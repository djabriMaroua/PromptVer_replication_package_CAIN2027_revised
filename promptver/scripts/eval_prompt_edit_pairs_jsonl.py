#!/usr/bin/env python3
"""Run versioning assessment (η/μ/ξ/δ) on ``EVALUATION/prompt_edit_pairs.jsonl``.

Builds :class:`PromptDocument` from **pre-decomposed** ``version_1/2_components`` (no extra
decomposition). **Does not** call ``diff_prompts``: operator codes come from the dataset
(``edit_applied_to_get_version_2.operator``, e.g. ``E7``) unless you pass
``--llm-detect-operators`` to use LLM-based detection (slower, for comparison runs).

**One JSONL line per (pair × model profile)**. Each line includes a single
``model_id`` / ``tier`` / ``model_snapshot`` and the label + ``commit_note`` for that
deployment. Default models: Gemini 2.5 Pro (large), Flash + Flash-Lite (mid), Llama 3.1 8B
(small); ``model_snapshot`` + ``metadata.model_tier`` are stamped on before/after for η/μ.

Requires Azure OpenAI. Loads ``prompt-versioning-tool/.env`` when present.

Progress bar total = ``rows × N profiles`` (one step per output line). Use
``--no-progress`` for CI. Select profiles: ``--profile-ids gemini-2.5-pro,llama-3.1-8b-instant``
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Any

DEFAULT_MODEL_PROFILES: list[dict[str, str]] = [
    {"id": "gemini-2.5-pro", "tier": "large", "snapshot": "gemini-2.5-pro"},
    {"id": "gemini-2.5-flash", "tier": "mid", "snapshot": "gemini-2.5-flash"},
    {"id": "gemini-2.5-flash-lite", "tier": "mid", "snapshot": "gemini-2.5-flash-lite"},
    {"id": "llama-3.1-8b-instant", "tier": "small", "snapshot": "llama-3.1-8b-instant"},
]

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from core.models import PromptDocument
from modules.module3_semantic_engine.differ import diff_prompts
from modules.module3_semantic_engine.unstructured_decompose import decomposed_to_prompt_document_fields
from services.versioning_workflow import (
    _load_prompt_tool_dotenv,
    assessment_to_note_dict,
    bump_semver,
    get_semver_from_doc,
    note_dict_with_operators,
    run_assessment_for_pair,
)

DEFAULT_IN = REPO_ROOT / "EVALUATION" / "prompt_edit_pairs.jsonl"
DEFAULT_OUT = REPO_ROOT / "EVALUATION" / "prompt_edit_pairs.pipeline.jsonl"


def apply_model_profile(
    doc: PromptDocument,
    *,
    snapshot: str,
    tier: str,
    profile_id: str,
) -> PromptDocument:
    """Stamp ``model_snapshot`` and ``metadata.model_tier`` for η/μ in ``semver_label``."""
    meta = {**(doc.metadata or {})}
    meta["model_tier"] = tier
    meta["eval_profile_id"] = profile_id
    return doc.model_copy(update={"model_snapshot": snapshot, "metadata": meta})


def _norm_operator_code(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().upper()
    if not s:
        return None
    m = re.match(r"^E(\d+)$", s, re.I)
    if m:
        return f"E{int(m.group(1))}"
    return s


def _gold_operator_codes(row: dict[str, Any]) -> list[str]:
    em = row.get("edit_applied_to_get_version_2")
    if not isinstance(em, dict):
        return []
    op = _norm_operator_code(em.get("operator"))
    return [op] if op else []


def _select_profiles(
    all_profiles: list[dict[str, str]],
    id_filter: list[str] | None,
) -> list[dict[str, str]]:
    if not id_filter:
        return list(all_profiles)
    want = {x.strip() for x in id_filter if x.strip()}
    out = [p for p in all_profiles if p["id"] in want]
    missing = want - {p["id"] for p in out}
    if missing:
        raise SystemExit(
            f"Unknown --profile-ids: {sorted(missing)}. "
            f"Valid: {', '.join(p['id'] for p in all_profiles)}"
        )
    if not out:
        raise SystemExit("No profiles selected.")
    return out


def _format_examples(e_examples: Any) -> str:
    if not e_examples or not isinstance(e_examples, list):
        return ""
    parts: list[str] = []
    for ex in e_examples:
        if isinstance(ex, dict):
            inp = str(ex.get("input", ""))
            out = str(ex.get("output", ""))
            parts.append(f"Input: {inp}\nOutput: {out}")
        else:
            parts.append(str(ex).strip())
    if not parts:
        return ""
    return "Examples:\n\n" + "\n\n".join(parts)


def _format_constraints(ctx: Any) -> str:
    if not ctx or not isinstance(ctx, list):
        return ""
    lines = [str(c).strip() for c in ctx if str(c).strip()]
    if not lines:
        return ""
    return "Constraints:\n" + "\n".join(f"- {c}" for c in lines)


def version_components_to_decomposition(comp: dict[str, Any]) -> dict[str, Any]:
    """Map evaluation JSON fields to the flat dict used by ``decomposed_to_prompt_document_fields``."""
    r = comp.get("R_role")
    system = (str(r).strip() if r is not None else "") or ""
    d = comp.get("D_directive")
    d_str = (d or "").strip() if d is not None else ""
    o = comp.get("O_output_schema")
    oschema: str | None
    if o is not None and str(o).strip():
        oschema = str(o).strip()
    else:
        oschema = None
    ex_s = _format_examples(comp.get("E_examples"))
    cons_s = _format_constraints(comp.get("Ctx_constraints"))
    return {
        "system": system,
        "instruction": d_str if d_str else None,
        "context": None,
        "constraints": cons_s if cons_s.strip() else None,
        "examples": ex_s if ex_s.strip() else None,
        "output_schema": oschema,
    }


def components_to_prompt_document(
    comp: dict[str, Any],
    *,
    prompt_id: str,
    row_meta: dict[str, Any],
) -> PromptDocument:
    dec = version_components_to_decomposition(comp)
    kw = decomposed_to_prompt_document_fields(dec)
    meta = {**row_meta, "source": "prompt_edit_pairs_jsonl"}
    return PromptDocument(id=prompt_id, name=prompt_id, metadata=meta, **kw)


def _assessment_for_profile(
    before_base: PromptDocument,
    after_base: PromptDocument,
    operator_codes: list[str],
    profile: dict[str, str],
    source_path: str,
) -> dict[str, Any]:
    b = apply_model_profile(
        before_base,
        snapshot=profile["snapshot"],
        tier=profile["tier"],
        profile_id=profile["id"],
    )
    a = apply_model_profile(
        after_base,
        snapshot=profile["snapshot"],
        tier=profile["tier"],
        profile_id=profile["id"],
    )
    sp = f"{source_path}#{profile['id']}"
    va, fb = run_assessment_for_pair(
        b,
        a,
        operator_codes,
        source_path=sp,
    )
    vb = get_semver_from_doc(b)
    if va:
        label = va.label
        commit_note = note_dict_with_operators(
            assessment_to_note_dict(va, run_llm=True),
            operator_codes,
        )
        out: dict[str, Any] = {
            "model_id": profile["id"],
            "tier": profile["tier"],
            "model_snapshot": profile["snapshot"],
            "label": label,
            "version_before": vb,
            "version_after": bump_semver(vb, str(label or "patch")),
            "commit_note": commit_note,
        }
    else:
        label = str((fb or {}).get("label", "patch"))
        merged = dict(fb or {})
        merged["operators"] = list(operator_codes)
        out = {
            "model_id": profile["id"],
            "tier": profile["tier"],
            "model_snapshot": profile["snapshot"],
            "label": label,
            "version_before": vb,
            "version_after": bump_semver(vb, str(label or "patch")),
            "commit_note": merged,
        }
        if (fb or {}).get("error"):
            out["assessment_fallback_error"] = (fb or {}).get("error")
    return out


def _one_jsonl_line(
    row_index: int,
    row: dict[str, Any],
    after_doc: PromptDocument,
    before_doc: PromptDocument,
    *,
    operator_codes: list[str],
    operator_source: str,
    profile: dict[str, str],
    source_path: str,
) -> dict[str, Any]:
    """Single output record: one row in JSONL = one (dataset pair × model)."""
    prompt_id = after_doc.id or f"row_{row_index}"
    prof_out = _assessment_for_profile(
        before_doc, after_doc, operator_codes, profile, source_path
    )
    edit = row.get("edit_applied_to_get_version_2") or {}
    if not isinstance(edit, dict):
        edit = {}

    return {
        "row_index": row_index,
        "dataset": row.get("dataset"),
        "edit_meta": {
            "id": edit.get("id"),
            "name": edit.get("name"),
            "base_prompt_key": edit.get("base_prompt_key"),
        },
        "gold_operator": (edit.get("operator") or "").strip() or None,
        "prompt_id": prompt_id,
        "operators_used": list(operator_codes),
        "operator_source": operator_source,
        "source_path": f"{source_path}#{profile['id']}",
        "pipeline": {
            "decompose": "structured_components_jsonl",
            "assessment": "run_assessment_for_pair",
        },
        **prof_out,
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_IN,
        dest="input_path",
        help="Input JSONL",
    )
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output JSONL")
    ap.add_argument("--limit", type=int, default=None, help="Max rows to process")
    ap.add_argument(
        "--start-row",
        type=int,
        default=0,
        help="0-based index in JSONL to start from",
    )
    ap.add_argument("--append", action="store_true", help="Append to --out")
    ap.add_argument(
        "--no-progress",
        action="store_true",
        help="Disable Rich progress bar (e.g. CI logs)",
    )
    ap.add_argument(
        "--profile-ids",
        type=str,
        default=None,
        metavar="IDS",
        help=(
            "Comma-separated profile ids to run (default: all). "
            "E.g. gemini-2.5-pro,gemini-2.5-flash,gemini-2.5-flash-lite,llama-3.1-8b-instant"
        ),
    )
    ap.add_argument(
        "--llm-detect-operators",
        action="store_true",
        help=(
            "Call diff_prompts (LLM) to detect E1–E20 instead of using "
            "edit_applied_to_get_version_2.operator from the JSONL. Slower; for ablations only."
        ),
    )
    args = ap.parse_args()

    if not args.input_path.exists():
        raise SystemExit(f"Input not found: {args.input_path}")

    _load_prompt_tool_dotenv()

    from modules.module3_semantic_engine.azure_decompose import get_azure_openai_client

    try:
        azure_client = get_azure_openai_client()
    except ImportError as e:
        raise SystemExit(str(e)) from e
    except ValueError as e:
        raise SystemExit(
            f"{e}\nSet AZURE_OPENAI_API_KEY (see .env in prompt-versioning-tool)."
        ) from e

    all_rows = _load_jsonl(args.input_path)
    start = max(0, args.start_row)
    slice_rows = all_rows[start:]
    if args.limit is not None:
        slice_rows = slice_rows[: args.limit]

    id_parts = (
        [x.strip() for x in args.profile_ids.split(",")]
        if (args.profile_ids or "").strip()
        else None
    )
    profiles = _select_profiles(DEFAULT_MODEL_PROFILES, id_parts)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_mode = "a" if args.append else "w"
    n_ok = 0
    n_err = 0

    pairs = list(enumerate(slice_rows, start=start))
    n_prof = len(profiles)
    # One progress step = one output JSONL line (one model assessment)
    total_steps = max(0, len(pairs) * n_prof)

    from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn, TimeElapsedColumn

    progress_cm = (
        nullcontext()
        if args.no_progress
        else Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
        )
    )

    def _advance(p: Any, tid: Any, n: int) -> None:
        if p is not None and tid is not None:
            p.update(tid, advance=n)

    with progress_cm as progress:
        task_id: Any = None
        if not args.no_progress and progress is not None:
            task_id = progress.add_task(
                "[cyan]Per-model assessments (1 line = 1 model)[/]", total=total_steps
            )

        with args.out.open(out_mode, encoding="utf-8") as f_out:
            for row_index, row in pairs:
                v1 = row.get("version_1_components")
                v2 = row.get("version_2_components")
                if not isinstance(v1, dict) or not isinstance(v2, dict):
                    f_out.write(
                        json.dumps(
                            {
                                "row_index": row_index,
                                "error": "missing version_1_components or version_2_components",
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    n_err += 1
                    _advance(progress, task_id, n_prof)
                    continue
                v2id = (v2.get("prompt_id") or "").strip() or f"v2_{row_index}"
                ds = (row.get("dataset") or "").strip() or "unknown"
                prompt_id = f"{ds}/{v2id}"
                em = row.get("edit_applied_to_get_version_2")
                eid = (em or {}).get("id") if isinstance(em, dict) else None
                row_meta = {
                    "dataset": ds,
                    "edit_id": eid,
                    "v1_hash": v1.get("hash"),
                    "v2_hash": v2.get("hash"),
                }
                try:
                    before = components_to_prompt_document(
                        v1, prompt_id=f"{prompt_id}::before", row_meta=row_meta
                    )
                    after = components_to_prompt_document(
                        v2, prompt_id=prompt_id, row_meta=row_meta
                    )
                    source_path = f"EVALUATION/{prompt_id}"

                    if args.llm_detect_operators:
                        ad = (os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()
                        if not ad:
                            raise SystemExit("Set AZURE_OPENAI_DEPLOYMENT.")
                        dr = diff_prompts(
                            before,
                            after,
                            use_llm_operators=True,
                            azure_client=azure_client,
                            azure_deployment=ad,
                        )
                        op_codes: list[str] = list(dr.operators)
                        op_source = "llm_diff_prompts"
                    else:
                        op_codes = _gold_operator_codes(row)
                        op_source = "dataset_gold"

                    for p in profiles:
                        try:
                            rec = _one_jsonl_line(
                                row_index,
                                row,
                                after,
                                before,
                                operator_codes=op_codes,
                                operator_source=op_source,
                                profile=p,
                                source_path=source_path,
                            )
                            f_out.write(
                                json.dumps(rec, ensure_ascii=False, default=str) + "\n"
                            )
                            f_out.flush()
                            n_ok += 1
                        except Exception as ex:
                            f_out.write(
                                json.dumps(
                                    {
                                        "row_index": row_index,
                                        "prompt_id": prompt_id,
                                        "model_id": p.get("id"),
                                        "error": str(ex),
                                        "error_type": type(ex).__name__,
                                    },
                                    ensure_ascii=False,
                                )
                                + "\n"
                            )
                            n_err += 1
                        _advance(progress, task_id, 1)
                except Exception as ex:
                    f_out.write(
                        json.dumps(
                            {
                                "row_index": row_index,
                                "prompt_id": prompt_id,
                                "error": str(ex),
                                "error_type": type(ex).__name__,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    n_err += 1
                    # Row failed before per-profile loop: catch up n_prof step slots
                    _advance(progress, task_id, n_prof)

    print(f"Wrote {n_ok} records to {args.out}" + (f" ({n_err} error rows)" if n_err else ""))


if __name__ == "__main__":
    main()
