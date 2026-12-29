"""
Decompose Theme4 CSV prompts into structured components using Azure GPT-4o or Google Gemini.

Reads the 'new' column (single text block), calls the MDE / promptware JSON framework
(P.R, P.D, P.C_tx, P.E, P.O, H, M, C runtime, T, Purpose_of_Change), stored as flat ``components`` plus ``framework``.
Writes results to a JSON file for use by test_consistency_theme4_csv.py.

Azure (``--backend azure``): same env as ``azure_decompose`` — AZURE_OPENAI_API_KEY, optional endpoint/deployment.

Gemini (``--backend gemini``): GEMINI_API_KEY or GOOGLE_API_KEY; optional GEMINI_MODEL (default gemini-2.5-pro), GEMINI_API_BASE.

Usage:
  pip install openai   # only for azure
  python scripts/decompose_prompts_theme4.py --backend gemini [--gemini-api-key KEY] [--limit N] [--output path]
  python scripts/decompose_prompts_theme4.py --backend azure [--api-key KEY] ...
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

# Add project root for imports
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.module3_semantic_engine.azure_decompose import (
    DEFAULT_DEPLOYMENT,
    decompose_with_gpt4o,
    get_azure_openai_client,
)
from modules.module3_semantic_engine.gemini_decompose import (
    DEFAULT_GEMINI_MODEL,
    decompose_with_gemini,
    get_gemini_api_key,
)

THEME4_CSV_PATH = PROJECT_ROOT / "tests" / "Feuille de calcul sans titre - Theme4 - Inconsistency.csv"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "tests" / "theme4_decomposed.json"


def get_azure_client(api_key_override: str | None = None):
    """Build Azure OpenAI client from env or api_key_override."""
    try:
        return get_azure_openai_client(api_key=api_key_override)
    except ImportError as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)
    except ValueError:
        print("AZURE_OPENAI_API_KEY is not set.", file=sys.stderr)
        print("  PowerShell: $env:AZURE_OPENAI_API_KEY = \"your-key\"", file=sys.stderr)
        print("  CMD:        set AZURE_OPENAI_API_KEY=your-key", file=sys.stderr)
        print("  Or pass:    --api-key your-key", file=sys.stderr)
        sys.exit(1)


def decompose_one_azure(client, prompt_text: str, deployment: str) -> dict:
    """Call GPT-4o to decompose a single prompt block into components."""
    return decompose_with_gpt4o(prompt_text, client=client, deployment=deployment)


def decompose_one_gemini(prompt_text: str, api_key: str | None, model: str) -> dict:
    return decompose_with_gemini(prompt_text, api_key=api_key, model=model)


def load_theme4_rows(path: Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Decompose Theme4 prompts with Azure or Gemini")
    parser.add_argument("--backend", choices=("azure", "gemini"), default="azure")
    parser.add_argument("--limit", type=int, default=0, help="Process only first N rows (0 = all)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path")
    parser.add_argument("--csv", type=Path, default=THEME4_CSV_PATH, help="Theme4 CSV path")
    parser.add_argument("--api-key", type=str, default=None, help="Azure OpenAI API key (or set AZURE_OPENAI_API_KEY)")
    parser.add_argument(
        "--gemini-api-key",
        type=str,
        default=None,
        help="Gemini API key (or set GEMINI_API_KEY / GOOGLE_API_KEY)",
    )
    parser.add_argument(
        "--gemini-model",
        type=str,
        default=None,
        help=f"Gemini model (default env GEMINI_MODEL or {DEFAULT_GEMINI_MODEL})",
    )
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"CSV not found: {args.csv}", file=sys.stderr)
        sys.exit(1)

    rows = load_theme4_rows(args.csv)
    if args.limit:
        rows = rows[: args.limit]

    azure_client = None
    deployment = os.environ.get("AZURE_OPENAI_DEPLOYMENT", DEFAULT_DEPLOYMENT)
    gemini_key: str | None = None
    gemini_model = (args.gemini_model or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()

    if args.backend == "azure":
        azure_client = get_azure_client(api_key_override=args.api_key)
    else:
        try:
            gemini_key = get_gemini_api_key(api_key=(args.gemini_api_key or "").strip() or None)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            print("  Or pass: --gemini-api-key your-key", file=sys.stderr)
            sys.exit(1)

    results = []
    for i, row in enumerate(rows):
        new_text = (row.get("new") or "").strip()
        row_id = row.get("id", row.get("annotation_id", str(i)))
        if args.backend == "azure":
            comp = decompose_one_azure(azure_client, new_text, deployment)
        else:
            comp = decompose_one_gemini(new_text, gemini_key, gemini_model)
        results.append({
            "row_index": i,
            "id": row_id,
            "annotation_id": row.get("annotation_id"),
            "project_file": row.get("project_file"),
            "inconsistency": (row.get("inconsistency") or "").strip(),
            "components": {
                "system": comp.get("system") or "",
                "instruction": comp.get("instruction") or "",
                "context": comp.get("context") or "",
                "constraints": comp.get("constraints") or "",
                "examples": comp.get("examples") or "",
                "output_schema": comp.get("output_schema"),
                "hyperparameters": comp.get("hyperparameters"),
                "model_snapshot": comp.get("model_snapshot"),
                "test_set": comp.get("test_set"),
                "Purpose_of_Change": comp.get("Purpose_of_Change"),
            },
            "framework": comp.get("framework_raw"),
            "error": comp.get("error"),
        })
        if (i + 1) % 10 == 0:
            print(f"Processed {i + 1}/{len(rows)}", file=sys.stderr)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"Wrote {len(results)} decomposed prompts to {args.output}")


if __name__ == "__main__":
    main()
