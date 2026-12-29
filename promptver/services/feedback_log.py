"""Opt-in JSONL logging of human agreement signals for offline RL / evaluation.

Set ``PV_FEEDBACK_LOG`` to a file path to append one JSON object per agreement prompt.
Nothing is written unless that variable is set (explicit opt-in).

Environment:
    PV_FEEDBACK_LOG
        Path to append-only JSON Lines file (created if missing).
    PV_FEEDBACK_MAX_DIAG_CHARS
        Max diagnostic string length per preview (default 8000); longer text is truncated.
    PV_FEEDBACK_VERBOSE
        If truthy, print write errors to stderr (otherwise fail silently).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "pv.feedback.v1"


def _tool_version() -> str:
    try:
        from interfaces.cli.commands.version import __version__

        return str(__version__)
    except Exception:
        return "unknown"


def feedback_log_path() -> Path | None:
    """Return expanded path when ``PV_FEEDBACK_LOG`` is set and non-empty, else ``None``."""
    raw = os.environ.get("PV_FEEDBACK_LOG", "").strip()
    if not raw:
        return None
    return Path(raw).expanduser()


def _max_diag_chars() -> int:
    try:
        return max(0, int(os.environ.get("PV_FEEDBACK_MAX_DIAG_CHARS", "8000")))
    except ValueError:
        return 8000


def _truncate(s: str, max_len: int) -> str:
    if max_len <= 0:
        return ""
    if len(s) <= max_len:
        return s
    return s[: max_len - 3] + "..."


def preview_row_from_commit_preview(p: Any) -> dict[str, Any]:
    from services.commit_service import CommitConfirmationPreview

    if not isinstance(p, CommitConfirmationPreview):
        raise TypeError("expected CommitConfirmationPreview")
    lim = _max_diag_chars()
    return {
        "path": p.path,
        "operators": list(p.operators),
        "label": p.label,
        "version_before": p.version_before,
        "version_after": p.version_after,
        "diagnostic": _truncate((p.diagnostic or "").strip(), lim),
    }


def preview_row_from_diff_preview(p: Any) -> dict[str, Any]:
    from services.versioning_workflow import PromptVersionPreview

    if not isinstance(p, PromptVersionPreview):
        raise TypeError("expected PromptVersionPreview")
    lim = _max_diag_chars()
    row: dict[str, Any] = {
        "path": p.path,
        "prompt_id": p.prompt_id,
        "operators": list(p.operators),
        "version_before": p.version_before,
        "version_after": p.version_after,
    }
    if p.assessment:
        a = p.assessment
        row["label"] = a.label
        row["diagnostic"] = _truncate((a.diagnostic or "").strip(), lim)
        row["eta_mu_label"] = a.eta_mu_label
        row["scores"] = {
            "eta": a.eta_score,
            "mu": a.mu_score,
            "xi": a.xi_score,
            "delta": a.delta_score,
        }
    else:
        fb = p.note_fallback or {}
        row["label"] = str(fb.get("label", ""))
        row["diagnostic"] = _truncate(str(fb.get("diagnostic", "") or "").strip(), lim)
        err = fb.get("error")
        if err:
            row["assessment_error"] = str(err)[:2000]
        row["scores"] = fb.get("scores")
    return row


def append_feedback_record(payload: dict[str, Any]) -> bool:
    """Append one JSON line with schema/ts/tool_version. Returns True if written."""
    path = feedback_log_path()
    if path is None:
        return False
    record = {
        "schema": SCHEMA,
        "ts": datetime.now(timezone.utc).isoformat(),
        "tool_version": _tool_version(),
        **payload,
    }
    line = json.dumps(record, ensure_ascii=False) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
        return True
    except OSError as e:
        if os.environ.get("PV_FEEDBACK_VERBOSE", "").strip().lower() in {"1", "true", "yes", "on"}:
            print(f"[pv] feedback log write failed ({path}): {e}", file=sys.stderr)
        return False


def log_commit_agreement(repo: Path | None, req: Any, agree: bool) -> None:
    """Record ``commit_agree`` event with previews snapshot (no-op if logging disabled)."""
    if feedback_log_path() is None:
        return
    from services.commit_service import CommitConfirmationRequest

    if not isinstance(req, CommitConfirmationRequest):
        raise TypeError("expected CommitConfirmationRequest")
    append_feedback_record(
        {
            "event": "commit_agree",
            "agree": bool(agree),
            "repo": str(repo.resolve()) if repo is not None else None,
            "commit_message": req.commit_message,
            "previews": [preview_row_from_commit_preview(p) for p in req.previews],
        }
    )


def log_diff_agreement(repo: Path, ref: str, previews: list[Any], agree: bool) -> None:
    """Record ``diff_agree`` event after layer-3 preview (no-op if logging disabled)."""
    if feedback_log_path() is None:
        return
    append_feedback_record(
        {
            "event": "diff_agree",
            "agree": bool(agree),
            "repo": str(repo.resolve()),
            "ref": ref,
            "previews": [preview_row_from_diff_preview(p) for p in previews],
        }
    )
