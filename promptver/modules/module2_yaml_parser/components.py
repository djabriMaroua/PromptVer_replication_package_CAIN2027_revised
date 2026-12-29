"""Extract components from parsed YAML.

Prompt = { P (template), H, M, C (context_schema), T, metrics }.
Template P = R, D, Ctx (context/knowledge), C (constraints), E, O.
"""

from typing import Any

from config.schema import COMPONENT_KEYS


# YAML key variants that map to canonical component names
ROLE_KEYS = ("role", "system", "R")
DIRECTIVE_KEYS = ("directive", "instruction", "D")
CONSTRAINTS_KEYS = ("constraints", "rules", "limitations")
# Injected knowledge / background (RAG, documents) — not rules
KNOWLEDGE_CONTEXT_KEYS = ("context", "background", "knowledge", "documents", "rag_context", "injected_context")
EXAMPLES_KEYS = ("examples", "E")
OUTPUT_SCHEMA_KEYS = ("output_schema", "output", "O")
HYPERPARAMETERS_KEYS = ("hyperparameters", "hyperparams", "H")
MODEL_SNAPSHOT_KEYS = ("model_snapshot", "model", "M")
CONTEXT_SCHEMA_KEYS = ("context_schema", "C")
TEST_SET_KEYS = ("test_set", "tests", "T")
METRICS_KEYS = ("metrics",)


def _pick_first(data: dict, keys: tuple[str, ...], default: Any = None) -> Any:
    """Return first present value for any of the given keys."""
    for k in keys:
        if k in data and data[k] is not None:
            return data[k]
    return default


def _strip_line_metadata(obj: Any) -> Any:
    """Recursively remove __line__ from dicts (and dicts inside lists). Used so parsed
    components are comparable and diff does not show parser metadata as content changes."""
    if isinstance(obj, dict):
        return {k: _strip_line_metadata(v) for k, v in obj.items() if k != "__line__"}
    if isinstance(obj, list):
        return [_strip_line_metadata(x) for x in obj]
    return obj


def extract_role(data: dict[str, Any]) -> str:
    """R: Persona/agent definition, e.g. 'You are a Python Expert'. Handles missing gracefully."""
    v = _pick_first(data, ROLE_KEYS, "")
    return _to_str(v)


def extract_directive(data: dict[str, Any]) -> str | None:
    """D: Immutable instruction core, e.g. 'Refactor this code'. Handles missing gracefully."""
    v = _pick_first(data, DIRECTIVE_KEYS)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return _to_str(v)


def extract_constraints(data: dict[str, Any]) -> str | None:
    """C: Rules and limitations (what NOT to do). Handles missing gracefully."""
    v = _pick_first(data, CONSTRAINTS_KEYS)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return _to_str(v)


def extract_knowledge_context(data: dict[str, Any]) -> str | None:
    """Ctx: Injected external knowledge / background (not constraints). Handles missing gracefully."""
    v = _pick_first(data, KNOWLEDGE_CONTEXT_KEYS)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return _to_str(v)


def extract_examples(data: dict[str, Any]) -> str | list[Any] | None:
    """E: Few-shot data pairs embedded in prompt. Handles missing gracefully."""
    v = _pick_first(data, EXAMPLES_KEYS)
    if v is None:
        return None
    if isinstance(v, list):
        return v
    return _to_str(v) or None


def extract_output_schema(data: dict[str, Any]) -> dict[str, Any] | str | None:
    """O: Strict formatting contract (JSON Schema or regex). Handles missing gracefully."""
    v = _pick_first(data, OUTPUT_SCHEMA_KEYS)
    if v is None:
        return None
    if isinstance(v, dict):
        return _strip_line_metadata(v)
    return _to_str(v) or None


def extract_hyperparameters(data: dict[str, Any]) -> dict[str, Any] | None:
    """H: Temperature, top_k, presence_penalty, seed, etc. Handles missing gracefully."""
    v = _pick_first(data, HYPERPARAMETERS_KEYS)
    if v is None or not isinstance(v, dict):
        return None
    return _strip_line_metadata(v)


def extract_model_snapshot(data: dict[str, Any]) -> str | None:
    """M: Specific version (e.g. gpt-4-0613), not 'latest'. Handles missing gracefully."""
    v = _pick_first(data, MODEL_SNAPSHOT_KEYS)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    return _to_str(v)


def extract_test_set(data: dict[str, Any]) -> list[dict[str, Any]] | None:
    """T: Specific input-output pairs for validation. Handles missing gracefully."""
    v = _pick_first(data, TEST_SET_KEYS)
    if v is None:
        return None
    if isinstance(v, list):
        return [
            _strip_line_metadata(x) if isinstance(x, dict) else {"input": str(x)}
            for x in v
        ]
    return None


def extract_context_schema(data: dict[str, Any]) -> dict[str, Any] | str | None:
    """C (at prompt level): Schema for context. Handles missing gracefully."""
    v = _pick_first(data, CONTEXT_SCHEMA_KEYS)
    if v is None:
        return None
    if isinstance(v, dict):
        return _strip_line_metadata(v)
    return _to_str(v) or None


def extract_metrics(data: dict[str, Any]) -> dict[str, Any] | None:
    """Metrics: map of (metric name -> value). Handles missing gracefully."""
    v = _pick_first(data, METRICS_KEYS)
    if v is None or not isinstance(v, dict):
        return None
    return _strip_line_metadata(v)


def _to_str(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    return str(v).strip()


def _normalize_examples(v: str | list[Any] | None) -> str | None:
    """Normalize examples to string for PromptDocument.examples (canonical form)."""
    if v is None:
        return None
    if isinstance(v, str):
        return v.strip() or None
    if isinstance(v, list):
        parts = []
        for item in v:
            if isinstance(item, dict):
                inp = item.get("input", item.get("user", ""))
                out = item.get("output", item.get("assistant", ""))
                parts.append(f"User: {inp}\nAssistant: {out}")
            else:
                parts.append(str(item))
        return "\n\n".join(parts) if parts else None
    return None


def extract_components(data: dict[str, Any]) -> dict[str, Any]:
    """Extract all schema components from raw YAML dict into canonical form for PromptDocument.

    Prompt = { P, H, M, C (context_schema), T, metrics }; P = R, D, Ctx, C, E, O.
    Validates structure minimally (types). Transforms to canonical keys expected by PromptDocument.
    """
    out = {
        "id": _to_str(data.get("id") or ""),
        "name": _to_str(data.get("name") or ""),
        "description": data.get("description") if data.get("description") is not None else None,
        "system": extract_role(data),
        "instruction": extract_directive(data),
        "context": extract_knowledge_context(data),
        "constraints": extract_constraints(data),
        "examples": _normalize_examples(extract_examples(data)),
        "output_schema": extract_output_schema(data),
        "hyperparameters": extract_hyperparameters(data),
        "model_snapshot": extract_model_snapshot(data),
        "context_schema": extract_context_schema(data),
        "test_set": extract_test_set(data),
        "metrics": extract_metrics(data),
        "metadata": data.get("metadata") if isinstance(data.get("metadata"), dict) else None,
    }
    allowed = set(COMPONENT_KEYS) | {"line_number"}
    return {k: v for k, v in out.items() if k in allowed}
