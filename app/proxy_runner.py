"""Run a single local proxy and propagate its exit status."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def main():
    return subprocess.call(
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
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )


if __name__ == "__main__":
    sys.exit(main())
