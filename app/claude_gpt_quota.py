"""Read only numeric quota metadata from LiteLLM responses. No API calls."""

from collections.abc import Mapping
from pathlib import Path
import math
import json
import os
import time
import tempfile
from litellm.integrations.custom_logger import CustomLogger

DEST = Path(__file__).resolve().parent / "claude-gpt-dev" / "codex-limits.json"


def save_windows(headers, now=None):
    if not isinstance(headers, Mapping):
        return False
    now = int(time.time()) if now is None else now
    values = {}
    for key in headers:
        field = str(key).lower().removeprefix("llm_provider-")
        if field.startswith("x-codex-primary-") or field.startswith(
            "x-codex-secondary-"
        ):
            values[field] = headers[key]
    periods = []
    for kind in ("primary", "secondary"):
        base = "x-codex-" + kind + "-"
        try:
            used = float(values[base + "used-percent"])
            minutes = int(values.get(base + "window-minutes") or 0)
            reset = int(values.get(base + "reset-at") or 0)
            if not reset and values.get(base + "reset-after-seconds"):
                reset = now + int(values[base + "reset-after-seconds"])
            if not math.isfinite(used) or used < 0 or minutes < 0 or minutes > 525600:
                continue
            periods.append(
                dict(kind=kind, minutes=minutes, used=min(100, used), reset=reset)
            )
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
    if not periods:
        return False
    data = dict(at=now, windows=periods)
    try:
        active = json.loads(
            (DEST.parent.parent / "chatgpt/accounts/state.json").read_bytes()
        ).get("active")
        if (
            isinstance(active, str)
            and active.startswith("account")
            and active[7:].isdigit()
        ):
            data["account"] = active
    except (ValueError, OSError):
        pass
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=DEST.parent, delete=False
    ) as f:
        json.dump(data, f)
    try:
        os.replace(f.name, DEST)
    finally:
        Path(f.name).unlink(missing_ok=True)
    return True


def record(response, meta=None):
    try:
        for obj in (
            response,
            getattr(response, "response", None),
            getattr(response, "exception", None),
            meta,
        ):
            if obj is None:
                continue
            for field in ("_raw_response_headers", "headers", "response_headers"):
                if save_windows(getattr(obj, field, None)):
                    return
            for info in (
                getattr(obj, "_hidden_params", None),
                getattr(obj, "hidden_params", None),
                obj,
            ):
                if not isinstance(info, Mapping):
                    continue
                for field in ("headers", "additional_headers", "response_headers"):
                    if save_windows(info.get(field)):
                        return
    except Exception:
        # A missing stats file must never break generation or a stream.
        pass


class WindowMeter(CustomLogger):
    async def async_post_call_response_headers_hook(
        self,
        data,
        user_api_key_dict,
        response,
        request_headers=None,
        litellm_call_info=None,
    ):
        record(response)
        return None

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        record(response_obj, kwargs)

    def log_success_event(self, kwargs, response_obj, start_time, end_time):
        record(response_obj, kwargs)

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        record(response_obj, kwargs)


meter = WindowMeter()
