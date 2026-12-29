"""Git-level merge operations and merge conflict handling for prompt files."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from modules.module1_git_interface.detector import (
    detect_changed_prompt_files,
    detect_merge_conflicts_in_prompts,
)


def merge_branch(repo_path: Path, branch: str, no_ff: bool = False) -> bool:
    """
    Merge the given branch into the current branch.

    Returns True on success. On conflict, merge is left in progress (call abort_merge to cancel).
    """
    try:
        import git
        repo = git.Repo(repo_path)
        repo.git.merge(branch, no_ff=no_ff)
        return True
    except Exception:
        return False


def get_merge_conflict_details(
    repo_path: Path,
    prompt_extensions: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Get details of merge conflicts in prompt files.

    Returns list of dicts: path, staged, change_type, and optionally conflict_markers (bool).
    """
    changes = detect_changed_prompt_files(
        repo_path,
        staged_only=False,
        unstaged_only=False,
        extensions=prompt_extensions,
    )
    conflicted = [c for c in changes if c.merge_conflict]
    return [
        {
            "path": c.path,
            "staged": c.staged,
            "change_type": c.change_type,
            "merge_conflict": True,
        }
        for c in conflicted
    ]


def detect_merge_conflicts_in_prompt_files(repo_path: Path) -> List[str]:
    """Return list of prompt file paths that have merge conflicts."""
    return detect_merge_conflicts_in_prompts(repo_path)


def abort_merge(repo_path: Path) -> bool:
    """Abort in-progress merge. Returns True on success."""
    try:
        import git
        repo = git.Repo(repo_path)
        if not (repo_path / ".git" / "MERGE_HEAD").exists():
            return True  # No merge in progress
        repo.git.merge("--abort")
        return True
    except Exception:
        return False


def abort_merge_on_semantic_conflicts(
    repo_path: Path,
    conflict_paths: Optional[List[str]] = None,
) -> bool:
    """
    If any prompt files have merge conflicts, abort the merge.

    Optionally restrict to given paths. Returns True if merge was aborted or no merge in progress.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        if not (repo_path / ".git" / "MERGE_HEAD").exists():
            return True
        if conflict_paths is not None:
            current = detect_merge_conflicts_in_prompts(repo_path)
            if not any(p in current for p in conflict_paths):
                return True
        return abort_merge(repo_path)
    except Exception:
        return False
