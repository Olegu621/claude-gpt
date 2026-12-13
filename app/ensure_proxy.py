"""Start the loopback proxy on demand and wait for it to respond."""

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def ready():
    try:
        with OPENER.open(
            "http://127.0.0.1:4000/health/liveliness", timeout=1
        ) as response:
            return response.status == 200
    except OSError:
        return False


def main():
    if ready():
        return
    with socket.socket() as sock:
        sock.settimeout(1)
        if sock.connect_ex(("127.0.0.1", 4000)) == 0:
            sys.exit("Port 4000 is busy. Check the existing service.")
    process = subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-WindowStyle",
            "Hidden",
            "-File",
            str(ROOT / "start-litellm.ps1"),
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    for _ in range(90):
        time.sleep(1)
        if ready():
            return
        if process.poll() is not None:
            break
    sys.exit("Proxy not ready. Run start-litellm.ps1 in PowerShell to see the error.")


if __name__ == "__main__":
    main()
