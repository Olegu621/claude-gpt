"""Local-only settings for OpenCodex. Never send the profile or auth records to the renderer."""

import hashlib
import hmac
import json
import os
import re
import runpy
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "panel"
PROFILE = Path.home() / ".claude/settings.gpt.json"
PREFS = ROOT / "panel-prefs.json"
BACKUP = ROOT / "panel-undo.json"
ACCOUNTS = ROOT / "chatgpt/accounts"
engine = runpy.run_path(str(ROOT / "engine.py"))
schema = runpy.run_path(str(ROOT / "panel_fields.py"))
FIELDS = schema["FIELDS"]
DISABLE = {"disableAutoMode", "disableDeepLinkRegistration"}
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.Lock()


def read(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise TypeError("Файл настроек повреждён.")
    return data


def write(path, data):
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, encoding="utf-8", delete=False
    ) as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def validate(k, value):
    if k not in FIELDS:
        return False
    field = FIELDS[k]
    if type(value) is not type(field["default"]):
        return False
    opts = field["options"]
    if isinstance(value, bool):
        return True
    if isinstance(value, int):
        return opts[0] <= value <= opts[1]
    if opts:
        return value in opts
    if k == "ui.instructions":
        return len(value) <= 6000 and "\x00" not in value
    if k == "ui.pins":
        return len(value) <= 20 and all(
            isinstance(s, str) and re.fullmatch("[a-z]+", s) for s in value
        )
    if k == "ui.projects":
        return len(value) <= 12 and all(
            isinstance(s, str)
            and len(s) < 1024
            and re.fullmatch(r"[a-zA-Z]:[\\/][^:\x00-\x1f]*", s)
            for s in value
        )
    if k == "ui.bookmarks":
        return len(value) <= 40 and all(valid_bookmark(s) for s in value)
    return False


def valid_bookmark(url):
    if not isinstance(url, str) or len(url) > 1024 or not url.startswith("https://"):
        return False
    try:
        parts = urlsplit(url)
        return bool(
            parts.hostname
            and parts.username is None
            and parts.password is None
            and not re.search(r"[\\\s\x00-\x1f]", url)
            and (parts.port is None or parts.port > 0)
        )
    except ValueError:
        return False


def values(profile, prefs):
    result = {}
    for k, f in FIELDS.items():
        d = f["default"]
        if k.startswith("ui."):
            v = prefs.get(k[3:], d)
        elif k in DISABLE:
            v = profile.get(k) == "disable"
        elif k.startswith("env."):
            v = profile.get("env", {}).get(k[4:], d)
            if isinstance(d, bool):
                v = str(v).lower() in ("1", "true", "yes")
            elif isinstance(d, int) and str(v).isdigit():
                v = int(v)
        elif k.startswith("permissions."):
            v = profile.get("permissions", {}).get(k.split(".")[1], d)
        elif k == "model":
            v = profile.get(k) or profile.get("env", {}).get("ANTHROPIC_MODEL", d)
        elif k == "effortLevel":
            v = profile.get("env", {}).get("CLAUDE_CODE_EFFORT_LEVEL") or profile.get(
                k, d
            )
        else:
            v = profile.get(k, d)
        result[k] = v if validate(k, v) else d
    return result


def revision():
    h = hashlib.sha256()
    for path in (PROFILE, PREFS):
        h.update(path.read_bytes() if path.exists() else b"")
    return h.hexdigest()


