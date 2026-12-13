import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WizardTests(unittest.TestCase):
    def test_existing_profile(self):
        spec = importlib.util.spec_from_file_location("configure", ROOT / "setup/configure.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as folder:
            module.PROFILE = Path(folder) / "settings.gpt.json"
            original = {"env": {"ANTHROPIC_BASE_URL":"http://127.0.0.1:4000"}, "custom": True}
            before = json.dumps(original).encode()
            module.PROFILE.write_bytes(before)
            module.configure("keep", "keep", True)
            self.assertEqual(module.PROFILE.read_bytes(), before)
            module.configure("gpt-6.2-sol", "medium", True)
            new = json.loads(module.PROFILE.read_bytes())
            self.assertTrue(new["custom"])
            self.assertEqual(new["env"]["ANTHROPIC_MODEL"], "gpt-6.2-sol")
            self.assertEqual(new["modelSettings"]["gpt-6.2-sol"]["effortLevel"], "medium")

    @unittest.skipUnless(os.name == "nt", "Windows login UI")
    def test_wizard_pipe_on_mock_account(self):
        # The provider is replaced in a separate process. No network or browser access.
        harness = """
import sys, types, runpy
from pathlib import Path
assert Path.home() == Path(sys.argv[1])
class Fake:
    def __init__(self, **kw): pass
    def _request_device_code(self): return dict(user_code="DEMO-0000")
    def _poll_for_authorization_code(self, info): return {}
    def _exchange_code_for_tokens(self, code): return {}
    def _build_auth_record(self, result):
        return dict(account_id="mock", access_token="sample", refresh_token="sample")
sys.modules["litellm.llms.chatgpt.authenticator"]=types.SimpleNamespace(
    Authenticator=Fake, CHATGPT_DEVICE_VERIFY_URL="https://auth.openai.com/codex/device")
runpy.run_path(sys.argv[2])
"""
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / ".config/litellm/chatgpt"
            slots = base / "accounts"
            slots.mkdir(parents=True)
            (slots / "state.json").write_text('{"active":"account1"}')
            (slots / "account1.json").write_text('{"account_id":"first"}')
            script = ROOT / "app/enroll.pyw"
            for outcome in ("ok", "duplicate"):
                result = subprocess.run(
                    [sys.executable, "-I", "-c", harness, folder, str(script), "--wizard"],
                    env=dict(os.environ, USERPROFILE=folder, HOME=folder),
                    check=True, capture_output=True, text=True, timeout=15)
                self.assertEqual(result.stdout.splitlines(), ["code DEMO-0000", outcome])
            self.assertEqual(len(list(slots.glob("account*.json"))), 2)
            self.assertEqual(json.loads((slots/"state.json").read_bytes())["active"], "account1")
