#!/usr/bin/env python3
"""Recovery launcher: pin SDK first, then official run_infer.py.

Accept include_security_params on the pin converter without editing frozen
prompts or tasks. Patch the call-site module global (non_native_fc).
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

OH = Path("<ANON>")
sys.path[:0] = [
    str(Path("<ANON>")),
    str(OH / "openhands-sdk"),
    str(OH / "openhands-tools"),
    str(OH),
]

from openhands.sdk.llm.mixins import fn_call_converter as fc  # noqa: E402
from openhands.sdk.llm.mixins import non_native_fc as nn  # noqa: E402

_raw = getattr(fc.convert_fncall_messages_to_non_fncall_messages, "__wrapped__", fc.convert_fncall_messages_to_non_fncall_messages)


def _compat(messages, tools, add_in_context_learning_example=True, include_security_params=False, **kwargs):
    try:
        return _raw(
            messages,
            tools,
            add_in_context_learning_example=add_in_context_learning_example,
            include_security_params=include_security_params,
        )
    except TypeError as exc:
        if "include_security_params" not in str(exc):
            raise
        return _raw(
            messages,
            tools,
            add_in_context_learning_example=add_in_context_learning_example,
        )


_compat.__wrapped__ = _raw  # type: ignore[attr-defined]
fc.convert_fncall_messages_to_non_fncall_messages = _compat
nn.convert_fncall_messages_to_non_fncall_messages = _compat
print("OH_RECOVERY_PATCH non_native_fc converter wrapped", file=sys.stderr, flush=True)

target = OH / "tests" / "integration" / "run_infer.py"
sys.argv[0] = str(target)
runpy.run_path(str(target), run_name="__main__")
