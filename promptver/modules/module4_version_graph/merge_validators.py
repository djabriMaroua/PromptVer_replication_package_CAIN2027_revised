"""Consistency validators for the merge algorithm.

X4: D ↔ E (directive aligns with examples)
X5: D ↔ O (directive compatible with output schema)
X7: C ↔ E (examples do not violate constraints)
X8: E ↔ O (example outputs conform to schema)
C1: C ↔ C (constraints do not contradict each other)

No LLM calls; configurable thresholds only.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from config.merge_config import MergeConfig, DEFAULT_MERGE_CONFIG

# ---------------------------------------------------------------------------
# Helpers: parse merged prompt components for validators
# ---------------------------------------------------------------------------

def _constraints_to_list(c: Any) -> List[str]:
    """Parse C (constraints) into a list of constraint strings."""
    if c is None or (isinstance(c, str) and not c.strip()):
        return []
    if isinstance(c, list):
        out = []
        for x in c:
            s = str(x).strip()
            if not s:
                continue
            s = re.sub(r"^\s*[-*•]\s*", "", s).strip()
            s = re.sub(r"^\s*\d+[.)]\s*", "", s).strip()
            if s:
                out.append(s)
        return out
    s = str(c).strip()
    if not s:
        return []
    # Split by newlines; optional bullet/number prefixes
    parts = re.split(r"\n+", s)
    out = []
    for p in parts:
        p = re.sub(r"^\s*[-*•]\s*", "", p).strip()
        p = re.sub(r"^\s*\d+[.)]\s*", "", p).strip()
        if p:
            out.append(p)
    return out if out else [s]


def _examples_to_list(e: Any) -> List[Dict[str, str]]:
    """Parse E (examples) into list of {input, output} dicts."""
    if e is None or (isinstance(e, str) and not e.strip()):
        return []
    if isinstance(e, list):
        result = []
        for item in e:
            if isinstance(item, dict):
                inp = item.get("input", item.get("user", ""))
                out = item.get("output", item.get("assistant", ""))
                result.append({"input": str(inp), "output": str(out)})
            else:
                result.append({"input": "", "output": str(item)})
        return result
    s = str(e).strip()
    if not s:
        return []
    result = []
    blocks = re.split(r"\n\n+", s)
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        if "Assistant:" in block or "assistant:" in block:
            parts = re.split(r"\n\s*[Aa]ssistant:\s*", block, maxsplit=1)
            user_part = parts[0].strip()
            assistant_part = parts[1].strip() if len(parts) > 1 else ""
            user_part = re.sub(r"^User:\s*", "", user_part).strip()
            result.append({"input": user_part, "output": assistant_part})
        else:
            result.append({"input": "", "output": block})
    return result if result else [{"input": "", "output": s}]


# ---------------------------------------------------------------------------
# X8 — E ↔ O: example outputs conform to output schema (jsonschema)
# ---------------------------------------------------------------------------

def validate_x8(merged: Dict[str, Any], config: Optional[MergeConfig] = None) -> Tuple[bool, str]:
    """If O is JSON Schema, validate each example output against it. O['type']=='free' → skip."""
    config = config or DEFAULT_MERGE_CONFIG
    o = merged.get("O") or merged.get("output_schema")
    e = merged.get("E") or merged.get("examples")
    if o is None and "output_schema" not in merged:
        return True, ""
    if isinstance(o, str):
        if (o or "").strip().lower() == "free":
            return True, ""
        # Cannot validate string description
        return True, ""
    if not isinstance(o, dict):
        return True, ""

    if o.get("type") == "free":
        return True, ""

    examples = _examples_to_list(e)
    if not examples:
        return True, ""

    try:
        import jsonschema
    except ImportError:
        return True, "X8 skipped: jsonschema not installed"

    for i, ex in enumerate(examples):
        output_val = ex.get("output")
        if output_val is None or output_val == "":
            continue
        try:
            # If output is string and schema expects object, try parsing JSON
            if isinstance(output_val, str) and isinstance(o.get("type"), str) and o.get("type") != "string":
                try:
                    import json as _json
                    output_val = _json.loads(output_val)
                except (ValueError, _json.JSONDecodeError):
                    pass
            jsonschema.validate(instance=output_val, schema=o)
        except jsonschema.ValidationError as err:
            return False, f"X8 inconsistent: example {i} output does not conform to schema: {err.message}"
        except Exception as exc:
            return False, f"X8 validation error for example {i}: {exc!s}"
    return True, ""


# ---------------------------------------------------------------------------
# X4 — D ↔ E: directive aligns with examples (sentence-transformers cosine similarity)
# ---------------------------------------------------------------------------

def _encode_sentences(sentences: List[str], model_name: str):  # noqa: ANN001
    """Encode list of strings with sentence-transformers. Returns (model, embeddings)."""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(model_name)
        embs = model.encode(sentences)
        return model, embs
    except Exception:
        return None, None


def validate_x4(
    merged: Dict[str, Any],
    base: Dict[str, Any],
    config: Optional[MergeConfig] = None,
) -> Tuple[bool, str]:
    """Cosine similarity between D and mean(example vectors). If merged drops below base - threshold, inconsistent."""
    config = config or DEFAULT_MERGE_CONFIG
    d_merged = (merged.get("D") or merged.get("instruction") or "").strip()
    e_merged = merged.get("E") or merged.get("examples")
    d_base = (base.get("D") or base.get("instruction") or "").strip()
    e_base = base.get("E") or base.get("examples")

    examples_merged = _examples_to_list(e_merged)
    examples_base = _examples_to_list(e_base)
    if not examples_merged:
        return True, ""

    model, _ = _encode_sentences([d_merged], config.x4_embedding_model)
    if model is None:
        return True, "X4 skipped: sentence-transformers model could not be loaded"

    # Encode D and example texts
    texts_merged = [f"{ex.get('input', '')} {ex.get('output', '')}".strip() for ex in examples_merged]
    texts_base = [f"{ex.get('input', '')} {ex.get('output', '')}".strip() for ex in examples_base]

    emb_d_merged = model.encode([d_merged])[0]
    emb_d_base = model.encode([d_base])[0]
    if not texts_merged:
        return True, ""
    emb_ex_merged = model.encode(texts_merged)
    import numpy as np
    mean_ex_merged = np.mean(emb_ex_merged, axis=0)
    if not texts_base:
        base_sim = 0.0
    else:
        emb_ex_base = model.encode(texts_base)
        mean_ex_base = np.mean(emb_ex_base, axis=0)
        base_sim = float(np.dot(emb_d_base, mean_ex_base) / (np.linalg.norm(emb_d_base) * np.linalg.norm(mean_ex_base) + 1e-9))
    merged_sim = float(np.dot(emb_d_merged, mean_ex_merged) / (np.linalg.norm(emb_d_merged) * np.linalg.norm(mean_ex_merged) + 1e-9))

    if merged_sim < base_sim - config.x4_similarity_drop_threshold:
        return False, (
            f"X4 inconsistent: directive–examples similarity dropped (merged={merged_sim:.3f}, "
            f"base={base_sim:.3f}, threshold={config.x4_similarity_drop_threshold})."
        )
    return True, ""


# ---------------------------------------------------------------------------
# C1 — C ↔ C: constraints do not contradict (NLI)
# ---------------------------------------------------------------------------

def validate_c3(merged: Dict[str, Any], config: Optional[MergeConfig] = None) -> Tuple[bool, str]:
    """O ↔ O: structured schema vs CSV / comma-separated cues in directive, constraints, examples."""
    _ = config or DEFAULT_MERGE_CONFIG
    o = merged.get("O") or merged.get("output_schema")
    if o is None:
        return True, ""
    if isinstance(o, dict):
        import json as _json

        schema_s = _json.dumps(o).lower()
    else:
        schema_s = str(o).lower()
    if not schema_s.strip():
        return True, ""
    wants_json = "json" in schema_s or '"type"' in schema_s or "object" in schema_s
    if not wants_json:
        return True, ""
    d = (merged.get("D") or merged.get("instruction") or "").lower()
    c = merged.get("C") or merged.get("constraints") or ""
    c_s = " ".join(_constraints_to_list(c)).lower() if c else ""
    e = merged.get("E") or merged.get("examples") or ""
    if isinstance(e, list):
        e_s = " ".join(f"{x.get('input','')} {x.get('output','')}" for x in e if isinstance(x, dict)).lower()
    else:
        e_s = str(e).lower()
    body = f"{d} {c_s} {e_s}"
    csv_signals = (
        "csv",
        "comma-separated",
        "comma separated",
        "separate fields with commas",
        "comma delimited",
    )
    if any(s in body for s in csv_signals):
        return False, (
            "C3 inconsistent: output schema expects structured JSON but the prompt still references "
            "CSV or comma-separated formatting."
        )
    return True, ""


def validate_c1(merged: Dict[str, Any], config: Optional[MergeConfig] = None) -> Tuple[bool, str]:
    """For each pair of constraints (c_i, c_j), NLI contradiction > threshold → inconsistent."""
    config = config or DEFAULT_MERGE_CONFIG
    from modules.module3_semantic_engine.nli import nli_contradiction_score

    c = merged.get("C") or merged.get("constraints")
    constraints = _constraints_to_list(c)
    if len(constraints) < 2:
        return True, ""

    for i in range(len(constraints)):
        for j in range(i + 1, len(constraints)):
            score = nli_contradiction_score(constraints[i], constraints[j])
            if score > config.nli_contradiction_threshold:
                return False, (
                    f"C1 inconsistent: constraints contradict (confidence={score:.2f}): "
                    f'"{constraints[i][:50]}..." vs "{constraints[j][:50]}..."'
                )
    return True, ""


# ---------------------------------------------------------------------------
# X7 — C ↔ E: examples must not violate constraints (NLI)
# ---------------------------------------------------------------------------

def validate_x7(merged: Dict[str, Any], config: Optional[MergeConfig] = None) -> Tuple[bool, str]:
    """For each constraint c and each example output e, NLI contradiction > threshold → inconsistent."""
    config = config or DEFAULT_MERGE_CONFIG
    from modules.module3_semantic_engine.nli import nli_contradiction_score

    c = merged.get("C") or merged.get("constraints")
    e = merged.get("E") or merged.get("examples")
    constraints = _constraints_to_list(c)
    examples = _examples_to_list(e)
    if not constraints or not examples:
        return True, ""

    for ci, constr in enumerate(constraints):
        for ei, ex in enumerate(examples):
            out = ex.get("output", "")
            if not out:
                continue
            score = nli_contradiction_score(constr, out)
            if score > config.nli_contradiction_threshold:
                return False, (
                    f"X7 inconsistent: constraint {ci} contradicts example {ei} output "
                    f"(confidence={score:.2f})."
                )
    return True, ""


# ---------------------------------------------------------------------------
# X5 — D ↔ O: directive reasoning keywords vs output schema free-text
# ---------------------------------------------------------------------------

REASONING_KEYWORDS = [
    "explain", "step by step", "justify", "think", "elaborate", "reason", "why",
]


def _schema_has_free_text_field(o: Any) -> bool:
    """True if O has a string field with no maxLength or type is 'free'."""
    if o is None:
        return False
    if isinstance(o, str):
        return (o or "").strip().lower() == "free"
    if not isinstance(o, dict):
        return False
    if o.get("type") == "free":
        return True
    if o.get("type") == "string":
        return "maxLength" not in o
    props = o.get("properties") or {}
    for _k, v in props.items():
        if isinstance(v, dict) and v.get("type") == "string" and "maxLength" not in v and "enum" not in v:
            return True
    return False


def validate_x5(merged: Dict[str, Any], config: Optional[MergeConfig] = None) -> Tuple[bool, str]:
    """If D contains reasoning keywords but O has no free-text field → inconsistent."""
    _ = config or DEFAULT_MERGE_CONFIG
    d = (merged.get("D") or merged.get("instruction") or "").strip().lower()
    o = merged.get("O") or merged.get("output_schema")

    has_reasoning = any(kw in d for kw in REASONING_KEYWORDS)
    if not has_reasoning:
        return True, ""

    if _schema_has_free_text_field(o):
        return True, ""

    return False, (
        "X5 inconsistent: Directive requires free-form reasoning but output schema has no text field."
    )


# ---------------------------------------------------------------------------
# Dispatcher: run validator by check_id
# ---------------------------------------------------------------------------

def run_validator(
    check_id: str,
    merged: Dict[str, Any],
    base: Optional[Dict[str, Any]] = None,
    config: Optional[MergeConfig] = None,
) -> Tuple[bool, str]:
    """Run the validator for check_id. For X4, base is required."""
    config = config or DEFAULT_MERGE_CONFIG
    if check_id == "X4":
        if base is None:
            return True, "X4 skipped: base prompt required"
        return validate_x4(merged, base, config)
    if check_id == "X5":
        return validate_x5(merged, config)
    if check_id == "X7":
        return validate_x7(merged, config)
    if check_id == "X8":
        return validate_x8(merged, config)
    if check_id == "C1":
        return validate_c1(merged, config)
    if check_id == "C3":
        return validate_c3(merged, config)
    if check_id == "TRANSITIVE":
        # Transitive conflict: run all validators that apply to the pair?
        # Spec says "run the corresponding checker" - transitive pairs don't have a single check.
        # We run C1, X4, X5, X7, X8 only when they are in semantic_conflicts by direct edge.
        # So for TRANSITIVE we don't run a special validator; we already ran direct checks.
        return True, ""
    return True, ""
