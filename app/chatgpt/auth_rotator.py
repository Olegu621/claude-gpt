#!/usr/bin/env python3
"""Manual local profile selection for OpenCodex. No background switching."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

BASE = Path.home() / ".config" / "litellm" / "chatgpt"
AUTH = BASE / "auth.json"
ACCOUNTS = BASE / "accounts"
BACKUPS = ACCOUNTS / "backups"
STATE_FILE = ACCOUNTS / "state.json"
LOG_FILE = BASE / "auth_rotator.log"
DEFAULT_ACCOUNT = "account1"

NUMBER_RE = re.compile(r"(\d+)$")

LINK_MODE = "auto"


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
    target = fallback
    if not switch_to(target, state, dry_run=dry_run):
        return 1
    print(target)
    return 0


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
    args = parser.parse_args()
    LINK_MODE = args.link_mode

    state = load_state()
    if args.init:
        return initialize(state, dry_run=args.dry_run)
    if args.next:
        return force_next(state, dry_run=args.dry_run)
    parser.error("Choose --init or --next")


if __name__ == "__main__":
    sys.exit(main())
