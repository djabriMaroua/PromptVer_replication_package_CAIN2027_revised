# -*- coding: utf-8 -*-
"""Witness/scope ablation C0-C3 on the 31 conclusive repository cases."""
from __future__ import annotations

from common import ROOT, check, read_csv

RESULTS = ROOT / "ablation" / "outputs" / "ABLATION_RESULTS.csv"


def main() -> bool:
    rows = read_csv(RESULTS)
    scored = [row for row in rows if str(row["conclusive"]).upper() == "YES"]
    correct = {}
    for row in scored:
        cell = row["configuration"]
        correct.setdefault(cell, 0)
        if row["predicted_label"] == row["reference_label"]:
            correct[cell] += 1
    n_cases = len({row["case_id"] for row in scored})
    ok = True
    ok &= check("witness_cases", n_cases, 31)
    ok &= check("witness_c0", correct.get("C0"), 24)
    ok &= check("witness_c1", correct.get("C1"), 25)
    ok &= check("witness_c2", correct.get("C2"), 25)
    ok &= check("witness_c3", correct.get("C3"), 26)
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
