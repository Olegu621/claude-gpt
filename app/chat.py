"""OpenCodex desktop chat for Windows. The browser only talks to this loopback service."""

import base64
import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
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
SESSIONS = {}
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
        db.executescript("""
            CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY, rev TEXT NOT NULL, text TEXT NOT NULL, images TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS search_text (
                chat TEXT, position INTEGER, text TEXT NOT NULL,
                PRIMARY KEY (chat,position)
            );
            CREATE TRIGGER IF NOT EXISTS chat_cleanup AFTER DELETE ON chats BEGIN
                DELETE FROM drafts WHERE id=old.id;
                DELETE FROM search_text WHERE chat=old.id;
            END;
        """)


def draft_keys():
    with database() as db:
        keys = [r[0] for r in db.execute("SELECT id FROM drafts")]
    PROJECTS.update(k[1:] for k in keys if k.startswith("@") and k[1:])
    return keys


def draft(req):
    key = req["id"]
    with database() as db:
        if req["op"] == "draft":
            row = db.execute("SELECT * FROM drafts WHERE id=?", (key,)).fetchone()
            return (
                dict(rev=row["rev"], text=row["text"], images=json.loads(row["images"]))
                if row
                else dict(rev=None, text="", images=[])
            )
        text = req["text"]
        if not isinstance(text, str) or len(text) > 80000:
            raise ValueError("Черновик слишком длинный.")
        if "images" in req:
            if req["images"] != []:
                content("", req["images"])
            images = json.dumps(req["images"])
        else:
            images = None
        db.execute("BEGIN IMMEDIATE")
        if key.startswith("@"):
            if key[1:] and key[1:] not in PROJECTS:
                raise ValueError("Сначала выберите проект.")
        elif not db.execute("SELECT 1 FROM chats WHERE id=?", (key,)).fetchone():
            raise ValueError("Чат удалён в другом окне.")
        row = db.execute(
            "SELECT rev,images!='[]' FROM drafts WHERE id=?", (key,)
        ).fetchone()
        if req["rev"] != (row[0] if row else None):
            return {"conflict": True}
        has_images = images != "[]" if images is not None else row and row[1]
        if not text and not has_images:
            db.execute("DELETE FROM drafts WHERE id=?", (key,))
            return {"rev": None}
        rev = new_session()
        if row and images is None:
            db.execute("UPDATE drafts SET rev=?,text=? WHERE id=?", (rev, text, key))
        else:
            db.execute(
                "INSERT OR REPLACE INTO drafts VALUES(?,?,?,?)",
                (key, rev, text, images or "[]"),
            )
        return {"rev": rev}


def index_messages(db, key, body, start=0):
    db.executemany(
        "INSERT OR REPLACE INTO search_text VALUES(?,?,?)",
        ((key, i, " ".join(body[i]["text"].split())) for i in range(start, len(body))),
    )


def find(query):
    q = " ".join(query.split()).casefold()
    hits = {}
    with database() as db:
        # Backfill old conversations on demand. Subsequent lookups skip images,
        # tool traces and other JSON payloads entirely.
        for row in db.execute("""SELECT id, body FROM chats
            WHERE NOT EXISTS (SELECT 1 FROM search_text WHERE chat=chats.id)"""):
            index_messages(db, row["id"], json.loads(row["body"]))
        for row in db.execute("SELECT id,title,folder FROM chats"):
            if q in row["title"].casefold() or q in row["folder"].casefold():
                hits[row["id"]] = {}
        for key, pos, text in db.execute(
            "SELECT chat,position,text FROM search_text ORDER BY chat,position DESC"
        ):
            if hits.get(key):
                continue
            at = text.casefold().find(q)
            if at < 0:
                continue
            left = max(0, at - 45)
            right = min(len(text), at + max(112, len(q)))
            hits[key] = dict(
                position=pos,
                snippet=("…" if left else "")
                + text[left:right]
                + ("…" if right < len(text) else ""),
            )
    return {"ids": list(hits), "hits": hits}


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


