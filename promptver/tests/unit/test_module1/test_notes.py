"""Unit tests for module1 notes (read_notes, read_notes_json, write_notes, write_notes_json, list_notes, delete_notes)."""

import subprocess
from pathlib import Path

from modules.module1_git_interface.notes import (
    read_notes,
    read_notes_json,
    write_notes,
    write_notes_json,
    list_notes,
    delete_notes,
)


def test_write_notes_and_read_notes(repo_path):
    """Write raw note and read it back."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    data = b"raw note content"
    assert write_notes(repo_path, sha, data) is True
    raw = read_notes(repo_path, commit_sha=sha)
    assert raw is not None
    assert raw.decode("utf-8") == "raw note content"


def test_read_notes_default_head(repo_path):
    """read_notes with no commit_sha uses HEAD."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo_path, capture_output=True, text=True).stdout.strip()
    write_notes(repo_path, sha, b"head note")
    raw = read_notes(repo_path)
    assert raw is not None
    assert b"head note" in raw


def test_write_notes_json_and_read_notes_json(repo_path):
    """Write JSON note and read as dict."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    meta = {"prompt_id": "p1", "parent_commit": "abc123", "nested": {"key": "value"}}
    assert write_notes_json(repo_path, sha, meta) is True
    out = read_notes_json(repo_path, commit_sha=sha)
    assert out == meta


def test_read_notes_json_invalid_json(repo_path):
    """Note with non-JSON content returns None."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    write_notes(repo_path, sha, b"not json {{{")
    assert read_notes_json(repo_path, commit_sha=sha) is None


def test_list_notes(repo_path):
    """list_notes returns commits that have notes."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c1"], cwd=repo_path, check=True, capture_output=True)
    sha1 = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    write_notes_json(repo_path, sha1, {"id": 1})
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c2"], cwd=repo_path, check=True, capture_output=True)
    sha2 = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    write_notes_json(repo_path, sha2, {"id": 2})
    notes_list = list_notes(repo_path)
    assert len(notes_list) >= 2
    shas_in_list = [n["commit_sha"] for n in notes_list]
    assert sha1 in shas_in_list
    assert sha2 in shas_in_list


def test_delete_notes(repo_path):
    """delete_notes removes note for commit."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    write_notes_json(repo_path, sha, {"x": 1})
    assert read_notes_json(repo_path, commit_sha=sha) is not None
    assert delete_notes(repo_path, sha) is True
    assert read_notes(repo_path, commit_sha=sha) is None


def test_read_notes_no_note(repo_path):
    """Read notes for commit with no note returns None."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert read_notes(repo_path, commit_sha=sha) is None
    assert read_notes_json(repo_path, commit_sha=sha) is None
