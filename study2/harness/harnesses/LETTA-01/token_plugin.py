"""Harness-only pytest plugin: capture Azure OpenAI usage without editing tests.

Load with: PYTHONPATH=<this dir> pytest -p token_plugin
Writes JSONL to LETTA_TOKEN_LOG (default: letta_token_usage.jsonl in cwd).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _log_path() -> Path:
    return Path(os.environ.get("LETTA_TOKEN_LOG") or "letta_token_usage.jsonl")


def _record(usage, source: str) -> None:
    if usage is None:
        return
    if hasattr(usage, "model_dump"):
        data = usage.model_dump()
    elif isinstance(usage, dict):
        data = usage
    else:
        data = {
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "total_tokens": getattr(usage, "total_tokens", None),
        }
    rec = {
        "ts": time.time(),
        "source": source,
        "prompt_tokens": data.get("prompt_tokens") or data.get("input_tokens"),
        "completion_tokens": data.get("completion_tokens") or data.get("output_tokens"),
        "total_tokens": data.get("total_tokens"),
        "raw": data,
    }
    path = _log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def _wrap(fn, source: str):
    def wrapped(*args, **kwargs):
        resp = fn(*args, **kwargs)
        try:
            _record(getattr(resp, "usage", None), source)
        except Exception:
            pass
        return resp

    async def awrapped(*args, **kwargs):
        resp = await fn(*args, **kwargs)
        try:
            _record(getattr(resp, "usage", None), source)
        except Exception:
            pass
        return resp

    return awrapped if fn.__name__.startswith("a") or "async" in source else wrapped


def pytest_configure(config) -> None:  # noqa: ARG001
    try:
        from openai.resources.chat.completions import Completions
        from openai.resources.chat.completions import AsyncCompletions
    except Exception:
        return
    if getattr(Completions.create, "_letta_token_patched", False):
        return
    orig = Completions.create
    aorig = AsyncCompletions.create

    def wrapped(self, *args, **kwargs):
        resp = orig(self, *args, **kwargs)
        try:
            _record(getattr(resp, "usage", None), "openai.chat.completions.create")
        except Exception:
            pass
        return resp

    async def awrapped(self, *args, **kwargs):
        resp = await aorig(self, *args, **kwargs)
        try:
            _record(getattr(resp, "usage", None), "openai.chat.completions.acreate")
        except Exception:
            pass
        return resp

    wrapped._letta_token_patched = True
    Completions.create = wrapped
    AsyncCompletions.create = awrapped