def store(d, sent_draft=None):
    previous = d.get("updated", 0)
    updated = max(previous + 1, time.time_ns() // 1000000)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT updated FROM chats WHERE id=?", (d["id"],)
        ).fetchone()
        if (existing[0] if existing else 0) != previous:
            raise ValueError("Чат изменился в другом окне. Откройте его заново.")
        if sent_draft:
            key, rev = sent_draft
            if (
                db.execute(
                    "DELETE FROM drafts WHERE id=? AND rev=?", (key, rev)
                ).rowcount
                != 1
            ):
                raise ValueError(
                    "Черновик изменился в другом окне. Проверьте текст перед отправкой."
                )
        db.execute(
            """INSERT INTO chats(id,title,folder,model,effort,mode,updated,resume,body)
        VALUES(:id,:title,:folder,:model,:effort,:mode,:updated,:resume,:body)
        ON CONFLICT(id) DO UPDATE SET model=excluded.model,effort=excluded.effort,
        mode=excluded.mode,updated=excluded.updated,resume=excluded.resume,body=excluded.body""",
            {
                **d,
                "updated": updated,
                "body": json.dumps(d["body"], ensure_ascii=False),
            },
        )
        size = db.execute(
            "SELECT COUNT(*) FROM search_text WHERE chat=?", (d["id"],)
        ).fetchone()[0]
        index_messages(db, d["id"], d["body"], size)
    d["updated"] = updated


def new_session():
    return str(uuid.uuid4())


def claim_turn(key):
    """Reserve this chat across independent Windows launchers until the handle closes."""
    if os.name != "nt":
        return None
    path = Path(tempfile.gettempdir()) / f"claude-gpt-{uuid.UUID(key)}.turn"
    try:
        return open(
            path, "xb", opener=lambda name, flags: os.open(name, flags | os.O_TEMPORARY)
        )
    except (FileExistsError, PermissionError) as exc:
        raise ValueError(
            "Этот чат уже занят в другом окне. Дождитесь окончания ответа."
        ) from exc


features = panel.engine["features"]


def goal_path(key):
    return STORE / "goals" / (str(uuid.UUID(key)) + ".json")


def get_goal(key):
    return features["read"](goal_path(key)) or None


def modify_goal(key, op, **args):
    return features["goal_op"](goal_path(key), op, **args)


def options_for(key, folder):
    return features["resolve"](
        folder,
        goal_path(key) if get_goal(key) else None,
        runtime()["permissions.defaultMode"] == "plan",
    )


def runtime():
    return panel.values(panel.read(panel.PROFILE), panel.read(panel.PREFS))


