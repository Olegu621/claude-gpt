"""GPT (ChatGPT subscription / Codex Responses) cache helper for LiteLLM.

This mirrors what pi-cache-optimizer does for Pi's Codex transport, where Pi
owns the Responses cache key and keeps one session pinned to one backend.
LiteLLM has the same hook points (it already turns Claude Code's
`metadata.user_id.session_id` into `prompt_cache_key`), so this callback only
supplies what the proxy cannot infer on its own:

1. A stable per-conversation key derived from Claude Code's session id, hashed
   the same way pi does it (`cc-<32 hex>`), placed in `litellm_metadata` so the
   ChatGPT provider emits it as the upstream `session_id` header. A key or
   session the caller already set is never overwritten.
2. Removal of the volatile `x-anthropic-billing-header` block from the system
   turn. clawgod already disables that header for non-Anthropic base URLs;
   stripping it here keeps a hand-written profile or a non-clawgod launch from
   changing the cached prefix on every request.
3. A readable reasoning summary (`detailed`). Claude Code's adaptive thinking
   carries no `summary` field, and LiteLLM only forwards one when the request
   supplies it or the global auto-summary switch is on. Setting it per-request
   keeps that switch off for other providers, which want a plain effort string.

Non-GPT requests are left byte-for-byte untouched.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from litellm.integrations.custom_logger import CustomLogger

_GPT_MODEL_PREFIXES = ("gpt-6", "gpt-5", "chatgpt/", "codex-")
_VOLATILE_PREFIXES = ("x-anthropic-billing-header",)
_SESSION_HEADERS = ("x-claude-code-session-id", "x-session-id", "session_id")


def _is_gpt_request(model: object) -> bool:
    if not isinstance(model, str):
        return False
    normalized = model.strip().lower()
    return normalized.startswith(_GPT_MODEL_PREFIXES) or "/gpt-" in normalized


def _text_of(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        out: list[str] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                out.append(block.get("text", ""))
            elif block.get("type") == "tool_result":
                out.append(_text_of(block.get("content")))
        return "".join(out)
    return ""


def _strip_volatile(text: str) -> str:
    if not text:
        return text
    kept: list[str] = []
    dropping = False
    for line in text.splitlines(keepends=True):
        if any(line.lstrip().startswith(prefix) for prefix in _VOLATILE_PREFIXES):
            dropping = True
            continue
        if dropping:
            dropping = False
            if re.match(r"^\s*cch=", line):
                continue
        kept.append(line)
    return "".join(kept)


def _stable_system(data: dict) -> str:
    if "system" in data:  # Anthropic shape
        return _strip_volatile(_text_of(data["system"])).strip()
    for msg in data.get("messages") or []:
        if isinstance(msg, dict) and msg.get("role") == "system":
            return _strip_volatile(_text_of(msg.get("content"))).strip()
    return ""


def _first_user(data: dict) -> str:
    for msg in data.get("messages") or []:
        if isinstance(msg, dict) and msg.get("role") == "user":
            return _text_of(msg.get("content"))[:8192]
    return ""


def _metadata_session_id(metadata: object) -> str | None:
    if not isinstance(metadata, dict):
        return None
    session_id = metadata.get("session_id")
    if isinstance(session_id, str) and session_id:
        return session_id
    user_id = metadata.get("user_id")
    if isinstance(user_id, str):
        try:
            parsed = json.loads(user_id)
        except ValueError:
            parsed = None
        if isinstance(parsed, dict):
            session_id = parsed.get("session_id")
            if isinstance(session_id, str) and session_id:
                return session_id
    return None


def _header_session_id(data: dict) -> str | None:
    request = data.get("proxy_server_request")
    headers = request.get("headers") if isinstance(request, dict) else None
    if not isinstance(headers, dict):
        headers = data.get("headers")
    if not isinstance(headers, dict):
        return None
    lowered = {str(key).lower(): value for key, value in headers.items()}
    for name in _SESSION_HEADERS:
        value = lowered.get(name)
        if isinstance(value, str) and value:
            return value
    return None


def _caller_session_id(data: dict) -> str | None:
    # litellm_metadata is the field the Anthropic adapter forwards to the
    # completed request; root litellm_session_id is what the ChatGPT provider
    # reads first.
    root_session = data.get("litellm_session_id")
    if isinstance(root_session, str) and root_session:
        return root_session
    for key in ("litellm_metadata", "metadata"):
        session_id = _metadata_session_id(data.get(key))
        if session_id:
            return session_id
    return _header_session_id(data)


def _derive_key(session_id: str) -> str:
    # Same shape as pi-cache-optimizer's `pi-<32 hex>`: a one-way hash keeps the
    # local session identity off the wire while staying stable for routing.
    digest = hashlib.sha256(session_id.encode("utf-8", "replace")).hexdigest()[:32]
    return f"cc-{digest}"


class GPTCacheOptimizer(CustomLogger):
    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):  # noqa: ANN001
        if not isinstance(data, dict):
            return data
        if not _is_gpt_request(data.get("model")):
            return data

        # 0. Ask the Codex backend for readable reasoning summaries. Claude
        #    Code's adaptive thinking carries no `summary` field, and LiteLLM
        #    only forwards one when the request supplies it or the global
        #    auto-summary switch is on. Setting it here keeps that switch off
        #    for other providers, which want a plain effort string.
        thinking = data.get("thinking")
        if isinstance(thinking, dict) and thinking.get("type") in (
            "adaptive",
            "enabled",
        ):
            thinking.setdefault("summary", "detailed")

        # 1. Keep the cached prefix identical across turns.
        if isinstance(data.get("system"), (str, list)):
            text = _strip_volatile(_text_of(data["system"]))
            if text.strip():
                data["system"] = text
        for msg in data.get("messages") or []:
            if isinstance(msg, dict) and msg.get("role") == "system":
                text = _strip_volatile(_text_of(msg.get("content")))
                if text.strip():
                    msg["content"] = text

        # 2. Stable per-conversation cache key and upstream session affinity.
        existing = data.get("prompt_cache_key")
        key = existing if isinstance(existing, str) and existing else None
        if key is None:
            session_id = _caller_session_id(data)
            if session_id:
                key = _derive_key(session_id)
            else:
                prefix = _stable_system(data) + "\n" + _first_user(data)
                if prefix.strip():
                    key = _derive_key(prefix)
        if not key:
            return data

        data.setdefault("prompt_cache_key", key)
        data.setdefault("litellm_session_id", key)
        metadata = data.get("litellm_metadata")
        if not isinstance(metadata, dict):
            metadata = {}
            data["litellm_metadata"] = metadata
        metadata.setdefault("session_id", key)
        return data


gpt_cache_optimizer_instance = GPTCacheOptimizer()
