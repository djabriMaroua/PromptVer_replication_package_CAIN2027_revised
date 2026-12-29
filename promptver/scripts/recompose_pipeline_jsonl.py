#!/usr/bin/env python3
"""Add recomposed labels (label_max, label_xi_priority, …) to pipeline JSONL rows.

Reads immutable pipeline artifacts; writes a **new** JSONL (default:
``EVALUATION/prompt_edit_pairs_pipeline_recomposed.jsonl``).

Does not modify ``prompt_edit_pairs_pipeline_fix1b.jsonl``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from aggregation.compositions import (
    compose_majority_vote,
    compose_max,
    compose_xi_priority,
    compose_xi_then_delta,
)

_ORD_TO_LABEL = ("patch", "minor", "major")


def _score_to_label(ordinal: int) -> str:
    o = max(0, min(2, int(ordinal)))
    return _ORD_TO_LABEL[o]


def _operators_from_row(row: dict[str, Any]) -> tuple[str, ...]:
    cn = row.get("commit_note")
    if isinstance(cn, dict):
        ops = cn.get("operators")
        if isinstance(ops, list):
            return tuple(str(x) for x in ops)
    ou = row.get("operators_used")
    if isinstance(ou, list):
        return tuple(str(x) for x in ou)
    return ()


def _scores_from_row(row: dict[str, Any]) -> tuple[int, int, int, int]:
    cn = row.get("commit_note")
    if not isinstance(cn, dict):
        return 0, 0, 0, 0
    sc = cn.get("scores")
    if not isinstance(sc, dict):
        return 0, 0, 0, 0
    def _i(k: str) -> int:
        v = sc.get(k)
        try:
            return int(v) if v is not None else 0
        except (TypeError, ValueError):
            return 0
    return _i("eta"), _i("xi"), _i("delta"), _i("mu")


def recompose_row(row: dict[str, Any]) -> dict[str, Any]:
    """Return shallow copy of row with four ``label_*`` fields and ``aggregation_traces``."""
    eta, xi, delta, mu = _scores_from_row(row)
    ops = _operators_from_row(row)

    s_max, t_max = compose_max(eta, xi, delta, mu)
    s_xi, t_xi = compose_xi_priority(eta, xi, delta, mu, operators=ops)
    s_mv, t_mv = compose_majority_vote(eta, xi, delta, mu)
    s_cascade, t_cascade = compose_xi_then_delta(eta, xi, delta, mu, operators=ops)

    out = dict(row)
    out["label_max"] = _score_to_label(s_max)
    out["label_xi_priority"] = _score_to_label(s_xi)
    out["label_majority_vote"] = _score_to_label(s_mv)
    out["label_xi_then_delta"] = _score_to_label(s_cascade)
    out["aggregation_traces"] = {
        "max": t_max,
        "xi_priority": t_xi,
        "majority_vote": t_mv,
        "xi_then_delta": t_cascade,
    }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs_pipeline_fix1b.jsonl",
        help="Source pipeline JSONL (e.g. fix1b; not modified).",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs_pipeline_recomposed.jsonl",
    )
    ap.add_argument(
        "--composition",
        choices=("max", "xi_priority", "majority_vote", "xi_then_delta"),
        default="max",
        help=(
            "Default composition label for sanity checks / logging only; "
            "all four label_* fields are always written."
        ),
    )
    args = ap.parse_args()
    if not args.input.is_file():
        raise SystemExit(f"Input not found: {args.input}")

    n = 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.input.open(encoding="utf-8") as fin, args.out.open("w", encoding="utf-8") as fout:
        for line in fin:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            new_rec = recompose_row(rec)
            fout.write(json.dumps(new_rec, ensure_ascii=False, default=str) + "\n")
            n += 1

    print(f"Wrote {n} rows to {args.out}")
    print(f"(CLI --composition={args.composition!r} does not filter output; all four rules applied.)")


if __name__ == "__main__":
    main()
