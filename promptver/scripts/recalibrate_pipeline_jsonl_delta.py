#!/usr/bin/env python3
"""Recompute δ scores and final labels on an existing pipeline JSONL (no LLM calls).

Uses stored ``dimension`` / ``delta_detail``. If ``impact`` is present in
``delta_detail``, it is passed through; otherwise ``impact`` is treated as unknown
(empty) so the score equals the calibrated dimension cap (Fix 1 / Fix 1b logic).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from modules.module3_semantic_engine.semver_label import score_to_label
from modules.module3_semantic_engine.versioning_pipeline import (
    _delta_score_from_response_payload,
    _dimension_delta_scores,
    _final_versioning_score,
)
from services.versioning_workflow import bump_semver, score_to_label_name


def _recalibrate_record(rec: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(rec)
    cn = out.get("commit_note")
    if not isinstance(cn, dict):
        return out
    scores = cn.get("scores")
    if not isinstance(scores, dict):
        return out
    try:
        eta_sc = int(scores["eta"])
        mu_sc = int(scores["mu"])
        xi_sc = int(scores["xi"])
    except (KeyError, TypeError, ValueError):
        return out

    detail = cn.get("delta_detail")
    if not isinstance(detail, dict):
        detail = {}
    dim = detail.get("dimension") or cn.get("delta_dimension") or "none"
    reasoning = detail.get("reasoning") or cn.get("delta_reasoning") or ""

    impact_raw = detail.get("impact")
    if isinstance(impact_raw, str) and impact_raw.strip():
        impact = impact_raw.strip().lower()
    else:
        impact = ""

    payload: dict[str, Any] = {
        "dimension": dim,
        "reasoning": reasoning,
        "impact": impact,
    }
    new_delta_sc, delta_data = _delta_score_from_response_payload(payload)

    final_score = _final_versioning_score(eta_sc, mu_sc, xi_sc, new_delta_sc)
    final_label = score_to_label(final_score)

    cn["label"] = final_label
    cn["scores"]["delta"] = new_delta_sc
    lb = cn.get("label_breakdown")
    if isinstance(lb, dict):
        lb["delta"] = score_to_label_name(new_delta_sc).lower()

    bd = cn.get("breakdown")
    if isinstance(bd, dict):
        bd["delta_score"] = new_delta_sc
        bd["final_score"] = final_score

    cn["delta_detail"] = {
        "dimension": delta_data.get("dimension", dim),
        "reasoning": delta_data.get("reasoning", reasoning),
    }
    if isinstance(detail.get("concrete_example"), str):
        cn["delta_detail"]["concrete_example"] = detail["concrete_example"]
    if impact:
        cn["delta_detail"]["impact"] = impact
    cn["delta_dimension"] = cn["delta_detail"].get("dimension")
    cn["delta_reasoning"] = cn["delta_detail"].get("reasoning")

    out["label"] = final_label
    vb = out.get("version_before", "0.1.0")
    if isinstance(vb, str):
        out["version_after"] = bump_semver(vb, final_label)
    out["commit_note"] = cn
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--input",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs.pipeline.jsonl",
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs.pipeline.jsonl",
        help="Default: overwrite input path",
    )
    args = ap.parse_args()
    if not args.input.is_file():
        raise SystemExit(f"Input not found: {args.input}")

    # Prime dimension table logging once before processing lines
    _dimension_delta_scores()

    lines_out: list[str] = []
    delta_hist: Counter[int] = Counter()
    with args.input.open(encoding="utf-8") as f:
        for line in f:
            raw = line.strip()
            if not raw:
                continue
            rec = json.loads(raw)
            new_rec = _recalibrate_record(rec)
            lines_out.append(json.dumps(new_rec, ensure_ascii=False, default=str))
            cn = new_rec.get("commit_note")
            if isinstance(cn, dict):
                sc = cn.get("scores")
                if isinstance(sc, dict) and isinstance(sc.get("delta"), int):
                    delta_hist[int(sc["delta"])] += 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        f.write("\n".join(lines_out) + "\n")
    print(f"Wrote {len(lines_out)} lines to {args.out}")
    print(f"delta_score distribution (0=patch, 1=minor, 2=major): {dict(sorted(delta_hist.items()))}")


if __name__ == "__main__":
    main()
