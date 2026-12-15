"""OpenCodex preferences shared by the GUI, the native CLI and the Pi bridge."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
USER = Path.home() / ".opencodex"
PI = Path.home() / ".pi/agent"
EXPOSURES = ("codemode", "direct", "deferred", "hidden")


def read(path):
    if not path.exists():
        return {}
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError("Ожидался объект JSON.")  # noqa: TRY004
    return obj


def write(path, value):
    if path.is_symlink():
        raise ValueError("Выберите обычный файл.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, encoding="utf8", delete=False
    ) as f:
        f.write(
            value
            if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        )
    os.replace(f.name, path)


def rev(path):
    return hashlib.sha256(path.read_bytes() if path.is_file() else b"").hexdigest()


def trusted(folder):
    return bool(folder and read(USER / "trust.json").get(str(Path(folder).resolve())))


def project_dir(folder):
    path = Path(folder).resolve()
    cfg = path / ".pi"
    if cfg.resolve().parent != path:
        raise ValueError("Каталог .pi должен находиться внутри проекта.")
    return cfg


def files(root, folder, req):
    op = req["action"]
    if op == "trust":
        if not folder or not Path(folder).is_dir():
            raise ValueError("Сначала выберите проект.")
        t = read(USER / "trust.json")
        t[str(Path(folder).resolve())] = req["enabled"] is True
        write(USER / "trust.json", t)
    allowed = trusted(folder)
    project = req.get("scope") == "project" and allowed
    base = project_dir(folder) if project else USER
    if req.get("scope") == "project" and not allowed and op not in ("trust", "list"):
        raise ValueError("Сначала подтвердите доверие к проекту.")
    prompt = base / "APPEND_SYSTEM.md"
    mcp = base / "mcp.json"
    if any(p.is_symlink() for p in (prompt, mcp)):
        raise ValueError("Для настроек нужны обычные файлы.")
    info = read(mcp)
    servers = info.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError("Проверьте mcpServers.")  # noqa: TRY004
    if op not in ("list", "trust"):
        if req.get("revision") != rev(prompt) + rev(mcp):
            raise ValueError("Файл изменился. Обновите раздел.")
        if op == "prompt":
            text = req["text"]
            if not isinstance(text, str) or len(text) > 64000 or "\x00" in text:
                raise ValueError("Максимум 64 000 символов.")
            write(prompt, text)
        elif op == "resetPrompt":
            if prompt.exists():
                os.replace(
                    prompt, prompt.with_suffix(".md.bak-" + uuid.uuid4().hex[:8])
                )
        else:
            name = req["name"]
            if op == "add":
                if (
                    not re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", name)
                    or name in servers
                    or name in ("lens", "opencodex-goal")
                ):
                    raise ValueError("Нужно уникальное имя латиницей.")
                address = req["address"].strip()
                if not address or any(c in address for c in ("\n", "\r", "\x00")):
                    raise ValueError("Укажите команду или URL.")
                if req["transport"] == "http":
                    u = urlsplit(address)
                    if (
                        not u.hostname
                        or u.username
                        or u.password
                        or u.query
                        or u.fragment
                        or (
                            u.scheme != "https"
                            and not (
                                u.scheme == "http"
                                and u.hostname in ("127.0.0.1", "localhost", "::1")
                            )
                        )
                    ):
                        raise ValueError(
                            "Введите HTTPS URL без ключей и параметров либо локальный адрес."
                        )
                    entry = {"url": address}
                else:
                    try:
                        args = json.loads(req.get("args") or "[]")
                    except ValueError as exc:
                        raise ValueError(
                            "Аргументы указываются массивом JSON."
                        ) from exc
                    if not isinstance(args, list) or not all(
                        isinstance(x, str) for x in args
                    ):
                        raise ValueError("Нужен массив строк.")
                    entry = {"command": address, "args": args}
                servers[name] = {**entry, "enabled": False, "exposure": "codemode"}
            elif name not in servers:
                raise ValueError("Сервер не найден.")
            elif op == "remove":
                del servers[name]
            elif op == "toggle":
                servers[name]["enabled"] = req.get("enabled") is True
            elif op == "visibility" and req.get("value") in EXPOSURES:
                servers[name]["exposure"] = req["value"]
            else:
                raise ValueError("Неизвестное действие.")
            write(mcp, info)
    return {
        "folder": folder,
        "project": project,
        "trusted": allowed,
        "path": str(base),
        "exists": prompt.exists(),
        "text": prompt.read_text(encoding="utf-8-sig") if prompt.exists() else "",
        "revision": rev(prompt) + rev(mcp),
        "servers": [
            {
                "name": k,
                "kind": "HTTP" if "url" in v else "stdio",
                "enabled": v.get("enabled", True),
                "exposure": v.get("exposure", "codemode"),
            }
            for k, v in servers.items()
            if isinstance(v, dict)
        ],
    }


def resolve(folder, goal=None, plan=False):
    prefs = read(ROOT / "panel-prefs.json")
    roots = ([PI] if prefs.get("piFiles", False) else []) + [USER]
    allowed = trusted(folder)
    if allowed:
        roots.append(project_dir(folder))
    servers = {}
    append = None
    for root in roots:
        f = root / "APPEND_SYSTEM.md"
        if f.is_file() and not f.is_symlink():
            append = f
        if plan:
            continue
        for name, cfg in read(root / "mcp.json").get("mcpServers", {}).items():
            if not isinstance(cfg, dict) or not re.fullmatch(r"[\w-]+", name):
                continue
            if not any(k in cfg for k in ("command", "url", "type")):
                if name in servers:
                    servers[name].update(
                        {
                            k: cfg[k]
                            for k in ("exposure", "enabled", "toolExposure")
                            if k in cfg
                        }
                    )
            else:
                servers[name] = cfg
    lens = bool(not plan and allowed and prefs.get("lens", True))
    if lens:
        servers["lens"] = {
            "command": "node",
            "args": [
                str(ROOT / "engine/node_modules/pi-lens/dist/mcp/server.js"),
                "--cwd=" + folder,
            ],
            "exposure": "codemode",
        }
    if goal and not plan:
        servers["opencodex-goal"] = {
            "command": "node",
            "args": [
                str(ROOT / "engine/extension.mjs"),
                str(ROOT / "engine/goal.mjs"),
                str(goal),
            ],
            "exposure": "direct",
        }
    native = {}
    policies = {}
    for name, cfg in servers.items():
        if cfg.get("enabled") is False:
            continue
        policies[name] = {k: cfg[k] for k in ("exposure", "toolExposure") if k in cfg}
        if cfg.get("exposure") == "hidden" and not cfg.get("toolExposure"):
            continue
        if "url" in cfg:
            native[name] = {
                "type": "http",
                "url": cfg["url"],
                "headers": cfg.get("headers", {}),
            }
        elif "command" in cfg:
            cmd = cfg["command"]
            args = cfg.get("args", [])
            if cfg.get("cwd"):
                cmd, args = (
                    "node",
                    [
                        str(ROOT / "engine/cwd.mjs"),
                        str(Path(cfg["cwd"]).expanduser()),
                        cmd,
                        *args,
                    ],
                )
            native[name] = {
                "type": "stdio",
                "command": os.path.expanduser(cmd),
                "args": [os.path.expanduser(x) for x in args],
                "env": cfg.get("env", {}),
            }
    return {
        "append": str(append) if append else None,
        "hash": rev(append) if append else None,
        "native": native,
        "lens": lens,
        "policy": {
            "mode": prefs.get("codeMode", "on"),
            "hints": prefs.get("binHints", True),
            "servers": policies,
        },
    }


def goal_op(path, op, **args):
    out = subprocess.run(
        ["node", str(ROOT / "engine/goal.mjs"), "control", str(path)],
        input=json.dumps(dict(op=op, **args)).encode(),
        capture_output=True,
        check=False,
        timeout=10,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if out.returncode:
        raise ValueError("Не удалось обновить цель. Проверьте Node.js и зависимости.")
    result = json.loads(out.stdout)
    if not result.get("ok"):
        raise ValueError(result.get("message", "Проверьте цель."))
    return result.get("goal")