def preferences():
    prefs = panel.read(panel.PREFS)
    v = panel.values(panel.read(panel.PROFILE), prefs)
    paths = v["ui.projects"] if v["ui.sidebar"] and not v["ui.pause"] else []
    ui = {
        k[3:]: value
        for k, value in v.items()
        if k.startswith("ui.")
        and k not in ("ui.instructions", "ui.projects", "ui.bookmarks", "ui.pins")
    }
    ui.update(
        {
            k: v[k]
            for k in (
                "autoScrollEnabled",
                "viewMode",
                "prefersReducedMotion",
                "permissions.defaultMode",
            )
        }
    )
    ui["contextWindow"] = v["env.CLAUDE_CODE_MAX_CONTEXT_TOKENS"]
    ui["bookmarks"] = v["ui.bookmarks"] if v["ui.browser"] and not v["ui.pause"] else []
    PROJECTS.update(paths)
    if v["ui.refresh"] and (ROOT / ".venv/Scripts/pythonw.exe").is_file():
        cache = panel.read(ROOT / "claude-gpt-dev/account-limits.json")
        if time.time() - cache.get("checked", 0) > v["ui.interval"]:
            panel.action({"op": "refresh"})
    return {
        "model": v["model"],
        "effort": v["effortLevel"],
        "theme": v["ui.theme"],
        "ui": ui,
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


def command(d, *, terminal=False):
    v = runtime()
    requested = v["permissions.defaultMode"]
    permission = (
        requested
        if requested in ("plan", "acceptEdits", "dontAsk", "bypassPermissions")
        else "manual"
    )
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
    isolated = STORE / "sessions"
    # Preserve pre-1.3 transcripts. New agents share ClawGod's regular settings,
    # MCP configuration, memory and skills with the terminal.
    uuid.UUID(d["id"])
    if not d["resume"] and d.get("body") and len(d["body"]) > 1:
        # A first turn interrupted before the first assistant event can
        # already have a native transcript. Reusing its ID as new fails.
        config = Path(env.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
        if next((config / "projects").glob("*/" + d["id"] + ".jsonl"), None):
            d["resume"] = 1
    if d["resume"] and next(
        (isolated / "projects").glob("*/" + d["id"] + ".jsonl"), None
    ):
        env.setdefault("CLAUDE_CONFIG_DIR", str(isolated))
    cmd += [
        "--settings",
        str(panel.PROFILE),
        "--permission-mode",
        permission,
        "--model",
        d["model"],
        "--effort",
        d["effort"],
    ]
    if not terminal:
        cmd += [
            "-p",
            "--verbose",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--permission-prompt-tool",
            "stdio",
        ]
        if v["ui.stream"]:
            cmd.append("--include-partial-messages")
    cmd += panel.engine["tool_args"](ROOT, v, permission == "plan", terminal=terminal)
    if not terminal and v["ui.maxTurns"]:
        cmd += ["--max-turns", str(v["ui.maxTurns"])]
    if terminal and d["resume"]:
        cmd += ["--fork-session"]
    cmd += ["--resume" if d["resume"] else "--session-id", d["id"]]
    return cmd, env


class Turn:
    def __init__(self, d, parts):
        self.claim = None
        self.previous = d.get("updated")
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
        self.waiting = {}
        self.tasks = {}
        self.proc = None
        self.stopped = False
        self.parent = None
        self.phase = "Подключение"
        self.last = 0
        self.buffer = ""
        self.blocks = []
        self.received = False
        self.finished = False
        self.started = self.round_start = time.monotonic()
        self.rounds = 0
        self.round_tokens = 0
        self.sound = runtime()["ui.sound"]

    def send(self, value):
        self.proc.stdin.write(json.dumps(value).encode() + b"\n")
        self.proc.stdin.flush()

    def update(self):
        self.rev += 1

    def next_prompt(self):
        self.prompt = self.control = None
        if self.waiting:
            key = next(iter(self.waiting))
            self.control = self.waiting[key]
            tool = self.control.get("tool_name", "")
            args = self.control.get("input") or {}
            self.prompt = {
                "id": key,
                "tool": tool,
                "details": clean(json.dumps(args, indent=2, ensure_ascii=False)),
                "count": len(self.waiting),
            }
            if tool == "AskUserQuestion" and isinstance(args.get("questions"), list):
                self.prompt["questions"] = args["questions"]
            self.phase = (
                "Вопрос агента"
                if self.prompt.get("questions")
                else "Требуется разрешение"
            )
            self.last = time.monotonic()
        self.update()

    def decide(self, key, allow, answers=None):
        if not self.prompt or self.prompt["id"] != key:
            raise ValueError("Запрос уже закрыт.")
        if allow:
            args = self.control["input"]
            if self.prompt.get("questions"):
                keys = [q["question"] for q in self.prompt["questions"]]
                if (
                    not isinstance(answers, dict)
                    or set(answers) != set(keys)
                    or not all(
                        isinstance(a, str) and a.strip() and len(a) <= 10000
                        for a in answers.values()
                    )
                ):
                    raise ValueError("Ответьте на все вопросы агента.")
                args = {**args, "answers": answers}
            result = {"behavior": "allow", "updatedInput": args}
        else:
            result = {"behavior": "deny", "message": "Пользователь отклонил действие."}
        self.respond(key, result)
        self.waiting.pop(key)
        self.phase = "Выполняю" if allow else "Действие отклонено"
        self.next_prompt()

    def respond(self, key, result):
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
                proc.stdin.close()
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
                for k in (
                    "file_path",
                    "command",
                    "description",
                    "pattern",
                    "skill",
                    "subject",
                    "url",
                    "query",
                    "path",
                )
                if arg.get(k)
            ),
            "",
        )
        self.msg["steps"].append(
            {
                "id": block.get("id"),
                "name": tool,
                "label": clean(label)[:420],
                "parent": self.parent,
                "state": "running",
            }
        )
        self.phase = "Работаю с проектом"

    def consume(self, o):
        kind = o.get("type")
        self.parent = o.get("parent_tool_use_id")
        if self.stopped:
            return
        # Subagent messages belong to their own tools, not to the main answer.
        if self.parent and kind in ("stream_event", "assistant"):
            for block in o.get("message", {}).get("content", []):
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    self.step(block)
            self.update()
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
            usage = o["message"].get("usage") or {}
            if usage:
                self.msg["tokens"] = sum(
                    usage.get(k) or 0
                    for k in (
                        "input_tokens",
                        "cache_creation_input_tokens",
                        "cache_read_input_tokens",
                        "output_tokens",
                    )
                )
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
        elif kind == "control_cancel_request":
            self.waiting.pop(o.get("request_id"), None)
            self.phase = "Работаю с проектом"
            self.next_prompt()
        elif kind == "control_request":
            r = o["request"]
            key = o["request_id"]
            if r.get("subtype") != "can_use_tool":
                self.respond(
                    key,
                    {
                        "behavior": "deny",
                        "message": "Действие недоступно в этом режиме.",
                    },
                )
            else:
                self.waiting[key] = r
                if not self.prompt:
                    self.next_prompt()
                else:
                    self.prompt["count"] = len(self.waiting)
        elif kind == "tool_progress":
            self.phase = (
                clean(o.get("tool_name", "Инструмент"))
                + " · "
                + str(int(o.get("elapsed_time_seconds") or 0))
                + " с"
            )
        elif kind == "system" and o.get("subtype") in (
            "task_started",
            "task_progress",
            "task_notification",
        ):
            key = o.get("task_id")
            if key not in self.tasks:
                self.tasks[key] = {
                    "name": "Задача",
                    "label": "",
                    "id": key,
                    "state": "running",
                }
                self.msg["steps"].append(self.tasks[key])
            task = self.tasks[key]
            task["label"] = clean(
                o.get("description") or o.get("summary") or task["label"]
            )[:420]
            if o["subtype"] == "task_notification":
                task["state"] = "done" if o.get("status") == "completed" else "error"
        elif kind == "system" and o.get("subtype") == "compact_boundary":
            self.msg["steps"].append(
                {"name": "Контекст", "label": "Диалог сжат", "state": "done"}
            )
        elif kind == "result":
            self.finished = True
            usage = o.get("usage") or {}
            self.round_tokens = sum(
                usage.get(k) or 0 for k in ("input_tokens", "output_tokens")
            )
            self.msg["seconds"] = round(time.monotonic() - self.started, 1)
            if not self.msg.get("tokens") and o.get("usage"):
                self.msg["tokens"] = sum(
                    o["usage"].get(k) or 0
                    for k in (
                        "input_tokens",
                        "cache_creation_input_tokens",
                        "cache_read_input_tokens",
                        "output_tokens",
                    )
                )
            if o.get("is_error") or o.get("subtype") != "success":
                detail = o.get("result") or " ".join(map(str, o.get("errors", [])))
                if o.get("subtype") == "error_max_turns":
                    detail = "Достигнут лимит шагов агента. Продолжите в следующем сообщении или измените лимит в /settings."
                self.msg["error"] = (
                    clean(detail)[:700] or "Клиент завершил запрос с ошибкой."
                )
                if self.msg["text"] == self.msg["error"]:
                    self.msg["text"] = ""
            elif not self.msg["text"]:
                self.msg["text"] = clean(o.get("result", ""))
        elif kind == "system" and o.get("subtype") == "init":
            self.msg["engine"] = {
                "tools": len(o.get("tools") or []),
                "skills": len(o.get("skills") or []),
                "plugins": len(o.get("plugins") or []),
                "connections": [
                    {"name": x.get("name", ""), "status": x.get("status", "")}
                    for x in o.get("mcp_servers", [])
                ],
                "mode": runtime()["ui.codeMode"],
                "mcp": sum(
                    m.get("status") == "connected" for m in o.get("mcp_servers", [])
                ),
                "commands": [
                    c
                    for c in o.get("slash_commands", [])
                    if isinstance(c, str) and re.fullmatch(r"[a-zA-Z0-9_:.\-]+", c)
                ],
            }
            self.phase = "Думаю"
        else:
            return
        self.update()

    def run(self):
        try:
            ensure_proxy()
            with LOCK:
                if self.stopped:
                    self.finish()
                    return
                cmd, env = command(self.data)
                key = self.data["id"]
                # A session-id becomes --resume after turn one. All other
                # startup options must match to reuse a live engine.
                options = options_for(key, self.data["folder"])
                signature = (
                    json.dumps(options, sort_keys=True),
                    tuple(cmd[:-2]),
                    hashlib.sha256(panel.PROFILE.read_bytes()).digest(),
                )
                engine = SESSIONS.get(key)
                if engine and (
                    engine.signature != signature
                    or engine.proc.poll() is not None
                    or engine.updated != self.previous
                ):
                    engine.close()
                    engine = None
                if not engine:
                    engine = Session(
                        key, cmd, env, self.data["folder"], signature, options
                    )
                try:
                    engine.submit(self)
                except Exception:
                    engine.close()
                    raise
        except (
            ValueError,
            RuntimeError,
            OSError,
            KeyError,
            TypeError,
            subprocess.SubprocessError,
        ) as e:
            with LOCK:
                self.msg["error"] = (
                    str(e)
                    if type(e) is ValueError and re.match("[А-Я]", str(e))
                    else "Не удалось запустить ClawGod. Проверьте установку OpenCodex."
                )
                self.finish()

    def next_goal_turn(self):
        key = self.data["id"]
        goal = get_goal(key)
        if not goal:
            return False
        elapsed = round(time.monotonic() - self.round_start)
        goal = modify_goal(key, "usage", tokens=self.round_tokens, seconds=elapsed)
        if goal["status"] != "active":
            return False
        v = runtime()
        if (
            self.msg["error"]
            or self.rounds >= v["ui.goalRounds"]
            or v["permissions.defaultMode"] == "plan"
        ):
            modify_goal(key, "status", status="paused")
            return False
        self.rounds += 1
        self.msg["steps"].append(
            {
                "name": "Цель",
                "state": "done",
                "label": "Продолжение " + str(self.rounds),
            }
        )
        self.parts = [{"type": "text", "text": goal_prompt(goal)}]
        self.finished = False
        self.round_start = time.monotonic()
        self.buffer = ""
        return True

    def finish(self):
        d = self.data
        if JOBS.get(d["id"]) is not self:
            return
        if (self.stopped or self.msg["error"]) and (get_goal(d["id"]) or {}).get(
            "status"
        ) == "active":
            try:
                modify_goal(d["id"], "status", status="paused")
            except (ValueError, OSError):
                pass
        if self.stopped:
            self.msg["error"] = "Ответ остановлен."
        for item in self.msg["steps"]:
            if item["state"] == "running":
                item["state"] = "ended"
        d["resume"] = int(
            bool(
                d["resume"] or self.received or self.finished and not self.msg["error"]
            )
        )
        d["body"].append(self.msg)
        try:
            store(d)
            session = SESSIONS.get(d["id"])
            if session:
                session.updated = d["updated"]
        finally:
            if self.claim:
                self.claim.close()
            JOBS.pop(d["id"], None)
        if self.finished and not self.stopped and self.sound and os.name == "nt":
            import winsound

            try:
                winsound.MessageBeep()
            except RuntimeError:
                pass


