"""Normalize prompt text for comparison (whitespace, Unicode, order, comments)."""

import re
import unicodedata
from typing import Any

from core.models import PromptDocument


def normalize_text(text: str | None) -> str:
    """Normalize whitespace (trim, collapse multiple spaces) and standardize line endings."""
    if not text:
        return ""
    text = text.strip()
    text = "\n".join(line.strip() for line in text.splitlines())
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def normalize_line_endings(text: str | None) -> str:
    """Standardize line endings to \\n."""
    if not text:
        return ""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def normalize_unicode(text: str | None) -> str:
    """Normalize Unicode characters (NFC)."""
    if not text:
        return ""
    return unicodedata.normalize("NFC", text)


def normalize_for_comparison(text: str | None) -> str:
    """Full normalization for comparison: whitespace + line endings + Unicode."""
    t = normalize_line_endings(text)
    t = normalize_unicode(t)
    t = normalize_text(t)
    return t


def remove_comments_for_comparison(text: str | None) -> str:
    """Remove YAML-style # comments for comparison; preserve for display elsewhere."""
    if not text:
        return ""
    lines = []
    for line in text.splitlines():
        in_string = False
        quote = None
        out = []
        i = 0
        while i < len(line):
            c = line[i]
            if not in_string:
                if c in ("'", '"'):
                    in_string = True
                    quote = c
                    out.append(c)
                elif c == "#":
                    break
                else:
                    out.append(c)
            else:
                if c == quote and (i == 0 or line[i - 1] != "\\"):
                    in_string = False
                    quote = None
                out.append(c)
            i += 1
        lines.append("".join(out).rstrip())
    return "\n".join(lines)


def sort_list_canonical(lst: list[Any]) -> list[Any]:
    """Sort list elements where order doesn't matter (for stable hashing)."""
    try:
        return sorted(lst, key=lambda x: (str(type(x).__name__), _sort_key(x)))
    except TypeError:
        return lst


def _sort_key(x: Any) -> Any:
    if isinstance(x, dict):
        return sorted((k, _sort_key(v)) for k, v in x.items())
    if isinstance(x, list):
        return [ _sort_key(v) for v in x ]
    return x


def normalize_document_for_comparison(doc: PromptDocument) -> PromptDocument:
    """Return a copy of the document with text fields normalized for diff/hash."""
    update = {
        "system": normalize_for_comparison(doc.system),
        "instruction": normalize_for_comparison(doc.instruction) if doc.instruction else None,
        "context": normalize_for_comparison(doc.context) if doc.context else None,
        "examples": normalize_for_comparison(doc.examples) if doc.examples else None,
    }
    if getattr(doc, "context_schema", None) is not None:
        if isinstance(doc.context_schema, str):
            update["context_schema"] = normalize_for_comparison(doc.context_schema)
        else:
            update["context_schema"] = doc.context_schema
    return doc.model_copy(update=update, deep=True)
