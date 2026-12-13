"""Wizard entry point. Leave independent profiles and unknown installations intact."""

import json
import os
import runpy
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
ROOT = HOME / ".config/litellm"
PROFILE = HOME / ".claude/settings.gpt.json"
SRC = Path(__file__).resolve().parent.parent
MODELS = ("gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-terra")


def configure(model, effort, existing):
    if model not in (*MODELS, "keep") or effort not in (
        "low",
        "medium",
        "high",
        "xhigh",
        "max",
        "keep",
    ):
        raise ValueError("Invalid selection")
    if not existing:
        runpy.run_path(str(SRC / "install.py"))["install"](HOME)
    data = json.loads(PROFILE.read_bytes())
    if data["env"].get("ANTHROPIC_BASE_URL") != "http://127.0.0.1:4000":
        raise ValueError("Unrecognized profile")
    if model != "keep":
        data["env"]["ANTHROPIC_MODEL"] = model
        if "model" in data:
            data["model"] = model
    if effort != "keep" or model != "keep":
        chosen = data["env"]["ANTHROPIC_MODEL"]
        level = (
            effort
            if effort != "keep"
            else data["env"].get("CLAUDE_CODE_EFFORT_LEVEL") or data.get("effortLevel")
        )
        if level in ("low", "medium", "high", "xhigh", "max"):
            runpy.run_path(str(SRC / "app/panel_fields.py"))["set_effort"](
                data, chosen, level
            )
    if model != "keep" or effort != "keep":
        with tempfile.NamedTemporaryFile(
            "w", dir=PROFILE.parent, encoding="utf-8", delete=False
        ) as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(f.name, PROFILE)


if __name__ == "__main__":
    configure(sys.argv[1], sys.argv[2], sys.argv[3] == "existing")
