"""Unit tests for module1 branch (create_branch, list_branches, list_with_version_info, delete_branch, get_branch_divergence)."""

import subprocess
from pathlib import Path

from modules.module1_git_interface.branch import (
    create_branch,
    list_branches,
    list_branches_with_prompt_version_info,
    delete_branch,
    get_branch_divergence,
)


def test_create_branch(repo_path):
    """Create branch returns ref path."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    ref = create_branch(repo_path, "feature")
    assert ref is not None
    assert "feature" in ref
    branches = list_branches(repo_path)
    assert "feature" in branches


def test_create_branch_from_start_point(repo_path):
    """Create branch from start_point."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c1"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c2"], cwd=repo_path, check=True, capture_output=True)
    ref = create_branch(repo_path, "at-c1", start_point="HEAD~1")
    assert ref is not None
    subprocess.run(["git", "checkout", "at-c1"], cwd=repo_path, check=True, capture_output=True)
    log = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert "c1" in log


def test_list_branches(repo_path):
    """List branch names."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "branch", "a"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "branch", "b"], cwd=repo_path, check=True, capture_output=True)
    names = list_branches(repo_path)
    assert "main" in names
    assert "a" in names
    assert "b" in names


def test_list_branches_with_prompt_version_info(repo_path):
    """List branches with notes on tip commit."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    from modules.module1_git_interface.notes import write_notes_json
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    write_notes_json(repo_path, sha, {"prompt_id": "p1"})
    result = list_branches_with_prompt_version_info(repo_path)
    assert len(result) >= 1
    main_entry = next((r for r in result if r["branch"] == "main"), None)
    assert main_entry is not None
    assert main_entry["tip_sha"] == sha
    assert main_entry.get("notes") == {"prompt_id": "p1"}


def test_delete_branch(repo_path):
    """Delete non-current branch succeeds."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "branch", "to_delete"], cwd=repo_path, check=True, capture_output=True)
    ok = delete_branch(repo_path, "to_delete")
    assert ok is True
    assert "to_delete" not in list_branches(repo_path)


def test_get_branch_divergence(repo_path):
    """Divergence between two branches returns merge_base, ahead_count, behind_count."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "base"], cwd=repo_path, check=True, capture_output=True)
    base_sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    subprocess.run(["git", "checkout", "-b", "a"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "on a"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-b", "b"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "on b"], cwd=repo_path, check=True, capture_output=True)
    div = get_branch_divergence(repo_path, "a", "b")
    assert div is not None
    assert div["merge_base_sha"] == base_sha
    assert div["ahead_count"] >= 1
    assert div["behind_count"] >= 1
