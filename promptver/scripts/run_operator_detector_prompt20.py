#!/usr/bin/env python3
"""Run operator detector on prompt20edit_depth012.csv and print/save results.

Usage:
  python scripts/run_operator_detector_prompt20.py [--limit N] [--out results.json]
  --limit N   Process only first N unique edits (default: all)
  --out FILE  Write per-row results to JSON (optional)
"""
import argparse
import csv
import json
import sys
from pathlib import Path

# Add repo root for imports
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from core.models import PromptDocument
from modules.module3_semantic_engine.differ import compare_components
from modules.module3_semantic_engine.operator_detector import detect_operators

CSV_PATH = REPO_ROOT / "tests" / "unit" / "prompt20edit_depth012.csv"


def _row_to_doc(row: dict, doc_id: str = "") -> PromptDocument:
    def str_or_empty(v) -> str:
        if v is None:
            return ""
        return (v or "").strip()

    def parse_schema(v) -> dict | str | None:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        if isinstance(v, dict):
            return v
        s = (v or "").strip()
        if not s:
            return None
        try:
            return json.loads(s)
        except (json.JSONDecodeError, TypeError):
            return s

    return PromptDocument(
        id=doc_id or str_or_empty(row.get("prompt_id")),
        name=str_or_empty(row.get("prompt_id")),
        system=str_or_empty(row.get("role")),
        instruction=str_or_empty(row.get("directive")) or None,
        context=str_or_empty(row.get("constraints")) or None,
        examples=str_or_empty(row.get("examples")) or None,
        output_schema=parse_schema(row.get("output_schema")),
    )


def load_pairs(limit: int | None = None):
    parent_by_id = {}
    seen_child = set()
    children = []
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            pid = (row.get("prompt_id") or "").strip()
            is_baseline = (row.get("is_baseline") or "").strip().lower() == "true"
            parent_id = (row.get("parent_id") or "").strip()
            if is_baseline and pid and pid not in parent_by_id:
                parent_by_id[pid] = row
            elif parent_id and pid and pid not in seen_child:
                seen_child.add(pid)
                children.append(row)
    pairs = []
    for row in children:
        parent_id = (row.get("parent_id") or "").strip()
        expected = (row.get("operator_id") or "").strip()
        if not parent_id or not expected:
            continue
        parent_row = parent_by_id.get(parent_id)
        if not parent_row:
            continue
        pairs.append((parent_row, row, expected))
        if limit is not None and len(pairs) >= limit:
            break
    return pairs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None, help="Max number of edits to process")
    ap.add_argument("--out", type=str, default=None, help="Write results JSON to file")
    args = ap.parse_args()

    if not CSV_PATH.exists():
        print(f"CSV not found: {CSV_PATH}", file=sys.stderr)
        sys.exit(1)

    pairs = load_pairs(limit=args.limit)
    print(f"Processing {len(pairs)} parent->child edit pairs...")

    results = []
    for i, (parent_row, child_row, expected) in enumerate(pairs):
        before = _row_to_doc(parent_row, doc_id=parent_row.get("prompt_id"))
        after = _row_to_doc(child_row, doc_id=child_row.get("prompt_id"))
        cc = compare_components(before, after)
        ops = detect_operators(cc)
        detected = [o.code for o in ops]
        match = expected in detected
        results.append({
            "prompt_id": child_row.get("prompt_id"),
            "parent_id": child_row.get("parent_id"),
            "expected": expected,
            "detected": detected,
            "match": match,
        })
        if (i + 1) % 50 == 0:
            print(f"  {i+1}/{len(pairs)} ...")

    matches = sum(1 for r in results if r["match"])
    total = len(results)
    rate = 100.0 * matches / total if total else 0
    print(f"\nResult: {matches}/{total} expected operators detected ({rate:.1f}%)")

    from collections import defaultdict
    by_exp = defaultdict(lambda: {"match": 0, "total": 0})
    for r in results:
        by_exp[r["expected"]]["total"] += 1
        if r["match"]:
            by_exp[r["expected"]]["match"] += 1
    print("\nPer expected operator:")
    for code in sorted(by_exp.keys()):
        m, t = by_exp[code]["match"], by_exp[code]["total"]
        pct = 100.0 * m / t if t else 0
        print(f"  {code}: {m}/{t} ({pct:.0f}%)")

    if args.out:
        out_path = Path(args.out)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"summary": {"matches": matches, "total": total, "match_rate_pct": rate}, "results": results}, f, indent=2)
        print(f"\nWrote {len(results)} results to {out_path}")


if __name__ == "__main__":
    main()
