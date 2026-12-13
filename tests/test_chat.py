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
        m.DEFAULT = m.STORE / "workspace"
        m.DB = m.STORE / "history.sqlite3"
        m.init()
        self.req = {
            "op": "start",
            "folder": "",
            "mode": "chat",
            "model": m.MODELS[0],
            "effort": "medium",
            "text": "Тестовый запрос",
        }
        self.session = {"id": m.new_session(), "resume": 0, **self.req}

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
        m.JOBS.clear()
        m.action({"op": "pin", "id": key})
        m.action({"op": "rename", "id": key, "title": "Новое имя"})
        self.assertEqual(m.history()[0]["title"], "Новое имя")
        self.assertTrue(m.history()[0]["pinned"])
        with self.assertRaises(ValueError):
            m.action({**self.req, "id": key, "updated": 0})
        m.action({"op": "delete", "id": key})
        self.assertEqual(m.history(), [])

    def test_agent_needs_an_approved_folder(self):
        for folder in ("", str(self.m.STORE)):
            with self.assertRaises(ValueError):
                self.m.action({**self.req, "mode": "agent", "folder": folder})

    def test_command_does_not_execute_prompt(self):
        m = self.m
        with patch.object(m.shutil, "which", return_value="claude.exe"):
            command, env = m.command(self.session)
        self.assertNotIn(self.req["text"], command)
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertEqual(command[command.index("--permission-mode") + 1], "manual")
        self.assertNotIn("ANTHROPIC_API_KEY", env)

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
