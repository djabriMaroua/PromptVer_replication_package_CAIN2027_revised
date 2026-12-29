# -*- coding: utf-8 -*-
"""USD from stored token counts at public list prices.

GPT-4o is $2.50 / $10.00 per 1M input / output tokens.
GPT-4.1 is $2.00 / $8.00 per 1M input / output tokens.
"""
from __future__ import annotations

import statistics

from common import ROOT, load_jsonl, read_csv

CALLS = ROOT / "judge_outputs" / "ablation" / "CALLS.jsonl"
REPO_COSTS = ROOT / "study2" / "costs" / "TARGETED_BATCH2_EXECUTION_COSTS.csv"

# USD per token.
PRICES = {
    "gpt-4o": (2.50 / 1_000_000, 10.00 / 1_000_000),
    "gpt-4.1": (2.00 / 1_000_000, 8.00 / 1_000_000),
}


def usd(prompt_tokens: int, completion_tokens: int, model: str) -> float:
    pin, pout = PRICES[model]
    return prompt_tokens * pin + completion_tokens * pout


def judge_cost_usd() -> str:
    """Ablation judge calls. Every stored snapshot is gpt-4o."""
    total = 0.0
    for row in load_jsonl(CALLS):
        if row.get("status") != "SUCCESS":
            continue
        snapshot = str(row.get("model_snapshot") or "")
        model = "gpt-4o" if snapshot.startswith("gpt-4o") else "gpt-4.1"
        total += usd(int(row.get("prompt_tokens") or 0), int(row.get("completion_tokens") or 0), model)
    return f"{total:.2f}"


def repo_cost_usd() -> str:
    """Median repository-case cost. Those runs used GPT-4.1 list prices."""
    costs = []
    for row in read_csv(REPO_COSTS):
        if row["case_id"] == "TOTAL":
            continue
        costs.append(
            usd(int(row["prompt_tokens"]), int(row["completion_tokens"]), "gpt-4.1")
        )
    return f"{statistics.median(costs):.2f}"
