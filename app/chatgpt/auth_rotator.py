#!/usr/bin/env python3
r"""Rotate LiteLLM's ChatGPT auth.json across any number of accounts.

Each account keeps its own auth file under ``accounts/accountN.json``. The
proxy reads ``auth.json`` on every request, so switching that path switches the
account without restarting LiteLLM. On POSIX ``auth.json`` is an atomic
symlink; on Windows, where symlinks need Developer Mode, it falls back to an
NTFS hard link with the active account tracked in ``state.json``.

The watcher reads LiteLLM's journal on systemd hosts and a log file elsewhere.
On ``usage_limit_reached`` it marks the active account burned until the
reported reset time and switches to the next unburned account in cyclic order.
When every account is burned it logs the exhausted state and leaves the last
active account in place; LiteLLM then returns the upstream 429.

``--next`` forces a switch to the next account in accountN order. The Windows
command ``claude-bat`` calls that path.

Stdlib only. No LiteLLM import is needed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

BASE = Path.home() / ".config" / "litellm" / "chatgpt"
CONF = BASE.parent
AUTH = BASE / "auth.json"
ACCOUNTS = BASE / "accounts"
BACKUPS = ACCOUNTS / "backups"
STATE_FILE = ACCOUNTS / "state.json"
LOG_FILE = BASE / "auth_rotator.log"
DEFAULT_PROXY_LOG = CONF / "litellm.log"
DEFAULT_UNIT = "litellm"
DEFAULT_ACCOUNT = "account1"

CALL_RE = re.compile(
    r"litellm_call_id=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
)
NUMBER_RE = re.compile(r"(\d+)$")
ERROR_START = '{"error"'

LINK_MODE = "auto"
DUPLICATE_WINDOW = 60  # seconds to attribute a repeated limit to the account we left


def now() -> float:
    return time.time()


def log(message: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def accounts() -> list[str]:
    names = [path.stem for path in ACCOUNTS.glob("account*.json") if path.is_file()]
    return sorted(names, key=_account_key)


def _account_key(name: str) -> tuple[int, str]:
    match = NUMBER_RE.search(name)
    return (int(match.group(1)) if match else sys.maxsize, name)


def primary_account() -> str:
    names = accounts()
    return names[0] if names else DEFAULT_ACCOUNT


def next_account(current: str, names: list[str] | None = None) -> str | None:
    names = names if names is not None else accounts()
    if not names:
        return None
    if current not in names:
        return names[0]
    return names[(names.index(current) + 1) % len(names)]


def link_active() -> str | None:
    """Return the symlink target on POSIX; hard links are tracked by state."""
    try:
        if AUTH.is_symlink():
            target = AUTH.resolve(strict=True)
            if target.parent == ACCOUNTS.resolve():
                return target.stem
    except OSError:
        pass
    return None


def _read_state_file() -> dict:
    try:
        raw = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    burned = raw.get("burned")
    switched_at = raw.get("switched_at")
    if not isinstance(switched_at, (int, float)):
        switched_at = 0
    return {
        "active": raw.get("active"),
        "burned": dict(burned) if isinstance(burned, dict) else {},
        "switched_from": raw.get("switched_from"),
        "switched_at": switched_at,
    }


def load_state() -> dict:
    raw = _read_state_file()
    active = link_active() or raw.get("active") or primary_account()
    return {
        "active": active,
        "burned": raw.get("burned", {}),
        "switched_from": raw.get("switched_from"),
        "switched_at": raw.get("switched_at", 0),
    }


def reload_state(state: dict) -> None:
    fresh = load_state()
    state.clear()
    state.update(fresh)


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, STATE_FILE)


def current_account(state: dict, dry_run: bool = False) -> str:
    """Symlink wins live; the hard-link/state path and dry runs use state."""
    if dry_run:
        return state.get("active") or link_active() or primary_account()
    return link_active() or state.get("active") or primary_account()


def backup(account: str) -> None:
    path = ACCOUNTS / f"{account}.json"
    try:
        BACKUPS.mkdir(parents=True, exist_ok=True)
        dest = BACKUPS / f"{account}-{int(now())}.json"
        shutil.copy2(path, dest)
        os.chmod(dest, 0o600)
        for old in sorted(BACKUPS.glob("account*.json"))[:-20]:
            old.unlink(missing_ok=True)
    except OSError as exc:
        log(f"backup failed for {account}: {exc}")


def _replace_with_retry(source: Path, destination: Path) -> None:
    last: OSError | None = None
    for _attempt in range(10):
        try:
            os.replace(source, destination)
            return
        except OSError as exc:
            last = exc
            # Windows can briefly hold auth.json open in the proxy.
            time.sleep(0.2)
    if last is not None:
        raise last


def install_link(account: str) -> None:
    target = ACCOUNTS / f"{account}.json"
    tmp = BASE / "auth.json.new"
    tmp.unlink(missing_ok=True)
    mode = LINK_MODE
    if mode == "auto":
        try:
            tmp.symlink_to(Path("accounts") / f"{account}.json")
        except OSError:
            os.link(target, tmp)
    elif mode == "symlink":
        tmp.symlink_to(Path("accounts") / f"{account}.json")
    elif mode == "hardlink":
        os.link(target, tmp)
    else:
        raise ValueError(f"unknown link mode: {mode}")
    _replace_with_retry(tmp, AUTH)


def switch_to(account: str, state: dict, dry_run: bool = False) -> bool:
    target = ACCOUNTS / f"{account}.json"
    if not target.is_file():
        log(f"cannot switch: {target} is missing")
        return False
    current = current_account(state, dry_run)
    if current == account:
        state["active"] = account
        return True
    if current and not dry_run:
        backup(current)
    log(f"switch {current or '?'} -> {account}")
    state["switched_from"] = current
    state["switched_at"] = int(now())
    if dry_run:
        state["active"] = account
        return True
    install_link(account)
    state["active"] = account
    save_state(state)
    return True


def initialize(state: dict, dry_run: bool = False) -> int:
    """Move a first login into accounts/account1.json and install the link."""
    ACCOUNTS.mkdir(parents=True, exist_ok=True)
    account1 = ACCOUNTS / "account1.json"
    if AUTH.exists() and not AUTH.is_symlink() and not account1.exists():
        shutil.copy2(AUTH, account1)
        os.chmod(account1, 0o600)
        log(f"migrated auth.json -> {account1}")
    if not accounts():
        log("no auth file and no accounts; run claude-gpt-login first")
        return 1
    target = "account1" if account1.exists() else primary_account()
    if dry_run:
        log(f"init would activate {target}")
        state["active"] = target
        return 0
    install_link(target)
    state["active"] = target
    state.setdefault("burned", {})
    save_state(state)
    log(
        f"initialized; active={target}; link={'symlink' if AUTH.is_symlink() else 'hardlink'}"
    )
    print(target)
    return 0


def force_next(state: dict, dry_run: bool = False) -> int:
    names = accounts()
    if not names:
        log("no accounts found")
        return 1
    current = current_account(state, dry_run)
    fallback = next_account(current, names)
    if fallback is None:
        return 1
    burned = state.get("burned", {})
    # Skip accounts still inside a known rate-limit window; the running
    # rotator would move off a burned active account on its next tick.
    target = _first_available(current, burned) or fallback
    if target == current:
        log(f"no other unburned account; staying on {current}")
    elif burned.get(target, 0) > now():
        log(f"all accounts are burned; forcing {target} anyway")
    else:
        log(f"forced switch {current or '?'} -> {target}")
    if not switch_to(target, state, dry_run=dry_run):
        return 1
    print(target)
    return 0


def parse_line(line: str) -> tuple[str | None, int] | None:
    call_id = None
    match = CALL_RE.search(line)
    if match:
        call_id = match.group(1)
    start = line.find(ERROR_START)
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(line[start:])
    except ValueError:
        return None
    if not isinstance(obj, dict):
        return None
    error = obj.get("error")
    if not isinstance(error, dict) or error.get("type") != "usage_limit_reached":
        return None
    resets_at = error.get("resets_at")
    if not isinstance(resets_at, (int, float)):
        resets_in = error.get("resets_in_seconds")
        if not isinstance(resets_in, (int, float)):
            return None
        resets_at = now() + float(resets_in)
    return call_id, int(resets_at)


def _first_available(start: str, burned: dict) -> str | None:
    names = accounts()
    if not names:
        return None
    order: list[str] = []
    cursor = start
    for _ in range(len(names)):
        cursor = next_account(cursor, names) or start
        order.append(cursor)
    for name in order:
        if burned.get(name, 0) <= now():
            return name
    return None


def handle(
    call_id: str | None,
    resets_at: int,
    state: dict,
    seen: deque[str],
    dry_run: bool = False,
) -> None:
    if call_id and call_id in seen:
        return
    if call_id:
        seen.append(call_id)
    active = current_account(state, dry_run)
    if active not in accounts():
        active = primary_account()
    burned = state.setdefault("burned", {})
    # A delayed error from the account we just left carries the same reset
    # epoch. Ignore it so it cannot mark the new active account as burned.
    # Only the account we actually switched from counts, and only briefly:
    # a genuine limit on the new account may share the same reset second.
    previous = state.get("switched_from")
    switched_at = float(state.get("switched_at") or 0)
    if (
        previous
        and previous != active
        and burned.get(previous) == resets_at
        and now() - switched_at <= DUPLICATE_WINDOW
    ):
        log(f"ignore duplicate resets_at={resets_at} from {previous} (active={active})")
        return
    if burned.get(active) == resets_at:
        return
    burned[active] = resets_at
    state["active"] = active
    reset_text = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(resets_at))
    log(f"usage limit on {active}; resets {reset_text} (epoch {resets_at})")
    target = _first_available(active, burned)
    if target:
        switch_to(target, state, dry_run=dry_run)
    else:
        log("all accounts exhausted; keeping the active account until reset")
    save_state(state)


def tick(state: dict, dry_run: bool = False) -> None:
    active = current_account(state, dry_run)
    burned = state.setdefault("burned", {})
    changed = False
    for account, until in list(burned.items()):
        if until <= now():
            del burned[account]
            changed = True
    if active not in accounts():
        target = _first_available(active, burned)
        if target and switch_to(target, state, dry_run=dry_run):
            changed = True
    elif burned.get(active, 0) > now():
        target = _first_available(active, burned)
        if target and switch_to(target, state, dry_run=dry_run):
            changed = True
    if changed:
        save_state(state)


def _journal_lines(unit: str):
    process = subprocess.Popen(
        ["/usr/bin/journalctl", "--user", "-u", unit, "-f", "-n", "0", "-o", "cat"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    try:
        while True:
            try:
                ready, _, _ = select.select([process.stdout], [], [], 5.0)
            except (OSError, ValueError):
                ready = []
            if not ready:
                yield None
                continue
            line = process.stdout.readline()
            if not line:
                if process.poll() is not None:
                    return
                continue
            yield line
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


def follow_journal(state: dict, seen: deque[str], dry_run: bool, unit: str) -> None:
    while True:
        log(f"watching journal for {unit}")
        try:
            for line in _journal_lines(unit):
                reload_state(state)
                if line is not None:
                    parsed = parse_line(line)
                    if parsed is not None:
                        handle(parsed[0], parsed[1], state, seen, dry_run=dry_run)
                tick(state, dry_run=dry_run)
        except KeyboardInterrupt:
            raise
        except Exception as exc:  # journalctl exited or was replaced
            log(f"journal watcher failed: {exc}")
        time.sleep(2)


def follow_file(state: dict, seen: deque[str], dry_run: bool, path: Path) -> None:
    log(f"watching log file {path}")
    position: int | None = None
    while True:
        reload_state(state)
        try:
            size = path.stat().st_size
            if position is None:
                position = size
            elif size < position:
                position = 0
            # Binary reads keep byte offsets valid. Windows PowerShell 5.1
            # writes Tee-Object output as UTF-16; this log is ASCII JSON, so
            # dropping the interleaved NULs recovers the text under either endianness.
            with open(path, "rb") as stream:
                stream.seek(position)
                while True:
                    raw = stream.readline()
                    if not raw:
                        break
                    if not raw.endswith(b"\n"):
                        break  # wait for the rest of the line
                    position = stream.tell()
                    line = raw.replace(b"\x00", b"").decode("utf-8", "replace")
                    parsed = parse_line(line)
                    if parsed is not None:
                        handle(parsed[0], parsed[1], state, seen, dry_run=dry_run)
        except OSError:
            pass
        tick(state, dry_run=dry_run)
        time.sleep(1)


def choose_source(requested: str) -> str:
    if requested in ("journal", "file"):
        return requested
    if os.name == "nt":
        return "file"
    if Path("/usr/bin/journalctl").exists():
        return "journal"
    return "file"


def main() -> int:
    global LINK_MODE

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--init",
        action="store_true",
        help="migrate auth.json into accounts/account1.json and link it",
    )
    parser.add_argument(
        "--next",
        action="store_true",
        help="force a switch to the next account and exit",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="log switches without changing auth.json"
    )
    parser.add_argument(
        "--link-mode",
        choices=("auto", "symlink", "hardlink"),
        default="auto",
        help="auth.json link type; auto is symlink then hardlink fallback",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "journal", "file"),
        default="auto",
        help="where to read LiteLLM errors from",
    )
    parser.add_argument("--log-file", type=Path, default=DEFAULT_PROXY_LOG)
    parser.add_argument("--journal-unit", default=DEFAULT_UNIT)
    parser.add_argument(
        "--test-line",
        action="append",
        default=[],
        metavar="LINE",
        help="process a synthetic journal line and exit (repeatable)",
    )
    args = parser.parse_args()
    LINK_MODE = args.link_mode

    state = load_state()
    seen: deque[str] = deque(maxlen=256)
    if args.init:
        return initialize(state, dry_run=args.dry_run)
    if args.next:
        return force_next(state, dry_run=args.dry_run)
    if args.test_line:
        for line in args.test_line:
            parsed = parse_line(line)
            if parsed is None:
                print("not a usage_limit line", file=sys.stderr)
                continue
            handle(parsed[0], parsed[1], state, seen, dry_run=args.dry_run)
        tick(state, dry_run=args.dry_run)
        print(json.dumps(state, indent=2, sort_keys=True))
        return 0

    def stop(*_args: object) -> None:
        raise KeyboardInterrupt

    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop)
    source = choose_source(args.source)
    log(
        f"starting rotator; source={source}; link_mode={LINK_MODE}; accounts={accounts()}"
    )
    try:
        if source == "journal":
            follow_journal(state, seen, args.dry_run, args.journal_unit)
        else:
            follow_file(state, seen, args.dry_run, args.log_file)
    except KeyboardInterrupt:
        log("stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
