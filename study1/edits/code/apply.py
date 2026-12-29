"""Apply an edit transform to a prompt, returning a new BasePrompt (immutable)."""

from __future__ import annotations

from edits.catalog import Edit
from prompts.base import BasePrompt


def _components(p: BasePrompt) -> dict[str, object]:
    return {
        "R": p.role,
        "D": p.directive,
        "Ctx": list(p.constraints),
        "E": [dict(x) for x in p.examples],
        "O": p.output_schema,
    }


def _target_non_empty(prompt: BasePrompt, operator: str) -> bool:
    if operator in {"E1", "E3", "E15", "E18", "E19"}:
        return bool(prompt.directive.strip())
    if operator == "E13":
        return bool((prompt.role or "").strip())
    if operator == "E6":
        return bool(prompt.constraints)
    if operator == "E7":
        return bool(prompt.examples)
    return False


def apply_edit(prompt: BasePrompt, edit: Edit) -> BasePrompt:
    """Apply edit.transform(prompt). Must return a NEW BasePrompt (do not mutate)."""
    out = edit.transform(prompt)
    guarded = {"E1", "E3", "E6", "E7", "E13", "E15", "E18", "E19"}
    if edit.operator in guarded and _target_non_empty(prompt, edit.operator):
        if _components(prompt) == _components(out):
            raise RuntimeError(
                f"silent_noop base={prompt.id} edit={edit.id} operator={edit.operator}"
            )
    return out
