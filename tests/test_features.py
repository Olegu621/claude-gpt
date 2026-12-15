"""Temporary projects only. No user MCP settings, shell commands or API required."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PiFeatures(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "features", ROOT / "app/features.py"
        )
        self.f = f = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(f)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        f.ROOT = home / "app"
        f.USER = home / ".opencodex"
        f.PI = home / ".pi/agent"
        self.folder = home / "project"
        self.folder.mkdir()

    def configure(self, action, **kw):
        return self.f.files(self.f.ROOT, str(self.folder), dict(action=action, **kw))

    def test_trust_and_precedence(self):
        f = self.f
        f.write(f.USER / "APPEND_SYSTEM.md", "User")
        f.write(self.folder / ".pi/APPEND_SYSTEM.md", "Project")
        f.write(
            f.USER / "mcp.json",
            {
                "mcpServers": {
                    "one": {"command": "node", "env": {"PLACEHOLDER": "not-for-ui"}}
                }
            },
        )
        f.write(
            self.folder / ".pi/mcp.json",
            {
                "mcpServers": {
                    "one": {"enabled": False},
                    "two": {"url": "https://example.com/mcp"},
                }
            },
        )
        prefs = f.resolve(str(self.folder))
        self.assertEqual(prefs["append"], str(f.USER / "APPEND_SYSTEM.md"))
        self.assertEqual(set(prefs["native"]), {"one"})
        self.assertNotIn("not-for-ui", json.dumps(self.configure("list")))
        self.configure("trust", enabled=True)
        prefs = f.resolve(str(self.folder))
        self.assertEqual(prefs["append"], str(self.folder / ".pi/APPEND_SYSTEM.md"))
        self.assertEqual(set(prefs["native"]), {"two", "lens"})
        self.assertFalse(f.resolve(str(self.folder), plan=True)["native"])
        self.configure("trust", enabled=False)
        self.assertEqual(set(f.resolve(str(self.folder))["native"]), {"one"})

    def test_conflicts_and_visibility(self):
        rev = self.configure("list")["revision"]
        state = self.configure("prompt", text="Инструкция", revision=rev)
        with self.assertRaises(ValueError):
            self.configure("prompt", text="overwrite", revision=rev)
        state = self.configure(
            "add",
            name="demo",
            address="node",
            args='["example.js"]',
            transport="stdio",
            revision=state["revision"],
        )
        self.assertFalse(state["servers"][0]["enabled"])
        state = self.configure(
            "toggle", name="demo", enabled=True, revision=state["revision"]
        )
        self.assertIn("demo", self.f.resolve("")["native"])
        state = self.configure(
            "visibility", name="demo", value="hidden", revision=state["revision"]
        )
        self.assertNotIn("demo", self.f.resolve("")["native"])
        with self.assertRaises(ValueError):
            self.configure(
                "add",
                name="bad",
                address="http://example.org/",
                transport="http",
                revision=state["revision"],
            )

    def test_pi_goal_controls(self):
        self.f.ROOT = ROOT / "app"
        path = self.folder / "goals/one.json"

        def action(op, **kw):
            return self.f.goal_op(path, op, **kw)

        goal = action("create", objective="Пример", budget=400)
        self.assertEqual(goal["status"], "active")
        self.assertEqual(action("status", status="paused")["status"], "paused")
        self.assertEqual(action("status", status="active")["status"], "active")
        self.assertEqual(
            action("usage", tokens=401, seconds=3)["status"], "budgetLimited"
        )
        self.assertIsNone(action("clear"))
