import importlib.util
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location("fixture", ROOT / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PanelTests(unittest.TestCase):
    def test_interrupted_response_closes_without_a_second_write(self):
        handler = Mock()
        handler.wfile.write.side_effect = ConnectionAbortedError()
        self.p.Handler.reply(handler, 200, b"{}")
        self.assertTrue(handler.close_connection)
        handler.wfile.write.assert_called_once_with(b"{}")
        handler.send_response.assert_called_once_with(200)

    def test_max_effort_and_undo(self):
        p = self.p
        p.save({"effortLevel": "max"}, p.revision())
        self.assertEqual(p.read(p.PROFILE)["env"]["CLAUDE_CODE_EFFORT_LEVEL"], "max")
        self.assertNotIn("effortLevel", p.state()["inherited"])
        self.assertEqual(p.state()["values"]["effortLevel"], "max")
        p.save({"effortLevel": "low"}, p.revision())
        self.assertNotIn("CLAUDE_CODE_EFFORT_LEVEL", p.read(p.PROFILE)["env"])
        self.assertEqual(p.state()["values"]["effortLevel"], "low")
        p.save(None, p.revision(), True)
        self.assertEqual(p.state()["values"]["effortLevel"], "max")

    def test_legacy_max_migration_and_wizard(self):
        p = self.p
        legacy = p.read(p.PROFILE)
        legacy["effortLevel"] = "max"
        p.write(p.PROFILE, legacy)
        self.install.enable_panel(self.root, p.PROFILE)
        self.assertEqual(p.read(p.PROFILE)["env"]["CLAUDE_CODE_EFFORT_LEVEL"], "max")
        wizard = module("setup/configure.py")
        wizard.PROFILE = p.PROFILE
        wizard.configure("keep", "high", True)
        self.assertNotIn("CLAUDE_CODE_EFFORT_LEVEL", p.read(p.PROFILE)["env"])
        wizard.configure("keep", "max", True)
        self.assertEqual(p.read(p.PROFILE)["env"]["CLAUDE_CODE_EFFORT_LEVEL"], "max")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = t = Path(temp.name)
        self.install = module("install.py")
        self.p = p = module("app/panel.py")
        p.ROOT = t
        p.PROFILE = t / "profile.json"
        p.PREFS = t / "panel-prefs.json"
        p.BACKUP = t / "undo.json"
        p.ACCOUNTS = t / "accounts"
        p.ACCOUNTS.mkdir()
        (p.ACCOUNTS / "account3.json").write_text("not a valid auth file")
        p.write(p.ACCOUNTS / "state.json", {"active": "account3"})
        p.transfer = list
        self.original = self.install.make_profile(t, "private-test-marker")
        self.original["plugins"] = {"custom": True}
        p.write(p.PROFILE, self.original)

    def test_merge_idempotent(self):
        data = self.original
        hooks = data["hooks"]["UserPromptExpansion"]
        expected = hooks[1:]
        del hooks[1:]
        self.p.write(self.p.PROFILE, data)
        for _ in range(2):
            self.install.enable_panel(self.root, self.p.PROFILE)
        actual = self.p.read(self.p.PROFILE)
        restored = actual["hooks"]["UserPromptExpansion"]
        self.assertEqual(restored[1:], expected)
        del restored[1:]
        self.assertEqual(actual, data)

    def test_roundtrip(self):
        p = self.p
        first = p.action({"op": "init"})
        self.assertNotIn("private-test-marker", json.dumps(first))
        self.assertTrue(first["accounts"][0]["active"])
        changes = {
            "ui.status": False,
            "model": "gpt-6.2-sol",
            "effortLevel": "medium",
            "env.ANTHROPIC_DEFAULT_OPUS_MODEL": "gpt-6.2-sol",
            "permissions.blockWritesOutsideWorkingDirectories": True,
            "disableAutoMode": True,
        }
        p.save(changes, first["revision"])
        self.assertNotIn("private-test-marker", p.BACKUP.read_text())
        d = p.read(p.PROFILE)
        self.assertTrue(d["permissions"]["blockWritesOutsideWorkingDirectories"])
        self.assertEqual(d["modelSettings"][d["model"]]["effortLevel"], "medium")
        self.assertEqual(d["env"]["ANTHROPIC_MODEL"], d["model"])
        self.assertEqual(d["hooks"], self.original["hooks"])
        self.assertEqual(d["plugins"], self.original["plugins"])
        self.assertEqual(d["env"]["ANTHROPIC_API_KEY"], "private-test-marker")
        self.assertEqual(d["disableAutoMode"], "disable")
        self.assertFalse(p.state()["values"]["ui.status"])
        with self.assertRaises(ValueError):
            p.save(changes, first["revision"])
        p.save(None, p.revision(), True)
        self.assertEqual(p.read(p.PROFILE), self.original)
        self.assertEqual(p.read(p.PREFS), {})

    def test_invalid_input_is_atomic(self):
        p = self.p
        for changes in (
            {"ui.warning": 1},
            {"env.ANTHROPIC_API_KEY": "bad"},
            {"env.CLAUDE_CODE_MAX_CONTEXT_TOKENS": 8192},
            {"ui.bookmarks": ["file:///local"]},
            {"ui.bookmarks": ["https://example.com:invalid"]},
            {"ui.bookmarks": ["https://[bad"]},
            {"ui.bookmarks": ["https://example .com"]},
            {"ui.projects": ["https://bad"]},
            {"ui.paste": 0},
            {"permissions.defaultMode": "invalid-mode"},
        ):
            with self.assertRaises(ValueError):
                p.save(changes, p.revision())
            self.assertEqual(p.read(p.PROFILE), self.original)
            self.assertFalse(p.PREFS.exists())

    def test_preferences_hook(self):
        h = module("app/gpt_status.py")
        h.ROOT = self.root
        ev = {
            "session_id": "test",
            "hook_event_name": "UserPromptSubmit",
            "prompt": "help",
        }
        self.assertEqual(h.hook(ev), {})
        self.p.write(
            self.p.PREFS,
            {
                "personality": "mentor",
                "tests": True,
                "instructions": "in Russian",
                "bookmarks": ["private-test-marker"],
            },
        )
        msg = h.hook(ev)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("mentor", msg)
        self.assertIn("in Russian", msg)
        self.assertIn("tests", msg)
        self.assertNotIn("private-test-marker", msg)
        self.assertEqual(h.hook(dict(ev, prompt="/settings")), {})

    def test_clawgod_import(self):
        p = self.p
        self.assertNotIn("codex", p.action({"op": "init"}))
        mapped = p.compatible(
            {
                "tui": {
                    "vim_mode_default": True,
                    "copy_on_select": True,
                    "status_line": ["project-root", "weekly-limit"],
                },
                "model_reasoning_effort": "medium",
                "desktop": {"private": "x"},
            }
        )
        self.assertEqual(mapped["editorMode"], "vim")
        self.assertTrue(mapped["ui.copySelection"])
        self.assertTrue(mapped["ui.statusProject"])
        self.assertFalse(mapped["ui.statusShort"])
        self.assertNotIn("desktop", mapped)
        self.assertEqual(mapped["effortLevel"], "medium")
        self.assertTrue(all(p.validate(k, v) for k, v in mapped.items()))

    def test_local_session(self):
        p = self.p
        with p.ThreadingHTTPServer(("127.0.0.1", 0), p.Handler) as s:
            s.host = "127.0.0.1:" + str(s.server_port)
            threading.Thread(target=s.serve_forever, daemon=True).start()
            try:
                for token, origin, expected in [
                    (p.TOKEN, "https://example.com", 403),
                    ("wrong", "http://" + s.host, 403),
                    (p.TOKEN, "http://" + s.host, 200),
                ]:
                    c = HTTPConnection(s.host, timeout=2)
                    c.request(
                        "POST",
                        "/api",
                        '{"op":"init"}',
                        {"X-Panel": token, "Origin": origin},
                    )
                    res = c.getresponse()
                    self.assertEqual(res.status, expected)
                    self.assertNotIn(b"private-test-marker", res.read())
                    c.close()
            finally:
                s.shutdown()
