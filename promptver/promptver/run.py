"""Run a PromptVer check, or replay a stored trace with no API call."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from promptver.decide import majority
from promptver.judge import judge
from promptver.trace import build_trace


def load_trace(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "label" not in data:
        raise ValueError(f"Stored trace must be a JSON object with a label: {path}")
    return data


def check_texts(
    old_text: str,
    new_text: str,
    change_description: Any = "unspecified",
    scope: Any = None,
    *,
    client: Any = None,
    model: str | None = None,
) -> dict[str, Any]:
    judged = judge(
        old_text,
        new_text,
        change_description,
        scope,
        client=client,
        model=model,
    )
    trace = build_trace(
        judged["votes"],
        component_scope=judged["component_scope"],
        model=judged["model"],
    )
    label, counts = majority(judged["votes"])
    trace["vote_counts"] = counts
    if label == "ERROR":
        trace["label"] = "ERROR"
        trace["decisive_stage"] = ""
    return trace


def check_files(
    old_file: Path,
    new_file: Path,
    *,
    change_description: Any = "unspecified",
    scope: Any = None,
    from_trace: Path | None = None,
    client: Any = None,
    model: str | None = None,
) -> dict[str, Any]:
    if from_trace is not None:
        return load_trace(from_trace)
    old_text = old_file.read_text(encoding="utf-8")
    new_text = new_file.read_text(encoding="utf-8")
    return check_texts(
        old_text,
        new_text,
        change_description,
        scope,
        client=client,
        model=model,
    )