class Session:
    """One native stream per conversation. A result ends a turn, not the process."""

    def __init__(self, key, cmd, env, folder, signature, options):
        self.key = key
        self.signature = signature
        self.updated = None
        self.turn = None
        self.idle = None
        self.engine = None
        self.bridge = panel.engine["Bridge"](panel.PROFILE, options)
        try:
            self.bridge.apply(env, cmd)
            self.proc = subprocess.Popen(
                cmd,
                cwd=folder or DEFAULT,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                creationflags=HIDDEN,
            )
        except Exception:
            self.bridge.close()
            raise
        SESSIONS[key] = self
        threading.Thread(target=self.read, daemon=True).start()

    def submit(self, job):
        if self.idle:
            self.idle.cancel()
        job.proc = self.proc
        self.turn = job
        if self.engine:
            job.msg["engine"] = self.engine
        job.send(
            {
                "type": "user",
                "session_id": self.key,
                "message": {"role": "user", "content": job.parts},
                "parent_tool_use_id": None,
            }
        )
        job.phase = "Запуск модели"
        job.update()

    def expire(self):
        with LOCK:
            if not self.turn and SESSIONS.get(self.key) is self:
                self.close()

    def close(self):
        if SESSIONS.get(self.key) is self:
            SESSIONS.pop(self.key)
        if self.idle:
            self.idle.cancel()
        try:
            self.proc.stdin.close()
        except OSError:
            pass

        def reap():
            try:
                self.proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            finally:
                self.bridge.close()

        threading.Thread(target=reap, daemon=True).start()

    def read(self):
        try:
            for line in self.proc.stdout:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                with LOCK:
                    if SESSIONS.get(self.key) is not self:
                        break
                    job = self.turn
                    if job is None:
                        # ClawGod may start a follow-up when a background agent finishes.
                        if o.get("type") not in (
                            "assistant",
                            "control_request",
                            "stream_event",
                        ):
                            continue
                        if self.key in JOBS:
                            continue
                        claim = claim_turn(self.key)
                        try:
                            data = load(self.key)
                            if data["updated"] != self.updated:
                                if claim:
                                    claim.close()
                                break
                            job = self.turn = JOBS[self.key] = Turn(data, [])
                            job.claim = claim
                        except Exception:
                            if claim:
                                claim.close()
                            raise
                        job.proc = self.proc
                        if self.engine:
                            job.msg["engine"] = self.engine
                        if self.idle:
                            self.idle.cancel()
                    if job.stopped:
                        continue
                    job.consume(o)
                    self.engine = job.msg.get("engine")
                    if job.finished and job.next_goal_turn():
                        self.submit(job)
                        continue
                    if job.finished or job.stopped:
                        self.turn = None
                        job.finish()
                        if job.stopped or job.msg["error"]:
                            break
                        self.idle = threading.Timer(600, self.expire)
                        self.idle.daemon = True
                        self.idle.start()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
        finally:
            with LOCK:
                if SESSIONS.get(self.key) is self:
                    self.close()
                if self.turn:
                    self.turn.msg["error"] = (
                        "ClawGod завершился до ответа. Проверьте профиль и доступ к проекту."
                    )
                    self.turn.finish()
            self.proc.stdout.close()


