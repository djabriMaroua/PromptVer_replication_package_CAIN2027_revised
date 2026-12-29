#!/usr/bin/env python3
"""Build ``config/empirical_calibration.json`` from ``EVALUATION/prompt_edit_pairs.pipeline.jsonl``.

Uses empirical **mode** of gold ``label`` per operator (ties → lower severity).
Uses empirical **mode** of gold ``label`` per ``delta_dimension`` for δ mapping.
Train/test split: pass ``--train-fraction 0.7`` to subsample rows (deterministic hash by prompt_id).

Example:
  python scripts/generate_empirical_calibration.py -o config/empirical_calibration.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

LABEL_TO_SCORE = {"patch": 0, "minor": 1, "major": 2}


def _norm_op(code: str) -> str:
    c = (code or "").strip().upper()
    m = re.match(r"^E(\d+)$", c)
    if m:
        return f"E{int(m.group(1))}"
    return c


def _mode_score(scores: list[int]) -> int:
    ctr = Counter(scores)
    return sorted(ctr.items(), key=lambda x: (-x[1], x[0]))[0][0]


def _row_key(r: dict) -> str:
    return str(r.get("prompt_id") or r.get("source_path") or "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "-i",
        "--input",
        type=Path,
        default=Path("EVALUATION/prompt_edit_pairs.pipeline.jsonl"),
    )
    ap.add_argument("-o", "--output", type=Path, default=Path("config/empirical_calibration.json"))
    ap.add_argument(
        "--train-fraction",
        type=float,
        default=1.0,
        help="If < 1, keep only rows whose hash falls below this fraction (for holdout calibration).",
    )
    args = ap.parse_args()

    rows_in = []
    with open(args.input, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows_in.append(json.loads(line))

    rows: list[dict] = []
    if args.train_fraction >= 1.0:
        rows = rows_in
    else:
        frac = args.train_fraction
        for r in rows_in:
            h = int(hashlib.sha256(_row_key(r).encode()).hexdigest()[:8], 16)
            if (h % 10_000) / 10_000 < frac:
                rows.append(r)

    by_op: dict[str, list[int]] = defaultdict(list)
    by_dim: dict[str, list[int]] = defaultdict(list)

    for r in rows:
        lab = (r.get("label") or "").lower().strip()
        if lab not in LABEL_TO_SCORE:
            continue
        sc = LABEL_TO_SCORE[lab]
        ops = r.get("operators_used") or []
        if not ops and r.get("gold_operator"):
            ops = [r["gold_operator"]]
        for op in ops:
            opn = _norm_op(str(op))
            if re.match(r"^E\d+$", opn):
                by_op[opn].append(sc)

        d = r.get("delta_dimension")
        if not d:
            d = (r.get("commit_note") or {}).get("delta_dimension") or "none"
        d = str(d).lower().strip() or "none"
        by_dim[d].append(sc)

    eta_operator_score = {op: _mode_score(v) for op, v in sorted(by_op.items())}
    dimension_delta_score = {dim: _mode_score(v) for dim, v in sorted(by_dim.items())}
    dimension_delta_score.setdefault("output_language", 2)

    out = {
        "version": 1,
        "source": str(args.input),
        "train_fraction": args.train_fraction,
        "method": "empirical mode of gold label per operator; ties → lower severity; "
        "dimensions from delta_dimension modes; output_language default 2.",
        "eta_operator_score": eta_operator_score,
        "dimension_delta_score": dimension_delta_score,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {args.output} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
