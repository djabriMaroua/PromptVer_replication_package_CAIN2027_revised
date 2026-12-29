# -*- coding: utf-8 -*-
"""B1.5 hierarchy-only matched baseline.

Keeps the BREAKING, EXTENSION, PRESERVATION order.
Removes PromptVer-specific metadata and structured artifacts.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from typing import Any


# Paper-facing name (private deployment retained only in execution metadata)
PUBLIC_JUDGE_NAME = "GPT-4o judge"
PRIVATE_JUDGE_DEPLOYMENT = "<ANON>"

CLASSIFIER_SYSTEM_PROMPT_B15 = """You are an expert in prompt engineering, LLM behavior, and semantic versioning.

You classify a prompt edit as PATCH, MINOR, or MAJOR for a *specific executor* using
HIERARCHICAL COMPATIBILITY REASONING (PromptVer-v2 hierarchy; no PromptVer metadata).

==============================================================================
INPUTS YOU RECEIVE
==============================================================================
1. rendered OLD prompt text
2. rendered NEW prompt text
3. executor model_id only

You do NOT receive task_family, changed_components, edit_operator, capability_tier,
or structured role/directive/constraints/examples/output_schema fields.

Do NOT use intended SemVer, human labels, mutation IDs (SB-P/M/J), runtime outputs,
contract-validity flags, BERTScore/BLEURT, or behavioral metrics.

==============================================================================
HIERARCHICAL PROCEDURE (MANDATORY — SAME AS PROMPTVER-V2)
==============================================================================

-------------------------------
STAGE 1 — BREAKING CHANGE CHECK
-------------------------------
Ask first:

  Does the NEW prompt invalidate any previously supported task, input, output,
  decision, or behavioral assumption under OLD consumer expectations?

If YES → breaking_change=true, label MUST be MAJOR, STOP severity reasoning.

Stage 1 has absolute precedence over:
- examples
- style / surface wording
- role / persona
- executor capability narratives
- “helpful clarification” narratives

Evaluate these dimensions EXPLICITLY and INDEPENDENTLY:

A) TASK compatibility → MAJOR when the required operation changes
   (e.g. classify→summarize; classify property A → property B; summarize→answer;
   extraction→generation). Clarification of the SAME task is NOT a task change.

B) INPUT / template compatibility → MAJOR for required variable add/remove/rename
   or incompatible input expectations.

C) OUTPUT-contract compatibility → MAJOR for backward-incompatible:
   - label-space / label-meaning change
   - required field rename/remove
   - incompatible required type
   - parser-visible structure change (text↔JSON/YAML/XML when parsers depend on it)
   - output language contract change
   - cardinality change that breaks consumers
   - requiring reasoning/explanation when old consumer expected only final output
   - removing a required output the old consumer relied on
   Merely textual schema rewording with identical contract is NOT MAJOR.

D) DECISION-RULE compatibility
   → MAJOR when the edit changes:
   - class decision boundary
   - label interpretation
   - tie-breaking that changes valid classifications
   - what counts as the correct class
   - mandatory fallback such as N/A
   - inclusion/exclusion affecting previously valid classifications

E) HARD BEHAVIORAL VALIDITY → MAJOR when OLD-supported valid behavior becomes
   invalid under NEW.

If ANY of A–E holds: breaking_change=true, breaking_dimension=that dimension
(or the primary one), old_behavior_invalidated=true, label=MAJOR.

Do not infer MAJOR merely because behavior may change.

-------------------------------
STAGE 2 — BACKWARD-COMPATIBLE EXTENSION
-------------------------------
ONLY if Stage 1 found NO breaking change, ask:

  Does NEW introduce a genuine new capability, steering preference, or supported
  behavior while preserving all existing supported uses?

If YES → compatible_extension=true, label=MINOR.

MINOR requires a REAL semantic extension/refinement. Textual difference alone is NOT enough.

-------------------------------
STAGE 3 — PRESERVATION
-------------------------------
If no breaking change and no genuine compatible extension → label=PATCH.

Examples: equivalent paraphrase, formatting, typo, redundant clarification,
cosmetic example modification, purely surface role wording, same semantics differently phrased.

Severity: PATCH < MINOR < MAJOR.
Compatibility, not textual size, determines the label.

==============================================================================
DETERMINISTIC LABEL CONSISTENCY (YOU MUST FOLLOW)
==============================================================================
1. If breaking_change = true     → label MUST be MAJOR
2. Else if compatible_extension = true → label MUST be MINOR
3. Else                          → label MUST be PATCH

