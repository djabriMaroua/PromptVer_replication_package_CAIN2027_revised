"""Shared versioning preview: semver from prompt YAML, bump by label, assessment orchestration."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from core.models import PromptDocument
from modules.module3_semantic_engine.semver_label import model_snapshot_info_from_prompt
from modules.module3_semantic_engine.versioning_pipeline import (
    VersioningAssessment,
    run_versioning_assessment,
)


def _load_prompt_tool_dotenv() -> None:
    """Load ``prompt-versioning-tool/.env`` so Azure vars are set without manual ``export``."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)


def _azure_client_for_versioning():
    """Return Azure OpenAI client. Loads sibling ``.env`` then requires valid configuration."""
    _load_prompt_tool_dotenv()
    try:
        from modules.module3_semantic_engine.azure_decompose import get_azure_openai_client

        return get_azure_openai_client()
    except Exception as e:
        raise RuntimeError(
            "Prompt versioning requires Azure OpenAI: set AZURE_OPENAI_API_KEY (and optionally "
            "AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT) in the environment or in "
            f"prompt-versioning-tool/.env. Underlying error: {e}"
        ) from e


def get_semver_from_doc(doc: PromptDocument | None) -> str:
    """Read prompt semantic version from metadata.metrics or default."""
    if doc is None:
        return "0.1.0"
    meta = doc.metadata if isinstance(doc.metadata, dict) else {}
    for key in ("version", "prompt_version", "semver"):
        v = meta.get(key)
        if isinstance(v, str) and _SEMVER_RE.match(v.strip()):
            return v.strip()
    m = doc.metrics if isinstance(doc.metrics, dict) else {}
    v = m.get("version")
    if isinstance(v, str) and _SEMVER_RE.match(v.strip()):
        return v.strip()
    return "0.1.0"


_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+")


def bump_semver(current: str, label: str) -> str:
    """Bump MAJOR.MINOR.PATCH based on label major|minor|patch."""
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)", (current or "0.1.0").strip())
    if not m:
        return "0.1.0"
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    lab = (label or "patch").lower()
    if lab == "major":
        return f"{major + 1}.0.0"
    if lab == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def label_display(label: str) -> str:
    return (label or "patch").upper()


def score_to_label_name(score: int | None) -> str:
    if score is None:
        return "—"
    return {0: "PATCH", 1: "MINOR", 2: "MAJOR"}.get(int(score), "—")


@dataclass
class PromptVersionPreview:
    """One prompt file: diff + full versioning assessment + semver preview."""

    path: str
    prompt_id: str
    operators: list[str]
    assessment: Optional[VersioningAssessment]
    note_fallback: Optional[dict[str, Any]]  # when assessment raised
    version_before: str
    version_after: str  # bump_semver(version_before, assessment.label)


def assessment_to_note_dict(va: VersioningAssessment, run_llm: bool) -> dict[str, Any]:
    """Serialize VersioningAssessment for Git notes (same shape as commit_service)."""
    return {
        "label": va.label,
        "tier": (va.breakdown or {}).get("tier"),
        "diagnostic": va.diagnostic,
        "eta_mu_label": va.eta_mu_label,
        "label_breakdown": {
            "eta": score_to_label_name(va.eta_score).lower(),
            "mu": score_to_label_name(va.mu_score).lower(),
            "xi": score_to_label_name(va.xi_score).lower(),
            "delta": score_to_label_name(va.delta_score).lower(),
        },
        "scores": {
            "eta": va.eta_score,
            "mu": va.mu_score,
            "xi": va.xi_score,
            "delta": va.delta_score,
        },
        "direct_label": va.direct_label,
        "direct_reasoning": va.direct_reasoning,
        "direct_confidence": va.direct_confidence,
        "structural_prior": va.structural_prior,
        "contract_delta_advisory": va.contract_delta_advisory,
        "final_decision_mode": va.final_decision_mode,
        "final_label_source": va.final_label_source,
        "operators": [],  # filled by caller
        "violations": [
            {
                "check_id": v.check_id,
                "severity": v.severity,
                "message": v.message,
                "xi_floor": v.xi_floor,
            }
            for v in va.violations
        ],
        "breakdown": va.breakdown,
        "delta_dimension": (va.delta_raw or {}).get("dimension"),
        "delta_reasoning": (va.delta_raw or {}).get("reasoning"),
        "delta_detail": {
            "dimension": (va.delta_raw or {}).get("dimension"),
            "reasoning": (va.delta_raw or {}).get("reasoning"),
        },
        "structured_label": va.structured_label,
        "structured_dimension": va.structured_dimension,
        "structured_reasoning": va.structured_reasoning,
        "structured_confidence": va.structured_confidence,
        "structured_step_triggered": va.structured_step_triggered or "default",
        "structured_constraint_type": va.structured_constraint_type or "none",
        "structured_violations": list(va.structured_violations),
        "eta_audit": dict(va.eta_audit),
        "mu_audit": dict(va.mu_audit),
        "xi_audit": dict(va.xi_audit),
        "delta_audit": va.delta_audit,
        "direct_audit": va.direct_audit,
        "llm": run_llm,
    }


