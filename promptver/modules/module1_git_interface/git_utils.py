"""Shared Git utilities and repository introspection."""

import re
from pathlib import Path
from typing import List, Optional

# Full SHA-1 hex string (40 chars)
SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{40}$")


def get_repo_root(start: Path) -> Optional[Path]:
    """Find repository root (directory containing .git) by walking up from start."""
    p = Path(start).resolve()
    if p.is_file():
        p = p.parent
    while p != p.parent:
        if (p / ".git").exists():
            return p
        p = p.parent
    return None


def get_current_branch(repo_path: Path) -> Optional[str]:
    """Get current branch name. Returns None if detached HEAD or error."""
    try:
        import git
        repo = git.Repo(repo_path)
        if repo.head.is_detached:
            return None
        return repo.active_branch.name
    except Exception:
        return None


def list_all_branches(repo_path: Path) -> List[str]:
    """List all branch names (local)."""
    try:
        import git
        repo = git.Repo(repo_path)
        return [ref.name for ref in repo.branches]
    except Exception:
        return []


def get_commit_history_for_file(
    repo_path: Path,
    relative_path: str,
    max_count: int = 100,
) -> List[dict]:
    """
    Get commit history for a single file.

    Returns list of dicts with keys: sha, author, timestamp, message.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        relative_path = relative_path.replace("\\", "/")
        commits = list(repo.iter_commits(paths=relative_path, max_count=max_count))
        return [
            {
                "sha": c.hexsha,
                "author": c.author.name if c.author else None,
                "timestamp": str(c.committed_datetime) if c.committed_datetime else None,
                "message": (c.message or "").strip(),
            }
            for c in commits
        ]
    except Exception:
        return []


def is_repo_clean(repo_path: Path, untracked: bool = False) -> bool:
    """
    Check if working tree and index are clean.

    If untracked=True, returns False when there are untracked files.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        if repo.is_dirty():
            return False
        if untracked and repo.untracked_files:
            return False
        return True
    except Exception:
        return False


def get_merge_base(repo_path: Path, ref_a: str, ref_b: str) -> Optional[str]:
    """Get merge base commit SHA between two refs (e.g. branches)."""
    try:
        import git
        repo = git.Repo(repo_path)
        base = repo.merge_base(ref_a, ref_b)
        if base:
            return base[0].hexsha
        return None
    except Exception:
        return None


def validate_commit_sha(sha: str) -> bool:
    """Validate that string is a valid full Git commit SHA (40 hex chars)."""
    return bool(sha and SHA_PATTERN.match(sha.strip()))


def get_commits_touching_path(
    repo_path: Path,
    relative_path: str,
    max_count: int = 500,
) -> List[dict]:
    """
    Get commits that touch the given path (e.g. prompts dir).

    Returns list of dicts: sha, parent_sha (first parent), message.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        relative_path = relative_path.replace("\\", "/").rstrip("/")
        commits = list(repo.iter_commits(paths=relative_path, max_count=max_count))
        return [
            {
                "sha": c.hexsha,
                "parent_sha": c.parents[0].hexsha if c.parents else None,
                "message": (c.message or "").strip().split("\n")[0],
            }
            for c in commits
        ]
    except Exception:
        return []
