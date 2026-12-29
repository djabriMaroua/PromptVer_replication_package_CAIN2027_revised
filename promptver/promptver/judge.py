"""Three temperature-0 judge calls. The system prompt is the frozen paper prompt.

The user message is format_user_message_v4: OLD text, NEW text, the change
fields, and the component scope. Execution results and reference labels are
not sent.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from promptver.decide import label_from_flags

SYSTEM_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "judge_system_prompt.txt"
N_VOTES = 3
TEMPERATURE = 0
MAX_TOKENS = 1600


def load_system_prompt() -> str:
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")

EMPTY_STRUCT = {
    "role": None,
    "directive": None,
    "constraints": [],
    "examples": [],
    "output_schema": None,
}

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


def component_scope(
    old_text: str,
    new_text: str,
    *,
    artifact_scope: str | None = None,
) -> dict[str, str]:
    """Describe empty sides as component absence/removal, not missing tasks."""
    old_present = bool((old_text or "").strip())
    new_present = bool((new_text or "").strip())
    if old_present and new_present:
        interp = "COMPONENT_MODIFICATION"
        old_st = "PRESENT"
        new_st = "PRESENT"
    elif (not old_present) and new_present:
        interp = "COMPONENT_ADDITION"
        old_st = "ABSENT from the larger prompt system"
        new_st = "PRESENT"
    elif old_present and (not new_present):
        interp = "COMPONENT_REMOVAL"
        old_st = "PRESENT"
        new_st = "REMOVED from the larger prompt system"
    else:
        interp = "COMPONENT_BOTH_EMPTY"
        old_st = "ABSENT from the larger prompt system"
        new_st = "REMOVED from the larger prompt system"
    return {
        "old_component_status": old_st,
        "new_component_status": new_st,
        "interpretation": interp,
        "artifact_scope": (artifact_scope or "").strip(),
    }


def format_user_message_v4(
    payload: dict[str, Any],
    *,
    artifact_scope: str | None = None,
    include_executor: bool = False,
) -> str:
    """v4 user message: v3 component-scope framing plus availability-witness reminder."""
    old_text = str(payload.get("old_rendered_prompt") or "")
    new_text = str(payload.get("new_rendered_prompt") or "")
    scope = component_scope(
        old_text,
        new_text,
        artifact_scope=artifact_scope or payload.get("artifact_scope"),
    )
    view = {
        "task_family": payload.get("task_family"),
        "changed_components": payload.get("changed_components"),
        "edit_operator": payload.get("edit_operator"),
        "old": payload.get("old") if payload.get("old") is not None else EMPTY_STRUCT,
        "new": payload.get("new") if payload.get("new") is not None else EMPTY_STRUCT,
    }
    assert_no_classifier_leakage(view)

    exec_line = "executor: REMOVED (NO_EXECUTOR_ID — no model_id/family/tier)\n"
    if include_executor and isinstance(payload.get("executor"), dict):
        exec_line = f"executor: {json.dumps(payload['executor'], ensure_ascii=False)}\n"

    scope_block = (
        "=== COMPONENT SCOPE (not a SemVer label) ===\n"
        "This pair is a component of a larger prompt system, not a standalone "
        "product contract by default.\n"
        f"OLD component status: {scope['old_component_status']}\n"
        f"NEW component status: {scope['new_component_status']}\n"
        f"Interpretation: {scope['interpretation']}\n"
    )
    if scope["artifact_scope"]:
        scope_block += (
            f"artifact_scope (metadata only): {scope['artifact_scope']}\n"
        )
    scope_block += (
        "Empty OLD means this component was absent — NOT that there was no task "
        "before. Empty NEW means this component was removed — NOT that the whole "
        "product now has no task.\n"
        "Component removal is NOT automatically MAJOR or PATCH. Inspect what OLD "
        "actually provides. If it exposes a usable capability now unavailable in "
        "the same scope, that is an availability witness → MAJOR. If it is only "
        "redundant example/guidance/text, PATCH.\n"
        "Reason about mode/scope only if OLD/NEW text names that scope.\n"
    )

    old_banner = "=== RENDERED OLD COMPONENT TEXT ===\n"
    if scope["interpretation"] == "COMPONENT_ADDITION":
        old_banner += (
            "[ABSENT COMPONENT — no OLD text; do not treat as 'no task existed']\n"
        )
    new_banner = "=== RENDERED NEW COMPONENT TEXT ===\n"
    if scope["interpretation"] == "COMPONENT_REMOVAL":
        new_banner += (
            "[REMOVED COMPONENT — no NEW text. Not automatic MAJOR/PATCH. "
            "If OLD exposes a usable capability now gone → availability witness. "
            "If OLD is only redundant guidance/example → PATCH.]\n"
        )

    structured = {"old": view["old"], "new": view["new"]}
    return (
        "=== DETERMINISTIC PROMPTVER EVIDENCE ===\n"
        f"task_family: {view['task_family']}\n"
        f"changed_components: {json.dumps(view['changed_components'], ensure_ascii=False)}\n"
        f"edit_operator: {view['edit_operator']}\n"
        f"{exec_line}"
        "\n"
        f"{scope_block}"
        "\n"
        "=== STRUCTURED SHELLS (often empty for free-text; not proof of 'no task') ===\n"
        f"{json.dumps(structured, ensure_ascii=False, indent=2)}\n"
        "\n"
        f"{old_banner}"
        '"""\n'
        f"{old_text}\n"
        '"""\n'
        "\n"
        f"{new_banner}"
        '"""\n'
        f"{new_text}\n"
        '"""\n'
        "\n"
        "Follow PromptVer-v4: Stage 1 needs a contract witness "
        "(old_supported_use + new_rejection) OR an availability witness "
        "(old_available_capability + new_availability_loss). "
        "Record old_scope when the loss is mode/scope-specific.\n"
        "Additive optional fields/tools/capabilities remain Stage 2 MINOR if old uses remain valid.\n"
        "Do not treat empty OLD as 'no task'. Do not auto-MAJOR or auto-PATCH empty NEW.\n"
        "Output the v4 JSON schema only.\n"
    )


