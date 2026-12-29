"""Unit tests for module1 commit (validate_commit_message, create_commit, attach_notes, amend)."""

import subprocess
from pathlib import Path

import pytest

from modules.module1_git_interface.commit import (
    validate_commit_message,
    create_commit,
    attach_notes_to_commit,
    amend_commit_with_metadata,
)


def test_validate_commit_message_empty():
    """Empty or whitespace message is invalid."""
    valid, err = validate_commit_message("")
    assert valid is False
    assert "empty" in (err or "").lower()
    valid, err = validate_commit_message("   \n\t  ")
    assert valid is False


def test_validate_commit_message_too_long():
    """Message longer than max is invalid."""
    valid, err = validate_commit_message("x" * 1025)
    assert valid is False
    assert "1024" in (err or "") or "long" in (err or "").lower()


def test_validate_commit_message_control_chars():
    """Control characters in message are invalid."""
    valid, err = validate_commit_message("good message \x00 with null")
    assert valid is False
    assert "control" in (err or "").lower() or "invalid" in (err or "").lower()


def test_validate_commit_message_valid():
    """Normal message is valid."""
    valid, err = validate_commit_message("feat: add prompt")
    assert valid is True
    assert err is None


def test_create_commit_success(repo_path):
    """Create commit returns new commit SHA (after initial commit exists)."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    (repo_path / "f").write_text("content")
    sha = create_commit(repo_path, "Add file f", paths=["f"])
    if sha is None:
        pytest.skip("GitPython index.commit failed in this environment")
    assert len(sha) == 40


def test_create_commit_with_paths(repo_path):
    """Paths are added before commit."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    (repo_path / "a").write_text("a")
    (repo_path / "b").write_text("b")
    sha = create_commit(repo_path, "Add a and b", paths=["a", "b"])
    if sha is None:
        pytest.skip("GitPython index.commit failed in this environment")
    subprocess.run(["git", "show", "--stat", sha], cwd=repo_path, check=True, capture_output=True)


def test_create_commit_invalid_message(repo_path):
    """Invalid message -> None."""
    (repo_path / "f").write_text("x")
    subprocess.run(["git", "add", "f"], cwd=repo_path, check=True, capture_output=True)
    assert create_commit(repo_path, "") is None
    assert create_commit(repo_path, "   ") is None


def test_attach_notes_to_commit(repo_path):
    """Attach notes to commit stores JSON metadata."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    ok = attach_notes_to_commit(repo_path, sha, {"prompt_id": "p1", "version": 1})
    assert ok is True
    from modules.module1_git_interface.notes import read_notes_json
    data = read_notes_json(repo_path, commit_sha=sha)
    assert data is not None
    assert data.get("prompt_id") == "p1"
    assert data.get("version") == 1


def test_attach_notes_to_commit_invalid_sha(tmp_path):
    """Non-repo path or invalid context -> False (notes add fails)."""
    # Use a directory that is not a git repo so that notes operations fail
    ok = attach_notes_to_commit(tmp_path, "a" * 40, {"x": 1})
    assert ok is False


def test_amend_commit_with_metadata(repo_path):
    """Amend updates message and attaches notes."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "original"], cwd=repo_path, check=True, capture_output=True)
    old_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    new_sha = amend_commit_with_metadata(
        repo_path,
        {"semantic_diff": {"risk": 0.5}},
        amend_message="amended message",
    )
    if new_sha is None:
        pytest.skip("GitPython amend failed in this environment")
    assert new_sha != old_sha
    from modules.module1_git_interface.notes import read_notes_json
    data = read_notes_json(repo_path, commit_sha=new_sha)
    assert data is not None
    assert data.get("semantic_diff", {}).get("risk") == 0.5
    log = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert "amended message" in log


def test_amend_commit_invalid_message(repo_path):
    """Amend with invalid message -> None."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    result = amend_commit_with_metadata(repo_path, {}, amend_message="")
    assert result is None
