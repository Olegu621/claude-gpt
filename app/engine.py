"""Shared GUI and terminal launcher for ClawGod and the local Code Mode bridge."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROFILE = Path.home() / ".claude/settings.gpt.json"


def registry(root):
    path = root / "extensions.json"
    return (
        json.loads(path.read_bytes())
        if path.exists()
        else {"folders": [], "disabled": []}
    )


def plugin_info(folder):
    path = folder / ".claude-plugin/plugin.json"
    try:
        meta = (
            json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
        )
        components = [
            x
            for x in (
                "commands",
                "skills",
                "agents",
                "hooks",
                "scripts",
                ".mcp.json",
                ".lsp.json",
            )
            if (folder / x).exists()
        ]
        if not path.exists() and not components:
            return None
        name = meta.get("name", folder.name)
        if not isinstance(name, str) or not re.fullmatch(
            r"[a-zA-Z0-9._-]{1,120}", name
        ):
            return None
        return {
            "name": name,
            "description": str(meta.get("description", ""))[:300],
            "version": str(meta.get("version", ""))[:40],
            "components": components,
            "path": str(folder),
        }
    except (ValueError, OSError, AttributeError):
        return None


def plugins(root):
    cfg = registry(root)
    base = root / "claude-gpt-dev/plugins"
    builtins = sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []
    rows = []
    for p in dict.fromkeys(builtins + [Path(x) for x in cfg["folders"]]):
        row = plugin_info(p)
        if row:
            rows.append(
                dict(**row, active=str(p) not in cfg["disabled"], builtin=p in builtins)
            )
    return rows


def manage(root, req):
    cfg = registry(root)
    rows = plugins(root)
    op = req["action"]
    if op == "list":
        return {"plugins": rows}
    if op == "create":
        name = req["name"].strip()
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,42}", name) or any(
            row["name"] == name for row in rows
        ):
            raise ValueError(
                "Выберите уникальное имя из строчных латинских букв, цифр и дефиса."
            )
        folder = root / "custom-plugins" / name
        folder.mkdir(parents=True, exist_ok=False)
        (folder / ".claude-plugin").mkdir()
        (folder / ".claude-plugin/plugin.json").write_text(
            json.dumps(
                {
                    "name": name,
                    "version": "1.0.0",
                    "description": "Моё расширение Claude GPT",
                },
                ensure_ascii=False,
            ),
            encoding="utf8",
        )
        skill = folder / "skills" / "hello"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\ndescription: Пример своей команды\ndisable-model-invocation: true\n---\nПоприветствуй пользователя и кратко объясни задачу $ARGUMENTS.\n",
            encoding="utf8",
        )
        (folder / "extension.mjs").write_text(
            (root / "engine/example.mjs").read_text(encoding="utf8"), encoding="utf8"
        )
        server = {
            "command": "node",
            "args": [str(root / "engine/extension.mjs"), str(folder / "extension.mjs")],
        }
        (folder / ".mcp.json").write_text(
            json.dumps({"mcpServers": {name: server}}, indent=2), encoding="utf8"
        )
        cfg["folders"].append(str(folder))
        cfg["disabled"].append(str(folder))
    elif op == "add":
        folder = Path(req["path"])
        if not re.fullmatch(r"[A-Za-z]:[\\/].+", str(folder)) or not folder.is_dir():
            raise ValueError("Выберите локальный каталог плагина.")
        folder = folder.resolve()
        info = plugin_info(folder)
        if not info or any(r["name"] == info["name"] for r in rows):
            raise ValueError("Плагин не найден или уже подключён.")
        cfg["folders"].append(str(folder))
        cfg["disabled"].append(str(folder))
    else:
        path = req["path"]
        row = next((x for x in rows if x["path"] == path), None)
        if not row:
            raise ValueError("Обновите список плагинов.")
        if op == "open":
            os.startfile(path, "explore")
            return {"plugins": rows}
        if op == "remove" and not row["builtin"]:
            cfg["folders"].remove(path)
        elif op not in ("enable", "disable"):
            raise ValueError("Недоступная операция.")
        cfg["disabled"] = [s for s in cfg["disabled"] if s != path]
        if op == "disable":
            cfg["disabled"].append(path)
    with tempfile.NamedTemporaryFile("w", dir=root, encoding="utf8", delete=False) as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(f.name, root / "extensions.json")
    return {"plugins": plugins(root)}


def plugin_args(root):
    return [
        arg for x in plugins(root) if x["active"] for arg in ("--plugin-dir", x["path"])
    ]


class Bridge:
    def __init__(self, profile=PROFILE):
        self.profile = profile
        self.temp = None
        base = json.loads(profile.read_bytes())["env"]["ANTHROPIC_BASE_URL"]
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", base):
            raise ValueError("Нужен локальный профиль LiteLLM.")
        self.proc = subprocess.Popen(
            ["node", str(ROOT / "engine/bridge.mjs"), base],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        port = self.proc.stdout.readline().strip()
        if not port.isdigit():
            self.close()
            raise ValueError(
                "Не удалось запустить Code Mode. Проверьте Node.js и зависимости."
            )
        self.url = "http://127.0.0.1:" + port.decode()

    def apply(self, env, cmd):
        # --settings env has precedence over inherited variables in ClawGod.
        # Keep the effective settings file private and scoped to this process.
        data = json.loads(self.profile.read_bytes())
        for key in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
            if key in data["env"]:
                env[key] = data["env"].pop(key)
        data["env"].update(ANTHROPIC_BASE_URL=self.url, ENABLE_TOOL_SEARCH="false")
        with tempfile.NamedTemporaryFile(
            "w",
            dir=self.profile.parent,
            suffix=".json",
            prefix="claude-gpt-runtime-",
            encoding="utf-8",
            delete=False,
        ) as temp:
            self.temp = Path(temp.name)
            json.dump(data, temp)
        cmd[cmd.index("--settings") + 1] = str(self.temp)
        env.update(ANTHROPIC_BASE_URL=self.url, ENABLE_TOOL_SEARCH="false")

    def close(self):
        if self.temp:
            self.temp.unlink(missing_ok=True)
        self.proc.stdin.close()
        self.proc.stdout.close()
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def terminal(args):
    aot = ROOT / "aot/claude.aot.exe"
    local = Path.home() / ".clawgod/aot-2.1.346"
    bun = Path.home() / ".bun/bin/bun.exe"
    env = os.environ.copy()
    if aot.exists():
        cmd = [str(aot)]
    elif (local / "cli.cjs").exists() and bun.exists():
        cmd = [str(bun), str(local / "cli.cjs")]
        env["CLAUDE_CODE_EXECPATH"] = str(local / "claude.aot.orig.exe")
    else:
        cmd = [shutil.which("clawgod") or shutil.which("claude") or "claude"]
    bridge = Bridge()
    try:
        cmd += [
            "--settings",
            str(PROFILE),
            "--add-dir",
            str(ROOT / "gpt-commands"),
            *plugin_args(ROOT),
            *args,
        ]
        bridge.apply(env, cmd)
        return subprocess.call(cmd, env=env)
    finally:
        bridge.close()


if __name__ == "__main__":
    sys.exit(terminal(sys.argv[1:]))
