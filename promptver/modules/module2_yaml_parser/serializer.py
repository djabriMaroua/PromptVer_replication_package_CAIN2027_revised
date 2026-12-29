"""Convert PromptObject (PromptDocument) back to YAML with optional style and round-trip support."""

from typing import Literal

import yaml
from core.models import PromptDocument


def to_yaml(
    doc: PromptDocument,
    style: Literal["block", "flow"] = "block",
    default_flow_style: bool | None = None,
    allow_unicode: bool = True,
) -> str:
    """Serialize PromptDocument to YAML string.

    Preserves formatting by using block style for multiline strings. Supports round-trip
    (parse_yaml_string(to_yaml(doc)) should match doc for normalized content).
    """
    data = doc.model_dump(exclude_none=True, exclude={"line_number"})
    if default_flow_style is None:
        default_flow_style = style == "flow"
    return yaml.safe_dump(
        data,
        default_flow_style=default_flow_style,
        allow_unicode=allow_unicode,
        sort_keys=False,
    )


def to_yaml_block(doc: PromptDocument) -> str:
    """Serialize using block style (multiline strings as | or >)."""
    return to_yaml(doc, style="block")


def to_yaml_flow(doc: PromptDocument) -> str:
    """Serialize using flow style (inline where possible)."""
    return to_yaml(doc, style="flow", default_flow_style=True)
