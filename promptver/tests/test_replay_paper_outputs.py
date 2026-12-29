"""Replay stored PromptVer judge votes through decide.py. No API calls.

The raw responses are the paper logs: 44 repository cases and 588 controlled
jobs. Each case has three raw responses. The test parses them and asks
promptver.decide for the final label, then compares that label with the label
stored next to those responses.

Set PROMPTVER_REPLICATION to the replication package root when the tests
are not inside that package.
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import pytest

from promptver.decide import label_from_flags, majority
from promptver.judge import build_user_message, parse_judge_json

EXPERIMENT_SECTIONS = (
    "=== DETERMINISTIC PROMPTVER EVIDENCE ===",
    "task_family:",
    "changed_components:",
    "edit_operator:",
    "executor:",
    "=== COMPONENT SCOPE",
    "OLD component status:",
    "NEW component status:",
    "Interpretation:",
    "artifact_scope",
    "=== STRUCTURED SHELLS",
    "=== RENDERED OLD COMPONENT TEXT ===",
    "=== RENDERED NEW COMPONENT TEXT ===",
)


def _replication_root() -> Path:
    candidates = []
    env = os.environ.get("PROMPTVER_REPLICATION")
    if env:
        candidates.append(Path(env))
    for parent in Path(__file__).resolve().parents:
        candidates.append(parent)
    for path in candidates:
        if (path / "judge_outputs").is_dir():
            return path
    pytest.skip("replication package not found; set PROMPTVER_REPLICATION")


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _vote(raw: str) -> dict:
    parsed = parse_judge_json(raw)
    if parsed is None:
        return {
            "label": "ERROR",
            "decisive_stage": "",
            "witness": {},
            "reasoning": "response was not JSON",
        }
    return label_from_flags(parsed)


def _replay(row: dict) -> tuple[str, list[str]]:
    raws = row["prediction"]["raw_responses"]
    votes = [_vote(raw) for raw in raws]
    final, _counts = majority(votes)
    return final, [vote["label"] for vote in votes]


def _stored_label(row: dict) -> str:
    prediction = row["prediction"]
    return prediction.get("predicted_semver") or prediction.get("predicted_label")


def _mismatches(rows: list[dict], case_id) -> list[str]:
    found = []
    for row in rows:
        final, votes = _replay(row)
        stored = _stored_label(row)
        if final != stored:
            found.append(
                f"{case_id(row)}: stored {stored}, replay {final}, "
                f"stored votes {row['prediction'].get('votes')}, replay votes {votes}"
            )
    return found


def test_replay_matches_stored_labels():
    root = _replication_root()
    repository = _load_jsonl(
        root / "judge_outputs/study2/promptver/PROMPTVER_V4_RAW_OUTPUTS.jsonl"
    )
    controlled = _load_jsonl(
        root / "judge_outputs/study1/promptver/PROMPTVER_V4_SYNTHETIC_RAW.jsonl"
    )
    assert len(repository) == 44
    assert len(controlled) == 588
    assert all(len(row["prediction"]["raw_responses"]) == 3 for row in repository)
    assert all(len(row["prediction"]["raw_responses"]) == 3 for row in controlled)

    repository_misses = _mismatches(repository, lambda row: row["case_id"])
    controlled_misses = _mismatches(
        controlled,
        lambda row: f"{row['dataset']}:{row['edit_id']}:{row['executor_model']}",
    )
    assert repository_misses == []
    assert controlled_misses == []


def test_repository_accuracy_on_conclusive_cases():
    root = _replication_root()
    repository = {
        row["case_id"]: row
        for row in _load_jsonl(
            root / "judge_outputs/study2/promptver/PROMPTVER_V4_RAW_OUTPUTS.jsonl"
        )
    }
    gold_path = root / "study2/reference/EMPIRICAL_GROUND_TRUTH.csv"
    with gold_path.open(encoding="utf-8", newline="") as handle:
        gold = list(csv.DictReader(handle))
    conclusive = [row for row in gold if str(row["conclusive"]).upper() == "YES"]
    correct = 0
    for row in conclusive:
        predicted, _votes = _replay(repository[row["case_id"]])
        if predicted == row["empirical_label"]:
            correct += 1
    assert (correct, len(conclusive)) == (27, 31)


def test_user_message_matches_experiment_format():
    """The experiment user message and promptver.judge.build_user_message."""
    root = _replication_root()
    sample = _load_jsonl(
        root / "judge_outputs/study2/promptver/PROMPTVER_V4_RAW_OUTPUTS.jsonl"
    )[0]["user_message"]
    built = build_user_message(
        "OLD_TEXT",
        "NEW_TEXT",
        {"components": ["other"], "operator": "UNKNOWN"},
        {"old": "PRESENT", "new": "PRESENT", "region": "full file"},
    )
    missing = [section for section in EXPERIMENT_SECTIONS if section not in built]
    present_in_log = [section for section in EXPERIMENT_SECTIONS if section in sample]
    assert missing == [], (
        "build_user_message does not use the experiment user-message format. "
        f"Stored logs contain {present_in_log}. Missing from the new builder: {missing}. "
        f"New builder starts with {built.splitlines()[:8]}"
    )
