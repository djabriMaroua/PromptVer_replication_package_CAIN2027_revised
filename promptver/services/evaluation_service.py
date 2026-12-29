"""Evaluation management service.

Orchestration: track pending evaluations -> store test results -> compute performance metrics
-> update baseline quality scores.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

# In-memory store for pending and completed evaluations (can be replaced by DB)
_pending: Dict[str, Dict[str, Any]] = {}
_results: Dict[str, Dict[str, Any]] = {}


def list_evaluations(
    status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """List evaluations. status: 'pending' | 'completed' | None (all)."""
    if status == "pending":
        return list(_pending.values())
    if status == "completed":
        return list(_results.values())
    return list(_pending.values()) + list(_results.values())


def get_evaluation(eval_id: str) -> Optional[Dict[str, Any]]:
    """Get evaluation by id (pending or completed)."""
    if eval_id in _pending:
        return _pending[eval_id]
    return _results.get(eval_id)


def track_pending(eval_id: str, prompt_id: str, commit_sha: str, metadata: Optional[Dict[str, Any]] = None) -> None:
    """Track a pending evaluation."""
    _pending[eval_id] = {
        "eval_id": eval_id,
        "prompt_id": prompt_id,
        "commit_sha": commit_sha,
        "status": "pending",
        "metadata": metadata or {},
    }


def store_test_results(
    eval_id: str,
    results: List[Dict[str, Any]],
    metadata: Optional[Dict[str, Any]] = None,
) -> bool:
    """Store test results for an evaluation and move to completed."""
    rec = _pending.pop(eval_id, None) or {"eval_id": eval_id, "prompt_id": "", "commit_sha": ""}
    rec["status"] = "completed"
    rec["results"] = results
    rec["metadata"] = {**(rec.get("metadata") or {}), **(metadata or {})}
    rec["metrics"] = compute_performance_metrics(results)
    _results[eval_id] = rec
    return True


def compute_performance_metrics(results: List[Dict[str, Any]]) -> Dict[str, float]:
    """Compute performance metrics from test results."""
    if not results:
        return {"accuracy": 0.0, "pass_rate": 0.0, "total": 0}
    total = len(results)
    passed = sum(1 for r in results if r.get("pass", r.get("passed", False)))
    correct = sum(1 for r in results if r.get("correct", r.get("pass", False)))
    return {
        "accuracy": correct / total if total else 0.0,
        "pass_rate": passed / total if total else 0.0,
        "total": float(total),
        "passed": float(passed),
    }


def update_baseline_quality(
    prompt_id: str,
    quality_score: float,
    store_impl: Optional[Any] = None,
) -> bool:
    """Update baseline quality score for a prompt (for risk context)."""
    if store_impl is not None and hasattr(store_impl, "set_baseline_quality"):
        store_impl.set_baseline_quality(prompt_id, quality_score)
        return True
    return True


class EvaluationService:
    """Orchestrates evaluation tracking and result storage."""

    def list_evaluations(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        return list_evaluations(status=status)

    def get_evaluation(self, eval_id: str) -> Optional[Dict[str, Any]]:
        return get_evaluation(eval_id)

    def track_pending(
        self,
        eval_id: str,
        prompt_id: str,
        commit_sha: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        track_pending(eval_id, prompt_id, commit_sha, metadata)

    def store_test_results(
        self,
        eval_id: str,
        results: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        return store_test_results(eval_id, results, metadata)

    def compute_performance_metrics(self, results: List[Dict[str, Any]]) -> Dict[str, float]:
        return compute_performance_metrics(results)

    def update_baseline_quality(
        self,
        prompt_id: str,
        quality_score: float,
        store_impl: Optional[Any] = None,
    ) -> bool:
        return update_baseline_quality(prompt_id, quality_score, store_impl)


evaluation_service = EvaluationService()
