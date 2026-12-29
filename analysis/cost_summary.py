# -*- coding: utf-8 -*-
"""Judge-call totals and repository execution-cost medians from stored logs."""
from __future__ import annotations

import statistics

from common import ROOT, check, load_jsonl, read_csv
from cost import judge_cost_usd, repo_cost_usd

CALLS = ROOT / "judge_outputs" / "ablation" / "CALLS.jsonl"
REPO_COSTS = ROOT / "study2" / "costs" / "TARGETED_BATCH2_EXECUTION_COSTS.csv"


def main() -> bool:
    calls = [row for row in load_jsonl(CALLS) if row.get("status") == "SUCCESS"]
    prompt = sum(int(row.get("prompt_tokens") or 0) for row in calls)
    completion = sum(int(row.get("completion_tokens") or 0) for row in calls)
    costs = [row for row in read_csv(REPO_COSTS) if row["case_id"] != "TOTAL"]
    calls_per_case = [int(row["llm_calls"]) for row in costs]
    minutes = [int(row["latency_ms"]) / 60000 for row in costs]
    median_calls = statistics.median(calls_per_case)
    median_minutes = statistics.median(minutes)
    ok = True
    ok &= check("cost_judge_calls", len(calls), 528)
    ok &= check("cost_input_tokens", prompt, 3704340)
    ok &= check("cost_output_tokens", completion, 138404)
    ok &= check("cost_usd", judge_cost_usd(), "10.64")
    ok &= check("cost_repo_median_calls", median_calls, 80)
    ok &= check("cost_repo_median_minutes", round(median_minutes), 3)
    ok &= check("cost_repo_usd", repo_cost_usd(), "0.08")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
