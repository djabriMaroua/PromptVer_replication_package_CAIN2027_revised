"""Three-way merge for prompts (R, D, C, E, O).

Implements the orchestrated merge: diff base vs each branch for touched components,
structural conflict on overlapping touches, then only dependency edges that *cross*
the two branches (one endpoint touched by A, the other by B) trigger validators.

Role (R) has no edges in the component graph — merges that only touch R on one side
and other disjoint components on the other auto-merge without consistency checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from config.merge_config import (
    DEFAULT_MERGE_CONFIG,
    DEPENDENCY_GRAPH,
    MergeConfig,
    TEMPLATE_COMPONENTS,
)
from modules.module4_version_graph.merge_validators import run_validator

# Canonical keys for prompt dict: R, D, C, E, O (aliases supported for read)
PROMPT_KEY_ALIASES = {
    "R": ("system", "role"),
    "D": ("instruction", "directive"),
    "C": ("constraints",),
    "E": ("examples",),
    "O": ("output_schema", "output"),
}


def _get_component_value(p: Dict[str, Any], k: str) -> Any:
    """Get value for component k from prompt dict (R,D,C,E,O or aliases)."""
    val = p.get(k)
    if val is None:
        for alias in PROMPT_KEY_ALIASES.get(k, ()):
            val = p.get(alias)
            if val is not None:
                break
    return val


def _normalize_prompt_dict(p: Dict[str, Any]) -> Dict[str, Any]:
    """Return a dict with keys R, D, C, E, O (values as-is for validators)."""
    return {k: _get_component_value(p, k) for k in TEMPLATE_COMPONENTS}


def diff_components(base: Dict[str, Any], branch: Dict[str, Any]) -> Set[str]:
    """Which template components differ between base and branch (field-by-field)."""
    changed: Set[str] = set()
    for k in TEMPLATE_COMPONENTS:
        if _get_component_value(base, k) != _get_component_value(branch, k):
            changed.add(k)
    return changed


def find_cross_boundary_checks(touched_a: Set[str], touched_b: Set[str]) -> List[Tuple[str, str, str]]:
    """
    Dependency edges where one endpoint lies in touched_a and the other in touched_b.

    Returns tuples (component_a, component_b, check_id) for each distinct check_id
    (first matching edge wins order; self-loops like O–O/C3 are skipped here because
    they would require both branches to touch O, which is a structural overlap).
    """
    result: List[Tuple[str, str, str]] = []
    seen_checks: Set[str] = set()
    for (k1, k2), check_id in DEPENDENCY_GRAPH.items():
        if k1 == k2:
            continue
        left_in_a = k1 in touched_a
        left_in_b = k1 in touched_b
        right_in_a = k2 in touched_a
        right_in_b = k2 in touched_b
        if (left_in_a and right_in_b) or (left_in_b and right_in_a):
            if check_id not in seen_checks:
                seen_checks.add(check_id)
                result.append((k1, k2, check_id))
    return result


@dataclass
class MergeResult:
    """Result of the three-way merge algorithm."""

    status: str  # "AUTO_MERGE" | "STRUCTURAL_CONFLICT" | "SEMANTIC_CONFLICT"
    merged_prompt: Optional[Dict[str, Any]] = None
    conflict_components: Optional[List[str]] = None
    failed_check: Optional[str] = None
    detail: str = ""
    operators_applied: List[str] = field(default_factory=list)
    semantic_conflicts_validated: List[Dict[str, Any]] = field(default_factory=list)
    # merge_case: 1 = auto, no cross edges; 2 = auto after cross-edge checks; 3 = structural; 4 = semantic conflict
    merge_case: int = 0
    cross_check_ids: List[str] = field(default_factory=list)


def _build_merged_prompt(
    base: Dict[str, Any],
    branch_a: Dict[str, Any],
    branch_b: Dict[str, Any],
    touched_a: Set[str],
    touched_b: Set[str],
) -> Dict[str, Any]:
    """Take each component from the branch that changed it, else base."""
    merged: Dict[str, Any] = {}
    for k in TEMPLATE_COMPONENTS:
        if k in touched_a:
            merged[k] = _get_component_value(branch_a, k)
        elif k in touched_b:
            merged[k] = _get_component_value(branch_b, k)
        else:
            merged[k] = _get_component_value(base, k)
    for k in TEMPLATE_COMPONENTS:
        if merged[k] is None:
            merged[k] = "" if k != "O" else None
    return merged


def merge(
    base: Dict[str, Any],
    branch_A: Dict[str, Any],
    branch_B: Dict[str, Any],
    operators_A: List[str],
    operators_B: List[str],
    config: Optional[MergeConfig] = None,
) -> MergeResult:
    """
    Three-way merge using content diff (not operator lists) for touched components.

    ``operators_A`` / ``operators_B`` are recorded in ``operators_applied`` only.
    """
    config = config or DEFAULT_MERGE_CONFIG
    ops = list(operators_A) + list(operators_B)

    touched_a = diff_components(base, branch_A)
    touched_b = diff_components(base, branch_B)

    overlap = touched_a & touched_b
    if overlap:
        return MergeResult(
            status="STRUCTURAL_CONFLICT",
            conflict_components=sorted(overlap),
            detail="Same component modified in both branches. Human resolution required.",
            operators_applied=ops,
            merge_case=3,
        )

    merged = _build_merged_prompt(base, branch_A, branch_B, touched_a, touched_b)
    cross_meta = find_cross_boundary_checks(touched_a, touched_b)
    checks_to_run = [t[2] for t in cross_meta]
    cross_edges_report = [
        {"pair": [t[0], t[1]], "check_id": t[2], "transitive": False} for t in cross_meta
    ]

    if not checks_to_run:
        return MergeResult(
            status="AUTO_MERGE",
            merged_prompt=merged,
            operators_applied=ops,
            semantic_conflicts_validated=cross_edges_report,
            merge_case=1,
            cross_check_ids=[],
        )

    base_normalized = _normalize_prompt_dict(base)
    for check_id in checks_to_run:
        ok, detail = run_validator(check_id, merged, base=base_normalized, config=config)
        if not ok:
            item = next((x for x in cross_edges_report if x["check_id"] == check_id), {"pair": [], "check_id": check_id})
            return MergeResult(
                status="SEMANTIC_CONFLICT",
                failed_check=check_id,
                conflict_components=list(item.get("pair", [])),
                detail=detail,
                operators_applied=ops,
                semantic_conflicts_validated=cross_edges_report,
                merge_case=4,
                cross_check_ids=checks_to_run,
            )

    return MergeResult(
        status="AUTO_MERGE",
        merged_prompt=merged,
        operators_applied=ops,
        semantic_conflicts_validated=cross_edges_report,
        merge_case=2,
        cross_check_ids=checks_to_run,
    )
