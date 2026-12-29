# -*- coding: utf-8 -*-
"""Study 1 observation, missingness, and split counts."""
from __future__ import annotations

from common import ROOT, check, key2, key3, load_jsonl

JOBS = ROOT / "study1" / "jobs"
REF = ROOT / "study1" / "reference" / "unified_empirical_reference_corrected.jsonl"
SPLIT = ROOT / "study1" / "split"


def main() -> bool:
    jobs = []
    for name in ("trec", "dbpedia", "xsum", "schemabench"):
        jobs.extend(load_jsonl(JOBS / f"promptver_prediction_jobs_{name}.jsonl"))
    job_keys = [key3(row) for row in jobs]
    ref_rows = load_jsonl(REF)
    ref = {key3(row): row for row in ref_rows}
    missing_outcome = [key for key in job_keys if key not in ref]
    inconclusive = [
        row for row in ref_rows
        if row.get("empirical_semver") == "INCONCLUSIVE" or row.get("included_in_metrics") is False
    ]
    scored = [
        row for row in ref_rows
        if row.get("included_in_metrics") is True and row.get("empirical_semver") in {"PATCH", "MINOR", "MAJOR"}
    ]
    splits = {}
    for split_name, filename in (
        ("DEV", "dev_keys.jsonl"),
        ("VALIDATION", "validation_keys.jsonl"),
        ("TEST", "test_keys.jsonl"),
    ):
        for row in load_jsonl(SPLIT / filename):
            splits[key2(row)] = split_name
    by_split = {"DEV": 0, "VALIDATION": 0, "TEST": 0}
    test_edits = set()
    for row in scored:
        split_name = splits.get(key2(row))
        if split_name in by_split:
            by_split[split_name] += 1
        if split_name == "TEST":
            test_edits.add(key2(row))
    ok = True
    ok &= check("study1_observations", len(job_keys), 588)
    ok &= check("study1_unique_job_keys", len(set(job_keys)), 588)
    ok &= check("study1_without_outcome", len(missing_outcome), 63)
    ok &= check("study1_inconclusive", len(inconclusive), 16)
    ok &= check("study1_scored", len(scored), 509)
    ok &= check("study1_dev", by_split["DEV"], 310)
    ok &= check("study1_validation", by_split["VALIDATION"], 105)
    ok &= check("study1_test", by_split["TEST"], 94)
    ok &= check("study1_test_edits", len(test_edits), 30)
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