def changes_for(profile, prefs, changes):
    for k, val in changes.items():
        if not validate(k, val):
            raise ValueError(
                "Проверьте значение поля «" + FIELDS.get(k, {}).get("label", "?") + "»."
            )
        if k.startswith("ui."):
            prefs[k[3:]] = val
        elif k in DISABLE:
            if val:
                profile[k] = "disable"
            else:
                profile.pop(k, None)
        elif k.startswith("env."):
            key = k[4:]
            profile["env"][key] = str(int(val)) if isinstance(val, bool) else str(val)
            if key.startswith("ANTHROPIC_DEFAULT_"):
                name = val.replace("gpt-", "GPT-").rsplit("-", 1)
                profile["env"][key + "_NAME"] = (
                    name[0] + " " + name[1].title() + " (Codex)"
                )
        elif k.startswith("permissions."):
            key = k.split(".")[1]
            if val == "inherit":
                profile.get("permissions", {}).pop(key, None)
            else:
                profile.setdefault("permissions", {})[key] = val
        elif k == "model":
            profile["env"]["ANTHROPIC_MODEL"] = profile[k] = val
        else:
            profile[k] = val
    current = values(profile, prefs)
    if "model" in changes or "effortLevel" in changes:
        schema["set_effort"](
            profile,
            current["model"],
            changes.get("effortLevel", current["effortLevel"]),
        )
    if current["env.BASH_DEFAULT_TIMEOUT_MS"] > current["env.BASH_MAX_TIMEOUT_MS"]:
        raise ValueError("Обычный тайм-аут Bash превышает максимальный.")
    if current["ui.warning"] <= current["ui.critical"]:
        raise ValueError("Жёлтый порог должен быть больше красного.")
    if (
        current["env.MAX_THINKING_TOKENS"]
        >= current["env.CLAUDE_CODE_MAX_OUTPUT_TOKENS"]
    ):
        raise ValueError("Бюджет рассуждения должен быть меньше лимита ответа.")
    if (
        current["env.CLAUDE_CODE_AUTO_COMPACT_WINDOW"]
        > current["env.CLAUDE_CODE_MAX_CONTEXT_TOKENS"]
    ):
        raise ValueError("Порог сжатия не должен превышать окно контекста.")


def save(changes, expected, restore=False):
    if expected != revision():
        raise ValueError("Настройки изменились в другом окне. Обновите страницу.")
    if not PROFILE.is_file():
        raise ValueError("Сначала установите профиль OpenCodex.")
    profile, prefs = read(PROFILE), read(PREFS)
    if profile.get("env", {}).get("ANTHROPIC_BASE_URL") != "http://127.0.0.1:4000":
        raise ValueError("Ожидался локальный профиль OpenCodex.")
    # Keep a reversible patch, never a copy of the key, hooks or entire profile.
    before = {
        k: profile.get(k)
        for k in ("model", "modelSettings", "permissions", "env", *FIELDS)
        if k in profile
    }
    old = json.loads(json.dumps(before))
    previous = read(PREFS)
    if restore:
        undo = read(BACKUP)
        if not undo or undo.get("after") != expected:
            raise ValueError("Нет подходящей точки отката.")
        for path, exists, value in undo["patch"]:
            if path[0] not in FIELDS and path[0] not in (
                "modelSettings",
                "permissions",
                "env",
            ):
                raise ValueError("Неверная копия.")
            if path[0] == "env" and not (
                ("env." + path[-1]) in FIELDS
                or path[-1] in ("ANTHROPIC_MODEL", "CLAUDE_CODE_EFFORT_LEVEL")
                or re.fullmatch(
                    "ANTHROPIC_DEFAULT_(OPUS|SONNET|HAIKU|FABLE)_MODEL_NAME", path[-1]
                )
            ):
                raise ValueError("Неверная копия.")
            obj = profile
            for key in path[:-1]:
                obj = obj.setdefault(key, {})
            if exists:
                obj[path[-1]] = value
            else:
                obj.pop(path[-1], None)
        prefs = undo["prefs"]
    else:
        if not isinstance(changes, dict) or not changes:
            raise ValueError("Нет изменений.")
        changes_for(profile, prefs, changes)
    patch = []

    def diff(a, b, prefix):
        for k in set(a) | set(b):
            if k in a and k in b and a[k] == b[k]:
                continue
            if isinstance(b.get(k), dict) and isinstance(a.get(k), dict):
                diff(a[k], b[k], prefix + [k])
            else:
                patch.append([prefix + [k], k in a, a.get(k)])

    diff(
        old,
        {
            k: profile[k]
            for k in ("model", "modelSettings", "permissions", "env", *FIELDS)
            if k in profile
        },
        [],
    )
    if revision() != expected:
        raise ValueError("Профиль изменён. Обновите страницу.")
    if prefs != previous:
        write(PREFS, prefs)
    try:
        if patch:
            write(PROFILE, profile)
    except Exception:
        if prefs != previous:
            write(PREFS, previous)
        raise
    write(BACKUP, {"patch": patch, "prefs": previous, "after": revision()})


