"""Claude GPT desktop chat for Windows. The browser only talks to this loopback service."""

import base64
import html
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path
from typing import ClassVar

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("settings_ui", ROOT / "panel.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)
HOME = Path.home()
STORE = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData/Local")) / "ClaudeGPT"
DEFAULT = STORE / "workspace"
DB = STORE / "history.sqlite3"
MODELS = panel.FIELDS["model"]["options"]
EFFORTS = panel.FIELDS["effortLevel"]["options"]
LOCK = panel.LOCK
JOBS = {}
PROJECTS = set()
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PROXY_LOCK = threading.Lock()
MAGIC = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "image/webp": b"RIFF",
    "image/gif": b"GIF8",
}


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def init():
    DEFAULT.mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS chats (
        id TEXT PRIMARY KEY, title TEXT, folder TEXT, model TEXT, effort TEXT, mode TEXT,
        updated INTEGER, pinned INTEGER DEFAULT 0, resume INTEGER DEFAULT 0, body TEXT)""")


def history():
    with database() as db:
        rows = db.execute(
            "SELECT id,title,folder,model,effort,mode,updated,pinned FROM chats ORDER BY pinned DESC,updated DESC"
        )
        result = [dict(r) for r in rows]
        PROJECTS.update(row["folder"] for row in result if row["folder"])
        return result


def load(key):
    with database() as db:
        row = db.execute("SELECT * FROM chats WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Чат не найден.")
    data = dict(row)
    data["body"] = json.loads(data["body"])
    return data


def store(d):
    d["updated"] = time.time_ns() // 1000000
    with database() as db:
        db.execute(
            """INSERT INTO chats(id,title,folder,model,effort,mode,updated,resume,body)
        VALUES(:id,:title,:folder,:model,:effort,:mode,:updated,:resume,:body)
        ON CONFLICT(id) DO UPDATE SET model=excluded.model,effort=excluded.effort,
        mode=excluded.mode,updated=excluded.updated,resume=excluded.resume,body=excluded.body""",
            {**d, "body": json.dumps(d["body"], ensure_ascii=False)},
        )


def new_session():
    return str(uuid.uuid4())


def preferences():
    prefs = panel.read(panel.PREFS)
    v = panel.values(panel.read(panel.PROFILE), prefs)
    paths = v["ui.projects"] if v["ui.sidebar"] and not v["ui.pause"] else []
    PROJECTS.update(paths)
    if v["ui.refresh"] and (ROOT / ".venv/Scripts/pythonw.exe").is_file():
        cache = panel.read(ROOT / "claude-gpt-dev/account-limits.json")
        if time.time() - cache.get("checked", 0) > v["ui.interval"]:
            panel.action({"op": "refresh"})
    return {
        "model": v["model"],
        "effort": v["effortLevel"],
        "theme": v["ui.theme"],
        "paths": paths,
        "accounts": panel.accounts(),
        "models": MODELS,
        "efforts": EFFORTS,
    }


def clean(text):
    return re.sub(
        r"(?i)(?:sk-[\w-]{15,}|Bearer [\w.-]{16,}|gh[pousr]_[\w-]{20,}|eyJ[\w-]{15,}\.[\w.-]+)",
        "[скрыто]",
        str(text),
    )


@lru_cache(maxsize=48)
def render(text):
    md = (
        MarkdownIt("commonmark", {"html": False, "breaks": True})
        .enable(["table", "strikethrough"])
        .disable("image")
    )
    md.validateLink = lambda url: bool(re.match(r"^https?://", url, re.IGNORECASE))

    def link(tokens, idx, options, env):
        return (
            '<a target="_blank" rel="noopener noreferrer" href="'
            + html.escape(tokens[idx].attrGet("href"), quote=True)
            + '">'
        )

    md.renderer.rules["link_open"] = link
    return md.render(text)


def public(message):
    if message["role"] == "user":
        return message
    return {**message, "html": render(message["text"])}


def content(text, images):
    if not isinstance(text, str) or len(text) > 80000:
        raise ValueError("Максимум 80 000 символов за раз.")
    if not isinstance(images, list) or len(images) > 6:
        raise ValueError("До шести изображений за раз.")
    parts = []
    size = 0
    for url in images:
        head, _, b64 = url.partition(",")
        mime = head[5:-7]
        if mime not in MAGIC or head != "data:" + mime + ";base64":
            raise ValueError("Выберите PNG, JPG, WebP или GIF.")
        raw = base64.b64decode(b64, validate=True)
        size += len(raw)
        if not raw.startswith(MAGIC[mime]) or (
            mime == "image/webp" and raw[8:12] != b"WEBP"
        ):
            raise ValueError("Не удалось прочитать изображение.")
        if size > 12 * 1024**2 or len(raw) > 5 * 1024**2:
            raise ValueError("До 5 МБ на изображение, до 12 МБ суммарно.")
        parts.append(
            {
                "type": "image",
                "source": {"type": "base64", "media_type": mime, "data": b64},
            }
        )
    if text.strip():
        parts.append({"type": "text", "text": text})
    if not parts:
        raise ValueError("Добавьте текст или изображение.")
    return parts


def ensure_proxy():
    with PROXY_LOCK:
        res = subprocess.run(
            [sys.executable, "-I", str(ROOT / "ensure_proxy.py")],
            cwd=ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=HIDDEN,
            timeout=110,
            check=False,
        )
        if res.returncode:
            raise ValueError("Прокси не запустился. Проверьте LiteLLM и порт 4000.")


def command(d):
    env = os.environ.copy()
    aot = ROOT / "aot/claude.aot.exe"
    bun = HOME / ".bun/bin/bun.exe"
    custom = HOME / ".clawgod/aot-2.1.346"
    if aot.is_file():
        cmd = [str(aot)]
    elif bun.is_file() and (custom / "cli.cjs").is_file():
        env["CLAUDE_CODE_EXECPATH"] = str(custom / "claude.aot.orig.exe")
        cmd = [str(bun), str(custom / "cli.cjs")]
    else:
        exe = shutil.which("clawgod") or shutil.which("claude")
        if not exe:
            raise ValueError("Установите Claude Code или ClawGod.")
        cmd = [exe]
    for k in (
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_EFFORT_LEVEL",
        "CLAUDECODE",
    ):
        env.pop(k, None)
    env.update(PYTHONUTF8="1", CLAUDE_CODE_MAX_RETRIES="1")
    env.setdefault("CLAUDE_CONFIG_DIR", str(STORE / "sessions"))
    cmd += [
        "--settings",
        str(panel.PROFILE),
        "--setting-sources",
        "",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "-p",
        "--verbose",
        "--input-format",
        "stream-json",
        "--output-format",
        "stream-json",
        "--include-partial-messages",
        "--permission-prompt-tool",
        "stdio",
        "--permission-mode",
        "manual",
        "--model",
        d["model"],
        "--effort",
        d["effort"],
    ]
    if d["mode"] == "chat":
        cmd += ["--tools", ""]
    else:
        cmd += ["--tools", "Read,Glob,Grep,Edit,Write,Bash,PowerShell,TodoWrite"]
    cmd += ["--resume" if d["resume"] else "--session-id", d["id"]]
    return cmd, env


class Turn:
    def __init__(self, d, parts):
        self.data = d
        self.parts = parts
        self.msg = {
            "role": "assistant",
            "text": "",
            "steps": [],
            "model": d["model"],
            "effort": d["effort"],
            "error": "",
        }
        self.rev = 0
        self.prompt = None
        self.control = None
        self.proc = None
        self.stopped = False
        self.phase = "Подключение"
        self.last = 0
        self.buffer = ""
        self.blocks = []
        self.received = False
        self.finished = False

    def send(self, value):
        self.proc.stdin.write(json.dumps(value).encode() + b"\n")
        self.proc.stdin.flush()

    def update(self):
        self.rev += 1

    def decide(self, key, allow):
        if not self.prompt or self.prompt["id"] != key:
            raise ValueError("Запрос уже закрыт.")
        if allow:
            result = {"behavior": "allow", "updatedInput": self.control["input"]}
        else:
            result = {"behavior": "deny", "message": "Пользователь отклонил действие."}
        self.send(
            {
                "type": "control_response",
                "response": {
                    "subtype": "success",
                    "request_id": key,
                    "response": result,
                },
            }
        )
        self.prompt = self.control = None
        self.phase = "Выполняю" if allow else "Действие отклонено"
        self.update()

    def stop(self):
        self.stopped = True
        self.phase = "Останавливаю"
        self.prompt = None
        self.update()
        proc = self.proc
        if proc and proc.poll() is None:
            try:
                self.send(
                    {
                        "type": "control_request",
                        "request_id": new_session(),
                        "request": {"subtype": "interrupt"},
                    }
                )
            except (OSError, ValueError):
                pass

            def kill():
                if proc.poll() is None:
                    proc.terminate()

            timer = threading.Timer(2, kill)
            timer.daemon = True
            timer.start()

    def step(self, block):
        tool = block.get("name", "")
        arg = block.get("input") or {}
        label = next(
            (
                arg[k]
                for k in ("file_path", "command", "pattern", "description")
                if arg.get(k)
            ),
            "",
        )
        self.msg["steps"].append(
            {
                "id": block.get("id"),
                "name": tool,
                "label": clean(label)[:420],
                "state": "running",
            }
        )
        self.phase = "Работаю с проектом"

    def consume(self, o):
        kind = o.get("type")
        if self.stopped:
            return
        if kind == "stream_event":
            e = o.get("event", {})
            if (
                e.get("type") == "content_block_delta"
                and e.get("delta", {}).get("type") == "text_delta"
            ):
                self.buffer += e["delta"]["text"]
                self.msg["text"] = clean("\n\n".join([*self.blocks, self.buffer]))
                self.phase = "Отвечаю"
            elif e.get("type") == "message_start":
                self.phase = "Думаю"
            else:
                return
        elif kind == "assistant":
            self.received = True
            for block in o["message"]["content"]:
                if block.get("type") == "text":
                    self.blocks.append(block["text"])
                    self.buffer = ""
                elif block.get("type") == "tool_use":
                    self.step(block)
            self.msg["text"] = clean("\n\n".join(self.blocks))
        elif kind == "user":
            for block in o.get("message", {}).get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    for step in self.msg["steps"]:
                        if step["id"] == block["tool_use_id"]:
                            step["state"] = "error" if block.get("is_error") else "done"
        elif kind == "control_request":
            r = o["request"]
            self.control = r
            self.prompt = {
                "id": o["request_id"],
                "tool": r.get("tool_name", ""),
                "details": clean(
                    json.dumps(r.get("input", {}), indent=2, ensure_ascii=False)
                ),
            }
            if r.get("subtype") != "can_use_tool" or self.data["mode"] != "agent":
                self.decide(o["request_id"], False)
            else:
                self.phase = "Требуется разрешение"
                self.last = time.monotonic()
        elif kind == "result":
            self.finished = True
            if o.get("is_error") or o.get("subtype") != "success":
                detail = o.get("result") or " ".join(map(str, o.get("errors", [])))
                self.msg["error"] = (
                    clean(detail)[:700] or "Клиент завершил запрос с ошибкой."
                )
                if self.msg["text"] == self.msg["error"]:
                    self.msg["text"] = ""
            elif not self.msg["text"]:
                self.msg["text"] = clean(o.get("result", ""))
        elif kind == "system" and o.get("subtype") == "init":
            self.phase = "Думаю"
        else:
            return
        self.update()

    def run(self):
        d = self.data
        try:
            ensure_proxy()
            cmd, env = command(d)
            with LOCK:
                if self.stopped:
                    return
                self.proc = proc = subprocess.Popen(
                    cmd,
                    cwd=d["folder"] or DEFAULT,
                    env=env,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    creationflags=HIDDEN,
                )
                self.send(
                    {
                        "type": "user",
                        "session_id": d["id"],
                        "message": {"role": "user", "content": self.parts},
                        "parent_tool_use_id": None,
                    }
                )
                self.phase = "Запуск модели"
                self.update()
            for line in proc.stdout:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                with LOCK:
                    self.consume(o)
                    if self.finished or self.stopped:
                        break
            if not self.finished:
                self.msg["error"] = (
                    "Нет ответа от клиента. Проверьте вход и выбранную папку. Если сеанс удалён, создайте новый чат."
                )
        except (
            ValueError,
            RuntimeError,
            OSError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
        ) as e:
            self.msg["error"] = (
                str(e)
                if type(e) is ValueError and re.match("[А-Я]", str(e))
                else "Не удалось выполнить запрос. Проверьте установку Claude GPT."
            )
        finally:
            if self.proc:
                try:
                    self.proc.stdin.close()
                    self.proc.wait(timeout=4)
                except (OSError, subprocess.TimeoutExpired):
                    if self.proc.poll() is None:
                        self.proc.kill()
                self.proc.stdout.close()
            with LOCK:
                if self.stopped:
                    self.msg["error"] = "Ответ остановлен."
                for item in self.msg["steps"]:
                    if item["state"] == "running":
                        item["state"] = "ended"
                d["resume"] = int(
                    bool(
                        d["resume"]
                        or self.received
                        or self.finished
                        and not self.msg["error"]
                    )
                )
                d["body"].append(self.msg)
                try:
                    store(d)
                finally:
                    JOBS.pop(d["id"], None)


def start(req):
    key = req.get("id")
    model, effort, mode = req["model"], req["effort"], req["mode"]
    if model not in MODELS or effort not in EFFORTS or mode not in ("chat", "agent"):
        raise ValueError("Проверьте параметры чата.")
    if key in JOBS:
        raise ValueError("Дождитесь окончания ответа.")
    text = req["text"].strip()
    parts = content(text, req.get("images", []))
    if key:
        d = load(key)
        if d["updated"] != req.get("updated"):
            raise ValueError("Чат изменился. Откройте его заново.")
    else:
        folder = req.get("folder", "")
        if folder and folder not in PROJECTS:
            raise ValueError("Выберите папку через диалог.")
        d = {
            "id": new_session(),
            "folder": folder,
            "title": " ".join(text.split())[:72] or "Изображение",
            "body": [],
            "resume": 0,
        }
    if d["folder"] and not Path(d["folder"]).is_dir():
        raise ValueError("Папка проекта недоступна.")
    if mode == "agent" and not d["folder"]:
        raise ValueError("Для агента выберите папку проекта.")
    d.update(model=model, effort=effort, mode=mode)
    d["body"].append({"role": "user", "text": text, "images": req.get("images", [])})
    store(d)
    job = JOBS[d["id"]] = Turn(d, parts)
    threading.Thread(target=job.run, daemon=True).start()
    return {"id": d["id"], "updated": d["updated"], "history": history()}


def action(req):
    op = req["op"]
    key = req.get("id")
    if op == "init":
        return dict(history=history(), jobs=running(), **preferences())
    if op == "jobs":
        return {"jobs": running(), "history": history()}
    if op == "prefs":
        return preferences()
    if op == "ping":
        return {}
    if op == "choose":
        folder = panel.action(req)["folder"]
        if folder:
            if not panel.validate("ui.projects", [folder]) or not Path(folder).is_dir():
                raise ValueError("Выберите локальный каталог.")
            PROJECTS.add(folder)
        return {"folder": folder}
    if op == "settings":
        subprocess.Popen(
            [
                str(Path(sys.executable).with_name("pythonw.exe")),
                "-I",
                str(ROOT / "panel.py"),
            ],
            cwd=ROOT,
            creationflags=HIDDEN,
        )
        return {}
    if op in ("refresh", "login"):
        return panel.action(req)
    if op == "start":
        return start(req)
    if op == "read":
        d = load(key)
        return {
            "body": [public(m) for m in d["body"]],
            "busy": key in JOBS,
            "updated": d["updated"],
        }
    if op in ("pin", "rename", "delete"):
        if key in JOBS and op == "delete":
            raise ValueError("Сначала остановите ответ.")
        with database() as db:
            if op == "pin":
                db.execute("UPDATE chats SET pinned=1-pinned WHERE id=?", (key,))
            elif op == "rename":
                title = req["title"].strip()[:100]
                if not title:
                    raise ValueError("Введите название чата.")
                db.execute("UPDATE chats SET title=? WHERE id=?", (title, key))
            else:
                db.execute("DELETE FROM chats WHERE id=?", (key,))
        return {"history": history()}
    if op == "find":
        q = req["q"].strip().casefold()
        with database() as db:
            return {
                "ids": [
                    r["id"]
                    for r in db.execute("SELECT id,title,body FROM chats")
                    if q in r["title"].casefold()
                    or any(q in msg["text"].casefold() for msg in json.loads(r["body"]))
                ]
            }
    job = JOBS.get(key)
    if not job:
        if op == "poll":
            d = load(key)
            return {
                "done": True,
                "msg": public(d["body"][-1]),
                "updated": d["updated"],
                "history": history(),
            }
        raise ValueError("Запрос завершён.")
    if op == "stop":
        job.stop()
    elif op == "allow":
        job.decide(req["request"], req["allow"] is True)
    elif op != "poll":
        raise ValueError("Неизвестная команда.")
    if req.get("rev") == job.rev:
        return {"rev": job.rev}
    return {
        "rev": job.rev,
        "msg": public(job.msg),
        "prompt": job.prompt,
        "phase": job.phase,
    }


def running():
    return {key: bool(job.prompt) for key, job in JOBS.items()}


class ChatHandler(panel.Handler):
    assets = ROOT / "chat"
    files: ClassVar = {
        "/": ("index.html", "text/html"),
        "/chat.css": ("chat.css", "text/css"),
        "/chat.js": ("chat.js", "text/javascript"),
    }
    limit = 18 * 1024**2
    dispatch = staticmethod(action)


def busy():
    with LOCK:
        for j in JOBS.values():
            if j.prompt and time.monotonic() - j.last > 300:
                j.stop()
        return bool(JOBS)


if __name__ == "__main__":
    init()
    panel.run(ChatHandler, busy)
