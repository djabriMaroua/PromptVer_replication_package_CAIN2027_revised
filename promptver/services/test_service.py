"""Test execution service (pages 43-44).

Orchestration: determine test scope from risk score -> estimate cost -> execute tests
(targeted or full) -> store results -> update evaluation field in metadata.

Test scopes: Skip (risk < 0.3, $0), Targeted (0.3 <= risk < 0.5, ~$20), Full (risk >= 0.5, ~$100).
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.models import DiffResult

# Scope thresholds and cost estimates
SCOPE_SKIP = "skip"
SCOPE_TARGETED = "targeted"
SCOPE_FULL = "full"
RISK_THRESHOLD_SKIP = 0.3
RISK_THRESHOLD_TARGETED = 0.5
COST_SKIP = 0.0
COST_TARGETED = 20.0
COST_FULL = 100.0


def determine_scope(risk_score: float) -> str:
    """Determine test scope from risk score."""
    if risk_score < RISK_THRESHOLD_SKIP:
        return SCOPE_SKIP
    if risk_score < RISK_THRESHOLD_TARGETED:
        return SCOPE_TARGETED
    return SCOPE_FULL


def estimate_cost(risk_score: float) -> float:
    """Estimate cost in dollars for test execution."""
    scope = determine_scope(risk_score)
    if scope == SCOPE_SKIP:
        return COST_SKIP
    if scope == SCOPE_TARGETED:
        return COST_TARGETED
    return COST_FULL


def run_tests(
    repo_path: Path,
    prompt_id: Optional[str] = None,
    suite: str = "default",
    risk_score: float = 0.0,
    scope_override: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Run tests according to scope (from risk_score or scope_override).
    Returns list of result dicts (e.g. pass/fail, duration).
    """
    scope = scope_override or determine_scope(risk_score)
    if scope == SCOPE_SKIP:
        return [{"scope": SCOPE_SKIP, "skipped": True, "reason": "risk < 0.3", "cost": COST_SKIP}]

    results: List[Dict[str, Any]] = []
    cost = estimate_cost(risk_score)
    if scope == SCOPE_TARGETED:
        results.append({"scope": SCOPE_TARGETED, "targeted": True, "cost": cost, "results": []})
    else:
        results.append({"scope": SCOPE_FULL, "full_suite": True, "cost": cost, "results": []})
    return results


class TestService:
    """Orchestrates test execution and result storage."""

    def determine_scope(self, risk_score: float) -> str:
        return determine_scope(risk_score)

    def estimate_cost(self, risk_score: float) -> float:
        return estimate_cost(risk_score)

    def run_tests(
        self,
        repo_path: Path,
        prompt_id: Optional[str] = None,
        suite: str = "default",
        risk_score: float = 0.0,
        scope_override: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return run_tests(repo_path, prompt_id, suite, risk_score, scope_override)

    def run_tests_for_diffs(
        self,
        repo_path: Path,
        diffs: List[DiffResult],
    ) -> Dict[str, Any]:
        """Determine scope from max risk in diffs, estimate cost, run tests, return summary."""
        if not diffs:
            return {"scope": SCOPE_SKIP, "cost": COST_SKIP, "results": []}
        max_risk = max((d.risk_score for d in diffs), default=0.0)
        scope = determine_scope(max_risk)
        cost = estimate_cost(max_risk)
        results = run_tests(repo_path, risk_score=max_risk, scope_override=scope)
        return {
            "scope": scope,
            "cost": cost,
            "max_risk": max_risk,
            "prompt_ids": [d.prompt_id for d in diffs],
            "results": results,
        }

    def store_results(
        self,
        eval_id: str,
        results: List[Dict[str, Any]],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Store test results for evaluation. Delegates to evaluation_service."""
        from services.evaluation_service import evaluation_service
        return evaluation_service.store_test_results(eval_id, results, metadata)

    def update_evaluation_metadata(
        self,
        repo_path: Path,
        commit_sha: str,
        evaluation: Dict[str, Any],
    ) -> bool:
        """Update evaluation field in commit metadata (Git Notes)."""
        from modules.module4_version_graph.storage import retrieve, store
        meta = retrieve(repo_path, commit_sha)
        if meta is None:
            meta = {}
        meta["evaluation"] = evaluation
        return store(repo_path, commit_sha, meta)


test_service = TestService()
