"""Unit tests for module1 git utils."""

import subprocess
from pathlib import Path

from modules.module1_git_interface.git_utils import (
    get_repo_root,
    get_current_branch,
    list_all_branches,
    get_commit_history_for_file,
    is_repo_clean,
    get_merge_base,
    validate_commit_sha,
)


def test_get_repo_root_outside_repo(tmp_path):
    """Outside a repo, get_repo_root returns None."""
    assert get_repo_root(tmp_path) is None


def test_get_repo_root_inside_repo(repo_path):
    """Inside a repo, get_repo_root returns the repo root."""
    assert get_repo_root(repo_path) == repo_path
    sub = repo_path / "prompts" / "nested"
    sub.mkdir(parents=True, exist_ok=True)
    assert get_repo_root(sub) == repo_path


def test_get_repo_root_from_file_path(repo_path):
    """When start is a file path, repo root is still found."""
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    f = repo_path / "prompts" / "x.yaml"
    f.write_text("x")
    assert get_repo_root(f) == repo_path


def test_get_current_branch(repo_path):
    """Current branch name is returned in a normal repo."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    assert get_current_branch(repo_path) == "main"


def test_get_current_branch_detached(repo_path):
    """Detached HEAD returns None."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    subprocess.run(["git", "checkout", sha], cwd=repo_path, check=True, capture_output=True)
    assert get_current_branch(repo_path) is None


def test_list_all_branches(repo_path):
    """List all local branch names."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "c"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "branch", "dev"], cwd=repo_path, check=True, capture_output=True)
    branches = list_all_branches(repo_path)
    assert "main" in branches
    assert "dev" in branches


def test_list_all_branches_empty_repo(repo_path):
    """New repo with no branch created yet may still list default or empty."""
    # After init, typically we have a branch (e.g. master/main) or none
    branches = list_all_branches(repo_path)
    assert isinstance(branches, list)


def test_get_commit_history_for_file(repo_path):
    """Commit history for a file returns sha, author, timestamp, message."""
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    p = repo_path / "prompts" / "h.yaml"
    p.write_text("id: h")
    subprocess.run(["git", "add", "prompts/h.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "first"], cwd=repo_path, check=True, capture_output=True)
    p.write_text("id: h2")
    subprocess.run(["git", "add", "prompts/h.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "second"], cwd=repo_path, check=True, capture_output=True)
    history = get_commit_history_for_file(repo_path, "prompts/h.yaml", max_count=10)
    assert len(history) >= 2
    assert all("sha" in e and "message" in e for e in history)
    assert any("second" in (e.get("message") or "") for e in history)


def test_get_commit_history_for_file_nonexistent(repo_path):
    """Nonexistent path returns empty list."""
    assert get_commit_history_for_file(repo_path, "nonexistent/path.yaml") == []


def test_is_repo_clean_clean(repo_path):
    """Clean repo (no changes) returns True."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    assert is_repo_clean(repo_path) is True


def test_is_repo_clean_dirty(repo_path):
    """Modified tracked file -> not clean."""
    (repo_path / "f").write_text("a")
    subprocess.run(["git", "add", "f"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "add f"], cwd=repo_path, check=True, capture_output=True)
    (repo_path / "f").write_text("b")
    assert is_repo_clean(repo_path) is False


def test_is_repo_clean_untracked(repo_path):
    """With untracked=True, untracked files make repo not clean."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    (repo_path / "untracked").write_text("x")
    assert is_repo_clean(repo_path, untracked=False) is True
    assert is_repo_clean(repo_path, untracked=True) is False


def test_get_merge_base(repo_path):
    """Merge base between two branches is returned."""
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
    result = get_merge_base(repo_path, "a", "b")
    assert result == base_sha


def test_validate_commit_sha_valid():
    """Valid 40-char hex SHA returns True."""
    assert validate_commit_sha("a" * 40) is True
    assert validate_commit_sha("0123456789abcdef0123456789abcdef01234567") is True


def test_validate_commit_sha_invalid():
    """Invalid SHAs return False."""
    assert validate_commit_sha("") is False
    assert validate_commit_sha("short") is False
    assert validate_commit_sha("a" * 39) is False
    assert validate_commit_sha("g" + "a" * 39) is False
    assert validate_commit_sha("  " + "a" * 40 + "  ") is True  # strip makes it valid