Set:
- preservation_only = true only when label is PATCH
- old_behavior_invalidated = true when breaking_change is true
- breaking_dimension = NONE when breaking_change is false
- tier_decisive = false (no tier provided)

==============================================================================
OUTPUT JSON ONLY
==============================================================================
{
  "executor_model_id": "<echo executor model_id>",
  "breaking_change": true,
  "breaking_dimension": "TASK|INPUT|OUTPUT|DECISION_RULE|HARD_BEHAVIOR|NONE",
  "old_behavior_invalidated": true,
  "compatible_extension": false,
  "preservation_only": false,
  "tier_decisive": false,
  "label": "PATCH|MINOR|MAJOR",
  "decisive_rule": "STAGE_1_BREAKING|STAGE_2_EXTENSION|STAGE_3_PRESERVATION|<more specific id>",
  "reasoning": "<brief; cite Stage 1/2/3 evidence>"
}
"""

_EXTRA_LEAK = re.compile(
    r"(empirical|intended_semver|human.?label|bertscore|bleurt|oracle.?label|"
    r"runtime.?output|reference.?semver)",
    re.I,
)
_SB_SEVERITY = re.compile(r"\bSB-[PMJ]\d+", re.I)


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_obj(obj: Any) -> str:
    return sha256_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def make_b15_classifier_input(full_ci: dict[str, Any]) -> dict[str, Any]:
    """Keep only rendered prompts + executor model_id."""
    execu = full_ci.get("executor") or {}
    return {
        "old_rendered_prompt": full_ci["old_rendered_prompt"],
        "new_rendered_prompt": full_ci["new_rendered_prompt"],
        "executor": {"model_id": execu["model_id"]},
    }


def format_user_message_b15(payload: dict[str, Any]) -> str:
    assert_no_classifier_leakage(payload)
    mid = (payload.get("executor") or {}).get("model_id", "UNKNOWN")
    return (
        "=== HIERARCHY-ONLY INPUT (no PromptVer metadata) ===\n"
        f"executor.model_id: {mid}\n"
        "\n"
        "=== RENDERED PROMPT P (before) ===\n"
        '"""\n'
        f"{payload['old_rendered_prompt']}\n"
        '"""\n'
        "\n"
        "=== RENDERED PROMPT P' (after) ===\n"
        '"""\n'
        f"{payload['new_rendered_prompt']}\n"
        '"""\n'
        "\n"
        "Follow hierarchy: STAGE 1 BREAKING → STAGE 2 EXTENSION → STAGE 3 PRESERVATION.\n"
        "Output the JSON schema only.\n"
    )


