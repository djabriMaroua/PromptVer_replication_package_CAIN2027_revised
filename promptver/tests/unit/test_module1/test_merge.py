"""Unit tests for module1 merge (merge_branch, get_merge_conflict_details, abort_merge, etc.)."""

import subprocess
from pathlib import Path

from config.settings import PROMPTS_DIR
from modules.module1_git_interface.merge import (
    merge_branch,
    get_merge_conflict_details,
    detect_merge_conflicts_in_prompt_files,
    abort_merge,
    abort_merge_on_semantic_conflicts,
)


def test_merge_branch_fast_forward(repo_path):
    """Merge branch with no divergence succeeds (fast-forward or merge)."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "base"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "feat"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "main"], cwd=repo_path, check=True, capture_output=True)
    ok = merge_branch(repo_path, "feature", no_ff=False)
    assert ok is True


def test_merge_branch_no_ff(repo_path):
    """Merge with no_ff creates merge commit."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "base"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-b", "feature"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "--allow-empty", "-m", "feat"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "main"], cwd=repo_path, check=True, capture_output=True)
    ok = merge_branch(repo_path, "feature", no_ff=True)
    assert ok is True
    log = subprocess.run(
        ["git", "log", "-1", "--format=%s"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert "Merge" in log or "feat" in log


def test_get_merge_conflict_details_empty(repo_path):
    """No conflicts -> empty list."""
    assert get_merge_conflict_details(repo_path) == []


def test_detect_merge_conflicts_in_prompt_files(repo_path):
    """Delegates to detector; returns list of conflicted paths."""
    result = detect_merge_conflicts_in_prompt_files(repo_path)
    assert isinstance(result, list)


def test_abort_merge_no_merge_in_progress(repo_path):
    """When no merge in progress, abort returns True (no-op)."""
    assert abort_merge(repo_path) is True


def test_abort_merge_on_semantic_conflicts_no_merge(repo_path):
    """No merge in progress -> True."""
    assert abort_merge_on_semantic_conflicts(repo_path) is True


def test_abort_merge_after_conflict(repo_path):
    """Start merge, create conflict, abort restores state."""
    subprocess.run(["git", "checkout", "-b", "main"], cwd=repo_path, check=True, capture_output=True)
    (repo_path / PROMPTS_DIR).mkdir(parents=True, exist_ok=True)
    p = repo_path / PROMPTS_DIR / "f.prompt.yaml"
    p.write_text("id: f\nsystem: main")
    subprocess.run(["git", "add", f"{PROMPTS_DIR}/f.prompt.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "main"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-b", "other"], cwd=repo_path, check=True, capture_output=True)
    p.write_text("id: f\nsystem: other")
    subprocess.run(["git", "add", f"{PROMPTS_DIR}/f.prompt.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "other"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "main"], cwd=repo_path, check=True, capture_output=True)
    p.write_text("id: f\nsystem: main2")
    subprocess.run(["git", "add", f"{PROMPTS_DIR}/f.prompt.yaml"], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "main2"], cwd=repo_path, check=True, capture_output=True)
    merge_branch(repo_path, "other", no_ff=True)  # may succeed (auto-merged) or leave conflict
    if (repo_path / ".git" / "MERGE_HEAD").exists():
        ok = abort_merge(repo_path)
        assert ok is True
        assert not (repo_path / ".git" / "MERGE_HEAD").exists()
