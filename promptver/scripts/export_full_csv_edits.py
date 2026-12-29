#!/usr/bin/env python3
"""Export E1–E20 operator edits for every row of tests/unit/full.csv.

Each row is Prompt A = `old`, Prompt B = `new`. Decomposition modes:

- ``heuristic`` (default): ``unstructured_decompose`` (regex / headings).
- ``azure``: Azure OpenAI GPT-4o MDE JSON (P, H, M, C, T, Purpose_of_Change) — **two** calls per row
  (old and new separately; component boundaries can drift).
- ``azure-paired``: Same model, **one** call per row for both prompts (aligned boundaries).
  Set ``AZURE_OPENAI_API_KEY``; optional endpoint/deployment env vars.
  Requires: ``pip install openai`` (or ``pip install -e '.[decompose]'``).
- ``gemini``: Google Gemini via REST (``aiplatform.googleapis.com/.../models/{model}:generateContent``).
  Set ``GEMINI_API_KEY`` or ``GOOGLE_API_KEY``; optional ``GEMINI_MODEL`` (default ``gemini-2.5-pro``),
  ``GEMINI_API_BASE``, ``GEMINI_READ_TIMEOUT_SECONDS`` (default 600), ``GEMINI_HTTP_RETRIES`` (default 3).
  Uses ``httpx`` (already a project dependency).
- ``flat``: whole blob in Directive only (``--flat-prompt``).

- **Operator classification** defaults to **Azure GPT-4o** (batch JSON); use ``--operators-heuristic``
  for rules + NLI only. Set ``AZURE_OPENAI_API_KEY`` (see ``.env.example``); ``pip install openai``.
- **Unified P-slot classification**: ``--operators-unified`` with ``--decompose azure``, ``azure-paired``,
  or ``gemini`` uses ``Benchmarking_solution/operator_classify_prompt.py`` (one JSON call per row for R,D,C_tx,E,O).

Usage:
  export AZURE_OPENAI_API_KEY=...  # never commit keys
  python scripts/export_full_csv_edits.py --decompose azure --decompose-cache /tmp/dec_cache.json
  export GEMINI_API_KEY=...
  python scripts/export_full_csv_edits.py --decompose gemini --decompose-cache /tmp/gem_cache.json
  python scripts/export_full_csv_edits.py [--decompose heuristic] [--csv PATH] [--out PATH]

Output: JSON Lines. Each line includes ``components_old`` / ``components_new``, ``edits``,
and optional ``decompose_errors`` when Azure/Gemini fails for a side.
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

from config.operators import OPERATOR_BY_CODE, OPERATOR_CHANGE_TYPE
from core.models import DetectedOperator, PromptDocument
from modules.module3_semantic_engine.differ import compare_components
from modules.module3_semantic_engine.operator_detector import (
    _operators_for_item,
    detect_operators,
    resolve_use_llm,
)
from modules.module3_semantic_engine.unstructured_decompose import (
    decompose_unstructured_prompt,
    decomposed_to_prompt_document_fields,
)

DEFAULT_CSV = REPO_ROOT / "tests" / "unit" / "full.csv"
DEFAULT_OUT = REPO_ROOT / "tests" / "unit" / "full.csv.edits.jsonl"

# Map PromptDocument component keys -> user's target_component letters
COMPONENT_TO_TARGET: dict[str, str] = {
    "system": "R",
    "instruction": "D",
    "context": "Ctx",
    "constraints": "C",
    "examples": "E",
    "output_schema": "O",
    "hyperparameters": "H",
    "model_snapshot": "M",
    "context_schema": "Ctx",
    "test_set": "T",
    "metrics": "T",
}


def _truncate(s: str | None, max_len: int) -> str:
    if not s:
        return ""
    t = s
    if len(t) <= max_len:
        return t
    return t[: max_len - 3] + "..."


def _text_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _cached_decompose(
    text: str,
    *,
    cache: dict[str, dict[str, Any]] | None,
    decompose_fn,
) -> dict[str, Any]:
    """Run decompose_fn(text), optionally memoized by UTF-8 SHA-256 of text."""
    key = _text_hash(text)
    if cache is not None and key in cache:
        return dict(cache[key])
    out = decompose_fn(text)
    # Do not cache failures so a later run can retry the same text.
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


def _docs_from_row(
    row: dict,
    row_index: int,
    *,
    flat_prompt: bool,
    decompose_mode: str,
    azure_client: Any | None,
    azure_deployment: str,
    gemini_api_key: str | None,
    gemini_model: str,
    gemini_timeout: float | None,
    cache: dict[str, dict[str, Any]] | None,
) -> tuple[PromptDocument, PromptDocument, dict, dict]:
    """Build before/after PromptDocuments and return raw decomposition dicts for export."""
    commit = (row.get("commit") or "").strip() or f"row_{row_index}"
    name = (row.get("project_file") or "")[:200]
    old_t = row.get("old") or ""
    new_t = row.get("new") or ""

    if flat_prompt:
        dec_old = {
            "system": "",
            "instruction": old_t.strip(),
            "context": "",
            "constraints": "",
            "examples": "",
            "output_schema": None,
        }
        dec_new = {
            "system": "",
            "instruction": new_t.strip(),
            "context": "",
            "constraints": "",
            "examples": "",
            "output_schema": None,
        }
    elif decompose_mode == "azure":
        from modules.module3_semantic_engine.azure_decompose import decompose_with_gpt4o

        def _az(t: str) -> dict[str, Any]:
            return decompose_with_gpt4o(
                t,
                client=azure_client,
                deployment=azure_deployment,
            )

        dec_old = _cached_decompose(old_t, cache=cache, decompose_fn=_az)
        dec_new = _cached_decompose(new_t, cache=cache, decompose_fn=_az)
    elif decompose_mode == "azure-paired":
        from modules.module3_semantic_engine.azure_decompose import decompose_pair_with_gpt4o

        def _pair() -> tuple[dict[str, Any], dict[str, Any]]:
            return decompose_pair_with_gpt4o(
                old_t,
                new_t,
                client=azure_client,
                deployment=azure_deployment,
            )

        dec_old, dec_new = _cached_decompose_pair(old_t, new_t, cache=cache, pair_fn=_pair)
    elif decompose_mode == "gemini":
        from modules.module3_semantic_engine.gemini_decompose import decompose_with_gemini

        def _gm(t: str) -> dict[str, Any]:
            return decompose_with_gemini(
                t,
                api_key=gemini_api_key,
                model=gemini_model,
                timeout_seconds=gemini_timeout,
            )

        dec_old = _cached_decompose(old_t, cache=cache, decompose_fn=_gm)
        dec_new = _cached_decompose(new_t, cache=cache, decompose_fn=_gm)
    else:
        dec_old = decompose_unstructured_prompt(old_t)
        dec_new = decompose_unstructured_prompt(new_t)

    kw_old = decomposed_to_prompt_document_fields(dec_old)
    kw_new = decomposed_to_prompt_document_fields(dec_new)
    before = PromptDocument(id=commit, name=name, **kw_old)
    after = PromptDocument(id=commit, name=name, **kw_new)
    return before, after, dec_old, dec_new


def _edits_for_row(
    cc,
    snippet_len: int,
    *,
    use_llm: bool | None = None,
    azure_client: Any | None = None,
    azure_deployment: str | None = None,
    precomputed_ops: list[DetectedOperator] | None = None,
    justification_mode: str = "default",
) -> list[dict]:
    """Build edit dicts from component changes (one or more per changed component).

    ``use_llm``: ``None`` = default (GPT-4o when configured); ``False`` = rules + NLI only.
    ``precomputed_ops``: if set, skip ``detect_operators`` and use this list (unified classifier).
    ``justification_mode``: ``unified`` uses each operator's ``rationale`` when present.
    """
    if precomputed_ops is not None:
        all_ops = precomputed_ops
        intent_llm = justification_mode == "unified"
    else:
        all_ops = detect_operators(
            cc,
            use_llm=use_llm,
            azure_client=azure_client,
            deployment=azure_deployment,
        )
        intent_llm = resolve_use_llm(use_llm)

    out: list[dict] = []
    for item in cc.items:
        if not item.changed:
            continue
        before_s = item.before_text or ""
        after_s = item.after_text or ""
        if item.formatting_only:
            op_code = "E17"
            op = OPERATOR_BY_CODE.get(op_code)
            out.append(
                {
                    "edit_id": op_code,
                    "edit_name": op.name if op else "Formatting Change",
                    "change_type": OPERATOR_CHANGE_TYPE.get(op_code, "Formatting"),
                    "target_component": COMPONENT_TO_TARGET.get(item.component, item.component),
                    "description": (op.description if op else "Whitespace or layout only."),
                    "before": _truncate(before_s, snippet_len),
                    "after": _truncate(after_s, snippet_len),
                    "justification": "Formatting-only delta between Prompt A and Prompt B.",
                }
            )
            continue

        ops = [o for o in all_ops if o.component == item.component]
        if not ops:
            ops = _operators_for_item(item)

        for op in ops:
            meta = OPERATOR_BY_CODE.get(op.code)
            change_type = OPERATOR_CHANGE_TYPE.get(op.code, "Modification")
            desc = meta.description if meta else op.code
            rat = (op.rationale or "").strip() if op.rationale else ""
            if justification_mode == "unified" and rat:
                just = rat
            elif intent_llm:
                if op.is_rephrase:
                    just = (
                        f"{op.code} on component '{item.component}': GPT-4o indicates same meaning "
                        f"(confidence {op.confidence:.3f})."
                    )
                else:
                    just = (
                        f"{op.code} on component '{item.component}' "
                        f"(GPT-4o confidence {op.confidence:.3f})."
                    )
            elif op.is_rephrase:
                just = (
                    f"{op.code} on component '{item.component}': NLI indicates same meaning "
                    f"(confidence {op.confidence:.3f})."
                )
            else:
                just = (
                    f"{op.code} on component '{item.component}' (confidence {op.confidence:.3f})."
                )
            out.append(
                {
                    "edit_id": op.code,
                    "edit_name": meta.name if meta else op.code,
                    "change_type": change_type,
                    "target_component": COMPONENT_TO_TARGET.get(item.component, item.component),
                    "description": desc,
                    "before": _truncate(before_s, snippet_len),
                    "after": _truncate(after_s, snippet_len),
                    "justification": just,
                }
            )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="Path to full.csv")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="JSONL output path")
    ap.add_argument("--limit", type=int, default=None, help="Process at most N rows")
    ap.add_argument(
        "--snippet-len",
        type=int,
        default=6000,
        help="Max chars for before/after snippets (full prompts can be very long).",
    )
    ap.add_argument(
        "--flat-prompt",
        action="store_true",
        help="Do not decompose: put entire old/new text in instruction (Directive) only.",
    )
    ap.add_argument(
        "--decompose",
        choices=("heuristic", "azure", "azure-paired", "gemini"),
        default="heuristic",
        help="How to split R/D/C/E/O before operator detection (ignored with --flat-prompt).",
    )
    ap.add_argument(
        "--decompose-cache",
        type=Path,
        default=None,
        help="JSON file: load/save LLM decomposition by SHA-256 of prompt text (azure/gemini modes).",
    )
    ap.add_argument(
        "--azure-deployment",
        type=str,
        default=None,
        help="Azure deployment name (env AZURE_OPENAI_DEPLOYMENT).",
    )
    ap.add_argument(
        "--gemini-api-key",
        type=str,
        default=None,
        help="Gemini API key (or set GEMINI_API_KEY / GOOGLE_API_KEY).",
    )
    ap.add_argument(
        "--gemini-model",
        type=str,
        default=None,
        help="Gemini model id (default: env GEMINI_MODEL or gemini-2.5-pro).",
    )
    ap.add_argument(
        "--gemini-timeout",
        type=float,
        default=None,
        metavar="SECONDS",
        help="HTTP read timeout for Gemini (default: env GEMINI_READ_TIMEOUT_SECONDS or 600).",
    )
    ap.add_argument(
        "--operators-heuristic",
        action="store_true",
        help="Use rules + NLI only for E1–E20 (no GPT-4o). Default is GPT-4o with API fallback.",
    )
    ap.add_argument(
        "--operators-unified",
        action="store_true",
        help=(
            "Use unified P-slot classifier (Benchmarking_solution/operator_classify_prompt.py). "
            "Requires --decompose azure or gemini (same API as decomposition)."
        ),
    )
    ap.add_argument(
        "--operators-llm",
        action="store_true",
        help="Deprecated: GPT-4o is the default for operators. Ignored.",
    )
    args = ap.parse_args()

    if not args.csv.exists():
        raise SystemExit(f"CSV not found: {args.csv}")

    if args.operators_unified and args.operators_heuristic:
        raise SystemExit("Use only one of --operators-unified and --operators-heuristic.")

    args.out.parent.mkdir(parents=True, exist_ok=True)

    flat = args.flat_prompt
    decompose_mode = "flat" if flat else args.decompose
    if args.operators_unified and decompose_mode not in ("azure", "azure-paired", "gemini"):
        raise SystemExit(
            "--operators-unified requires --decompose azure, azure-paired, or gemini "
            "(not heuristic or --flat-prompt)."
        )
    cache: dict[str, dict[str, Any]] = {}
    if not flat and decompose_mode in ("azure", "azure-paired", "gemini") and args.decompose_cache is not None:
        cache = _load_decompose_cache(args.decompose_cache)

    azure_client: Any | None = None
    azure_deployment = (args.azure_deployment or os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()

    gemini_api_key = (args.gemini_api_key or "").strip() or None
    gemini_model = (
        (args.gemini_model or os.environ.get("GEMINI_MODEL") or "gemini-2.5-pro").strip()
    )

    if not flat and decompose_mode in ("azure", "azure-paired"):
        from modules.module3_semantic_engine.azure_decompose import get_azure_openai_client

        try:
            azure_client = get_azure_openai_client()
        except ImportError as e:
            raise SystemExit(str(e)) from e
        except ValueError as e:
            raise SystemExit(
                f"{e}\nSet AZURE_OPENAI_API_KEY in the environment (do not commit API keys)."
            ) from e

    if not flat and decompose_mode == "gemini":
        from modules.module3_semantic_engine.gemini_decompose import get_gemini_api_key

        try:
            get_gemini_api_key(api_key=gemini_api_key)
        except ValueError as e:
            raise SystemExit(
                f"{e}\nSet GEMINI_API_KEY or GOOGLE_API_KEY (do not commit API keys)."
            ) from e

    n = 0
    try:
        with args.csv.open(encoding="utf-8", newline="") as f_in, args.out.open(
            "w", encoding="utf-8"
        ) as f_out:
            reader = csv.DictReader(f_in)
            for enum_index, row in enumerate(reader):
                if args.limit is not None and n >= args.limit:
                    break
                raw_ri = (row.get("row_index") or "").strip()
                if raw_ri:
                    try:
                        row_index = int(float(raw_ri))
                    except ValueError:
                        row_index = enum_index
                else:
                    row_index = enum_index
                before_doc, after_doc, dec_old, dec_new = _docs_from_row(
                    row,
                    row_index,
                    flat_prompt=flat,
                    decompose_mode=decompose_mode,
                    azure_client=azure_client,
                    azure_deployment=azure_deployment,
                    gemini_api_key=gemini_api_key,
                    gemini_model=gemini_model,
                    gemini_timeout=args.gemini_timeout,
                    cache=cache if decompose_mode in ("azure", "azure-paired", "gemini") else None,
                )
                cc = compare_components(before_doc, after_doc)
                if args.operators_unified:
                    from modules.module3_semantic_engine.unified_operator_detect import (
                        detect_operators_unified_for_row,
                    )

                    unified_backend = "azure" if decompose_mode == "azure-paired" else decompose_mode
                    pre = detect_operators_unified_for_row(
                        cc,
                        dec_old,
                        dec_new,
                        backend=unified_backend,
                        azure_client=azure_client,
                        azure_deployment=azure_deployment,
                        gemini_api_key=gemini_api_key,
                        gemini_model=gemini_model,
                        gemini_timeout=args.gemini_timeout,
                    )
                    edits = _edits_for_row(
                        cc,
                        args.snippet_len,
                        use_llm=False,
                        precomputed_ops=pre,
                        justification_mode="unified",
                    )
                else:
                    edits = _edits_for_row(
                        cc,
                        args.snippet_len,
                        use_llm=(False if args.operators_heuristic else None),
                        azure_client=azure_client,
                        azure_deployment=azure_deployment,
                    )
                decompose_errors: list[dict[str, str]] = []
                if err := dec_old.get("error"):
                    decompose_errors.append({"side": "old", "error": str(err)})
                if err := dec_new.get("error"):
                    decompose_errors.append({"side": "new", "error": str(err)})

                if flat:
                    mapping_note = "Flat mode: entire prompt in instruction (D) only."
                elif decompose_mode == "azure":
                    mapping_note = (
                        "Azure OpenAI GPT-4o decomposition (R/D/C/E/O), two calls per row; "
                        "operators on non-empty components that changed."
                    )
                elif decompose_mode == "azure-paired":
                    mapping_note = (
                        "Azure OpenAI GPT-4o paired decomposition (one call per row); "
                        "operators on non-empty components that changed."
                    )
                elif decompose_mode == "gemini":
                    mapping_note = (
                        "Google Gemini MDE JSON decomposition (R/D/C_tx/E/O + H/M/C/T); "
                        "operators on non-empty components that changed."
                    )
                else:
                    mapping_note = (
                        "Heuristic R/D/C/E/O decomposition (unstructured_decompose); "
                        "operators only on non-empty components that changed."
                    )

                if args.operators_unified:
                    mapping_note = (
                        f"{mapping_note} Operators: unified P-slot classifier "
                        "(Benchmarking_solution/operator_classify_prompt.py)."
                    )
                elif args.operators_llm:
                    mapping_note = (
                        f"{mapping_note} Operators: Azure GPT-4o batch classification."
                    )

                record = {
                    "row_index": row_index,
                    "project_file": row.get("project_file"),
                    "commit": row.get("commit"),
                    "commit_message": row.get("commit_message"),
                    "date": row.get("date"),
                    "similarity": row.get("similarity"),
                    "prompt_length_old": row.get("prompt_length_old"),
                    "prompt_length_new": row.get("prompt_length_new"),
                    "decompose_mode": decompose_mode,
                    "operators_llm": bool(args.operators_llm),
                    "operators_unified": bool(args.operators_unified),
                    "mapping_note": mapping_note,
                    "components_old": dec_old,
                    "components_new": dec_new,
                    "edits": edits,
                }
                if decompose_errors:
                    record["decompose_errors"] = decompose_errors
                f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
                n += 1
                if (
                    decompose_mode in ("azure", "azure-paired", "gemini")
                    and args.decompose_cache is not None
                    and n % 25 == 0
                ):
                    _save_decompose_cache(args.decompose_cache, cache)
    finally:
        if decompose_mode in ("azure", "azure-paired", "gemini") and args.decompose_cache is not None:
            _save_decompose_cache(args.decompose_cache, cache)

    print(f"Wrote {n} records to {args.out}")


if __name__ == "__main__":
    main()
