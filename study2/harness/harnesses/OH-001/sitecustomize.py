"""Recovery sitecustomize: accept include_security_params on pin converter.

Does not edit frozen prompts, tasks, or pin source. Worker processes inherit this
via PYTHONPATH so ProcessPoolExecutor imports the compatible wrapper.
"""
from __future__ import annotations

try:
    from openhands.sdk.llm.mixins import fn_call_converter as fc

    _orig = fc.convert_fncall_messages_to_non_fncall_messages

    def convert_fncall_messages_to_non_fncall_messages(  # noqa: N802
        messages,
        tools,
        add_in_context_learning_example: bool = True,
        include_security_params: bool = False,
        **kwargs,
    ):
        return _orig(
            messages,
            tools,
            add_in_context_learning_example=add_in_context_learning_example,
        )

    fc.convert_fncall_messages_to_non_fncall_messages = (
        convert_fncall_messages_to_non_fncall_messages
    )
except Exception:
    pass