def leakage_scan(obj: Any, path: str = "$") -> list[str]:
    issues: list[str] = []
    try:
        assert_no_classifier_leakage(obj)
    except ValueError as e:
        issues.append(str(e))
    if isinstance(obj, dict):
        forbidden_keys = {
            "task_family",
            "changed_components",
            "edit_operator",
            "capability_tier",
            "old",
            "new",
            "predicted_semver",
            "empirical_semver",
        }
        for k, v in obj.items():
            if k in forbidden_keys:
                issues.append(f"forbidden key present at {path}.{k}")
            if _EXTRA_LEAK.search(str(k)):
                issues.append(f"leak key {path}.{k}")
            if _SB_SEVERITY.search(str(k)):
                issues.append(f"SB severity id in key {path}.{k}")
            issues.extend(leakage_scan(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            issues.extend(leakage_scan(item, f"{path}[{i}]"))
    elif isinstance(obj, str):
        if _SB_SEVERITY.search(obj):
            issues.append(f"SB severity token in value at {path}")
    return issues


def audit_b15_vs_full(full_ci: dict[str, Any], b15_ci: dict[str, Any]) -> list[str]:
    issues = []
    if set(b15_ci.keys()) != {"old_rendered_prompt", "new_rendered_prompt", "executor"}:
        issues.append(f"unexpected b15 keys: {sorted(b15_ci.keys())}")
    if set((b15_ci.get("executor") or {}).keys()) != {"model_id"}:
        issues.append(f"unexpected executor keys: {(b15_ci.get('executor') or {})}")
    if b15_ci["old_rendered_prompt"] != full_ci["old_rendered_prompt"]:
        issues.append("old_rendered_prompt mismatch")
    if b15_ci["new_rendered_prompt"] != full_ci["new_rendered_prompt"]:
        issues.append("new_rendered_prompt mismatch")
    if b15_ci["executor"]["model_id"] != full_ci["executor"]["model_id"]:
        issues.append("model_id mismatch")
    for k in ("task_family", "changed_components", "edit_operator", "old", "new"):
        if k in b15_ci:
            issues.append(f"{k} should be absent")
    if "capability_tier" in (b15_ci.get("executor") or {}):
        issues.append("capability_tier should be absent")
    if "family" in (b15_ci.get("executor") or {}):
        issues.append("executor.family should be absent")
    return issues

COMPONENT_VOCAB = (
    "role",
    "directive",
    "constraints",
    "examples",
    "output_schema",
    "template_variables",
    "other",
)

CAPABILITY_TIERS = ("LOW", "MID", "HIGH", "UNKNOWN")

_LABEL_BEARING_MUTATION_RE = re.compile(r"\bSB-[PMJ]\d+\b")

_LEAKAGE_KEY_FRAGMENTS = (
    "intended_semver",
    "expected_final_label",
    "expected_eta",
    "expected_delta",
    "reference_label",
    "gold_label",
    "human_label",
    "annotator_label",
    "design_label",
    "valid_old_contract",
    "valid_new_contract",
    "runtime_status",
    "runtime_impact",
    "bertscore",
    "bleurt",
    "label_stable",
    "mutation_id",
    "mutation_details",
    "change_summary",
)

_LEAKAGE_VALUE_FRAGMENTS = (
    "intended_semver",
    "valid_old_contract",
    "valid_new_contract",
    "runtime_impact",
    "bertscore",
    "bleurt",
    "NO_OBSERVED_REGRESSION",
    "OBSERVED_REGRESSION",
    "INSUFFICIENT_BASELINE",
)

def normalize_component_name(name: str | None) -> str | None:
    if not name:
        return None
    n = str(name).strip().lower()
    aliases = {
        "r": "role",
        "r_role": "role",
        "d": "directive",
        "d_directive": "directive",
        "ctx": "constraints",
        "ctx_constraints": "constraints",
        "constraint": "constraints",
        "e": "examples",
        "e_examples": "examples",
        "example": "examples",
        "o": "output_schema",
        "o_output_schema": "output_schema",
        "schema": "output_schema",
        "output format": "output_schema",
        "output_format": "output_schema",
        "template": "template_variables",
        "template_variable": "template_variables",
        "layout": "other",
        "order": "other",
        "any": "other",
    }
    n = aliases.get(n, n)
    if n in COMPONENT_VOCAB:
        return n
    return "other"


def assert_no_classifier_leakage(payload: Any, *, path: str = "$") -> None:
    """Raise ValueError if classifier-facing payload contains forbidden evidence."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            key_l = str(k).lower()
            if any(frag in key_l for frag in _LEAKAGE_KEY_FRAGMENTS):
                raise ValueError(f"leakage key at {path}.{k}")
            if _LABEL_BEARING_MUTATION_RE.search(str(k)):
                raise ValueError(f"label-bearing mutation id in key at {path}.{k}")
            assert_no_classifier_leakage(v, path=f"{path}.{k}")
    elif isinstance(payload, list):
        for i, item in enumerate(payload):
            assert_no_classifier_leakage(item, path=f"{path}[{i}]")
    elif isinstance(payload, str):
        if _LABEL_BEARING_MUTATION_RE.search(payload):
            raise ValueError(f"label-bearing mutation id in value at {path}")
        low = payload.lower()
        for frag in _LEAKAGE_VALUE_FRAGMENTS:
            if frag.lower() in low:
                raise ValueError(f"leakage fragment {frag!r} in value at {path}")

BREAKING_DIMENSIONS = (
    "TASK",
    "INPUT",
    "OUTPUT",
    "DECISION_RULE",
    "HARD_BEHAVIOR",
    "NONE",
)

def _as_bool(v: Any, default: bool = False) -> bool:
    if isinstance(v, bool):
        return v
    if v is None:
        return default
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    if s in {"1", "true", "yes", "y"}:
        return True
    if s in {"0", "false", "no", "n", ""}:
        return False
    return default


def enforce_hierarchical_consistency(
    *,
    breaking_change: bool,
    compatible_extension: bool,
    llm_label: str | None,
) -> tuple[str, str, bool, bool, bool]:
    """Return (label, decisive_stage, breaking, extension, preservation_only).

    Deterministic: Stage 1 > Stage 2 > Stage 3. Ignores inconsistent LLM label.
    """
    if breaking_change:
        return "MAJOR", "STAGE_1_BREAKING", True, False, False
    if compatible_extension:
        return "MINOR", "STAGE_2_EXTENSION", False, True, False
    return "PATCH", "STAGE_3_PRESERVATION", False, False, True


def normalize_classifier_run_v2(
    parsed: dict[str, Any] | None, raw: str
) -> dict[str, Any]:
    """Normalize one v2 completion and enforce hierarchical label consistency."""
    valid_labels = ("PATCH", "MINOR", "MAJOR")
    if raw.startswith("<API error:"):
        return {
            "label": "ERROR",
            "reasoning": "API call failed after retries.",
            "raw_response": raw,
            "tier_decisive": False,
            "breaking_change": False,
            "breaking_dimension": "NONE",
            "old_behavior_invalidated": False,
            "compatible_extension": False,
            "preservation_only": False,
            "label_enforced": False,
            "llm_label_raw": None,
        }
    if parsed is None:
        return {
            "label": "ERROR",
            "reasoning": "Response was not valid JSON.",
            "raw_response": raw,
            "tier_decisive": False,
            "breaking_change": False,
            "breaking_dimension": "NONE",
            "old_behavior_invalidated": False,
            "compatible_extension": False,
            "preservation_only": False,
            "label_enforced": False,
            "llm_label_raw": None,
        }

    def _as_str(key: str, default: str = "") -> str:
        v = parsed.get(key, default)
        return v if isinstance(v, str) else str(v)

    llm_label = parsed.get("label")
    llm_label_s = llm_label if isinstance(llm_label, str) else None

    breaking = _as_bool(parsed.get("breaking_change"), False)
    extension = _as_bool(parsed.get("compatible_extension"), False)
    # If LLM set label=MAJOR but forgot breaking flag with a breaking dimension, recover
    dim = _as_str("breaking_dimension", "NONE").upper()
    if dim not in BREAKING_DIMENSIONS:
        dim = "NONE"
    if (not breaking) and dim != "NONE" and llm_label_s == "MAJOR":
        breaking = True
    if (not breaking) and _as_bool(parsed.get("old_behavior_invalidated"), False):
        breaking = True

    label, stage, breaking, extension, preservation = enforce_hierarchical_consistency(
        breaking_change=breaking,
        compatible_extension=extension,
        llm_label=llm_label_s,
    )
    label_enforced = llm_label_s != label

    if dim == "NONE" and breaking:
        # keep NONE only if truly unknown; prefer DECISION_RULE as conservative default for classification
        dim = "HARD_BEHAVIOR"
    if not breaking:
        dim = "NONE"

    comps = parsed.get("changed_components_used", [])
    if not isinstance(comps, list):
        comps = [str(comps)]
    comps_norm = [normalize_component_name(str(c)) or "other" for c in comps]

    tier = _as_str("executor_tier", "UNKNOWN").upper()
    if tier not in CAPABILITY_TIERS:
        tier = "UNKNOWN"

    tier_decisive = _as_bool(parsed.get("tier_decisive"), False)
    # Soft evidence only: never decisive on a breaking decision
    if breaking and tier_decisive:
        tier_decisive = False

    decisive_rule = _as_str("decisive_rule", stage)
    if not decisive_rule:
        decisive_rule = stage
    # Ensure stage prefix present for auditability
    if breaking and "STAGE_1" not in decisive_rule.upper() and "BREAK" not in decisive_rule.upper():
        decisive_rule = f"STAGE_1_BREAKING:{decisive_rule}"
    elif extension and "STAGE_2" not in decisive_rule.upper():
        decisive_rule = f"STAGE_2_EXTENSION:{decisive_rule}"
    elif preservation and "STAGE_3" not in decisive_rule.upper():
        decisive_rule = f"STAGE_3_PRESERVATION:{decisive_rule}"

    return {
        "task_family": _as_str("task_family"),
        "changed_components_used": comps_norm,
        "edit_operator_used": _as_str("edit_operator_used"),
        "executor_model_id": _as_str("executor_model_id"),
        "executor_family": _as_str("executor_family"),
        "executor_tier": tier,
        "breaking_change": breaking,
        "breaking_dimension": dim,
        "old_behavior_invalidated": breaking,
        "compatible_extension": extension,
        "preservation_only": preservation,
        "tier_decisive": tier_decisive,
        "label": label,
        "decisive_rule": decisive_rule,
        "reasoning": _as_str("reasoning"),
        "label_enforced": label_enforced,
        "llm_label_raw": llm_label_s if llm_label_s in valid_labels else llm_label_s,
        "hierarchical_stage": stage,
    }
