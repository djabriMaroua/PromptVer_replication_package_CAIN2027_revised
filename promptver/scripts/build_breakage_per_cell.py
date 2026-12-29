#!/usr/bin/env python3
"""Build ``breakage_per_cell.csv`` from optional raw output files under ``--outputs-root``.

If no outputs are found for a cell, writes ``applicable=False`` and NaN rate (join-safe).
Does not invent breakage numbers.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from breakage.validators import (
    EDIT_FORMAT_VALIDATORS,
    EDIT_LANGUAGE_VALIDATORS,
    EDIT_SCOPE_VALIDATORS,
    format_break_rate,
    lang_mismatch_rate,
    scope_na_violation_rate,
)


def _expected_output_path(root: Path, model: str, dataset: str, edit_id: str) -> Path:
    safe = edit_id.replace("/", "_")
    return root / model / dataset / f"{safe}_v2.jsonl"


def _classify_edit(edit_id: str) -> tuple[str | None, str | None]:
    e = (edit_id or "").strip()
    if e in EDIT_FORMAT_VALIDATORS:
        return "format", None
    if e in EDIT_LANGUAGE_VALIDATORS:
        return "language", "en"  # protocol-dependent; override via manifest
    if e in EDIT_SCOPE_VALIDATORS:
        return "scope", None
    return None, None


def iter_cells_from_recomposed(path: Path) -> list[tuple[str, str, str]]:
    keys: set[tuple[str, str, str]] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            em = row.get("edit_meta")
            if not isinstance(em, dict):
                continue
            eid = em.get("id")
            ds = row.get("dataset")
            m = row.get("model_id")
            if eid and ds and m:
                keys.add((str(eid), str(ds), str(m)))
    return sorted(keys)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--recomposed",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs_pipeline_recomposed.jsonl",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "breakage_per_cell.csv",
    )
    ap.add_argument("--outputs-root", type=Path, default=None, help="e.g. outputs/raw")
    args = ap.parse_args()

    if not args.recomposed.is_file():
        raise SystemExit(f"Need recomposed JSONL: {args.recomposed}")

    cells = iter_cells_from_recomposed(args.recomposed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "edit_id",
                "dataset",
                "model",
                "breakage_metric",
                "breakage_rate",
                "n_samples",
                "applicable",
            ],
        )
        w.writeheader()
        for edit_id, dataset, model in cells:
            metric, lang = _classify_edit(edit_id)
            if metric is None:
                w.writerow(
                    {
                        "edit_id": edit_id,
                        "dataset": dataset,
                        "model": model,
                        "breakage_metric": "",
                        "breakage_rate": "",
                        "n_samples": "",
                        "applicable": "False",
                    }
                )
                continue
            applicable = True
            rate = float("nan")
            n_samples = 0
            p: Path | None = None
            if args.outputs_root and args.outputs_root.is_dir():
                p = _expected_output_path(args.outputs_root, model, dataset, edit_id)
            if p and p.is_file():
                if metric == "format":
                    rate = format_break_rate(p)
                elif metric == "language":
                    rate = lang_mismatch_rate(p, expected_lang=lang or "en")
                else:
                    rate = scope_na_violation_rate(p)
                with p.open(encoding="utf-8") as jf:
                    n_samples = sum(1 for _ in jf if _.strip())
                if math.isnan(rate):
                    applicable = False
            else:
                applicable = False
                rate = float("nan")
                n_samples = 0

            w.writerow(
                {
                    "edit_id": edit_id,
                    "dataset": dataset,
                    "model": model,
                    "breakage_metric": metric,
                    "breakage_rate": "" if math.isnan(rate) else f"{rate:.6f}",
                    "n_samples": n_samples,
                    "applicable": str(applicable),
                }
            )

    print(f"Wrote {len(cells)} rows to {args.out}")


if __name__ == "__main__":
    main()
