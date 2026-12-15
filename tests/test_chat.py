"""Offline desktop chat tests. Use only a temporary profile, projects and history."""

import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class ChatTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "desktop_chat", ROOT / "app/chat.py"
        )
        self.m = m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        m.STORE = Path(tmp.name)
        m.ROOT = m.panel.ROOT = m.STORE
        m.panel.PROFILE = m.STORE / "profile.json"
        m.panel.PREFS = m.STORE / "prefs.json"
        m.panel.BACKUP = m.STORE / "undo.json"
        m.panel.ACCOUNTS = m.STORE / "accounts"
        m.panel.write(
            m.panel.PROFILE, json.loads((ROOT / "templates/profile.json").read_bytes())
        )
        m.DEFAULT = m.STORE / "workspace"
        m.DB = m.STORE / "history.sqlite3"
        m.init()
        self.addCleanup(self.clear_jobs)
        self.req = {
            "op": "start",
            "folder": "",
            "mode": "agent",
            "model": m.MODELS[0],
            "effort": "medium",
            "text": "Тестовый запрос",
        }
        self.session = {"id": m.new_session(), "resume": 0, **self.req}

    def clear_jobs(self):
        for job in self.m.JOBS.values():
            if job.claim:
                job.claim.close()
        self.m.JOBS.clear()

    def test_history(self):
        m = self.m
        with patch.object(m.threading.Thread, "start"):
            chat = m.action(self.req)
        key = chat["id"]
        self.assertIn(key, m.running())
        self.assertEqual(
            m.action({"op": "read", "id": key})["body"][0]["text"], self.req["text"]
        )
        self.assertEqual(m.action({"op": "find", "q": "ТЕСТОВЫЙ"})["ids"], [key])
        with self.assertRaises(ValueError):
            m.action({"op": "delete", "id": key})
        self.clear_jobs()
        m.action({"op": "pin", "id": key})
        m.action({"op": "rename", "id": key, "title": "Новое имя"})
        self.assertEqual(m.history()[0]["title"], "Новое имя")
        self.assertTrue(m.history()[0]["pinned"])
        with self.assertRaises(ValueError):
            m.action({**self.req, "id": key, "updated": 0})
        m.action({"op": "delete", "id": key})
        self.assertEqual(m.history(), [])

    def test_draft_persists_images_and_rejects_stale_versions(self):
        m = self.m
        folder = str(m.DEFAULT)
        key = "@" + folder
        image = "data:image/png;base64,iVBORw0KGgo="
        draft = dict(
            op="writeDraft", id=key, text="Мой проект", images=[image], rev=None
        )
        with self.assertRaises(ValueError):
            m.action(draft)
        m.PROJECTS.add(folder)
        rev = m.action(draft)["rev"]
        m.init()
        m.PROJECTS.clear()
        self.assertIn(key, m.draft_keys())
        self.assertIn(folder, m.PROJECTS)
        rev2 = m.action(dict(op="writeDraft", id=key, text="Другая версия", rev=rev))[
            "rev"
        ]
        self.assertTrue(m.action({**draft, "rev": rev})["conflict"])
        self.assertEqual(
            m.action(dict(op="draft", id=key)),
            dict(text="Другая версия", images=[image], rev=rev2),
        )
        with self.assertRaises(ValueError):
            m.action({**draft, "rev": rev2, "images": ["bad"]})
        m.action({**draft, "rev": rev2, "text": "", "images": []})
        self.assertFalse(m.draft_keys())

    def test_draft_consumed_only_on_accepted_turn(self):
        m = self.m
        rev = m.action(dict(op="writeDraft", id="@", text="Запрос", rev=None))["rev"]
        with self.assertRaises(ValueError):
            m.action({**self.req, "draftRev": "stale"})
        self.assertFalse(m.JOBS)
        self.assertFalse(m.history())
        self.assertIn("@", m.draft_keys())
        with patch.object(m.threading.Thread, "start"):
            key = m.action({**self.req, "draftRev": rev})["id"]
        self.assertFalse(m.draft_keys())
        if m.os.name == "nt":
            with self.assertRaises(ValueError):
                m.claim_turn(key)
        self.clear_jobs()
        m.action(dict(op="writeDraft", id=key, text="Черновик", rev=None))
        m.action(dict(op="delete", id=key))
        self.assertFalse(m.draft_keys())
        self.assertFalse(m.find("Тестовый")["hits"])

    def test_existing_history_search_excludes_binary_and_tool_content(self):
        m = self.m
        d = {
            **self.session,
            "title": "Старая беседа",
            "body": [
                dict(role="user", text="Первый вопрос", images=["binary_string"]),
                dict(
                    role="assistant",
                    text="Северный\n ветер",
                    steps=[dict(label="trace_only")],
                ),
            ],
        }
        m.store(d)
        with m.database() as db:
            db.execute("DELETE FROM search_text")
        hit = m.find("СЕВЕРНЫЙ Ветер")["hits"][d["id"]]
        self.assertEqual(hit, dict(position=1, snippet="Северный ветер"))
        with patch.object(m.json, "loads", side_effect=AssertionError):
            for q in ["binary_string", "trace_only"]:
                self.assertEqual(m.find(q)["ids"], [])
            self.assertIn(d["id"], m.find("Первый")["ids"])
        stale = m.load(d["id"])
        d["body"].append(dict(role="user", text="Продолжение"))
        m.store(d)
        with self.assertRaises(ValueError):
            m.store(stale)
        m.action(dict(op="delete", id=d["id"]))
        with self.assertRaises(ValueError):
            m.store(d)

    def test_agent_needs_an_approved_folder(self):
        for folder in (str(self.m.STORE),):
            with self.assertRaises(ValueError):
                self.m.action({**self.req, "mode": "agent", "folder": folder})

    def test_command_does_not_execute_prompt(self):
        m = self.m
        with patch.object(m.shutil, "which", return_value="claude.exe"):
            command, env = m.command(self.session)
        self.assertNotIn(self.req["text"], command)
        self.assertNotIn("--tools", command)
        self.assertNotIn("--disable-slash-commands", command)
        self.assertEqual(command[command.index("--permission-mode") + 1], "manual")
        self.assertNotIn("ANTHROPIC_API_KEY", env)

    def test_clawgod_project_settings(self):
        m = self.m
        agent = {**self.session, "mode": "agent"}

        def launch(changes):
            m.panel.save(changes, m.panel.revision())
            with patch.object(m.shutil, "which", return_value="claude.exe"):
                return m.command(agent)[0]

        args = launch(
            {"permissions.defaultMode": "plan", "ui.maxTurns": 8, "ui.stream": False}
        )
        self.assertEqual(args[args.index("--tools") + 1], "Read,Glob,Grep")
        self.assertEqual(args[args.index("--permission-mode") + 1], "plan")
        self.assertEqual(args[args.index("--max-turns") + 1], "8")
        self.assertNotIn("--include-partial-messages", args)
        args = launch(
            {
                "permissions.defaultMode": "default",
                "ui.agentShell": "bash",
                "ui.agentEdit": False,
                "ui.agentTodo": False,
                "ui.stream": True,
            }
        )
        self.assertNotIn("--tools", args)
        self.assertNotIn("--strict-mcp-config", args)
        self.assertNotIn("--disable-slash-commands", args)
        excluded = args[args.index("--disallowedTools") + 1].split(",")
        self.assertTrue({"Edit", "Write", "PowerShell", "TodoWrite"}.issubset(excluded))
        self.assertNotIn("Bash", excluded)
        self.assertIn("--include-partial-messages", args)
        self.assertEqual(args[args.index("--settings") + 1], str(m.panel.PROFILE))

    def test_terminal_and_chat_use_the_same_tool_selection(self):
        m = self.m
        p = m.panel
        p.PREFS = m.ROOT / "panel-prefs.json"
        terminal_args = p.engine["terminal_args"]
        (m.ROOT / "gpt-commands").mkdir()
        for shell in ("both", "bash", "powershell", "off"):
            changes = {
                "ui.agentEdit": False,
                "ui.agentShell": shell,
                "ui.agentTodo": False,
            }
            p.save(changes, p.revision())
            for key in changes:
                self.assertEqual(p.FIELDS[key]["scope"], "Чат и терминал")
            cli, plan = terminal_args(m.ROOT, p.PROFILE, ["задача"])
            self.assertFalse(plan)
            self.assertEqual(cli[-1], "задача")
            with patch.object(m.shutil, "which", return_value="claude.exe"):
                chat, _ = m.command(self.session)
            for args in (cli, chat):
                block = args[args.index("--disallowedTools") + 1].split(",")
                self.assertIn("Write", block)
                self.assertIn("TaskCreate", block)
                self.assertEqual("Bash" in block, shell in ("powershell", "off"))
                self.assertEqual("PowerShell" in block, shell in ("bash", "off"))

    def test_full_access_profile_and_overrides(self):
        m = self.m
        p = m.panel
        key = "permissions.defaultMode"
        p.save({key: "bypassPermissions"}, p.revision())
        self.assertEqual(m.preferences()["ui"][key], "bypassPermissions")
        flags = p.engine["terminal_args"]
        mode = p.engine["permission_override"]
        with patch.object(m.shutil, "which", return_value="claude.exe"):
            for terminal in (True, False):
                cmd, _ = m.command(self.session, terminal=terminal)
                self.assertEqual(mode(cmd), "bypassPermissions")
        args, plan = flags(m.ROOT, p.PROFILE, [])
        self.assertFalse(plan)
        self.assertEqual(mode(args), "bypassPermissions")
        for override in ("plan", "manual", "dontAsk"):
            args, plan = flags(m.ROOT, p.PROFILE, ["--permission-mode=" + override])
            self.assertEqual(plan, override == "plan")
            self.assertNotIn("bypassPermissions", args)
            self.assertEqual(mode(args), override)
        p.save({key: "default"}, p.revision())
        self.assertNotIn("bypassPermissions", flags(m.ROOT, p.PROFILE, [])[0])
        with patch.object(m.shutil, "which", return_value="claude.exe"):
            self.assertEqual(mode(m.command(self.session)[0]), "manual")

    def test_terminal_plan_keeps_local_commands(self):
        m = self.m
        p = m.panel
        (m.ROOT / "gpt-commands").mkdir()
        flags = p.engine["terminal_args"]
        for args in (["--permission-mode", "plan"], ["--permission-mode=plan"], []):
            if not args:
                p.save({"permissions.defaultMode": "plan"}, p.revision())
            cli, plan = flags(m.ROOT, p.PROFILE, args)
            self.assertTrue(plan)
            self.assertIn("--strict-mcp-config", cli)
            self.assertEqual(cli[cli.index("--setting-sources") + 1], "project")
            self.assertIn("--add-dir", cli)
            self.assertNotIn("--disable-slash-commands", cli)
            self.assertEqual(cli[cli.index("--tools") + 1], "Read,Glob,Grep")
            self.assertEqual(sum(a.startswith("--permission-mode") for a in cli), 1)

    def test_parallel_chat_limit(self):
        m = self.m
        m.panel.save({"ui.parallelChats": 1}, m.panel.revision())
        with patch.object(m.threading.Thread, "start"):
            m.action(self.req)
            with self.assertRaisesRegex(ValueError, "одновременных"):
                m.action(self.req)

    def test_favorites_shared_with_settings(self):
        m = self.m
        folder = str(m.DEFAULT)
        url = "https://example.com/"
        pin = {"op": "projectPin", "value": folder, "add": True}
        with self.assertRaises(ValueError):
            m.action(pin)
        m.PROJECTS.add(folder)
        self.assertEqual(m.action(pin)["paths"], [folder])
        m.action({"op": "bookmark", "value": url, "add": True})
        self.assertEqual(m.panel.state()["values"]["ui.bookmarks"], [url])
        with self.assertRaises(ValueError):
            m.action({"op": "bookmark", "value": "file:///local", "add": True})
        m.panel.save(
            {"ui.pause": True, "ui.instructions": "private-test-marker"},
            m.panel.revision(),
        )
        data = m.action({"op": "init"})
        self.assertNotIn("private-test-marker", json.dumps(data))
        self.assertEqual(data["paths"], [])
        self.assertEqual(data["ui"]["bookmarks"], [])
        m.panel.save({"ui.pause": False}, m.panel.revision())
        self.assertEqual(m.preferences()["ui"]["bookmarks"], [url])
        self.assertEqual(m.action({**pin, "add": False})["paths"], [])

    def test_permission_response(self):
        m = self.m
        job = m.Turn({**self.session, "mode": "agent"}, [])
        job.proc = Mock(stdin=io.BytesIO())
        job.consume(
            {
                "type": "control_request",
                "request_id": "r",
                "request": {
                    "subtype": "can_use_tool",
                    "tool_name": "Write",
                    "input": {"file_path": "demo"},
                },
            }
        )
        self.assertEqual(job.prompt["tool"], "Write")
        self.assertEqual(job.proc.stdin.getvalue(), b"")
        with self.assertRaises(ValueError):
            job.decide("other", True)
        job.decide("r", False)
        self.assertEqual(
            json.loads(job.proc.stdin.getvalue())["response"]["response"]["behavior"],
            "deny",
        )
        with self.assertRaises(ValueError):
            job.decide("r", True)

    def test_questions_and_queued_permissions(self):
        m = self.m
        job = m.Turn(self.session, [])
        job.proc = Mock(stdin=io.BytesIO())
        for key, name, args in [
            ("q", "AskUserQuestion", {"questions": [{"question": "Какой цвет?"}]}),
            ("w", "Write", {"file_path": "demo"}),
        ]:
            job.consume(
                {
                    "type": "control_request",
                    "request_id": key,
                    "request": {
                        "subtype": "can_use_tool",
                        "tool_name": name,
                        "input": args,
                    },
                }
            )
        self.assertEqual(job.prompt["count"], 2)
        with self.assertRaises(ValueError):
            job.decide("q", True, {})
        job.decide("q", True, {"Какой цвет?": "Зелёный"})
        self.assertEqual(job.prompt["id"], "w")
        answer = json.loads(job.proc.stdin.getvalue())["response"]["response"]
        self.assertEqual(answer["updatedInput"]["answers"], {"Какой цвет?": "Зелёный"})
        job.consume({"type": "control_cancel_request", "request_id": "w"})
        self.assertIsNone(job.prompt)

    def test_legacy_chat_continues_as_agent(self):
        m = self.m
        with patch.object(m.threading.Thread, "start"):
            first = m.action({**self.req, "mode": "chat"})
            key = first["id"]
            self.clear_jobs()
            with m.database() as db:
                db.execute("UPDATE chats SET mode='chat' WHERE id=?", (key,))
            m.action({**self.req, "id": key, "updated": first["updated"]})
            saved = m.load(key)
            self.assertEqual(saved["mode"], "agent")
            self.assertEqual(len(saved["body"]), 2)

    def test_stream_and_full_message_do_not_duplicate_text(self):
        m = self.m
        job = m.Turn(self.session, [])
        for s in ["при", "вет"]:
            job.consume(
                {
                    "type": "stream_event",
                    "event": {
                        "type": "content_block_delta",
                        "delta": {"type": "text_delta", "text": s},
                    },
                }
            )
        self.assertEqual(job.msg["text"], "привет")
        job.consume(
            {
                "type": "assistant",
                "message": {"content": [{"type": "text", "text": "привет"}]},
            }
        )
        job.consume({"type": "result", "subtype": "success", "result": "привет"})
        self.assertEqual(job.msg["text"], "привет")
        self.assertTrue(job.finished)

    def test_markup_and_images(self):
        m = self.m
        result = m.render(
            "**bold** <script>alert(0)</script> [link](javascript:alert) ![pic](https://example.com/image.jpg)"
        )
        self.assertIn("<strong>bold</strong>", result)
        self.assertNotIn("<script", result)
        self.assertNotIn('href="javascript:', result)
        self.assertNotIn("<img", result)
        with self.assertRaises(ValueError):
            m.content("", [])
        with self.assertRaises(ValueError):
            m.content("", ["data:image/svg+xml;base64,YQ=="])
        with self.assertRaises(ValueError):
            m.content("", ["data:image/jpeg;base64,YQ=="])
        self.assertEqual(m.content("текст", []), [{"type": "text", "text": "текст"}])
