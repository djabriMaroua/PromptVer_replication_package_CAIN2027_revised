"""Alerts and notifications service.

Channels: CLI output, web dashboard, email, Slack, webhooks.
Events: high risk commit, regression in tests, merge conflict requires resolution, evaluation completed.
"""

from typing import Any, Dict, List, Optional

# Event types
EVENT_HIGH_RISK_COMMIT = "high_risk_commit"
EVENT_REGRESSION_DETECTED = "regression_detected"
EVENT_MERGE_CONFLICT = "merge_conflict"
EVENT_EVALUATION_COMPLETED = "evaluation_completed"

# Channel identifiers
CHANNEL_CLI = "cli"
CHANNEL_WEB = "web"
CHANNEL_EMAIL = "email"
CHANNEL_SLACK = "slack"
CHANNEL_WEBHOOK = "webhook"

# Optional: list of registered handlers per channel (callables)
_handlers: Dict[str, List[Any]] = {
    CHANNEL_CLI: [],
    CHANNEL_WEB: [],
    CHANNEL_EMAIL: [],
    CHANNEL_SLACK: [],
    CHANNEL_WEBHOOK: [],
}


def notify_high_risk(recipients: List[str], message: str, context: Optional[Dict[str, Any]] = None) -> None:
    """Send high-risk commit alert."""
    payload = {
        "event": EVENT_HIGH_RISK_COMMIT,
        "message": message,
        "recipients": recipients,
        "context": context or {},
    }
    _dispatch(payload, channels=[CHANNEL_CLI, CHANNEL_EMAIL, CHANNEL_WEB])


def notify_regression(
    recipients: List[str],
    message: str,
    prompt_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Notify that regression was detected in tests."""
    payload = {
        "event": EVENT_REGRESSION_DETECTED,
        "message": message,
        "recipients": recipients,
        "prompt_id": prompt_id,
        "details": details or {},
    }
    _dispatch(payload)


def notify_merge_conflict(
    recipients: List[str],
    message: str,
    conflict_paths: Optional[List[str]] = None,
) -> None:
    """Notify that merge conflict requires resolution."""
    payload = {
        "event": EVENT_MERGE_CONFLICT,
        "message": message,
        "recipients": recipients,
        "conflict_paths": conflict_paths or [],
    }
    _dispatch(payload)


def notify_evaluation_completed(
    recipients: List[str],
    eval_id: str,
    message: str,
    metrics: Optional[Dict[str, Any]] = None,
) -> None:
    """Notify that evaluation completed."""
    payload = {
        "event": EVENT_EVALUATION_COMPLETED,
        "message": message,
        "recipients": recipients,
        "eval_id": eval_id,
        "metrics": metrics or {},
    }
    _dispatch(payload)


def suggest_tests(recipients: List[str], prompt_ids: List[str], message: Optional[str] = None) -> None:
    """Suggest running tests for given prompts."""
    msg = message or f"Consider running tests for: {', '.join(prompt_ids)}"
    payload = {
        "event": "suggest_tests",
        "message": msg,
        "recipients": recipients,
        "prompt_ids": prompt_ids,
    }
    _dispatch(payload, channels=[CHANNEL_CLI, CHANNEL_WEB])


def _dispatch(payload: Dict[str, Any], channels: Optional[List[str]] = None) -> None:
    """Invoke registered handlers for the given channels."""
    chs = channels or list(_handlers.keys())
    for ch in chs:
        for h in _handlers.get(ch, []):
            try:
                h(payload)
            except Exception:
                pass


def register_handler(channel: str, handler: Any) -> None:
    """Register a handler (callable) for a channel."""
    _handlers.setdefault(channel, []).append(handler)


def cli_output(message: str, level: str = "info") -> None:
    """Emit notification to CLI (e.g. rich console)."""
    payload = {"event": "cli", "message": message, "level": level}
    _dispatch(payload, channels=[CHANNEL_CLI])


class NotificationService:
    """Orchestrates alerts and notifications across channels."""

    def notify_high_risk(self, recipients: List[str], message: str, context: Optional[Dict[str, Any]] = None) -> None:
        notify_high_risk(recipients, message, context)

    def notify_regression(
        self,
        recipients: List[str],
        message: str,
        prompt_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        notify_regression(recipients, message, prompt_id, details)

    def notify_merge_conflict(
        self,
        recipients: List[str],
        message: str,
        conflict_paths: Optional[List[str]] = None,
    ) -> None:
        notify_merge_conflict(recipients, message, conflict_paths)

    def notify_evaluation_completed(
        self,
        recipients: List[str],
        eval_id: str,
        message: str,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> None:
        notify_evaluation_completed(recipients, eval_id, message, metrics)

    def suggest_tests(self, recipients: List[str], prompt_ids: List[str], message: Optional[str] = None) -> None:
        suggest_tests(recipients, prompt_ids, message)

    def register_handler(self, channel: str, handler: Any) -> None:
        register_handler(channel, handler)


notification_service = NotificationService()
