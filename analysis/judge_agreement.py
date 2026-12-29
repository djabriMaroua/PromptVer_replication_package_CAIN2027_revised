# -*- coding: utf-8 -*-
"""Unanimous judge votes on controlled jobs and repository cases."""
from __future__ import annotations

from common import ROOT, check, load_jsonl

CONTROLLED = ROOT / "judge_outputs" / "study1" / "promptver" / "PROMPTVER_V4_SYNTHETIC_RAW.jsonl"
REPOSITORY = ROOT / "judge_outputs" / "study2" / "promptver" / "PROMPTVER_V4_PREDICTIONS.jsonl"


def unanimous(votes) -> bool:
    return bool(votes) and len(set(votes)) == 1


def main() -> bool:
    controlled = load_jsonl(CONTROLLED)
    repository = load_jsonl(REPOSITORY)
    controlled_agree = sum(1 for row in controlled if unanimous(row.get("prediction", {}).get("votes") or row.get("votes")))
    repo_agree = sum(1 for row in repository if unanimous(row.get("votes")))
    ok = True
    ok &= check("judge_controlled_n", len(controlled), 588)
    ok &= check("judge_controlled_agree", controlled_agree, 546)
    ok &= check("judge_repository_n", len(repository), 44)
    ok &= check("judge_repository_agree", repo_agree, 41)
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