def goal_prompt(goal):
    return (
        "Work toward this user goal: "
        + goal["objective"]
        + "\nVerify each requirement before marking it complete. Call the available update_goal tool (possibly namespaced) with status complete after verification, blocked with a reason if user input is required, or waiting for a named background result. Use codemode and api('goal') to discover it if necessary. Do not poll."
    )


def start(req):
    key = req.get("id")
    if key in JOBS:
        raise ValueError("Дождитесь окончания ответа.")
    claim = claim_turn(key) if key else None
    try:
        return start_claimed(req, claim)
    except Exception:
        if claim:
            claim.close()
        raise


def start_claimed(req, claim):
    key = req.get("id")
    model, effort = req["model"], req["effort"]
    if model not in MODELS or effort not in EFFORTS:
        raise ValueError("Проверьте параметры чата.")
    if len(JOBS) >= runtime()["ui.parallelChats"]:
        raise ValueError(
            "Достигнут лимит одновременных запросов. Измените его в разделе «Агент проекта»."
        )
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
    key = d["id"]
    task = req.get("objective")
    goal = get_goal(key)
    if task:
        if runtime()["permissions.defaultMode"] == "plan":
            raise ValueError("Для автоматической цели выйдите из режима планирования.")
        if not isinstance(task, str) or len(task) > 8000:
            raise ValueError("Цель должна быть короче 8001 символа.")
        if goal and goal["status"] != "complete" and not req.get("replace"):
            raise ValueError("Подтвердите замену текущей цели.")
        goal = modify_goal(
            key, "replace", objective=task, budget=runtime()["ui.goalBudget"] or None
        )
    elif req.get("resumeGoal") or (goal and goal["status"] == "waiting"):
        goal = modify_goal(key, "status", status="active")
    if goal and goal["status"] == "active":
        if task and text.startswith("/create-goal "):
            parts.append(
                {
                    "type": "text",
                    "text": "First turn this objective into verifiable completion checks, then execute and audit each check.",
                }
            )
        parts.append({"type": "text", "text": goal_prompt(goal)})
    d.update(model=model, effort=effort, mode="agent")
    if task or req.get("resumeGoal"):
        parts = [b for b in parts if b.get("type") != "text" or b.get("text") != text]
    d["body"].append({"role": "user", "text": text, "images": req.get("images", [])})
    sent = (
        (req.get("id") or "@" + d["folder"], req["draftRev"])
        if req.get("draftRev")
        else None
    )
    job = Turn(d, parts)
    job.claim = claim or claim_turn(key)
    JOBS[key] = job
    try:
        store(d, sent)
        threading.Thread(target=job.run, daemon=True).start()
    except Exception:
        JOBS.pop(key, None)
        if job.claim:
            job.claim.close()
        raise
    return {
        "id": d["id"],
        "goal": get_goal(key),
        "updated": d["updated"],
        "history": history(),
    }


