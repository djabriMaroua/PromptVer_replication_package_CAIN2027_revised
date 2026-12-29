"""Best-effort parser for prompt YAML files that are not strict YAML.

Developer prompt files often use top-level keys (system, instruction, constraints, …)
with multi-line prose or broken quoting. Strict PyYAML fails on those files even when
the structure is obvious. This loader splits on known top-level keys and assigns
orphan lines to instruction/constraints heuristically — it does not modify the file.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from core.models import PromptDocument
from modules.module2_yaml_parser.components import extract_components

# Top-level keys we recognize (canonical + common aliases).
_TOP_LEVEL_KEYS = frozenset(
    {
        "id",
        "name",
        "description",
        "system",
        "role",
        "instruction",
        "directive",
        "context",
        "background",
        "knowledge",
        "constraints",
        "rules",
        "examples",
        "output_schema",
        "output",
        "hyperparameters",
        "hyperparams",
        "model_snapshot",
        "model",
        "context_schema",
        "test_set",
        "tests",
        "metrics",
        "metadata",
    }
)

_KEY_LINE_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:\s*(.*)$")


def _strip_wrapping_quotes(value: str) -> str:
    """Remove one pair of surrounding quotes when the whole value is quoted."""
    v = (value or "").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1].strip()
    return v


def _post_split_system_tail(sections: dict[str, str]) -> None:
    """Move a second paragraph under system into instruction when unkeyed."""
    sys = (sections.get("system") or "").strip()
    if not sys or "\n" not in sys:
        return
    head, tail = sys.split("\n", 1)
    head, tail = head.strip(), tail.strip()
    if not (head and tail):
        return
    sections["system"] = head
    prev_inst = (sections.get("instruction") or "").strip()
    sections["instruction"] = f"{tail}\n\n{prev_inst}".strip() if prev_inst else tail


def _assign_orphan_block(sections: dict[str, str], block: str) -> None:
    """Map unkeyed lines between sections to instruction, then constraints."""
    text = block.strip()
    if not text:
        return
    # system still has a folded continuation and the orphan opens with a quote:
    # typical broken file — continuation is instruction, quoted block is constraints.
    sys = (sections.get("system") or "").strip()
    if (
        "\n" in sys
        and text.lstrip().startswith(("'", '"'))
        and not (sections.get("instruction") or "").strip()
    ):
        if not (sections.get("constraints") or "").strip():
            sections["constraints"] = _strip_wrapping_quotes(text)
        return
    parts = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    if len(parts) >= 2:
        if not (sections.get("instruction") or "").strip():
            sections["instruction"] = parts[0]
        if not (sections.get("constraints") or "").strip():
            sections["constraints"] = "\n\n".join(parts[1:])
        return
    if not (sections.get("instruction") or "").strip():
        sections["instruction"] = text
        return
    if not (sections.get("constraints") or "").strip():
        sections["constraints"] = text
        return
    # Append to the last populated template field.
    for key in ("constraints", "instruction", "system", "examples", "output_schema"):
        if (sections.get(key) or "").strip():
            sections[key] = (sections[key].rstrip() + "\n" + text).strip()
            return
    sections["instruction"] = text


def _is_keyed_continuation(line: str) -> bool:
    """True when a line continues the value of the current top-level key."""
    if not line.strip():
        return True
    # Indented continuation (typical folded scalar in prompt files).
    if line.startswith(("  ", "\t")):
        return True
    # Single leading space: common typo when folding under system/instruction.
    if line.startswith(" ") and not line.startswith("  "):
        return True
    return False


def lenient_load_prompt_sections(text: str) -> dict[str, str]:
    """Split raw file text into top-level key → multiline string value."""
    sections: dict[str, str] = {}
    current_key: str | None = None
    current_lines: list[str] = []
    orphan_lines: list[str] = []
    in_orphan_run = False

    def _flush_key() -> None:
        nonlocal current_key, current_lines, in_orphan_run
        if current_key is None:
            return
        body = "\n".join(current_lines).strip()
        body = _strip_wrapping_quotes(body)
        if body:
            prev = (sections.get(current_key) or "").strip()
            sections[current_key] = (prev + "\n" + body).strip() if prev else body
        current_key = None
        current_lines = []
        in_orphan_run = False

    def _flush_orphan() -> None:
        nonlocal orphan_lines, in_orphan_run
        if not orphan_lines:
            return
        _assign_orphan_block(sections, "\n".join(orphan_lines))
        orphan_lines = []
        in_orphan_run = False

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            if in_orphan_run:
                orphan_lines.append("")
            elif current_key is not None:
                current_lines.append("")
            continue

        m = _KEY_LINE_RE.match(stripped)
        key = m.group(1) if m else ""
        if m and key in _TOP_LEVEL_KEYS:
            _flush_orphan()
            _flush_key()
            current_key = key
            rest = m.group(2)
            current_lines = [rest] if rest else []
            in_orphan_run = False
            continue

        if current_key is not None and not in_orphan_run and _is_keyed_continuation(line):
            current_lines.append(line)
            continue

        # Unkeyed body line: end current keyed section and collect orphans until next key.
        if current_key is not None:
            _flush_key()
        in_orphan_run = True
        orphan_lines.append(line)

    _flush_orphan()
    _flush_key()
    _post_split_system_tail(sections)
    return sections


def _sections_to_raw_dict(sections: dict[str, str]) -> dict[str, Any]:
    """Normalize alias keys into a dict suitable for extract_components."""
    raw: dict[str, Any] = {}
    for key, value in sections.items():
        if not (value or "").strip():
            continue
        k = key
        if k == "role":
            k = "system"
        elif k in ("directive",):
            k = "instruction"
        elif k in ("rules", "limitations"):
            k = "constraints"
        elif k == "output":
            k = "output_schema"
        elif k in ("hyperparams",):
            k = "hyperparameters"
        elif k == "model":
            k = "model_snapshot"
        elif k == "tests":
            k = "test_set"
        if k in raw and isinstance(raw[k], str):
            raw[k] = (str(raw[k]).rstrip() + "\n" + value.strip()).strip()
        else:
            raw[k] = value.strip()
    return raw


def lenient_parse_prompt_text(text: str) -> PromptDocument:
    """Build PromptDocument from loose prompt-file layout."""
    sections = lenient_load_prompt_sections(text)
    raw = _sections_to_raw_dict(sections)
    return PromptDocument(**extract_components(raw))


def lenient_parse_prompt_file(path: Path) -> PromptDocument:
    """Read file and parse with the lenient top-level-key splitter."""
    text = path.read_text(encoding="utf-8")
    return lenient_parse_prompt_text(text)


def parse_yaml_text_best_effort(content: str) -> tuple[PromptDocument, bool]:
    """Try strict YAML on string content; on failure use lenient loader."""
    from core.exceptions import ParseError
    from modules.module2_yaml_parser.parser import parse_yaml_string

    try:
        return parse_yaml_string(content), False
    except (ParseError, Exception):
        pass
    return lenient_parse_prompt_text(content), True


def parse_prompt_file_best_effort(path: Path) -> tuple[PromptDocument, bool, str | None]:
    """Try strict YAML first; on failure use lenient loader.

    Returns (document, used_lenient, user_message).
    """
    from core.exceptions import ParseError

    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ParseError(f"Failed to read {path}: {e}") from e
    except UnicodeDecodeError as e:
        raise ParseError(f"Encoding error in {path}: {e}") from e
    try:
        doc, used_lenient = parse_yaml_text_best_effort(text)
        if not used_lenient:
            return doc, False, None
        return (
            doc,
            True,
            "Strict YAML parsing failed; fields were recovered with the lenient prompt loader.",
        )
    except Exception as exc:
        raise ParseError(f"Could not parse {path}: {exc}") from exc
