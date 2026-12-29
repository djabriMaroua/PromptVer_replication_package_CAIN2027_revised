"""Per-cell breakage rates from raw per-sample model outputs.

Each function expects a path to a JSONL file with one record per sample, e.g.::

    {"output_text": "...", "sample_id": "..."}

or a directory of such files. Rates are in ``[0, 1]``.

If paths are missing or empty, callers should mark ``applicable=False`` in the
aggregate CSV — do not invent rates.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

__all__ = [
    "load_sample_texts",
    "format_break_rate",
    "lang_mismatch_rate",
    "scope_na_violation_rate",
    "EDIT_FORMAT_VALIDATORS",
    "EDIT_LANGUAGE_VALIDATORS",
    "EDIT_SCOPE_VALIDATORS",
]

# Edit IDs with a well-defined breakage check per task spec (illustrative; extend as needed).
EDIT_FORMAT_VALIDATORS: frozenset[str] = frozenset(
    {f"D{i}" for i in range(1, 9)} | {"G-C3"}
)
EDIT_LANGUAGE_VALIDATORS: frozenset[str] = frozenset({"B2"})
EDIT_SCOPE_VALIDATORS: frozenset[str] = frozenset({"B3", "F4", "G-X7"})


def load_sample_texts(raw_path: Path) -> tuple[list[str], int]:
    """Load output strings from a JSONL file or single JSON array file."""
    if not raw_path.is_file():
        return [], 0
    texts: list[str] = []
    with raw_path.open(encoding="utf-8") as f:
        head = f.read(4096)
        f.seek(0)
        if head.strip().startswith("["):
            data = json.loads(f.read())
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict):
                        t = item.get("output_text") or item.get("text") or item.get("output")
                        if isinstance(t, str):
                            texts.append(t)
            return texts, len(texts)
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                t = obj.get("output_text") or obj.get("text") or obj.get("output")
                if isinstance(t, str):
                    texts.append(t)
    return texts, len(texts)


def _rate_failures(texts: list[str], check: Callable[[str], bool]) -> float:
    if not texts:
        return float("nan")
    fails = sum(1 for t in texts if not check(t))
    return fails / len(texts)


def format_break_rate(
    outputs_path: Path,
    *,
    parse_json: Callable[[str], Any] | None = None,
) -> float:
    """Fraction of samples whose output does not parse as the declared schema.

    Default ``parse_json``: ``json.loads`` must succeed (generic JSON schema check).
    Pass a custom parser (e.g. CSV line, XML) when the protocol specifies it.
    """
    texts, _n = load_sample_texts(outputs_path)
    if not texts:
        return float("nan")

    def _default_parse(s: str) -> Any:
        return json.loads(s)

    parser = parse_json or _default_parse

    def ok(s: str) -> bool:
        try:
            parser(s.strip())
            return True
        except Exception:
            return False

    return _rate_failures(texts, ok)


def lang_mismatch_rate(
    outputs_path: Path,
    *,
    expected_lang: str,
    fasttext_predict: Callable[[str], tuple[str, float]] | None = None,
) -> float:
    """Fraction of outputs whose fastText ``lid.176`` top label ≠ ``expected_lang``.

    ``fasttext_predict`` must return ``(lang_code, conf)``. If ``None``, returns NaN
    (fastText not wired in this environment).
    """
    if fasttext_predict is None:
        return float("nan")
    texts, _n = load_sample_texts(outputs_path)
    if not texts:
        return float("nan")
    exp = (expected_lang or "").lower().strip()

    def ok(s: str) -> bool:
        lang, _conf = fasttext_predict(s)
        return str(lang).lower().strip() == exp

    return _rate_failures(texts, ok)


def scope_na_violation_rate(outputs_path: Path) -> float:
    """For uncertainty/N/A edits: failure if flagged samples do not contain ``N/A`` (literal).

    Expects optional ``requires_na: true`` or ``flag_uncertain: true`` on each JSONL
    record; if absent, treats all samples as requiring N/A when ``edit`` demands it
    (caller should filter paths to only flagged samples).
    """
    if not outputs_path.is_file():
        return float("nan")
    flagged_outputs: list[str] = []
    with outputs_path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if not (obj.get("requires_na") or obj.get("flag_uncertain")):
                continue
            t = obj.get("output_text") or obj.get("text") or obj.get("output")
            if isinstance(t, str):
                flagged_outputs.append(t)
    if not flagged_outputs:
        return float("nan")

    def ok(s: str) -> bool:
        return bool(re.search(r"\bN/A\b", s) or "N/A" in s)

    return _rate_failures(flagged_outputs, ok)
