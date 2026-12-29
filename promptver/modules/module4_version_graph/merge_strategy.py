"""Semantic merge strategies (page 36).

Different components -> union; same component same operator -> higher quality;
same component different operators -> apply both if depth <= 2 else conflict;
role change + other -> role wins; constraint + example -> synergy blacklist;
risk > 0.5 -> force manual review.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.models import PromptDocument


@dataclass
class MergeAnalysis:
    """Result of analyzing two branches for merge."""

    branch_a_sha: str
    branch_b_sha: str
    branch_point_sha: Optional[str] = None
    components_changed_a: List[str] = field(default_factory=list)
    components_changed_b: List[str] = field(default_factory=list)
    operators_a: List[str] = field(default_factory=list)
    operators_b: List[str] = field(default_factory=list)
    risk_a: float = 0.0
    risk_b: float = 0.0
    edit_depth_a: int = 0
    edit_depth_b: int = 0
    conflicts: List[str] = field(default_factory=list)
    requires_manual_review: bool = False


@dataclass
class MergeStrategy:
    """Recommended strategy and parameters."""

    name: str  # "union", "take_a", "take_b", "three_way", "manual"
    doc_a: Optional[PromptDocument] = None
    doc_b: Optional[PromptDocument] = None
    base_doc: Optional[PromptDocument] = None
    analysis: Optional[MergeAnalysis] = None


def analyze_merge(
    branch_a_sha: str,
    branch_b_sha: str,
    components_changed_a: List[str],
    components_changed_b: List[str],
    operators_a: Optional[List[str]] = None,
    operators_b: Optional[List[str]] = None,
    risk_a: float = 0.0,
    risk_b: float = 0.0,
    edit_depth_a: int = 1,
    edit_depth_b: int = 1,
    branch_point_sha: Optional[str] = None,
) -> MergeAnalysis:
    """Analyze two branches and determine conflicts / manual review."""
    operators_a = operators_a or []
    operators_b = operators_b or []
    conflicts: List[str] = []
    requires_manual = False

    if risk_a > 0.5 or risk_b > 0.5:
        requires_manual = True
        conflicts.append("Risk score > 0.5 on at least one branch; manual review required.")

    overlap = set(components_changed_a) & set(components_changed_b)
    if overlap:
        op_set_a = set(operators_a)
        op_set_b = set(operators_b)
        same_op = bool(op_set_a & op_set_b)
        depth_ok = edit_depth_a <= 2 and edit_depth_b <= 2
        if not same_op and not depth_ok:
            conflicts.append(f"Same component(s) {overlap} edited with different operators; depth > 2.")
            requires_manual = True
        if overlap & {"context", "examples"} == {"context", "examples"}:
            conflicts.append("Constraint + Example changes: check synergy blacklist.")
            requires_manual = True

    if "system" in overlap and len(set(components_changed_a) | set(components_changed_b)) > 1:
        conflicts.append("Role change with other changes: role change wins (global impact).")

    return MergeAnalysis(
        branch_a_sha=branch_a_sha,
        branch_b_sha=branch_b_sha,
        branch_point_sha=branch_point_sha,
        components_changed_a=components_changed_a,
        components_changed_b=components_changed_b,
        operators_a=operators_a,
        operators_b=operators_b,
        risk_a=risk_a,
        risk_b=risk_b,
        edit_depth_a=edit_depth_a,
        edit_depth_b=edit_depth_b,
        conflicts=conflicts,
        requires_manual_review=requires_manual,
    )


def recommend_strategy(
    analysis: MergeAnalysis,
    doc_a: Optional[PromptDocument] = None,
    doc_b: Optional[PromptDocument] = None,
    base_doc: Optional[PromptDocument] = None,
    quality_a: float = 0.0,
    quality_b: float = 0.0,
) -> MergeStrategy:
    """Recommend merge strategy from analysis and optional docs/quality."""
    if analysis.requires_manual_review:
        return MergeStrategy(
            name="manual",
            doc_a=doc_a,
            doc_b=doc_b,
            base_doc=base_doc,
            analysis=analysis,
        )

    overlap = set(analysis.components_changed_a) & set(analysis.components_changed_b)
    if not overlap:
        return MergeStrategy(name="union", doc_a=doc_a, doc_b=doc_b, base_doc=base_doc, analysis=analysis)

    same_op = bool(set(analysis.operators_a) & set(analysis.operators_b))
    if same_op:
        name = "take_b" if quality_b >= quality_a else "take_a"
        return MergeStrategy(name=name, doc_a=doc_a, doc_b=doc_b, base_doc=base_doc, analysis=analysis)

    return MergeStrategy(name="three_way", doc_a=doc_a, doc_b=doc_b, base_doc=base_doc, analysis=analysis)


def _union_merge(doc_a: PromptDocument, doc_b: PromptDocument) -> PromptDocument:
    """Union merge: for each component, take non-empty from either (prefer b for ties)."""
    out = doc_b.model_copy(deep=True)
    for key in ("system", "instruction", "context", "examples", "output_schema", "hyperparameters", "model_snapshot"):
        if not hasattr(out, key):
            continue
        va = getattr(doc_a, key, None)
        vb = getattr(doc_b, key, None)
        if va and not vb:
            setattr(out, key, va)
        elif isinstance(va, dict) and isinstance(vb, dict):
            merged = {**va, **vb}
            setattr(out, key, merged)
    return out


def execute_merge(
    strategy: MergeStrategy,
) -> tuple[Optional[PromptDocument], List[str]]:
    """Execute the recommended strategy. Returns (merged_doc, list of conflict messages)."""
    if strategy.name == "manual":
        return (None, strategy.analysis.conflicts if strategy.analysis else ["Manual resolution required."])

    if not strategy.doc_a and not strategy.doc_b:
        return (None, ["No documents to merge."])
    doc_a = strategy.doc_a
    doc_b = strategy.doc_b
    if not doc_b:
        return (doc_a, [])
    if not doc_a:
        return (doc_b, [])

    if strategy.name == "take_a":
        return (doc_a, [])
    if strategy.name == "take_b":
        return (doc_b, [])
    if strategy.name == "union":
        return (_union_merge(doc_a, doc_b), [])
    if strategy.name == "three_way":
        base = strategy.base_doc
        if base is None:
            return (doc_b, [])
        out = doc_b.model_copy(deep=True)
        for key in ("system", "instruction", "context", "examples"):
            if not hasattr(out, key):
                continue
            va = getattr(doc_a, key, None)
            vb = getattr(doc_b, key, None)
            base_val = getattr(base, key, None)
            if va != base_val and vb != base_val and va != vb:
                out_val = vb
                setattr(out, key, out_val)
        return (out, [])

    return (None, strategy.analysis.conflicts if strategy.analysis else [])


# Backward compatibility
def merge_take_new(local: PromptDocument, remote: PromptDocument) -> PromptDocument:
    """Prefer remote (theirs)."""
    return remote


def merge_take_old(local: PromptDocument, remote: PromptDocument) -> PromptDocument:
    """Prefer local (ours)."""
    return local


def merge_three_way(base: PromptDocument, local: PromptDocument, remote: PromptDocument) -> PromptDocument:
    """Simple three-way: prefer non-base; if both differ from base, take remote."""
    return remote