def accounts():
    state = read(ACCOUNTS / "state.json")
    data = read(ROOT / "claude-gpt-dev/account-limits.json").get("accounts", {})
    live = read(ROOT / "claude-gpt-dev/codex-limits.json")
    rows = []
    for p in ACCOUNTS.glob("account*.json"):
        if not re.fullmatch(r"account\d+", p.stem):
            continue
        row = {
            "id": p.stem,
            "active": p.stem == state.get("active"),
            "limited": state.get("burned", {}).get(p.stem, 0) > time.time(),
        }
        entries = [data.get(p.stem, {})]
        if live.get("account") == p.stem:
            entries.append(live)
        for entry in sorted(entries, key=lambda e: e.get("at", 0)):
            if not -3 <= time.time() - entry.get("at", 0) < 1800:
                continue
            for w in entry.get("windows", []):
                if w.get("minutes") not in (300, 10080):
                    continue
                key = str(w["minutes"])
                if w.get("reset") and w["reset"] <= time.time():
                    row.pop(key, None)
                elif isinstance(w.get("used"), (int, float)) and w["used"] >= 0:
                    row[key] = round(max(0, 100 - w["used"]), 1)
        rows.append(row)
    return sorted(rows, key=lambda a: int(a["id"][7:]))


def transfer():
    paths = [
        Path(os.getenv("CODEX_HOME") or Path.home() / ".codex"),
        Path.home() / ".codex",
    ]
    if os.getenv("LOCALAPPDATA"):
        paths.extend(
            sorted(
                Path(os.environ["LOCALAPPDATA"]).glob(
                    "Packages/OpenAI.Codex_*/LocalCache/Local/CodexProfiles/Account*/codex"
                )
            )
        )
    result = []
    for p in dict.fromkeys(paths):
        try:
            d = tomllib.loads((p / "config.toml").read_text(encoding="utf-8-sig"))
        except (ValueError, OSError):
            continue
        name = "Codex CLI" if p.name == ".codex" else "Codex Desktop"
        if re.fullmatch("Account[0-9]+", p.parent.name):
            name += " · " + p.parent.name
        result.append({"name": name, "changes": compatible(d)})
    return result


