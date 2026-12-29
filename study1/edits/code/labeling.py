"""Framework label aggregation: final = max(η, ξ, δ) with binary δ semantics (Table 6)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from edits.xi_sensitivity import max_xi_effective_for_tier
from pipeline.schema import Label


def eta_token_to_label(token: str) -> Label:
    """Map η lookup tokens Pat/Min/Maj to Label."""
    return {"Pat": Label.Pat, "Min": Label.Min, "Maj": Label.Maj}[token]


def xi_floor_to_label(max_xi: int) -> Label:
    """Map max fired check ξ value (0/1/2) to escalation label."""
    if max_xi >= 2:
        return Label.Maj
    if max_xi == 1:
        return Label.Min
    return Label.Pat


def delta_to_label(dimension: str, severity: int) -> Label:
    """
    Binary δ semantics: dimension 'None' or severity 0 → Pat.
    Task/Scope/Audience/OutputLanguage: severities {0, 2} only → Pat or Maj.
    Tone/OutputStructure: severities {0, 1} → Pat or Min.
    """
    if dimension == "None" or severity == 0:
        return Label.Pat
    if dimension in ("Task", "Scope", "Audience", "OutputLanguage"):
        if severity == 2:
            return Label.Maj
        if severity != 0:
            raise ValueError(f"Invalid δ severity {severity} for dimension {dimension!r} (expect 0 or 2)")
        return Label.Pat
    if dimension in ("Tone", "OutputStructure"):
        if severity == 1:
            return Label.Min
        if severity != 0:
            raise ValueError(f"Invalid δ severity {severity} for dimension {dimension!r} (expect 0 or 1)")
        return Label.Pat
    raise ValueError(f"Unknown δ dimension: {dimension!r}")


def label_to_token(L: Label) -> str:
    return {Label.Pat: "Pat", Label.Min: "Min", Label.Maj: "Maj"}[L]


def compute_expected_final_label(
    expected_eta: dict[str, str],
    xi_fired_checks: tuple[str, ...],
    expected_delta: tuple[str, int],
) -> dict[str, str]:
    """final[τ] = max(η(τ), ξ_eff(τ), δ) on {Pat, Min, Maj}; ξ_eff is tier-aware (see xi_sensitivity)."""
    out: dict[str, str] = {}
    delta_l = delta_to_label(expected_delta[0], expected_delta[1])
    for tier in ("large", "mid", "small"):
        eta_l = eta_token_to_label(expected_eta[tier])
        xi_l = xi_floor_to_label(max_xi_effective_for_tier(xi_fired_checks, tier))
        final = Label(max(int(eta_l), int(xi_l), int(delta_l)))
        out[tier] = label_to_token(final)
    return out


def validate_delta_binary(dimension: str, severity: int) -> None:
    """Assert Table 6 binary δ convention."""
    if dimension == "None":
        if severity != 0:
            raise ValueError("δ dimension None requires severity 0")
        return
    if severity == 0:
        return
    if dimension in ("Task", "Scope", "Audience", "OutputLanguage"):
        if severity != 2:
            raise ValueError(f"{dimension} δ must be severity 0 or 2, got {severity}")
    elif dimension in ("Tone", "OutputStructure"):
        if severity != 1:
            raise ValueError(f"{dimension} δ must be severity 0 or 1, got {severity}")
    else:
        raise ValueError(f"Unknown δ dimension {dimension!r}")


def attach_final_labels(edit: Any) -> Any:
    """Fill expected_final_label using max(η, ξ_eff(τ), δ) and consistency_warning from fired checks."""
    validate_delta_binary(edit.expected_delta[0], edit.expected_delta[1])
    fired = getattr(edit, "xi_fired_checks", ())
    return replace(
        edit,
        expected_final_label=compute_expected_final_label(
            edit.expected_eta, fired, edit.expected_delta
        ),
        consistency_warning=bool(fired),
    )
