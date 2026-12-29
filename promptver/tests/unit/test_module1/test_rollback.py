"""Tests for prompt file rollback from Git."""

import subprocess
from pathlib import Path

import pytest

from modules.module1_git_interface.rollback import (
    RollbackError,
    resolve_prompt_relative_path,
    rollback_prompt_to_commit,
)


def test_resolve_prompt_relative_path_short_name(repo_path: Path):
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    assert resolve_prompt_relative_path(repo_path, "chat.yaml") == "prompts/chat.yaml"


def test_resolve_prompt_relative_path_explicit(repo_path: Path):
    assert resolve_prompt_relative_path(repo_path, "prompts/chat.yaml") == "prompts/chat.yaml"


def test_resolve_rejects_outside_prompts(repo_path: Path):
    (repo_path / "other").mkdir()
    (repo_path / "other" / "x.yaml").write_text("x: 1")
    with pytest.raises(RollbackError, match="prompts/"):
        resolve_prompt_relative_path(repo_path, "other/x.yaml")


def test_rollback_to_head_tilde_one(repo_path: Path):
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    f = repo_path / "prompts" / "a.yaml"
    f.write_text("id: p\ninstruction: version-one\n")
    subprocess.run(["git", "add", "prompts/a.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "v1"], cwd=repo_path, check=True, capture_output=True)

    f.write_text("id: p\ninstruction: version-two\n")
    subprocess.run(["git", "add", "prompts/a.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "v2"], cwd=repo_path, check=True, capture_output=True)

    rollback_prompt_to_commit(repo_path, "prompts/a.yaml", commit=None)
    assert "version-one" in f.read_text()
    assert "version-two" not in f.read_text()


def test_rollback_to_specific_commit(repo_path: Path):
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    f = repo_path / "prompts" / "b.yaml"
    f.write_text("id: p\ninstruction: first\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "c1"], cwd=repo_path, check=True, capture_output=True)
    sha1 = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    f.write_text("id: p\ninstruction: second\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "c2"], cwd=repo_path, check=True, capture_output=True)

    rollback_prompt_to_commit(repo_path, "prompts/b.yaml", commit=sha1)
    assert "first" in f.read_text()


def test_rollback_head_tilde_one_fails_single_commit(repo_path: Path):
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    f = repo_path / "prompts" / "c.yaml"
    f.write_text("id: x\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "only"], cwd=repo_path, check=True, capture_output=True)

    with pytest.raises(RollbackError):
        rollback_prompt_to_commit(repo_path, "prompts/c.yaml", commit=None)


def test_rollback_dry_run_does_not_write(repo_path: Path):
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    f = repo_path / "prompts" / "d.yaml"
    f.write_text("id: p\ninstruction: one\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "a"], cwd=repo_path, check=True, capture_output=True)
    f.write_text("id: p\ninstruction: two\n")
    subprocess.run(["git", "add", "."], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "b"], cwd=repo_path, check=True, capture_output=True)

    rollback_prompt_to_commit(repo_path, "prompts/d.yaml", commit=None, dry_run=True)
    assert "two" in f.read_text()