def compatible(d):
    options = {
        "model": d.get("model"),
        "effortLevel": d.get("model_reasoning_effort"),
        "ui.verbosity": d.get("model_verbosity"),
        "ui.personality": d.get("personality"),
        "env.CLAUDE_CODE_MAX_CONTEXT_TOKENS": d.get("model_context_window"),
        "env.CLAUDE_CODE_AUTO_COMPACT_WINDOW": d.get("model_auto_compact_token_limit"),
    }
    tui = d.get("tui", {})
    if isinstance(tui, dict):
        for src, dest in [
            ("status_line_use_colors", "ui.statusColor"),
            ("auto_recap", "awaySummaryEnabled"),
            ("copy_on_select", "ui.copySelection"),
            ("copy_on_select_clear_selection", "ui.clearSelection"),
            ("raw_output_mode", "ui.raw"),
            ("max_conversation_width", "ui.chatWidth"),
            ("show_tooltips", "ui.hints"),
            ("show_tooltips", "spinnerTipsEnabled"),
        ]:
            options[dest] = tui.get(src)
        if isinstance(tui.get("animations"), bool):
            options["prefersReducedMotion"] = not tui["animations"]
        if isinstance(tui.get("vim_mode_default"), bool):
            options["editorMode"] = "vim" if tui["vim_mode_default"] else "normal"
        options["theme"] = tui.get("theme")
        options["ui.theme"] = tui.get("theme")
        if isinstance(tui.get("effects"), dict):
            options["ui.welcome"] = tui["effects"].get("welcome")
            options["ui.progressTitle"] = tui["effects"].get("title")
        if isinstance(tui.get("notifications"), bool):
            options["ui.notifyDone"] = options["ui.notifyPermission"] = tui[
                "notifications"
            ]
        if tui.get("notifications") is False:
            options["preferredNotifChannel"] = "notifications_disabled"
        elif tui.get("notification_method") == "bel":
            options["preferredNotifChannel"] = "terminal_bell"
        if tui.get("alternate_screen") in ("always", "never"):
            options["tui"] = (
                "fullscreen" if tui["alternate_screen"] == "always" else "default"
            )
        if isinstance(tui.get("collapse_turn_details"), bool):
            options["viewMode"] = "focus" if tui["collapse_turn_details"] else "default"
        if tui.get("status_line") == []:
            options["ui.status"] = False
        elif isinstance(tui.get("status_line"), list):
            items = tui["status_line"]
            options["ui.status"] = True
            for key, labels in {
                "statusModel": ("model-name", "model-with-reasoning"),
                "statusEffort": ("model-with-reasoning", "reasoning-effort"),
                "statusProject": ("current-dir", "project-root"),
                "statusContext": (
                    "context-used",
                    "context-remaining",
                    "context-window-size",
                ),
                "statusShort": ("five-hour-limit",),
                "statusWeek": ("weekly-limit",),
            }.items():
                options["ui." + key] = any(x in items for x in labels)
    if isinstance(d.get("analytics"), dict) and d["analytics"].get("enabled") is False:
        options["env.DISABLE_TELEMETRY"] = True
    if d.get("check_for_update_on_startup") is False:
        options["env.DISABLE_AUTOUPDATER"] = True
    if isinstance(d.get("agents"), dict):
        options["ui.parallelChats"] = d["agents"].get(
            "max_concurrent_threads_per_session"
        )
        options["env.CLAUDE_CODE_SUBAGENT_MODEL"] = d["agents"].get(
            "default_subagent_model"
        )
    if isinstance(d.get("memories"), dict):
        options["autoMemoryEnabled"] = d["memories"].get("use_memories")
    if d.get("hide_agent_reasoning") is True:
        options["showThinkingSummaries"] = False
    if d.get("model_reasoning_summary") in ("auto", "detailed", "concise", "none"):
        options["showThinkingSummaries"] = d["model_reasoning_summary"] != "none"
    if d.get("sandbox_mode") == "read-only":
        options["permissions.defaultMode"] = "plan"
    elif d.get("approval_policy") in ("on-request", "untrusted"):
        options["permissions.defaultMode"] = "default"
    return {k: v for k, v in options.items() if validate(k, v)}


def state():
    rev = revision()
    profile = read(PROFILE)
    inherited = []
    for k in FIELDS:
        if k.startswith("ui.") or k in DISABLE or k == "permissions.defaultMode":
            continue
        if k == "model" and profile.get("env", {}).get("ANTHROPIC_MODEL"):
            continue
        if k == "effortLevel" and profile.get("env", {}).get(
            "CLAUDE_CODE_EFFORT_LEVEL"
        ):
            continue
        parts = k.split(".")
        parent = profile if len(parts) == 1 else profile.get(parts[0], {})
        if parts[-1] not in parent:
            inherited.append(k)
    return {
        "values": values(profile, read(PREFS)),
        "inherited": inherited,
        "revision": rev,
        "canUndo": read(BACKUP).get("after") == rev,
        "accounts": accounts(),
    }


