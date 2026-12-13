"""Local status line and per-session Persistent hooks. No network or auth reads."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path.home() / ".config" / "litellm"
CONTINUE = "[persistent:continue:{tag}]"
GUIDANCE = """Codex-style Persistent mode is ON for this conversation.
Track all open requests, respect the user's latest scope and stopping conditions,
and keep working through implementation and verification. Don't stop at a plan
if you can act. Follow through on directly relevant checks, debug concrete
failures, and give brief progress updates. For requested monitoring, wait in
bounded intervals within the current turn. Do not schedule background automations.
Stop when verified, canceled, awaiting permission or user input, or genuinely
blocked. Report evidence and any remaining gap. Never expand permissions.
If you are about to end the turn with actionable work still pending, instead
continue using tools. Only if you need another pass, put {continuation}
on its own final line to request one extra pass. Never use it when finished."""


def marker(event: dict) -> Path | None:
    sid = event.get("session_id")
    if not isinstance(sid, str) or not sid:
        return None
    return ROOT / "persistent" / hashlib.sha256(sid.encode()).hexdigest()


def hook(event: dict) -> dict:
    flag = marker(event)
    if flag is None:
        return {}
    enabled = flag.is_file()
    continuation = CONTINUE.format(tag=flag.name[:12])
    name = event.get("hook_event_name")
    if name == "Stop":
        last = str(event.get("last_assistant_message") or "").strip().splitlines()
        if (
            enabled
            and event.get("stop_hook_active") is False
            and last
            and last[-1].strip() == continuation
        ):
            return {
                "decision": "block",
                "reason": "Resume the unfinished work now. This is the final extra pass. Verify the result or state the blocker; do not request another pass.",
            }
        return {}
    if name != "UserPromptSubmit":
        return {}
    words = str(event.get("prompt") or "").split()
    if words[:1] == ["/persistent"]:
        action = " ".join(words[1:]).lower() or ("off" if enabled else "on")
        if action == "on":
            flag.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not enabled:
                flag.touch(mode=0o600, exist_ok=False)
        elif action == "off":
            flag.unlink(missing_ok=True)
        state = "ON" if flag.is_file() else "OFF"
        if action not in ("on", "off", "status"):
            state = "invalid syntax; unchanged: " + state
        context = (
            f"claude-gpt switch: {state}. Confirm only. Do not continue earlier tasks."
        )
    elif enabled:
        context = GUIDANCE.format(continuation=continuation)
    else:
        context = ""
    if words and not words[0].startswith("/"):
        prefs = record(ROOT / "panel-prefs.json")
        notes = []
        if prefs.get("verbosity") in ("low", "medium", "high"):
            notes.append(f"Answer detail: {prefs['verbosity']}.")
        if prefs.get("personality") in ("friendly", "pragmatic", "mentor", "formal"):
            notes.append(f"Tone: {prefs['personality']}.")
        for key, text in (
            ("progress", "Give progress updates during longer tasks."),
            ("tests", "Verify your changes with relevant tests."),
            ("sources", "Link sources for verifiable factual claims."),
            ("summary", "End with a short summary."),
        ):
            if prefs.get(key) is True:
                notes.append(text)
        if isinstance(prefs.get("instructions"), str):
            notes.append(prefs["instructions"][:6000])
        if notes:
            context += (
                "\nUser preferences for this request, subject to explicit user instructions:\n"
                + "\n".join(notes)
            )
    if not context:
        return {}
    return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": context}}


def record(path: Path) -> dict:
    try:
        value = json.loads(path.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def active_slot(root: Path) -> Path | None:
    auth = root / "auth.json"
    accounts = root / "accounts"
    # samefile covers Unix symlinks and Windows hardlinks.
    for path in accounts.glob("account*.json"):
        try:
            if re.fullmatch(r"account[0-9]+\.json", path.name) and path.samefile(auth):
                return path
        except OSError:
            continue
    return None


def status(event: dict) -> str:
    parts = ["GPT"]
    flag = marker(event)
    if flag and flag.is_file():
        parts.append("Persistent")
    path = active_slot(ROOT / "chatgpt")
    if path:
        parts.append(path.stem)
        now = time.time()
        cache = record(path.with_suffix(".usage"))
        updated, windows = cache.get("updated"), cache.get("windows")
        if (
            isinstance(updated, (int, float))
            and 0 <= now - updated < 600
            and isinstance(windows, dict)
        ):
            for label in ("5h", "7d"):
                left = windows.get(label)
                if isinstance(left, (int, float)) and 0 <= left <= 100:
                    parts.append(f"{label} {left:g}% left (cached)")
        limits = record(path.parent / "state.json").get("burned")
        reset = limits.get(path.stem) if isinstance(limits, dict) else None
        if isinstance(reset, (int, float)) and now < reset < 32503680000:
            parts.append(
                time.strftime("limited until %b %d %H:%M", time.localtime(reset))
            )
    window = event.get("context_window")
    used = window.get("used_percentage") if isinstance(window, dict) else None
    if isinstance(used, (int, float)) and 0 <= used <= 100:
        parts.append(f"context {used:g}%")
    return " | ".join(parts)


if __name__ == "__main__":
    data = json.load(sys.stdin)
    print(json.dumps(hook(data)) if "--hook" in sys.argv else status(data))
