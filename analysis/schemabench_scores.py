# -*- coding: utf-8 -*-
"""SchemaBench decisive rows and the 82-row contract subset."""
from __future__ import annotations

import csv
from collections import Counter

from common import LABELS, ROOT, check, key3, load_jsonl, schema_bucket

REF = ROOT / "study1" / "reference" / "unified_empirical_reference_corrected.jsonl"
SB = ROOT / "study1" / "schemabench_contract" / "schema_empirical_labels_v5.jsonl"
V4 = ROOT / "judge_outputs" / "study1" / "promptver" / "PROMPTVER_V4_SYNTHETIC_PREDICTIONS.jsonl"
B15 = ROOT / "baselines" / "b15" / "b15_predictions.jsonl"
B0 = ROOT / "baselines" / "b0" / "always_patch.jsonl"
B2 = ROOT / "baselines" / "b2" / "levenshtein.jsonl"
B1_DIR = ROOT / "baselines" / "b1"
B3 = ROOT / "baselines" / "b3" / "b3_predictions.csv"


def pred_map(path) -> dict:
    out = {}
    for row in load_jsonl(path):
        label = row.get("predicted_semver")
        if label in LABELS:
            out[key3(row)] = label
    return out


def main() -> bool:
    ref = {
        key3(row): row["empirical_semver"]
        for row in load_jsonl(REF)
        if row.get("included_in_metrics") and row.get("empirical_semver") in LABELS and row["dataset"] == "SchemaBench"
    }
    sb = {}
    for row in load_jsonl(SB):
        row.setdefault("dataset", "SchemaBench")
        sb[key3(row)] = row
    methods = {
        "PromptVer": pred_map(V4),
        "B1.5": pred_map(B15),
        "B0": pred_map(B0),
        "B2": pred_map(B2),
        "B1": {},
    }
    for name in ("trec", "dbpedia", "xsum", "schemabench"):
        methods["B1"].update(pred_map(B1_DIR / f"direct_llm_{name}.jsonl"))
    b3 = {}
    with B3.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            b3[(row["dataset"], row["edit_id"])] = row["predicted_semver"]

    buckets = Counter(schema_bucket(sb[key]) for key in ref)
    contract_keys = [
        key for key in ref
        if schema_bucket(sb[key]) in {"EXPLICIT_CONTRACT_BREAK", "CONTRACT_EXTENSION", "EQUIVALENT_NO_SHIFT"}
    ]
    equivalent = buckets["EQUIVALENT_NO_SHIFT"] + buckets["EQUIVALENT_PLUS_BEHAVIORAL_SHIFT"]

    def correct(method: str) -> int:
        n = 0
        for key in contract_keys:
            if method == "B3":
                pred = b3.get((key[0], key[1]))
            else:
                pred = methods[method].get(key)
            if pred == ref[key]:
                n += 1
        return n

    ok = True
    ok &= check("schemabench_scored", len(ref), 92)
    ok &= check("schemabench_breaks", buckets["EXPLICIT_CONTRACT_BREAK"], 30)
    ok &= check("schemabench_extensions", buckets["CONTRACT_EXTENSION"], 18)
    ok &= check("schemabench_equivalent", equivalent, 44)
    ok &= check("schemabench_contract_subset", len(contract_keys), 82)
    ok &= check("schemabench_promptver", correct("PromptVer"), 62)
    ok &= check("schemabench_b1", correct("B1"), 61)
    ok &= check("schemabench_b15", correct("B1.5"), 62)
    ok &= check("schemabench_b2", correct("B2"), 43)
    ok &= check("schemabench_b3", correct("B3"), 61)
    ok &= check("schemabench_b0", correct("B0"), 34)
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
