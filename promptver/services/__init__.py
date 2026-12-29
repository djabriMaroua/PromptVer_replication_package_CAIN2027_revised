"""Business logic orchestration (services layer).

Services that need the semantic engine are left unset when that package is absent.
`pv promptver check` does not use it.
"""

import importlib

_GROUPS = {
    "services.commit_service": (
        "commit_service",
        "commit_workflow_with_analysis",
        "CommitOutcome",
    ),
    "services.diff_service": ("diff_service", "PromptDiffEntry"),
    "services.risk_service": ("risk_service", "risk_service_compute"),
    "services.test_service": ("test_service", "run_tests", "determine_scope", "estimate_cost"),
    "services.merge_service": ("merge_service", "get_merge_recommendation"),
    "services.evaluation_service": (
        "evaluation_service",
        "list_evaluations",
        "get_evaluation",
        "store_test_results",
        "compute_performance_metrics",
    ),
    "services.notification_service": (
        "notification_service",
        "notify_high_risk",
        "notify_regression",
        "notify_merge_conflict",
        "notify_evaluation_completed",
        "suggest_tests",
    ),
}


def _load(module_name, names):
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        for name in names:
            globals()[name] = None
        return
    for name in names:
        globals()[name] = getattr(module, name)


for _module_name, _names in _GROUPS.items():
    _load(_module_name, _names)

__all__ = [name for names in _GROUPS.values() for name in names]
