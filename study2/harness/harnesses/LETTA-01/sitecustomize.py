"""Harness-only OpenAI usage logger for LETTA-01.

Loaded via PYTHONPATH to this directory. Does not modify tests or
summarizer_prompt.py. Writes JSONL to LETTA_TOKEN_LOG.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

_LOG = Path(os.environ.get("LETTA_TOKEN_LOG") or "letta_tokens.jsonl")


def _usage_to_dict(usage) -> dict | None:
    if usage is None:
        return None
    if isinstance(usage, dict):
        pin = usage.get("prompt_tokens") or usage.get("input_tokens")
        pout = usage.get("completion_tokens") or usage.get("output_tokens")
        ptot = usage.get("total_tokens")
    else:
        pin = getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", None)
        pout = getattr(usage, "completion_tokens", None) or getattr(
            usage, "output_tokens", None
        )
        ptot = getattr(usage, "total_tokens", None)
    if pin is None and pout is None and ptot is None:
        return None
    rec = {
        "input_tokens": pin,
        "output_tokens": pout,
        "total_tokens": ptot if ptot is not None else (None if pin is None or pout is None else pin + pout),
    }
    return rec


def _dump(usage) -> None:
    rec = _usage_to_dict(usage)
    if not rec:
        return
    _LOG.parent.mkdir(parents=True, exist_ok=True)
    with _LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _patch() -> None:
    try:
        from openai.resources.chat.completions import AsyncCompletions, Completions
    except Exception:
        return

    orig = Completions.create

    def wrapped(self, *args, **kwargs):
        resp = orig(self, *args, **kwargs)
        try:
            _dump(getattr(resp, "usage", None))
        except Exception:
            pass
        return resp

    Completions.create = wrapped  # type: ignore[method-assign]

    orig_async = AsyncCompletions.create

    async def wrapped_async(self, *args, **kwargs):
        resp = await orig_async(self, *args, **kwargs)
        try:
            _dump(getattr(resp, "usage", None))
        except Exception:
            pass
        return resp

    AsyncCompletions.create = wrapped_async  # type: ignore[method-assign]


_patch()
