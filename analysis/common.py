# -*- coding: utf-8 -*-
"""Shared loaders for the offline replication scripts."""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("PATCH", "MINOR", "MAJOR")
RESULTS = Path(__file__).resolve().parent / "results"


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def key3(row: dict) -> tuple[str, str, str]:
    return (str(row["dataset"]), str(row["edit_id"]), str(row["executor_model"]))


def key2(row: dict) -> tuple[str, str]:
    return (str(row["dataset"]), str(row["edit_id"]))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def check(name: str, got, expected, ok: bool | None = None) -> bool:
    if ok is None:
        ok = got == expected
    status = "OK" if ok else "MISMATCH"
    print(f"{name}: {status}  got={got}  expected={expected}")
    return ok


def schema_bucket(row: dict) -> str:
    if row.get("empirical_semver") not in LABELS:
        return "INCONCLUSIVE"
    relation = str(row.get("contract_relationship") or "")
    behavior = str(row.get("behavioral_change") or "")
    if relation == "BACKWARD_INCOMPATIBLE":
        return "EXPLICIT_CONTRACT_BREAK"
    if relation in {"EXTENSION", "BACKWARD_COMPATIBLE_EXTENSION"}:
        return "CONTRACT_EXTENSION"
    if relation == "EQUIVALENT" and behavior == "MEANINGFUL_COMPATIBLE_CHANGE":
        return "EQUIVALENT_PLUS_BEHAVIORAL_SHIFT"
    if relation == "EQUIVALENT":
        return "EQUIVALENT_NO_SHIFT"
    return "OTHER_" + relation
