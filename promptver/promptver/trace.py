"""Decision trace stored with the Git note."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from promptver.decide import WITNESS_KEYS, majority


def _empty_witness() -> dict[str, str]:
    return {key: "" for key in WITNESS_KEYS}


def build_trace(
    votes: list[dict[str, Any]],
    *,
    component_scope: dict[str, str],
    model: str,
    timestamp: str | None = None,
) -> dict[str, Any]:
    label, _counts = majority(votes)
    chosen = next((vote for vote in votes if vote.get("label") == label), None)
    if chosen is None and votes:
        chosen = votes[0]
    witness = dict(_empty_witness())
    stage = ""
    reasoning = ""
    if chosen:
        raw_witness = chosen.get("witness") or {}
        if isinstance(raw_witness, dict):
            witness.update({key: "" if raw_witness.get(key) is None else str(raw_witness.get(key)) for key in WITNESS_KEYS})
        stage = str(chosen.get("decisive_stage") or "")
        reasoning = str(chosen.get("reasoning") or "")
    if label != "MAJOR":
        witness = _empty_witness()
    return {
        "label": label,
        "decisive_stage": stage,
        "witness": witness,
        "component_scope": dict(component_scope),
        "reasoning": reasoning,
        "votes": [str(vote.get("label")) for vote in votes],
        "model": model,
        "timestamp": timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
