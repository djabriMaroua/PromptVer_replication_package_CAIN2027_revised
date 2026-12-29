"""Dashboard API: repository overview, risk distribution, recent commits, pending evaluations, cost savings."""

import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Query

from config.settings import web_default_repo_path

router = APIRouter()


def _get_repo_path(repo: Optional[str] = None) -> Optional[Path]:
    if repo:
        p = Path(repo).resolve()
        if (p / ".git").exists():
            return p
    env_repo = web_default_repo_path()
    if env_repo is not None:
        return env_repo
    cwd = Path(os.getcwd()).resolve()
    return cwd if (cwd / ".git").exists() else None


@router.get("/dashboard")
def dashboard(repo: Optional[str] = Query(None, description="Repository path")) -> dict:
    """Dashboard overview: status, stats, and quick links."""
    path = _get_repo_path(repo)
    if not path:
        return {"status": "ok", "message": "Dashboard API", "repo": None, "ui": "/"}
    return {
        "status": "ok",
        "message": "Dashboard API",
        "repo": str(path),
        "ui": "/",
        "endpoints": {
            "stats": "/api/dashboard/stats",
            "risk": "/api/dashboard/risk",
            "commits": "/api/dashboard/commits",
            "evaluations": "/api/dashboard/evaluations",
            "cost": "/api/dashboard/cost",
        },
    }


@router.get("/dashboard/stats")
def dashboard_stats(repo: Optional[str] = Query(None)) -> dict:
    """Repository overview statistics: prompt count, node count, etc."""
    path = _get_repo_path(repo)
    if not path:
        return {"prompt_count": 0, "node_count": 0, "edge_count": 0}
    try:
        from modules.module4_version_graph.storage import sync
        from modules.module4_version_graph.builders import graph_statistics
        graph = sync(path)
        stats = graph_statistics(graph)
        return stats
    except Exception:
        return {"prompt_count": 0, "node_count": 0, "edge_count": 0}


@router.get("/dashboard/risk")
def dashboard_risk(repo: Optional[str] = Query(None)) -> dict:
    """Risk distribution: current uncommitted risk and level."""
    path = _get_repo_path(repo)
    if not path:
        return {"score": 0.0, "level": "low", "by_file": {}}
    try:
        from services.diff_service import diff_service
        from services.risk_service import risk_service
        diffs = diff_service.get_diffs(path, "HEAD")
        result = risk_service.compute(diffs)
        return result
    except Exception:
        return {"score": 0.0, "level": "low", "by_file": {}}


@router.get("/dashboard/commits")
def dashboard_commits(
    repo: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
) -> dict:
    """Recent commits timeline (from version graph)."""
    path = _get_repo_path(repo)
    if not path:
        return {"commits": []}
    try:
        from modules.module4_version_graph.storage import sync
        graph = sync(path)
        nodes = graph.nodes[:limit]
        return {
            "commits": [
                {"commit_sha": n.commit_sha, "prompt_id": n.prompt_id, "metadata": n.metadata}
                for n in nodes
            ],
        }
    except Exception:
        return {"commits": []}


@router.get("/dashboard/evaluations")
def dashboard_evaluations(
    status: Optional[str] = Query("pending", description="pending | completed"),
) -> dict:
    """Pending (or completed) evaluations list."""
    try:
        from services.evaluation_service import list_evaluations
        evals = list_evaluations(status=status)
        return {"evaluations": evals}
    except Exception:
        return {"evaluations": []}


@router.get("/dashboard/cost")
def dashboard_cost(repo: Optional[str] = Query(None)) -> dict:
    """Cost savings tracker: estimated test cost for current changes."""
    path = _get_repo_path(repo)
    if not path:
        return {"scope": "skip", "cost": 0.0, "savings": 0.0}
    try:
        from services.diff_service import diff_service
        from services.test_service import test_service
        diffs = diff_service.get_diffs(path, "HEAD")
        summary = test_service.run_tests_for_diffs(path, diffs)
        cost = summary.get("cost", 0.0)
        full_cost = 100.0
        savings = full_cost - cost if cost < full_cost else 0.0
        return {
            "scope": summary.get("scope", "skip"),
            "cost": cost,
            "full_cost": full_cost,
            "savings": savings,
        }
    except Exception:
        return {"scope": "skip", "cost": 0.0, "savings": 0.0}
