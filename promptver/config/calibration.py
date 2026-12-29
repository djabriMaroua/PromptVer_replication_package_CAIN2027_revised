"""Optional empirical calibration (η operator scores, δ dimension scores) from JSON.

When ``PROMPT_VERSIONING_LEGACY_CALIBRATION`` is set to a truthy value, loaders return
``None`` and callers keep research-spec tables / static dimension scores (used in unit tests).

Pipeline config (see ``VersioningPipelineConfig``): ``VERSIONING_DECISION_MODE``,
``PROMPT_VERSIONING_RUN_XI_CHECKS``, ``PROMPT_VERSIONING_ENABLE_XI_SAFETY_FLOOR``,
``PROMPT_VERSIONING_INCLUDE_MU_IN_LABEL``, ``PROMPT_VERSIONING_STRUCTURED_LABELER_MODEL``.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_CONFIG_DIR = Path(__file__).resolve().parent
_DEFAULT_FILE = _CONFIG_DIR / "empirical_calibration.json"


def _calibration_path() -> Path:
    override = (os.environ.get("PROMPT_VERSIONING_CALIBRATION_PATH") or "").strip()
    if override:
        return Path(override)
    return _DEFAULT_FILE


def use_legacy_calibration() -> bool:
    return os.environ.get("PROMPT_VERSIONING_LEGACY_CALIBRATION", "").lower() in (
        "1",
        "true",
        "yes",
    )


def load_empirical_calibration() -> dict[str, Any] | None:
    path = _calibration_path()
    if not path.is_file():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _norm_op(code: str) -> str:
    c = (code or "").strip().upper()
    m = re.match(r"^E(\d+)$", c)
    if m:
        return f"E{int(m.group(1))}"
    return c


def empirical_eta_score(operator_code: str) -> int | None:
    """Return 0|1|2 from calibration file, or ``None`` to use legacy η tables."""
    if use_legacy_calibration():
        return None
    cal = load_empirical_calibration()
    if not cal:
        return None
    table = cal.get("eta_operator_score")
    if not isinstance(table, dict):
        return None
    key = _norm_op(operator_code)
    v = table.get(key)
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        s = int(v)
        if 0 <= s <= 2:
            return s
    return None


def load_dimension_delta_scores() -> dict[str, int] | None:
    """Lowercase dimension -> score 0|1|2, or ``None`` to use code defaults."""
    if use_legacy_calibration():
        return None
    cal = load_empirical_calibration()
    if not cal:
        return None
    raw = cal.get("dimension_delta_score")
    if not isinstance(raw, dict):
        return None
    out: dict[str, int] = {}
    for k, v in raw.items():
        dim = str(k).lower().strip()
        if isinstance(v, (int, float)):
            s = int(v)
            if 0 <= s <= 2:
                out[dim] = s
    return out or None


def include_mu_in_final_label() -> bool:
    """When true, μ participates in ``max(η, μ, ξ, δ)``. Default false (edit-only / fixed-model)."""

    return os.environ.get("PROMPT_VERSIONING_INCLUDE_MU_IN_LABEL", "").lower() in (
        "1",
        "true",
        "yes",
    )


_VALID_DECISION_MODES = frozenset({"structured_context", "llm_primary_xi_guard", "legacy_max"})


@dataclass(frozen=True)
class VersioningPipelineConfig:
    """Env-driven settings for ``run_versioning_assessment`` (single snapshot per call)."""

    decision_mode: str
    run_xi_checks: bool
    enable_xi_safety_floor: bool
    include_mu_in_label: bool
    structured_labeler_model: str

    @classmethod
    def from_env(cls) -> VersioningPipelineConfig:
        raw_mode = (os.environ.get("VERSIONING_DECISION_MODE") or "structured_context").strip().lower()
        if raw_mode not in _VALID_DECISION_MODES:
            raw_mode = "structured_context"
        run_xi_raw = (os.environ.get("PROMPT_VERSIONING_RUN_XI_CHECKS") or "").strip().lower()
        run_xi = run_xi_raw not in ("0", "false", "no")
        safety = os.environ.get("PROMPT_VERSIONING_ENABLE_XI_SAFETY_FLOOR", "").lower() in (
            "1",
            "true",
            "yes",
        )
        mu_in = include_mu_in_final_label()
        model = (os.environ.get("PROMPT_VERSIONING_STRUCTURED_LABELER_MODEL") or "").strip()
        if not model:
            model = (os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()
        return cls(
            decision_mode=raw_mode,
            run_xi_checks=run_xi,
            enable_xi_safety_floor=safety,
            include_mu_in_label=mu_in,
            structured_labeler_model=model,
        )


def load_versioning_pipeline_config() -> VersioningPipelineConfig:
    return VersioningPipelineConfig.from_env()


def run_xi_checks_enabled() -> bool:
    """When false (env ``PROMPT_VERSIONING_RUN_XI_CHECKS``), structured_context mode skips deterministic ξ."""

    return load_versioning_pipeline_config().run_xi_checks


def enable_xi_safety_floor() -> bool:
    """When true, new ξ block violations with ``xi_floor >= 2`` force MAJOR in structured_context mode."""

    return load_versioning_pipeline_config().enable_xi_safety_floor


def versioning_decision_mode() -> str:
    """``structured_context`` (default), ``llm_primary_xi_guard``, or ``legacy_max``."""

    return load_versioning_pipeline_config().decision_mode


def check_meta_xi_overrides() -> dict[str, dict[str, Any]] | None:
    """Optional ``check_id -> {xi_floor: int, ...}`` merged into ``CHECK_META``."""
    if use_legacy_calibration():
        return None
    cal = load_empirical_calibration()
    if not cal:
        return None
    raw = cal.get("xi_check_meta_override")
    if not isinstance(raw, dict):
        return None
    out: dict[str, dict[str, Any]] = {}
    for cid, meta in raw.items():
        if isinstance(meta, dict) and isinstance(cid, str):
            out[cid.strip().upper()] = dict(meta)
    return out or None
