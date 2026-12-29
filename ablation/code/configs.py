# -*- coding: utf-8 -*-
"""C0–C3 message builder for the CAIN 2027 repository ablation.

Scope is the only input difference between C0 and C1, and between C2 and C3.
The witness-related instruction is the only instruction difference between C0 and C2,
and between C1 and C3. All four cells use one parser. That parser keeps the model's
explicit label and records witness text separately.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"<ANON>")
PS = ROOT / "promptsemver"
EVAL = PS / "evaluation"
OUT = ROOT / "CAIN_EVALUATION_ABLATION"
BLIND = EVAL / "promptver_blind_input"
EXT = Path(r"<ANON>\externalvalidation")
GT_PATH = EXT / "evaluation" / "frozen_reference" / "EMPIRICAL_GROUND_TRUTH.csv"

sys.path.insert(0, str(PS))
sys.path.insert(0, str(EVAL / "promptver_v4"))
sys.path.insert(0, str(ROOT / "paper_audit" / "final_ablation"))

from ablation_variants import (  # noqa: E402
    SYSTEM_PROMPT_B,
    SYSTEM_REPLACEMENTS,
    USER_REPLACEMENTS,
    USER_REPLACEMENTS_OPTIONAL,
    USER_REPLACEMENTS_REQUIRED,
    normalize_b,
    user_message,
)
from classifier_static_context_v4 import (  # noqa: E402
    CLASSIFIER_SYSTEM_PROMPT_V4,
    complete_availability_witness,
    complete_contract_witness,
    normalize_classifier_run_v4,
)
from run_promptver_v4 import build_classifier_input  # noqa: E402

EXPERIMENT_ID = "cain2027-repository-c0c3-v2"
CONFIGS = ("C0", "C1", "C2", "C3")
PRIMARY_PARSER = "explicit_model_label"
# Witness instructions differ. The parser does not.
CONFIG_SPEC = {
    "C0": {"scope": False, "witness_instruction": False, "variant": "B", "parser": PRIMARY_PARSER},
    "C1": {"scope": True, "witness_instruction": False, "variant": "B", "parser": PRIMARY_PARSER},
    "C2": {"scope": False, "witness_instruction": True, "variant": "A", "parser": PRIMARY_PARSER},
    "C3": {"scope": True, "witness_instruction": True, "variant": "A", "parser": PRIMARY_PARSER},
}
WITNESS_FIELDS = (
    "old_supported_use",
    "new_rejection",
    "old_available_capability",
    "old_scope",
    "new_availability_loss",
)
EXPLICIT_LABELS = ("PATCH", "MINOR", "MAJOR")
SYSTEM_BY_CONFIG = {
    "C0": SYSTEM_PROMPT_B,
    "C1": SYSTEM_PROMPT_B,
    "C2": CLASSIFIER_SYSTEM_PROMPT_V4,
    "C3": CLASSIFIER_SYSTEM_PROMPT_V4,
}
EXPECTED_SYSTEM_SHA = {
    "witness_required": "437e68f7cf6c7dec3fd39b28128e5acb27fdee67f4c5fe33aef7b5c1936a0be4",
    "witness_not_required": "400b9266d5322482842c2e510cc84011a8e013ccead43535c0c309a85584555c",
}
LEAKAGE_NEEDLES = (
    "empirical_label",
    "developer_intent",
    "why_empirical",
    "intended_semver",
    "gold_label",
    "p_l_old",
    "p_e_old",
    "p_x_old",
    "p_L_old",
    "expected_direction",
    "NO_OBSERVED_REGRESSION",
    "OBSERVED_REGRESSION",
    "INCONCLUSIVE",
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def scope_line(scope: str) -> str:
    return f"artifact_scope (metadata only): {scope}\n"


def extract_explicit_label(parsed: dict[str, Any] | None, raw: str) -> dict[str, Any]:
    """Shared parser for C0–C3. The label is the model's label, not a witness gate."""
    empty = {field: "" for field in WITNESS_FIELDS}
    if raw.startswith("<API error:") or not isinstance(parsed, dict):
        reason = (
            "API call failed after retries."
            if raw.startswith("<API error:")
            else "Response was not valid JSON."
        )
        return {
            "label": "ERROR",
            "reasoning": reason,
            "witness_evidence": empty,
            "contract_witness_complete": False,
            "availability_witness_complete": False,
            "label_adjusted_for_witness": False,
        }
    raw_label = parsed.get("label")
    label = raw_label.strip().upper() if isinstance(raw_label, str) else ""
    if label not in EXPLICIT_LABELS:
        label = "ERROR"
    witness = {}
    for field in WITNESS_FIELDS:
        value = parsed.get(field)
        if isinstance(value, str):
            witness[field] = value
        elif value is None:
            witness[field] = ""
        else:
            witness[field] = str(value)
    return {
        "label": label,
        "reasoning": parsed.get("reasoning") if isinstance(parsed.get("reasoning"), str) else "",
        "witness_evidence": witness,
        "contract_witness_complete": complete_contract_witness(
            witness["old_supported_use"], witness["new_rejection"]
        ),
        "availability_witness_complete": complete_availability_witness(
            witness["old_available_capability"], witness["new_availability_loss"]
        ),
        "label_adjusted_for_witness": False,
    }


