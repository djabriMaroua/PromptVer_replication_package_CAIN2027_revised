# -*- coding: utf-8 -*-
"""Repository conclusive cases, McNemar tests, and project-clustered intervals."""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
from scipy.stats import binomtest

from common import LABELS, ROOT, check, load_jsonl, read_csv

GT = ROOT / "study2" / "reference" / "EMPIRICAL_GROUND_TRUTH.csv"
RAW = ROOT / "judge_outputs" / "study2" / "baselines" / "repository_baseline_raw.jsonl"
CASES = ROOT / "study2" / "cases" / "PROMPTVER_CASES.jsonl"
BOOT_N = 10_000
BOOT_SEED = 42


def mcnemar_p(gold: list[str], left: list[str], right: list[str]) -> float:
    left_only = sum(g == a and g != b for g, a, b in zip(gold, left, right))
    right_only = sum(g == b and g != a for g, a, b in zip(gold, left, right))
    n = left_only + right_only
    if n == 0:
        return 1.0
    return float(binomtest(left_only, n, 0.5, alternative="two-sided").pvalue)


def format_p(p: float) -> str:
    if p < 0.001:
        return "<0.001"
    return f"{p:.3f}"


def clustered_gain(rows: list[dict], pred_a: str, pred_b: str) -> tuple[float, float, float]:
    clusters = defaultdict(list)
    for index, row in enumerate(rows):
        clusters[row["project"]].append(index)
    ids = list(clusters)
    y = np.array([row["gold"] for row in rows])
    a = np.array([row[pred_a] for row in rows])
    b = np.array([row[pred_b] for row in rows])
    point = float(np.mean(a == y) - np.mean(b == y))
    rng = np.random.default_rng(BOOT_SEED)
    diffs = np.empty(BOOT_N)
    for draw in range(BOOT_N):
        chosen = rng.choice(len(ids), size=len(ids), replace=True)
        idx = []
        for cluster_index in chosen:
            idx.extend(clusters[ids[cluster_index]])
        idx_a = np.asarray(idx, dtype=int)
        diffs[draw] = float(np.mean(a[idx_a] == y[idx_a]) - np.mean(b[idx_a] == y[idx_a]))
    low = float(np.percentile(diffs, 2.5))
    high = float(np.percentile(diffs, 97.5))
    return point, low, high


def main() -> bool:
    gold = {row["case_id"]: row for row in read_csv(GT)}
    projects = {row["case_id"]: row["repository"] for row in load_jsonl(CASES)}
    preds = {}
    for row in load_jsonl(RAW):
        if row.get("status") in {"SUCCESS", "REUSED_FROZEN"} and row.get("predicted_semver") in LABELS:
            preds[(row["case_id"], row["method"])] = row["predicted_semver"]
    conclusive = sorted(cid for cid, row in gold.items() if str(row["conclusive"]).upper() == "YES")
    labels = [gold[cid]["empirical_label"] for cid in conclusive]
    label_counts = Counter(labels)
    methods = ["PromptVer_v4", "B0", "B1", "B1.5", "B2", "B3"]
    vectors = {}
    for method in methods:
        vectors[method] = [preds[(cid, method)] for cid in conclusive]
    correct = {method: sum(g == p for g, p in zip(labels, vectors[method])) for method in methods}

    major_gold = [i for i, lab in enumerate(labels) if lab == "MAJOR"]
    major_pred = [vectors["PromptVer_v4"][i] for i in major_gold]
    precision_den = [p for p in vectors["PromptVer_v4"] if p == "MAJOR"]
    major_p = sum(p == "MAJOR" for p in major_pred) / len(major_gold)
    major_r = sum(gold_i == "MAJOR" for gold_i in (labels[i] for i, p in enumerate(vectors["PromptVer_v4"]) if p == "MAJOR")) / len(precision_den)

    rows = []
    for cid, lab in zip(conclusive, labels):
        rows.append({
            "project": projects[cid],
            "gold": lab,
            "PromptVer_v4": preds[(cid, "PromptVer_v4")],
            "B0": preds[(cid, "B0")],
            "B1": preds[(cid, "B1")],
        })
    gain_b1, low_b1, high_b1 = clustered_gain(rows, "PromptVer_v4", "B1")
    gain_b0, low_b0, high_b0 = clustered_gain(rows, "PromptVer_v4", "B0")

    expected_p = {"B0": "0.019", "B1": "<0.001", "B1.5": "<0.001", "B2": "0.004", "B3": "0.001"}
    ok = True
    ok &= check("repo_cases", len(gold), 44)
    ok &= check("repo_conclusive", len(conclusive), 31)
    ok &= check("repo_patch", label_counts["PATCH"], 16)
    ok &= check("repo_minor", label_counts["MINOR"], 8)
    ok &= check("repo_major", label_counts["MAJOR"], 7)
    ok &= check("repo_promptver_correct", correct["PromptVer_v4"], 27)
    ok &= check("repo_b0_correct", correct["B0"], 16)
    ok &= check("repo_b1_correct", correct["B1"], 14)
    ok &= check("repo_b15_correct", correct["B1.5"], 10)
    ok &= check("repo_b2_correct", correct["B2"], 15)
    ok &= check("repo_b3_correct", correct["B3"], 13)
    ok &= check("repo_major_precision", round(major_p, 3), 1.0)
    ok &= check("repo_major_recall", round(major_r, 3), 1.0)
    for method, text in expected_p.items():
        p = mcnemar_p(labels, vectors["PromptVer_v4"], vectors[method])
        ok &= check(f"repo_mcnemar_{method}", format_p(p), text)
    ok &= check("repo_gain_b1", f"{gain_b1:+.2f} [{low_b1:.2f}, {high_b1:.2f}]", "+0.42 [0.24, 0.86]")
    ok &= check("repo_gain_b0", f"{gain_b0:+.2f} [{low_b0:.2f}, {high_b0:.2f}]", "+0.35 [-0.32, 0.71]")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
