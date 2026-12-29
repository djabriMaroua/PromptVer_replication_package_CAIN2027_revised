#!/usr/bin/env python3
"""Evaluate rows of EVALUATION/prompts_before_after.csv with the same LLM pipeline as a commit.

For each row (before_prompt → after_prompt):

1. **Decomposition** (``--decompose-mode``):
   - ``yaml`` (default): deterministic parse of the CSV export layout (SYSTEM / USER sections and
     ``--- DIRECTIVE ---`` markers). No LLM; avoids ghost E3/E6 from inconsistent two-call Azure splits.
   - ``llm-paired``: single Azure call for both sides (:func:`decompose_pair_with_gpt4o`).
   - ``llm-single``: two separate Azure calls (legacy; can disagree across sides).
2. **Diff / operators**: ``diff_prompts(..., use_llm_operators=True)`` — GPT-4o E1–E20, not rules-only.
3. **Versioning assessment** (as ``commit_service``): ``run_assessment_for_pair`` — η/μ/ξ/δ, consistency
   checks (LLM where applicable), combined δ+diagnostic reasoning.

Output: **JSON Lines**; each record includes ``diff_result`` and ``commit_note`` (same shape as
``assessment_to_note_dict`` + operators), plus semver preview.

Requires: ``AZURE_OPENAI_API_KEY`` (and optional endpoint/deployment). Optional ``--decompose-cache``
JSON file to cache decomposition (per-text for ``llm-single``, ``pair:…`` keys for ``llm-paired``).

Usage::

  cd prompt-versioning-tool
  export AZURE_OPENAI_API_KEY=...
  python scripts/eval_prompts_before_after_jsonl.py \\
    --csv EVALUATION/prompts_before_after.csv \\
    --out EVALUATION/prompts_before_after.llm_analysis.jsonl \\
    --decompose-mode yaml \\
    --decompose-cache /tmp/prompt_eval_dec_cache.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from core.models import PromptDocument
from modules.module3_semantic_engine.differ import diff_prompts
from modules.module3_semantic_engine.unstructured_decompose import decomposed_to_prompt_document_fields
from services.versioning_workflow import (
    assessment_to_note_dict,
    bump_semver,
    get_semver_from_doc,
    note_dict_with_operators,
    run_assessment_for_pair,
)

DEFAULT_CSV = REPO_ROOT / "EVALUATION" / "prompts_before_after.csv"
DEFAULT_OUT = REPO_ROOT / "EVALUATION" / "prompts_before_after.llm_analysis.jsonl"


def _find_row_index_for_prompt_id(csv_path: Path, target_id: str) -> int:
    """0-based data row index (after header) of the first row whose prompt_id equals target_id."""
    want = (target_id or "").strip()
    if not want:
        raise SystemExit("--start-from-prompt-id requires a non-empty id")
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            pid = (row.get("prompt_id") or "").strip()
            if pid == want:
                return i
    raise SystemExit(f"No row with prompt_id={want!r} in {csv_path}")


def _text_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _load_decompose_cache(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        raw = json.load(f)
    return raw if isinstance(raw, dict) else {}


def _save_decompose_cache(path: Path | None, data: dict[str, dict[str, Any]]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def _cached_decompose(
    text: str,
    *,
    cache: dict[str, dict[str, Any]] | None,
    decompose_fn,
) -> dict[str, Any]:
    key = _text_hash(text)
    if cache is not None and key in cache:
        return dict(cache[key])
    out = decompose_fn(text)
    if cache is not None and not out.get("error"):
        cache[key] = dict(out)
    return out


def _pair_cache_key(old_t: str, new_t: str) -> str:
    return f"pair:{_text_hash(old_t)}:{_text_hash(new_t)}"


def _cached_decompose_pair(
    old_t: str,
    new_t: str,
    *,
    cache: dict[str, dict[str, Any]] | None,
    pair_fn,
) -> tuple[dict[str, Any], dict[str, Any]]:
    key = _pair_cache_key(old_t, new_t)
    if cache is not None:
        hit = cache.get(key)
        if isinstance(hit, dict) and "before" in hit and "after" in hit:
            return dict(hit["before"]), dict(hit["after"])
    dec_old, dec_new = pair_fn()
    if cache is not None and not dec_old.get("error") and not dec_new.get("error"):
        cache[key] = {"before": dict(dec_old), "after": dict(dec_new)}
    return dec_old, dec_new


def _docs_from_csv_row(
    row: dict[str, str],
    *,
    prompt_id: str,
    azure_client: Any,
    azure_deployment: str,
    cache: dict[str, dict[str, Any]] | None,
    decompose_mode: str,
) -> tuple[PromptDocument, PromptDocument, dict[str, Any], dict[str, Any]]:
    from modules.module3_semantic_engine.azure_decompose import (
        decompose_pair_with_gpt4o,
        decompose_with_gpt4o,
    )
    from modules.module3_semantic_engine.evaluation_export_decompose import (
        decompose_from_evaluation_export,
    )

    old_t = row.get("before_prompt") or ""
    new_t = row.get("after_prompt") or ""

    if decompose_mode == "yaml":

        def _ym(t: str) -> dict[str, Any]:
            return decompose_from_evaluation_export(t)

        dec_old = _cached_decompose(old_t, cache=cache, decompose_fn=_ym)
        dec_new = _cached_decompose(new_t, cache=cache, decompose_fn=_ym)
    elif decompose_mode == "llm-paired":

        def _pair() -> tuple[dict[str, Any], dict[str, Any]]:
            return decompose_pair_with_gpt4o(
                old_t,
                new_t,
                client=azure_client,
                deployment=azure_deployment,
            )

        dec_old, dec_new = _cached_decompose_pair(old_t, new_t, cache=cache, pair_fn=_pair)
    else:

        def _az(t: str) -> dict[str, Any]:
            return decompose_with_gpt4o(t, client=azure_client, deployment=azure_deployment)

        dec_old = _cached_decompose(old_t, cache=cache, decompose_fn=_az)
        dec_new = _cached_decompose(new_t, cache=cache, decompose_fn=_az)

    kw_old = decomposed_to_prompt_document_fields(dec_old)
    kw_new = decomposed_to_prompt_document_fields(dec_new)
    before = PromptDocument(id=prompt_id, name=prompt_id, **kw_old)
    after = PromptDocument(id=prompt_id, name=prompt_id, **kw_new)
    return before, after, dec_old, dec_new


def _row_to_record(
    *,
    row_index: int,
    prompt_id: str,
    before_doc: PromptDocument,
    after_doc: PromptDocument,
    dec_old: dict[str, Any],
    dec_new: dict[str, Any],
    azure_client: Any,
    azure_deployment: str,
    include_decomposition: bool,
    decompose_mode: str,
) -> dict[str, Any]:
    diff_result = diff_prompts(
        before_doc,
        after_doc,
        use_llm_operators=True,
        azure_client=azure_client,
        azure_deployment=azure_deployment,
    )
    source_path = f"EVALUATION/{prompt_id}.yaml"
    va, fb = run_assessment_for_pair(
        before_doc,
        after_doc,
        diff_result.operators,
        source_path=source_path,
    )
    if va:
        diff_result.version_label = va.label
        commit_note = note_dict_with_operators(
            assessment_to_note_dict(va, run_llm=True),
            diff_result.operators,
        )
        assessment_error = None
    else:
        diff_result.version_label = str((fb or {}).get("label", diff_result.version_label or "patch"))
        merged = dict(fb or {})
        merged["operators"] = list(diff_result.operators)
        commit_note = merged
        assessment_error = (fb or {}).get("error")

    vb = get_semver_from_doc(before_doc)
    label_for_bump = str(diff_result.version_label or "patch")
    vafter = bump_semver(vb, label_for_bump)

    decompose_errors: list[dict[str, str]] = []
    if err := dec_old.get("error"):
        decompose_errors.append({"side": "before", "error": str(err)})
    if err := dec_new.get("error"):
        decompose_errors.append({"side": "after", "error": str(err)})

    record: dict[str, Any] = {
        "row_index": row_index,
        "prompt_id": prompt_id,
        "pipeline": {
            "decompose": (
                "evaluation_csv_yaml"
                if decompose_mode == "yaml"
                else ("azure_gpt4o_paired" if decompose_mode == "llm-paired" else "azure_gpt4o")
            ),
            "decompose_mode": decompose_mode,
            "operators_llm": True,
            "operators_use_llm_flag": True,
            "assessment": "run_assessment_for_pair",
        },
        "diff_result": diff_result.model_dump(mode="json"),
        "commit_note": commit_note,
        "version_before": vb,
        "version_after": vafter,
        "source_path": source_path,
    }
    if assessment_error:
        record["assessment_fallback_error"] = assessment_error
    if decompose_errors:
        record["decompose_errors"] = decompose_errors
    if include_decomposition:
        record["components_before"] = dec_old
        record["components_after"] = dec_new
    return record


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Input CSV path")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="JSONL output path")
    ap.add_argument("--limit", type=int, default=None, help="Process at most N rows")
    ap.add_argument(
        "--decompose-mode",
        choices=("yaml", "llm-paired", "llm-single"),
        default="yaml",
        help="yaml=parse CSV export layout (default); llm-paired=one Azure call for both; "
        "llm-single=two Azure calls (legacy).",
    )
    ap.add_argument(
        "--decompose-cache",
        type=Path,
        default=None,
        help="JSON file: load/save Azure decomposition by SHA-256 of prompt text",
    )
    ap.add_argument(
        "--azure-deployment",
        type=str,
        default=None,
        help="Azure deployment name (env AZURE_OPENAI_DEPLOYMENT)",
    )
    ap.add_argument(
        "--include-decomposition",
        action="store_true",
        help="Include components_before/components_after (large; off by default)",
    )
    ap.add_argument(
        "--start-row",
        type=int,
        default=0,
        help="Skip the first N data rows (after header); ignored if --start-from-prompt-id is set",
    )
    ap.add_argument(
        "--start-from-prompt-id",
        type=str,
        default=None,
        metavar="ID",
        help="Resume at the first CSV row with this prompt_id (e.g. dbpedia_E1); overrides --start-row",
    )
    ap.add_argument(
        "--append",
        action="store_true",
        help="Append to --out instead of overwriting (use when continuing a previous run)",
    )
    args = ap.parse_args()

    start_row = args.start_row
    if args.start_from_prompt_id is not None:
        start_row = _find_row_index_for_prompt_id(args.csv, args.start_from_prompt_id)

    if not args.csv.exists():
        raise SystemExit(f"CSV not found: {args.csv}")

    from modules.module3_semantic_engine.azure_decompose import get_azure_openai_client

    try:
        azure_client = get_azure_openai_client()
    except ImportError as e:
        raise SystemExit(str(e)) from e
    except ValueError as e:
        raise SystemExit(
            f"{e}\nSet AZURE_OPENAI_API_KEY (see .env.example). Heuristic decomposition is disabled."
        ) from e

    azure_deployment = (args.azure_deployment or os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()
    if not azure_deployment:
        raise SystemExit("Set AZURE_OPENAI_DEPLOYMENT.")

    cache: dict[str, dict[str, Any]] = {}
    if args.decompose_cache is not None:
        cache = _load_decompose_cache(args.decompose_cache)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_mode = "a" if args.append else "w"
    n = 0
    errors = 0
    try:
        with args.csv.open(encoding="utf-8-sig", newline="") as f_in, args.out.open(
            out_mode, encoding="utf-8"
        ) as f_out:
            reader = csv.DictReader(f_in)
            if reader.fieldnames:
                cleaned = {((f or "").replace("\ufeff", "").strip()) for f in reader.fieldnames}
                required = {"prompt_id", "before_prompt", "after_prompt"}
                missing = required - cleaned
                if missing:
                    raise SystemExit(
                        f"CSV must have columns prompt_id, before_prompt, after_prompt; missing {missing}"
                    )

            for enum_index, row in enumerate(reader):
                if enum_index < start_row:
                    continue
                if args.limit is not None and n >= args.limit:
                    break
                prompt_id = (row.get("prompt_id") or "").strip() or f"row_{enum_index}"
                try:
                    before_doc, after_doc, dec_old, dec_new = _docs_from_csv_row(
                        row,
                        prompt_id=prompt_id,
                        azure_client=azure_client,
                        azure_deployment=azure_deployment,
                        cache=cache,
                        decompose_mode=args.decompose_mode,
                    )
                    rec = _row_to_record(
                        row_index=enum_index,
                        prompt_id=prompt_id,
                        before_doc=before_doc,
                        after_doc=after_doc,
                        dec_old=dec_old,
                        dec_new=dec_new,
                        azure_client=azure_client,
                        azure_deployment=azure_deployment,
                        include_decomposition=args.include_decomposition,
                        decompose_mode=args.decompose_mode,
                    )
                    f_out.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
                    n += 1
                except RuntimeError as ex:
                    err_rec = {
                        "row_index": enum_index,
                        "prompt_id": prompt_id,
                        "error": str(ex),
                        "error_type": type(ex).__name__,
                    }
                    f_out.write(json.dumps(err_rec, ensure_ascii=False) + "\n")
                    errors += 1
                except Exception as ex:
                    err_rec = {
                        "row_index": enum_index,
                        "prompt_id": prompt_id,
                        "error": str(ex),
                        "error_type": type(ex).__name__,
                    }
                    f_out.write(json.dumps(err_rec, ensure_ascii=False) + "\n")
                    errors += 1

                if args.decompose_cache is not None and n > 0 and n % 25 == 0:
                    _save_decompose_cache(args.decompose_cache, cache)
    finally:
        if args.decompose_cache is not None:
            _save_decompose_cache(args.decompose_cache, cache)

    extra = f" (start_row={start_row}"
    if args.start_from_prompt_id:
        extra += f", from prompt_id={args.start_from_prompt_id!r}"
    extra += ", append)" if args.append else ")"
    print(
        f"Wrote {n} OK records to {args.out}" + (f" ({errors} error rows)" if errors else "") + f" {extra}"
    )


if __name__ == "__main__":
    main()
