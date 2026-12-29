"""Branch operations: create, list with prompt version info, delete, divergence."""

from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from config.settings import GIT_NOTES_REF
except ImportError:
    GIT_NOTES_REF = "refs/notes/prompt-version"


def create_branch(repo_path: Path, branch_name: str, start_point: Optional[str] = None) -> Optional[str]:
    """
    Create a new branch.

    Args:
        repo_path: Repository root.
        branch_name: New branch name.
        start_point: Commit/branch to start from (default: current HEAD).

    Returns:
        Full ref path of new branch or None on failure.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        if start_point:
            ref = repo.create_head(branch_name, start_point)
        else:
            ref = repo.create_head(branch_name)
        return ref.path
    except Exception:
        return None


def list_branches(repo_path: Path) -> List[str]:
    """List local branch names."""
    try:
        import git
        repo = git.Repo(repo_path)
        return [b.name for b in repo.branches]
    except Exception:
        return []


def list_branches_with_prompt_version_info(
    repo_path: Path,
    notes_ref: str = GIT_NOTES_REF,
) -> List[Dict[str, Any]]:
    """
    List branches with prompt version metadata from notes on branch tip.

    Returns list of dicts: branch name, tip_sha, notes (if any).
    """
    try:
        import git
        from modules.module1_git_interface import notes
        repo = git.Repo(repo_path)
        result = []
        for b in repo.branches:
            tip_sha = b.commit.hexsha
            note_data = notes.read_notes_json(repo_path, commit_sha=tip_sha, ref=notes_ref)
            result.append({
                "branch": b.name,
                "tip_sha": tip_sha,
                "notes": note_data,
            })
        return result
    except Exception:
        return []


def delete_branch(repo_path: Path, branch_name: str, force: bool = False) -> bool:
    """
    Delete a branch safely. Fails if branch is current or has unmerged changes unless force=True.

    Returns True on success.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        ref = repo.delete_head(branch_name, force=force)
        return True
    except Exception:
        return False


def get_branch_divergence(
    repo_path: Path,
    branch_a: str,
    branch_b: str,
) -> Optional[Dict[str, Any]]:
    """
    Get divergence information between two branches.

    Returns dict with: merge_base_sha, ahead_count (commits in branch_a not in b),
    behind_count (commits in branch_b not in a), or None on error.
    """
    try:
        import git
        from modules.module1_git_interface.git_utils import get_merge_base
        repo = git.Repo(repo_path)
        base_sha = get_merge_base(repo_path, branch_a, branch_b)
        if not base_sha:
            return None
        base = repo.commit(base_sha)
        a_commit = repo.commit(branch_a)
        b_commit = repo.commit(branch_b)
        ahead = len(list(repo.iter_commits(f"{base_sha}..{a_commit.hexsha}")))
        behind = len(list(repo.iter_commits(f"{base_sha}..{b_commit.hexsha}")))
        return {
            "merge_base_sha": base_sha,
            "ahead_count": ahead,
            "behind_count": behind,
        }
    except Exception:
        return None