def _change_fields(change_description: Any) -> tuple[Any, Any, Any]:
    task_family = "other"
    changed_components: Any = ["other"]
    edit_operator = "UNKNOWN"
    if isinstance(change_description, dict):
        task_family = change_description.get("task_family", task_family)
        changed_components = change_description.get(
            "changed_components",
            change_description.get("components", changed_components),
        )
        edit_operator = change_description.get(
            "edit_operator",
            change_description.get("operator", edit_operator),
        )
    elif isinstance(change_description, str) and change_description.strip() not in {"", "unspecified"}:
        edit_operator = change_description.strip()
    return task_family, changed_components, edit_operator


def _artifact_scope(scope: Any) -> str | None:
    if isinstance(scope, str) and scope.strip():
        return scope.strip()
    if isinstance(scope, dict):
        raw = scope.get("artifact_scope", scope.get("region"))
        if raw is None or str(raw).strip() == "":
            return None
        return str(raw).strip()
    return None


def build_user_message(
    old_text: str,
    new_text: str,
    change_description: Any = "unspecified",
    scope: Any = None,
) -> str:
    """User message for one pair. The body is format_user_message_v4."""
    task_family, changed_components, edit_operator = _change_fields(change_description)
    payload = {
        "old_rendered_prompt": old_text,
        "new_rendered_prompt": new_text,
        "task_family": task_family,
        "changed_components": changed_components,
        "edit_operator": edit_operator,
    }
    return format_user_message_v4(
        payload,
        artifact_scope=_artifact_scope(scope),
        include_executor=False,
    )


def parse_judge_json(raw: str) -> dict[str, Any] | None:
    text = (raw or "").strip()
    if not text:
        return None
    if text.startswith("```"):
        lines = text.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return parsed if isinstance(parsed, dict) else None


def resolve_model(model: str | None = None) -> str:
    chosen = (model or os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()
    if not chosen:
        raise RuntimeError(
            "Set AZURE_OPENAI_DEPLOYMENT. The paper configuration is gpt-4o-2024-11-20."
        )
    return chosen


def _azure_client():
    try:
        from openai import AzureOpenAI
    except ImportError as exc:
        raise ImportError("Install the OpenAI SDK: pip install openai") from exc
    key = (os.environ.get("AZURE_OPENAI_API_KEY") or "").strip()
    endpoint = (os.environ.get("AZURE_OPENAI_ENDPOINT") or "").strip()
    if not key:
        raise RuntimeError("Set AZURE_OPENAI_API_KEY.")
    if not endpoint:
        raise RuntimeError("Set AZURE_OPENAI_ENDPOINT.")
    api_version = (os.environ.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview").strip()
    return AzureOpenAI(azure_endpoint=endpoint, api_key=key, api_version=api_version)


def _one_call(client: Any, model: str, system: str, user: str) -> dict[str, Any]:
    response = client.chat.completions.create(
        model=model,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    raw = (response.choices[0].message.content or "").strip()
    parsed = parse_judge_json(raw)
    if parsed is None:
        return {
            "label": "ERROR",
            "decisive_stage": "",
            "breaking_change": False,
            "compatible_extension": False,
            "witness": {key: "" for key in (
                "old_supported_use",
                "new_rejection",
                "old_available_capability",
                "old_scope",
                "new_availability_loss",
            )},
            "reasoning": "Response was not valid JSON.",
            "raw_label": None,
        }
    return label_from_flags(parsed)


def judge(
    old_text: str,
    new_text: str,
    change_description: Any = "unspecified",
    scope: Any = None,
    *,
    client: Any = None,
    model: str | None = None,
) -> dict[str, Any]:
    """Run N_VOTES calls. `client` is injectable so tests do not call the API."""
    system = load_system_prompt()
    artifact_scope = _artifact_scope(scope)
    user = build_user_message(old_text, new_text, change_description, scope)
    resolved_scope = component_scope(old_text, new_text, artifact_scope=artifact_scope)
    chosen_model = resolve_model(model)
    llm = client if client is not None else _azure_client()
    votes = [_one_call(llm, chosen_model, system, user) for _ in range(N_VOTES)]
    return {
        "model": chosen_model,
        "system_message": system,
        "user_message": user,
        "component_scope": resolved_scope,
        "votes": votes,
    }
