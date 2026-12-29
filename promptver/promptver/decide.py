"""Turn judge flags into a label, then take the majority of three votes.

Stage order is fixed: BREAK, then EXTENSION, then PRESERVATION.
A MAJOR flag is kept only when a contract witness or an availability witness
is filled. Otherwise the decision falls through to the extension check.

The tie rule matches the experiments runner: among labels with the same
vote count, the higher severity wins (MAJOR over MINOR over PATCH).
"""

from __future__ import annotations

from typing import Any

VALID_LABELS = ("PATCH", "MINOR", "MAJOR")
SEVERITY_ORDER = {"PATCH": 0, "MINOR": 1, "MAJOR": 2}

STAGE_BREAK = "STAGE_1_BREAKING"
STAGE_EXTENSION = "STAGE_2_EXTENSION"
STAGE_PRESERVATION = "STAGE_3_PRESERVATION"

WITNESS_KEYS = (
    "old_supported_use",
    "new_rejection",
    "old_available_capability",
    "old_scope",
    "new_availability_loss",
)

_PLACEHOLDERS = {"n/a", "na", "none", "null", "-", "unknown"}


def as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y"}:
        return True
    if text in {"0", "false", "no", "n", ""}:
        return False
    return default


def _filled(value: Any) -> bool:
    text = "" if value is None else str(value).strip()
    if not text:
        return False
    return text.lower() not in _PLACEHOLDERS


def witness_from_parsed(parsed: dict[str, Any] | None) -> dict[str, str]:
    source = parsed or {}
    return {key: "" if source.get(key) is None else str(source.get(key)) for key in WITNESS_KEYS}


def witness_complete(witness: dict[str, str]) -> bool:
    """Contract pair or availability pair. Scope alone does not complete a witness."""
    contract = _filled(witness.get("old_supported_use")) and _filled(witness.get("new_rejection"))
    availability = _filled(witness.get("old_available_capability")) and _filled(
        witness.get("new_availability_loss")
    )
    return contract or availability


def label_from_flags(parsed: dict[str, Any] | None) -> dict[str, Any]:
    """Apply BREAK -> EXTENSION -> PRESERVATION. Ignore the model's raw label."""
    source = parsed or {}
    witness = witness_from_parsed(source)
    breaking_flag = as_bool(source.get("breaking_change"), False)
    extension_flag = as_bool(source.get("compatible_extension"), False)
    kept_major = breaking_flag and witness_complete(witness)
    if kept_major:
        label, stage = "MAJOR", STAGE_BREAK
    elif extension_flag:
        label, stage = "MINOR", STAGE_EXTENSION
        witness = {key: "" for key in WITNESS_KEYS}
    else:
        label, stage = "PATCH", STAGE_PRESERVATION
        witness = {key: "" for key in WITNESS_KEYS}
    reasoning = source.get("reasoning")
    return {
        "label": label,
        "decisive_stage": stage,
        "breaking_change": kept_major,
        "compatible_extension": extension_flag and not kept_major,
        "witness": witness,
        "reasoning": "" if reasoning is None else str(reasoning),
        "raw_label": source.get("label"),
    }


def majority(votes: list[dict[str, Any]]) -> tuple[str, dict[str, int]]:
    """Majority of enforced labels. Ties break toward the higher severity."""
    counts: dict[str, int] = {label: 0 for label in VALID_LABELS}
    for vote in votes:
        label = vote.get("label") if isinstance(vote, dict) else vote
        if label in counts:
            counts[label] += 1
    if sum(counts.values()) == 0:
        return "ERROR", counts
    best = max(counts.values())
    top = [label for label in VALID_LABELS if counts[label] == best]
    if len(top) == 1:
        return top[0], counts
    return max(top, key=lambda label: SEVERITY_ORDER[label]), counts
