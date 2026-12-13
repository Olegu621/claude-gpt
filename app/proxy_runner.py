"""Run the local proxy and its watcher. Persist only usage-limit events."""

import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

root = Path(__file__).resolve().parent
rotator = root / "chatgpt" / "auth_rotator.py"
parse = runpy.run_path(str(rotator))["parse_line"]
log = root / "litellm.log"


def limit_event(line):
    if "usage_limit_reached" not in line:
        return None
    result = parse(line)
    if result is None:
        return None
    uid, reset = result
    prefix = ("litellm_call_id=" + uid + " ") if uid else ""
    return prefix + json.dumps(
        {"error": {"type": "usage_limit_reached", "resets_at": reset}}
    )


def main():
    log.touch(exist_ok=True)
    os.environ["PYTHONUNBUFFERED"] = "1"
    watcher = subprocess.Popen(
        [
            sys.executable,
            "-I",
            str(rotator),
            "--source",
            "file",
            "--log-file",
            str(log),
        ],
        stdout=subprocess.DEVNULL,
    )
    try:
        with subprocess.Popen(
            [
                str(root / ".venv/Scripts/litellm.exe"),
                "--config",
                str(root / "config.yaml"),
                "--host",
                "127.0.0.1",
                "--port",
                "4000",
                "--num_workers",
                "1",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        ) as server:
            for line in server.stdout:
                try:
                    event = limit_event(line)
                    if event:
                        with log.open("a", encoding="utf-8") as f:
                            print(event, file=f)
                except (OSError, ValueError, TypeError, OverflowError):
                    pass
                if sys.stdout is not None and sys.stdout.isatty():
                    print(line, end="")
            return server.wait()
    finally:
        watcher.terminate()
        watcher.wait()


if __name__ == "__main__":
    sys.exit(main())
