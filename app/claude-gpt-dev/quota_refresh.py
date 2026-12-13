"""Refresh numeric window usage on demand, without refreshing or changing credentials."""

import concurrent.futures
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import httpx

HERE = Path(__file__).resolve().parent
SLOTS = HERE.parent / "chatgpt" / "accounts"
CACHE = HERE / "account-limits.json"
LOCK = HERE / "account-limits.lock"


def fetch(slot):
    try:
        auth = json.loads(slot.read_bytes())
        response = httpx.get(
            "https://chatgpt.com/backend-api/wham/usage",
            headers={
                "Authorization": "Bearer " + auth["access_token"],
                "ChatGPT-Account-Id": auth["account_id"],
            },
            follow_redirects=False,
            timeout=8,
        )
        if response.status_code != 200:
            return None
        data = response.json()
        if data.get("account_id") and data["account_id"] != auth["account_id"]:
            return None
        now = int(time.time())
        periods = []
        for key in ("primary_window", "secondary_window"):
            item = data["rate_limit"].get(key)
            if not item:
                continue
            seconds = int(item["limit_window_seconds"])
            used = float(item["used_percent"])
            reset = int(item.get("reset_at") or 0)
            if seconds in (18000, 604800) and math.isfinite(used) and 0 <= used <= 100:
                periods.append(dict(minutes=seconds // 60, used=used, reset=reset))
        if periods:
            return dict(at=now, windows=periods)
    except Exception:
        # Never surface account data, response bodies, or headers in the terminal.
        return None


def refresh():
    try:
        if LOCK.exists() and time.time() - LOCK.stat().st_mtime > 90:
            LOCK.unlink(missing_ok=True)
        LOCK.touch(exist_ok=False)
    except OSError:
        return
    try:
        try:
            old = json.loads(CACHE.read_bytes()).get("accounts", {})
        except (OSError, ValueError, AttributeError):
            old = {}
        slots = sorted(
            p
            for p in SLOTS.glob("account*.json")
            if re.fullmatch(r"account[0-9]+", p.stem) and p.is_file()
        )
        results = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            for slot, result in zip(slots, pool.map(fetch, slots)):
                entry = result or old.get(slot.stem)
                if entry:
                    results[slot.stem] = entry
        with tempfile.NamedTemporaryFile(
            "w", dir=HERE, delete=False, encoding="utf-8"
        ) as f:
            json.dump(dict(checked=int(time.time()), accounts=results), f)
        try:
            os.replace(f.name, CACHE)
        finally:
            Path(f.name).unlink(missing_ok=True)
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    refresh()