def action(req):
    op = req["op"]
    if op == "ping":
        return {}
    if op == "init":
        return dict(
            **state(),
            fields=FIELDS,
            startup="plugins" if sys.argv[1:] == ["--plugins"] else "",
        )
    if op in ("save", "undo"):
        save(req.get("changes"), req["revision"], op == "undo")
        return state()
    if op == "features":
        folder = req.get("folder", "")
        if folder and folder not in read(PREFS).get("projects", []):
            raise ValueError("Выберите проект в окне агента.")
        return engine["features"]["files"](ROOT, folder, req)
    if op == "plugins":
        return engine["manage"](ROOT, req)
    if op == "import":
        return {"imports": transfer()}
    if op == "choose":
        proc = subprocess.run(
            [sys.executable, "-I", str(ROOT / "panel.py"), "--choose"],
            cwd=ROOT,
            capture_output=True,
            check=True,
        )
        return {"folder": proc.stdout.decode("utf-8")}
    if op == "explore":
        folder = req.get("folder")
        if (
            not validate("ui.projects", [folder])
            or folder not in read(PREFS).get("projects", [])
            or not Path(folder).is_dir()
        ):
            raise ValueError(
                "Сохраните настройки и проверьте, что папка проекта доступна."
            )
        os.startfile(folder, "explore")
        return {}
    if op == "switch":
        key = req["id"]
        if not any(r["id"] == key and not r["limited"] for r in accounts()):
            raise ValueError("Аккаунт недоступен.")
        rot = runpy.run_path(str(ROOT / "chatgpt/auth_rotator.py"))
        if not rot["switch_to"](key, rot["load_state"]()):
            raise ValueError("Не удалось переключить аккаунт.")
        return {"accounts": accounts()}
    if op in ("refresh", "login"):
        args = [
            str(Path(sys.executable).with_name("pythonw.exe")),
            "-I",
            str(
                ROOT
                / ("enroll.pyw" if op == "login" else "claude-gpt-dev/quota_refresh.py")
            ),
        ]
        subprocess.Popen(
            args,
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {}
    if op == "accounts":
        return {"accounts": accounts()}
    raise ValueError("Неизвестная команда.")


class Handler(BaseHTTPRequestHandler):
    timeout = 5
    assets = ASSETS
    files: ClassVar = {
        "/": ("index.html", "text/html"),
        "/art/fox.png": ("../chat/art/fox.png", "image/png"),
        "/panel.css": ("panel.css", "text/css"),
        "/panel.js": ("panel.js", "text/javascript"),
    }
    limit = 200000
    dispatch = staticmethod(action)

    def log_message(self, *a):
        pass

    def reply(self, code, content=b"", kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'self'; frame-src 'self'; media-src 'self'; base-uri 'none'; form-action 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(content)))
        try:
            self.end_headers()
            self.wfile.write(content)
        except ConnectionError:
            # A reload can cancel a poll after dispatch. Never try to send a
            # second HTTP response on the disconnected socket.
            self.close_connection = True

    def do_GET(self):
        files = self.files
        if self.headers.get("Host") != self.server.host or self.path not in files:
            return self.reply(404)
        name, kind = files[self.path]
        self.reply(200, (self.assets / name).read_bytes(), kind)

    def do_POST(self):
        if (
            self.path != "/api"
            or self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or not hmac.compare_digest(self.headers.get("X-Panel", ""), TOKEN)
        ):
            return self.reply(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= self.limit:
                return self.reply(413)
            req = json.loads(self.rfile.read(n))
            self.server.last = time.monotonic()
            if req.get("op") == "choose":
                payload = self.dispatch(req)
            else:
                with LOCK:
                    payload = self.dispatch(req)
            self.reply(200, json.dumps(payload, allow_nan=False).encode())
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            AttributeError,
            RuntimeError,
            sqlite3.Error,
            subprocess.SubprocessError,
        ) as e:
            msg = (
                str(e)
                if type(e) is ValueError and re.match("[А-Я]", str(e))
                else "Не удалось выполнить действие. Проверьте значения и доступ к файлам."
            )
            self.reply(400, json.dumps({"error": msg}).encode())


def run(handler=Handler, busy=lambda: False):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        server.host = "127.0.0.1:" + str(server.server_port)
        url = "http://" + server.host + "/#" + TOKEN
        for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            for name in (
                "Microsoft/Edge/Application/msedge.exe",
                "Google/Chrome/Application/chrome.exe",
            ):
                exe = Path(os.environ.get(key, "")) / name
                if exe.is_absolute() and exe.is_file():
                    subprocess.Popen(
                        [str(exe), "--app=" + url, "--window-size=1160,810"], cwd=ROOT
                    )
                    break
            else:
                continue
            break
        else:
            webbrowser.open(url)
        server.last = time.monotonic()
        server.timeout = 2
        while time.monotonic() - server.last < 180 or busy():
            server.handle_request()


if __name__ == "__main__":
    if sys.argv[1:] == ["--choose"]:
        import tkinter as tk
        from tkinter import filedialog

        window = tk.Tk()
        window.withdraw()
        window.attributes("-topmost", True)
        selected = filedialog.askdirectory(
            parent=window, mustexist=True, title="Закрепить проект"
        )
        if selected:
            sys.stdout.buffer.write(str(Path(selected)).encode("utf-8"))
        window.destroy()
    else:
        run()
