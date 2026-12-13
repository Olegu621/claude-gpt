import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ROTATOR = ROOT / "app/chatgpt/auth_rotator.py"


class SetupTests(unittest.TestCase):
    def test_profile(self):
        setup = runpy.run_path(str(ROOT / "install.py"))
        with tempfile.TemporaryDirectory() as temp:
            profile = setup["make_profile"](Path(temp) / "space test", "fake")
            self.assertEqual(profile["env"]["ANTHROPIC_API_KEY"], "fake")
            self.assertEqual(
                profile["hooks"]["UserPromptExpansion"][0]["matcher"], "^login$"
            )
            self.assertIn("status.cjs", profile["statusLine"]["command"])

    def test_existing_profile_is_preserved(self):
        setup = runpy.run_path(str(ROOT / "install.py"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / ".claude/settings.gpt.json"
            path.parent.mkdir()
            path.write_text("unchanged")
            with self.assertRaises(SystemExit):
                setup["install"](Path(temp))
            self.assertEqual(path.read_text(), "unchanged")

    def test_rotation(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home)
            base = Path(home) / ".config/litellm/chatgpt"
            accounts = base / "accounts"
            accounts.mkdir(parents=True)
            for n in (1, 2, 3):
                (accounts / f"account{n}.json").write_text(json.dumps({"test": n}))

            def rotate(expected, *args):
                subprocess.run(
                    [sys.executable, "-I", str(ROTATOR), *args],
                    env=env,
                    check=True,
                    capture_output=True,
                )
                self.assertTrue(
                    (base / "auth.json").samefile(accounts / f"account{expected}.json")
                )
                self.assertEqual(
                    json.loads((accounts / "state.json").read_bytes())["active"],
                    f"account{expected}",
                )

            rotate(1, "--init")
            for expected in (2, 3, 1):
                rotate(expected, "--next")
            event = json.dumps(
                {"error": {"type": "usage_limit_reached", "resets_in_seconds": 120}}
            )
            rotate(2, "--test-line", event)
            rotate(3, "--next")
            rotate(2, "--next")

    def test_log_does_not_store_arbitrary_text(self):
        event = runpy.run_path(str(ROOT / "app/proxy_runner.py"))["limit_event"]
        self.assertIsNone(event("example"))
        raw = '{"error":{"type":"usage_limit_reached","resets_at":42,"other":"not-for-log"}}'
        self.assertNotIn("not-for-log", event(raw))


if __name__ == "__main__":
    unittest.main()
