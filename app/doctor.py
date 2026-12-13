#!/usr/bin/env python3
"""Read-only health check for the claude-gpt setup.

Checks the local files, the ChatGPT auth record, and the LiteLLM proxy's
liveness and model list. It never sends a model request and never prints a
token or a key.

Run with any Python 3.10+; it uses the standard library only.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
LITELLM_DIR = HOME / ".config" / "litellm"
CONFIG = LITELLM_DIR / "config.yaml"
# The package creates litellm.env; accept an existing `env` file too, so the
# doctor also works on a machine that followed an older layout.
ENV_FILE = LITELLM_DIR / "litellm.env"
if not ENV_FILE.is_file():
    ENV_FILE = LITELLM_DIR / "env"
AUTH_FILE = LITELLM_DIR / "chatgpt" / "auth.json"
PROFILE = HOME / ".claude" / "settings.gpt.json"
EXPECTED = {"gpt-6.1-terra", "gpt-6.2-sol", "gpt-6.2-astra", "gpt-6.3-astra"}
PLACEHOLDER = "REPLACE_WITH"

passed = 0
failed = 0


def check(ok: bool, label: str, detail: str = "") -> None:
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS  {label}" + (f"  ({detail})" if detail else ""))
    else:
        failed += 1
        print(f"FAIL  {label}" + (f"  ({detail})" if detail else ""))


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def main() -> int:
    print(f"Home: {HOME}\n")

    check(CONFIG.is_file(), "LiteLLM config exists", str(CONFIG))
    check(ENV_FILE.is_file(), "LiteLLM env file exists", str(ENV_FILE))
    check(PROFILE.is_file(), "Claude Code GPT profile exists", str(PROFILE))
    check(AUTH_FILE.is_file(), "ChatGPT auth file exists", str(AUTH_FILE))

    env = read_env()
    master = os.environ.get("LITELLM_MASTER_KEY") or env.get("LITELLM_MASTER_KEY", "")
    check(bool(master) and "REPLACE" not in master, "Master key is set")

    if AUTH_FILE.is_file():
        try:
            auth = json.loads(AUTH_FILE.read_text(encoding="utf-8"))
            keys = {"access_token", "refresh_token"}
            check(keys.issubset(auth), "Auth file has access + refresh tokens")
            check(bool(auth.get("account_id")), "Auth file has an account id")
        except (OSError, ValueError) as exc:
            check(False, "Auth file is valid JSON", str(exc))

    if PROFILE.is_file():
        try:
            profile = json.loads(PROFILE.read_text(encoding="utf-8"))
            penv = profile.get("env") or {}
            base = penv.get("ANTHROPIC_BASE_URL", "")
            check(
                base == "http://127.0.0.1:4000",
                "Profile points at the local proxy",
                base or "(missing)",
            )
            key = penv.get("ANTHROPIC_API_KEY", "")
            check(
                bool(key) and "REPLACE_WITH" not in key,
                "Profile has an API key",
            )
            check(key == master, "Profile key matches litellm.env")
        except (OSError, ValueError) as exc:
            check(False, "Profile is valid JSON", str(exc))

    if master and "REPLACE" not in master:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(
                "http://127.0.0.1:4000/health/liveliness", timeout=5
            ) as resp:
                check(resp.status == 200, "Proxy liveness", f"HTTP {resp.status}")
        except (urllib.error.URLError, OSError) as exc:
            check(False, "Proxy liveness", str(exc))

        req = urllib.request.Request(
            "http://127.0.0.1:4000/v1/models",
            headers={"Authorization": f"Bearer {master}"},
        )
        try:
            with opener.open(req, timeout=5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            ids = {item.get("id") for item in payload.get("data", [])}
            missing = EXPECTED - ids
            check(
                not missing,
                "All GPT models are served",
                ", ".join(sorted(missing)) or "ok",
            )
        except urllib.error.HTTPError as exc:
            check(False, "Model list", f"HTTP {exc.code} (check the master key)")
        except (urllib.error.URLError, OSError, ValueError) as exc:
            check(False, "Model list", str(exc))

    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the FAIL lines above before launching Claude Code.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
