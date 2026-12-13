"""Build ClawGod AOT locally, checking each input before it is used."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

SOURCE = Path(__file__).resolve().parents[1]
ROOT = Path.home() / ".config/litellm"
BASE = "https://raw.githubusercontent.com/0Chencc/clawgod/6cc0cf93f3c22ceba59d72d410b00cb416d741eb/src/shared/"
PACKAGE = "https://registry.npmjs.org/@anthropic-ai/claude-code-win32-x64/-/claude-code-win32-x64-2.1.346.tgz"


def verify(path, expected):
    with path.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != expected.lower():
        raise ValueError(f"Unexpected digest for {path.name}")


def download(url, dest, expected):
    with urllib.request.urlopen(url, timeout=90) as response, dest.open("xb") as f:
        shutil.copyfileobj(response, f)
    verify(dest, expected)


def add_launcher():
    folder = Path.home() / ".local/bin"
    folder.mkdir(exist_ok=True, parents=True)
    if shutil.which("clawgod") or any(folder.glob("clawgod.*")):
        return
    with (folder / "clawgod.cmd").open("x", encoding="ascii") as output:
        output.write('@echo off\n"%USERPROFILE%\\.config\\litellm\\aot\\claude.aot.exe" %*\nexit /b %ERRORLEVEL%\n')


def build():
    if not (ROOT / ".claude-gpt-managed").is_file():
        raise RuntimeError("Run setup first")
    if (ROOT / "aot/claude.aot.exe").is_file():
        verify(ROOT / "aot/claude.aot.exe", "1B75D9B3D5C7EEFF1731D210947476C82907F335EE79151F6B62B553514B6297")
        add_launcher()
        return
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        temp = Path(folder)
        stage = temp / "aot"
        package = temp / "claude.tgz"
        download(PACKAGE, package, "0D45C91D57A09A3C9A657395BAB704E1A03701E1969BA460607318980982FC4E")
        binary = temp / "claude.exe"
        with tarfile.open(package, "r:gz") as tgz:
            with tgz.extractfile("package/claude.exe") as src, binary.open("xb") as f:
                shutil.copyfileobj(src, f)
        verify(binary, "04BB534359956E47BD24441143FA86687B55054B6FC4ED7951AE7428589A655A")
        extract = temp / "extract-natives.mjs"
        download(BASE + extract.name, extract, "DEC4018EFC8FFDD58C7CAD8B1C50D4F69458BFCC7A907976C42C4AC14846DBBF")
        subprocess.run(["node", extract, binary, stage], check=True)
        patcher = stage / "aot-patches.mjs"
        download(BASE + patcher.name, patcher, "7322AD1B4BFC9FD4301D0C27E1E5C2C3A43EE9C45A58D76D5AE871AD27A24675")
        for file in ("patches.json", "build-local.mjs"):
            shutil.copyfile(SOURCE / "tools" / file, stage / file)
        for args in (["--capture"], [], ["--verify"]):
            subprocess.run(["node", stage / "build-local.mjs", *args], check=True)
        result = stage / "claude.aot.exe"
        verify(result, "1B75D9B3D5C7EEFF1731D210947476C82907F335EE79151F6B62B553514B6297")
        subprocess.run([result, "--version"], check=True, timeout=30)
        stage.rename(ROOT / "aot")
        add_launcher()


if __name__ == "__main__":
    build()
