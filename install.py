"""Install into a fresh user profile. Keep the Git checkout free of runtime files."""

import json
import os
import runpy
import secrets
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
COMMANDS = (
    "claude-gpt.cmd",
    "opencodex.cmd",
    "opencodex-cli.cmd",
    "claude-gpt-login.cmd",
    "claude-gpt-settings.cmd",
    "claude-gpt-chat.cmd",
    "claude-bat.bat",
)


def make_profile(root, key):
    profile = json.loads((SOURCE / "templates/profile.json").read_bytes())
    profile["env"]["ANTHROPIC_API_KEY"] = key
    py = (root / ".venv/Scripts/python.exe").as_posix()
    status = (root / "claude-gpt-dev/status.cjs").as_posix()
    profile["statusLine"] = {
        "type": "command",
        "command": f'node "{status}"',
        "padding": 0,
    }

    def command(script, args=""):
        cmd = f'"{py}" -I "{(root / script).as_posix()}"{args}'
        return {"type": "command", "command": cmd, "timeout": 5}

    profile["hooks"] = {
        "UserPromptExpansion": [
            {"matcher": "^login$", "hooks": [command("login_hook.py")]},
            {"matcher": "^settings$", "hooks": [command("login_hook.py")]},
            {
                "matcher": "^(focus|bookmarks|projects|plugins|gpt-plugins)$",
                "hooks": [command("login_hook.py")],
            },
        ],
        **{
            event: [{"hooks": [command("gpt_status.py", " --hook")]}]
            for event in ("UserPromptSubmit", "Stop")
        },
    }
    return profile


def enable_panel(root, profile):
    data = json.loads(profile.read_bytes())
    entries = data.setdefault("hooks", {}).setdefault("UserPromptExpansion", [])
    required = make_profile(root, "")["hooks"]["UserPromptExpansion"][1:]
    missing = [entry for entry in required if entry not in entries]
    migrate_max = data.get("effortLevel") == "max" and not data.get("env", {}).get(
        "CLAUDE_CODE_EFFORT_LEVEL"
    )
    if not missing and not migrate_max:
        return
    entries.extend(missing)
    if migrate_max:
        model = data.get("model") or data["env"]["ANTHROPIC_MODEL"]
        runpy.run_path(str(SOURCE / "app/panel_fields.py"))["set_effort"](
            data, model, "max"
        )
    with tempfile.NamedTemporaryFile(
        "w", dir=profile.parent, encoding="utf-8", delete=False
    ) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(f.name, profile)


def install(home):
    root = home / ".config/litellm"
    profile = home / ".claude/settings.gpt.json"
    folder = home / ".local/bin"
    marker = root / ".claude-gpt-managed"
    env = root / "litellm.env"
    if not marker.exists():
        existing = [
            p for p in (profile, *(folder / name for name in COMMANDS)) if p.exists()
        ]
        if root.exists():
            existing.extend(p for p in root.iterdir() if p.name != ".venv")
        if existing:
            sys.exit(
                "An existing installation was found. No changes made. See README.md."
            )
    python = root / ".venv/Scripts/python.exe"
    if not python.is_file():
        venv.create(root / ".venv", with_pip=True)
    subprocess.run(
        [
            str(python),
            "-I",
            "-m",
            "pip",
            "install",
            "-r",
            str(SOURCE / "requirements.txt"),
        ],
        check=True,
    )
    subprocess.run(
        [
            str(python),
            "-I",
            "-c",
            "import tkinter; from litellm.llms.chatgpt.authenticator import Authenticator",
        ],
        check=True,
    )
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        sys.exit("Install Node.js with npm first.")
    engine = root / "engine"
    engine.mkdir(exist_ok=True)
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(SOURCE / "app/engine" / name, engine / name)
    subprocess.run(
        [
            npm,
            "ci",
            "--legacy-peer-deps",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
        ],
        cwd=engine,
        check=True,
    )
    marker.touch()
    for source in (SOURCE / "app").rglob("*"):
        if (
            "node_modules" in source.parts
            or not source.is_file()
            or (
                source.suffix
                not in {
                    ".html",
                    ".css",
                    ".js",
                    ".py",
                    ".pyw",
                    ".cjs",
                    ".mjs",
                    ".gif",
                    ".webm",
                    ".png",
                    ".ico",
                    ".ps1",
                    ".yaml",
                    ".md",
                }
            )
        ):
            continue
        dest = root / source.relative_to(SOURCE / "app")
        if dest.name == "config.yaml" and dest.exists():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
    (root / "chatgpt/accounts").mkdir(exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    for name in COMMANDS:
        shutil.copyfile(SOURCE / "bin" / name, folder / name)
    if not env.exists():
        key = "sk-" + secrets.token_hex(32)
        env.write_text(
            f"LITELLM_MASTER_KEY={key}\nLITELLM_HTTP2=False\nAIOHTTP_KEEPALIVE_TIMEOUT=0\n",
            encoding="utf-8",
        )
    if profile.exists():
        enable_panel(root, profile)
    else:
        lines = env.read_text(encoding="utf-8").splitlines()
        key = next(
            line.split("=", 1)[1]
            for line in lines
            if line.startswith("LITELLM_MASTER_KEY=")
        )
        profile.parent.mkdir(parents=True, exist_ok=True)
        profile.write_text(
            json.dumps(make_profile(root, key), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    install(Path.home())
