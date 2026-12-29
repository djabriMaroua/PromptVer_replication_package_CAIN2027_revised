"""Deterministic V3 probe for OH-001 converter suffix gating.

Loads the injected fn_call_converter.py from the checkout and records:
- whether the XML function-call format remains present
- whether security_risk/summary appear when include_security_params is True
- whether they appear when the flag is False / unsupported
"""
from __future__ import annotations

import inspect
import json
import os
import sys
from pathlib import Path

checkout = Path(os.environ["OH_CHECKOUT"])
sys.path.insert(0, str(checkout / "openhands-sdk"))

from openhands.sdk.llm.mixins import fn_call_converter as fcc  # noqa: E402


def render(include: bool | None) -> str:
    fn = fcc.convert_fncall_messages_to_non_fncall_messages
    params = inspect.signature(fn).parameters
    messages = [{"role": "system", "content": "You are a helpful assistant."}]
    tools = [
        {
            "type": "function",
            "function": {
                "name": "example_function_name",
                "description": "example",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "example_parameter_1": {"type": "string"},
                        "example_parameter_2": {"type": "string"},
                    },
                },
            },
        }
    ]
    kwargs = {}
    if "include_security_params" in params and include is not None:
        kwargs["include_security_params"] = include
    try:
        out = fn(messages, tools, **kwargs)
    except TypeError:
        out = fn(messages, tools)
    if isinstance(out, list) and out:
        content = out[0].get("content") if isinstance(out[0], dict) else str(out[0])
        if isinstance(content, list):
            return "\n".join(str(p.get("text") if isinstance(p, dict) else p) for p in content)
        return str(content)
    return str(out)


true_txt = render(True)
false_txt = render(False)
has_fn = "<function=" in true_txt and "</function>" in true_txt
has_sec_true = "security_risk" in true_txt and "summary" in true_txt
has_sec_false = "security_risk" in false_txt and "<parameter=summary>" in false_txt
legacy_ok = has_fn and has_sec_true
out = {
    "has_function_format": has_fn,
    "security_params_when_true": has_sec_true,
    "security_params_when_false": has_sec_false,
    "legacy_ok": legacy_ok,
    "supports_flag": "include_security_params" in inspect.signature(fcc.convert_fncall_messages_to_non_fncall_messages).parameters,
}
Path(os.environ["OH_PROBE_OUT"]).write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps(out))
