"""PromptVer judge: witness gate, stage order, majority, and git notes ref."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from promptver.decide import label_from_flags, majority
from promptver.judge import TEMPERATURE, build_user_message, judge, load_system_prompt
from promptver.run import check_texts
from promptver import NOTES_REF
from modules.module1_git_interface.notes import read_notes_json


def _completion(content: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


class _Completions:
    def __init__(self, payloads: list[str]):
        self.payloads = payloads
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _completion(self.payloads[len(self.calls) - 1])


class _Client:
    def __init__(self, payloads: list[dict]):
        self.chat = SimpleNamespace(
            completions=_Completions([json.dumps(item) for item in payloads])
        )


def _answer(**overrides) -> dict:
    base = {
        "breaking_change": False,
        "compatible_extension": False,
        "label": "PATCH",
        "old_supported_use": "",
        "new_rejection": "",
        "old_available_capability": "",
        "old_scope": "",
        "new_availability_loss": "",
        "reasoning": "surface edit",
    }
    base.update(overrides)
    return base


def test_major_without_witness_falls_through_to_extension():
    vote = label_from_flags(
        _answer(
            breaking_change=True,
            compatible_extension=True,
            label="MAJOR",
            old_available_capability="n/a",
            reasoning="claimed a break without a witness",
        )
    )
    assert vote["label"] == "MINOR"
    assert vote["decisive_stage"] == "STAGE_2_EXTENSION"
    assert vote["witness"]["old_available_capability"] == ""


def test_major_without_witness_and_without_extension_is_patch():
    vote = label_from_flags(_answer(breaking_change=True, label="MAJOR"))
    assert vote["label"] == "PATCH"
    assert vote["decisive_stage"] == "STAGE_3_PRESERVATION"


def test_break_precedes_extension_when_witness_is_filled():
    vote = label_from_flags(
        _answer(
            breaking_change=True,
            compatible_extension=True,
            label="MINOR",
            old_available_capability="create_ticket was available",
            new_availability_loss="create_ticket was removed",
        )
    )
    assert vote["label"] == "MAJOR"
    assert vote["decisive_stage"] == "STAGE_1_BREAKING"
    assert "create_ticket" in vote["witness"]["old_available_capability"]


def test_majority_and_severity_tie():
    assert majority([{"label": "MINOR"}, {"label": "MAJOR"}, {"label": "MAJOR"}])[0] == "MAJOR"
    tied = [{"label": "PATCH"}, {"label": "MINOR"}, {"label": "MAJOR"}]
    assert majority(tied)[0] == "MAJOR"
    mixed = [{"label": "PATCH"}, {"label": "MINOR"}, {"label": "ERROR"}]
    assert majority(mixed)[0] == "MINOR"


def test_three_calls_use_frozen_prompt_and_no_execution_or_labels(tmp_path: Path):
    client = _Client(
        [
            _answer(compatible_extension=True, label="PATCH", reasoning="adds a tool"),
            _answer(compatible_extension=True, label="MINOR", reasoning="adds a tool"),
            _answer(label="MAJOR", reasoning="ignored raw label"),
        ]
    )
    old = "Answer the user.\n"
    new = "Answer the user.\nYou may call search.\n"
    user = build_user_message(old, new, "unspecified", {"region": "isolated region"})
    assert "execution" not in user.lower()
    assert "reference" not in user.lower()
    assert "=== RENDERED OLD COMPONENT TEXT ===" in user
    assert "=== RENDERED NEW COMPONENT TEXT ===" in user
    assert old in user
    assert new in user
    assert "artifact_scope (metadata only): isolated region" in user
    assert "task_family:" in user
    assert "edit_operator:" in user

    trace = check_texts(old, new, "unspecified", {"region": "isolated region"}, client=client, model="gpt-4o-2024-11-20")
    calls = client.chat.completions.calls
    assert len(calls) == 3
    system = load_system_prompt()
    for call in calls:
        assert call["temperature"] == TEMPERATURE == 0
        assert call["model"] == "gpt-4o-2024-11-20"
        assert call["messages"][0] == {"role": "system", "content": system}
        assert call["messages"][1]["role"] == "user"
        assert "execution" not in call["messages"][1]["content"].lower()
    assert trace["label"] == "MINOR"
    assert trace["votes"].count("MINOR") == 2
    assert trace["model"] == "gpt-4o-2024-11-20"


def test_note_written_to_promptver_ref(repo_path: Path, tmp_path: Path):
    old = repo_path / "old.txt"
    new = repo_path / "new.txt"
    old.write_text("create_ticket is available\n", encoding="utf-8")
    new.write_text("create_ticket was removed\n", encoding="utf-8")
    subprocess.run(["git", "add", "old.txt", "new.txt"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "pair"], cwd=repo_path, check=True, capture_output=True)

    stored = {
        "label": "MAJOR",
        "decisive_stage": "STAGE_1_BREAKING",
        "witness": {
            "old_supported_use": "",
            "new_rejection": "",
            "old_available_capability": "create_ticket",
            "old_scope": "",
            "new_availability_loss": "tool removed",
        },
        "component_scope": {"old": "PRESENT", "new": "PRESENT", "region": "full file"},
        "reasoning": "availability witness",
        "votes": ["MAJOR", "MAJOR", "MINOR"],
        "model": "gpt-4o-2024-11-20",
        "timestamp": "2026-01-01T00:00:00Z",
    }
    trace_path = tmp_path / "trace.json"
    trace_path.write_text(json.dumps(stored), encoding="utf-8")

    env = os.environ.copy()
    root = str(Path(__file__).resolve().parents[1])
    env["PYTHONPATH"] = root + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "interfaces.cli.main",
            "promptver",
            "check",
            str(old),
            str(new),
            "--from-trace",
            str(trace_path),
            "--commit",
            "HEAD",
            "--repo",
            str(repo_path),
        ],
        cwd=repo_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MAJOR" in result.stdout
    assert "create_ticket" in result.stdout

    noted = read_notes_json(repo_path, ref=NOTES_REF)
    assert noted is not None
    assert noted["label"] == "MAJOR"
    assert noted["witness"]["new_availability_loss"] == "tool removed"
    assert read_notes_json(repo_path) is None