def action(req):
    if req.get("panel") is True:
        if req.get("op") == "features":
            folder = req.get("folder", "")
            if folder and folder not in PROJECTS:
                raise ValueError("Выберите проект.")
            return features["files"](ROOT, folder, req)
        return panel.action(req)
    op = req["op"]
    key = req.get("id")
    if op == "init":
        startup = (
            sys.argv[1] if sys.argv[1:] in (["--projects"], ["--bookmarks"]) else ""
        )
        return dict(
            startup=startup,
            history=history(),
            jobs=running(),
            drafts=draft_keys(),
            **preferences(),
        )
    if op in ("draft", "writeDraft"):
        return draft(req)
    if op == "goal":
        load(key)
        action = req.get("action")
        if action == "clear":
            return {"goal": modify_goal(key, "clear")}
        if action == "pause":
            return {"goal": modify_goal(key, "status", status="paused")}
        return {"goal": get_goal(key)}
    if op == "jobs":
        return {"jobs": running(), "history": history()}
    if op == "prefs":
        return preferences()
    if op in ("projectPin", "bookmark"):
        expected = panel.revision()
        v = runtime()
        project = op == "projectPin"
        if v["ui.pause"] or not v["ui.sidebar" if project else "ui.browser"]:
            raise ValueError("Дополнение отключено в настройках.")
        name = "ui.projects" if project else "ui.bookmarks"
        value = req["value"]
        old = v[name]
        if project and value not in PROJECTS and value not in old:
            raise ValueError("Выберите папку через диалог.")
        new = [x for x in old if x != value]
        if req.get("add") is True:
            new.insert(0, value)
        if new != old:
            if not panel.validate(name, new):
                raise ValueError("Проверьте адрес и количество элементов в избранном.")
            panel.save({name: new}, expected)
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
    if op in ("refresh", "login"):
        return panel.action(req)
    if op == "start":
        return start(req)
    if op == "read":
        d = load(key)
        return {
            "goal": get_goal(key),
            "body": [public(m) for m in d["body"]],
            "busy": key in JOBS,
            "updated": d["updated"],
        }
    if op == "terminal":
        if key in JOBS:
            raise ValueError("Дождитесь окончания действия агента.")
        d = load(key)
        if not d["resume"]:
            raise ValueError("Сначала отправьте сообщение агенту.")
        cmd, env = command(d, terminal=True)
        bridge = panel.engine["Bridge"](panel.PROFILE, options_for(key, d["folder"]))
        try:
            bridge.apply(env, cmd)
            proc = subprocess.Popen(
                cmd,
                cwd=d["folder"] or DEFAULT,
                env=env,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
            )
        except Exception:
            bridge.close()
            raise

        def wait_terminal():
            try:
                proc.wait()
            finally:
                bridge.close()

        threading.Thread(target=wait_terminal, daemon=False).start()
        return {}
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
                claim = claim_turn(key)
                try:
                    if key in SESSIONS:
                        SESSIONS[key].close()
                    db.execute("DELETE FROM chats WHERE id=?", (key,))
                    goal_path(key).unlink(missing_ok=True)
                    db.commit()
                finally:
                    if claim:
                        claim.close()
        return {"history": history()}
    if op == "find":
        return find(req["q"])
    job = JOBS.get(key)
    if not job:
        if op == "poll":
            d = load(key)
            return {
                "done": True,
                "goal": get_goal(key),
                "msg": public(d["body"][-1]),
                "updated": d["updated"],
                "history": history(),
            }
        raise ValueError("Запрос завершён.")
    if op == "stop":
        job.stop()
    elif op == "allow":
        job.decide(req["request"], req["allow"] is True, req.get("answers"))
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
        "/settings": ("../panel/index.html", "text/html"),
        "/panel.css": ("../panel/panel.css", "text/css"),
        "/panel.js": ("../panel/panel.js", "text/javascript"),
        "/chat.css": ("chat.css", "text/css"),
        "/chat.js": ("chat.js", "text/javascript"),
        **{
            "/art/" + name: ("art/" + name, mime)
            for mime, names in {
                "image/png": ["fox.png"],
                "image/gif": ["think.gif", "ask.gif", "done.gif"],
                "video/webm": ["aurora.webm", "orbit.webm"],
            }.items()
            for name in names
        },
    }
    limit = 18 * 1024**2
    dispatch = staticmethod(action)


def busy():
    with LOCK:
        for j in JOBS.values():
            if j.prompt and time.monotonic() - j.last > 300:
                j.stop()
        return bool(JOBS)


def shutdown():
    with LOCK:
        sessions = list(SESSIONS.values())
        for s in sessions:
            s.close()
    for s in sessions:
        try:
            s.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            s.proc.kill()


if __name__ == "__main__":
    init()
    try:
        panel.run(ChatHandler, busy)
    finally:
        shutdown()