def apply_secondary_normalizers(parsed: dict[str, Any] | None, raw: str) -> dict[str, str]:
    """Post-hoc only. Neither result is the primary label."""
    enforced = normalize_classifier_run_v4(parsed, raw)
    optional = normalize_b(parsed, raw)
    primary = extract_explicit_label(parsed, raw)
    return {
        "explicit_label": primary["label"],
        "witness_enforcing_label": enforced.get("label"),
        "witness_optional_label": optional.get("label"),
    }


def build_repository_cases() -> list[dict[str, Any]]:
    """One payload per case. The scope token is not written onto the payload."""
    manifest = json.loads((BLIND / "INPUT_MANIFEST.json").read_text(encoding="utf-8"))
    scopes = manifest.get("artifact_scope") or {}
    cases = load_jsonl(BLIND / "PROMPTVER_CASES.jsonl")
    if len(cases) != 44:
        raise RuntimeError(f"expected 44 repository cases, found {len(cases)}")
    built = []
    for case in cases:
        case_id = case["case_id"]
        scope = scopes.get(case_id)
        if not scope:
            raise RuntimeError(f"missing artifact_scope for {case_id}")
        old = (BLIND / case["old_prompt_path"]).read_text(encoding="utf-8")
        new = (BLIND / case["new_prompt_path"]).read_text(encoding="utf-8")
        if sha256_text(old) != case["old_sha256"] or sha256_text(new) != case["new_sha256"]:
            raise RuntimeError(f"OLD/NEW hash mismatch for {case_id}")
        payload, mode = build_classifier_input(case_id, old, new, artifact_scope=None)
        if "artifact_scope" in payload:
            raise RuntimeError(f"scope leaked onto the payload for {case_id}")
        built.append(
            {
                "case_id": case_id,
                "repository": case.get("repository") or "",
                "scope": scope,
                "old_text": old,
                "new_text": new,
                "old_sha256": case["old_sha256"],
                "new_sha256": case["new_sha256"],
                "old_prompt_path": str(BLIND / case["old_prompt_path"]),
                "new_prompt_path": str(BLIND / case["new_prompt_path"]),
                "payload": payload,
                "preprocess_mode": mode,
            }
        )
    return built


def render_config(case: dict[str, Any], config: str) -> dict[str, str]:
    spec = CONFIG_SPEC[config]
    system = SYSTEM_BY_CONFIG[config]
    user = user_message(
        case["payload"],
        variant=spec["variant"],
        include_executor=False,
        artifact_scope=case["scope"] if spec["scope"] else None,
    )
    return {
        "configuration": config,
        "system": system,
        "user": user,
        "system_sha256": sha256_text(system),
        "user_sha256": sha256_text(user),
        "parser": spec["parser"],
    }
