"""Unit tests for module1 detector (detect_changed_prompt_files, FileChange, merge conflicts)."""

import subprocess
from pathlib import Path

from config.settings import PROMPTS_DIR
from modules.module1_git_interface.detector import (
    FileChange,
    detect_changed_prompt_files,
    detect_merge_conflicts_in_prompts,
)


def test_detect_changed_prompt_files_empty_repo(repo_path):
    """No prompts dir or no yaml -> empty list."""
    assert detect_changed_prompt_files(repo_path) == []


def test_detect_changed_prompt_files_no_prompts_dir(repo_path):
    """Prompts dir does not exist -> empty list."""
    assert not (repo_path / PROMPTS_DIR).exists()
    assert detect_changed_prompt_files(repo_path) == []


def test_detect_changed_prompt_files_new_untracked_file(repo_path):
    """New prompt file under prompts/ is detected once staged (or as dirty)."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    p = prompt_dir / "new.yaml"
    p.write_text("id: x\nname: X\nsystem: You are X.")
    rel = str(Path(PROMPTS_DIR) / "new.yaml")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    changed = detect_changed_prompt_files(repo_path)
    names = [c.name for c in changed]
    assert "new.yaml" in names, f"Expected new.yaml in changed (staged), got {names}"


def test_detect_changed_prompt_files_modified_after_commit(repo_path):
    """Modified prompt file after commit is detected as changed."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    p = prompt_dir / "prompt.yaml"
    p.write_text("id: p\nname: P\nsystem: S.")
    rel = str(Path(PROMPTS_DIR) / "prompt.yaml")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "add prompt"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    p.write_text("id: p\nname: P\nsystem: Modified.")
    changed = detect_changed_prompt_files(repo_path)
    names = [c.name for c in changed]
    assert "prompt.yaml" in names, f"Expected prompt.yaml in changed, got {names}"


def test_detect_changed_prompt_files_ignores_non_yaml(repo_path):
    """Only .yaml/.yml are considered; .txt is ignored."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / "readme.txt").write_text("not a prompt")
    changed = detect_changed_prompt_files(repo_path)
    assert all(c.suffix.lower() in (".yaml", ".yml") for c in changed)


def test_file_change_name_and_suffix():
    """FileChange .name and .suffix properties."""
    fc = FileChange(path="prompts/nested/my.prompt.yaml", change_type="modified", staged=False)
    assert fc.name == "my.prompt.yaml"
    assert fc.suffix == ".yaml"
    fc2 = FileChange(path="prompts/x.prompt.yml", change_type="added", staged=True)
    assert fc2.name == "x.prompt.yml"
    assert fc2.suffix == ".yml"


def test_detect_merge_conflicts_in_prompts_empty(repo_path):
    """No conflicts -> empty list."""
    assert detect_merge_conflicts_in_prompts(repo_path) == []


def test_detect_merge_conflicts_in_prompts_with_markers(repo_path):
    """File with conflict markers is reported as conflicted."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    p = prompt_dir / "conflict.prompt.yaml"
    p.write_text("id: x\n<<<<<<< HEAD\nleft\n=======\nright\n>>>>>>> branch\n")
    listed = detect_merge_conflicts_in_prompts(repo_path)
    assert any("conflict.prompt.yaml" in path for path in listed)
