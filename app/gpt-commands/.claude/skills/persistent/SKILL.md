---
name: persistent
description: Toggle Codex-style follow-through for this claude-gpt conversation, or check its state.
argument-hint: "[on|off|status]"
disable-model-invocation: true
---

This is a settings command, not a request to resume work. Report the new state
from the current prompt's `claude-gpt switch:` hook message, then stop. If it
reports invalid syntax, show `/persistent [on|off|status]`. If the current
prompt has no such hook message, say the claude-gpt profile hook is missing;
do not assume the switch worked. Never edit the switch files yourself.