def run_assessment_for_pair(
    old_doc: PromptDocument | None,
    new_doc: PromptDocument | None,
    operator_codes: list[str],
    *,
    edit_description: str | None = None,
    source_path: str | None = None,
) -> tuple[Optional[VersioningAssessment], Optional[dict[str, Any]]]:
    """Run full pipeline; return (VersioningAssessment, None) or (None, error_payload)."""
    client = _azure_client_for_versioning()
    try:
        va = run_versioning_assessment(
            old_doc,
            new_doc,
            operator_codes,
            edit_description=edit_description,
            client=client,
            run_delta=True,
            run_diagnostic_llm=True,
            source_path=source_path,
        )
        return va, None
    except RuntimeError:
        raise
    except Exception as ex:
        from config.calibration import load_versioning_pipeline_config
        from modules.module3_semantic_engine.semver_label import compute_label_for_prompts

        label, br = compute_label_for_prompts(old_doc, new_doc, operator_codes)
        cfg = load_versioning_pipeline_config()
        _fl_src = "legacy_max_fallback" if cfg.decision_mode == "structured_context" else "legacy_max"
        _ei = int(br.get("operator_impact") or 0)
        _mi = int(br.get("model_impact") or 0)
        fallback = {
            "label": label,
            "diagnostic": "",
            "eta_mu_label": label,
            "direct_label": None,
            "direct_reasoning": None,
            "direct_confidence": None,
            "structural_prior": br.get("operator_impact"),
            "contract_delta_advisory": None,
            "final_decision_mode": cfg.decision_mode,
            "final_label_source": _fl_src,
            "structured_label": None,
            "structured_dimension": None,
            "structured_reasoning": None,
            "structured_confidence": None,
            "structured_step_triggered": "default",
            "structured_constraint_type": "none",
            "structured_violations": [],
            "eta_audit": {
                "label": score_to_label_name(_ei).lower(),
                "score": _ei,
                "operator_breakdown": {},
            },
            "mu_audit": {"label": score_to_label_name(_mi).lower(), "score": _mi},
            "xi_audit": {
                "label": "patch",
                "score": 0,
                "new_violations": [],
                "all_violations": [],
            },
            "delta_audit": None,
            "direct_audit": None,
            "scores": {
                "eta": br.get("operator_impact"),
                "mu": br.get("model_impact"),
                "xi": None,
                "delta": None,
            },
            "operators": list(operator_codes),
            "violations": [],
            "breakdown": br,
            "error": str(ex),
            "llm": False,
        }
        return None, fallback


def note_dict_with_operators(note: dict[str, Any], operators: list[str]) -> dict[str, Any]:
    out = {**note}
    out["operators"] = list(operators)
    return out


def build_previews_for_repo(repo_path: Path, ref: str = "HEAD") -> list[PromptVersionPreview]:
    """Working tree vs ref: one preview per prompt file (same inputs as commit)."""
    from services.diff_service import diff_service

    entries = diff_service.get_prompt_diff_entries(repo_path, ref)
    out: list[PromptVersionPreview] = []
    for e in entries:
        d = e.diff_result
        cc = (d.details or {}).get("component_changes") or {}
        changed = cc.get("changed_component_names") or []
        if not changed and not d.operators:
            continue
        va, err = run_assessment_for_pair(
            e.old_doc,
            e.new_doc,
            d.operators,
            source_path=e.path.replace("\\", "/"),
        )
        vb = get_semver_from_doc(e.old_doc)
        if va:
            va_label = va.label
            note_fb = None
        else:
            va_label = (err or {}).get("label", "patch")
            note_fb = err
        va_after = bump_semver(vb, va_label)
        out.append(
            PromptVersionPreview(
                path=e.path,
                prompt_id=d.prompt_id or "",
                operators=d.operators,
                assessment=va,
                note_fallback=note_fb,
                version_before=vb,
                version_after=va_after,
            )
        )
    return out


def format_preview_panel_text(p: PromptVersionPreview) -> str:
    """Plain-text block for Rich (workflow 1)."""
    lines: list[str] = []
    lines.append("[bold]pv diff — Prompt Version Preview[/bold]")
    lines.append("")
    ops = ", ".join(p.operators) or "—"
    lines.append(f"  File: [cyan]{p.path}[/cyan]")
    lines.append(f"  Operators: {ops}")
    lines.append("")

    if p.assessment:
        a = p.assessment
        eta = score_to_label_name(a.eta_score)
        mu = score_to_label_name(a.mu_score)
        xi = score_to_label_name(a.xi_score)
        dl = score_to_label_name(a.delta_score)
        lines.append("  [bold]Label breakdown[/bold]")
        lines.append(f"    η (operator + μ):  {a.eta_mu_label.upper()}  (table)")
        lines.append(f"    μ (model Δ):       {mu}")
        lines.append(f"    ξ (checks):        {xi}")
        lines.append(f"    δ (contract):      {dl}" + (f"  (dimension: {a.delta_raw.get('dimension', '—')})" if a.delta_raw else ""))
        lines.append("")
        esc = ""
        if a.label != a.eta_mu_label:
            esc = f"  [yellow]↑ escalated vs η-only[/yellow]" if a.delta_score > a.eta_score else ""
        lines.append(f"  [bold]▶ Label:[/bold]       [bold]{label_display(a.label)}[/bold]  {esc}")
        lines.append("")
        if a.diagnostic:
            lines.append("  [bold]Diagnostic[/bold]")
            lines.append(f"  {a.diagnostic}")
        lines.append("")
        lines.append(f"  Version preview: [green]{p.version_before}[/green] → [green]{p.version_after}[/green] (if committed as-is)")
    else:
        fb = p.note_fallback or {}
        lines.append(f"  [red]Assessment incomplete:[/red] {fb.get('error', 'unknown')}")
        lines.append(f"  Partial label: {label_display(str(fb.get('label', '?')))}")
        lines.append(f"  Version preview: {p.version_before} → {p.version_after}")
    return "\n".join(lines)
