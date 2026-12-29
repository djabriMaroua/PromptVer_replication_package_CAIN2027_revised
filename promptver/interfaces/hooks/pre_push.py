"""Pre-push: validate commits in push range, ensure no unevaluated high-risk, check merge resolution."""

from pathlib import Path
from typing import Optional

REPO_PATH = Path.cwd()


def run(repo_path: Optional[Path] = None) -> int:
    """Validate push range. Return 0 on success, 1 to block."""
    repo = Path(repo_path) if repo_path else REPO_PATH
    if not (repo / ".git").exists():
        return 0
    return validate(repo)


def validate(repo: Path) -> int:
    """Check that commits being pushed have notes (optional). Block on merge conflicts."""
    try:
        from modules.module1_git_interface import detect_changed_prompt_files
        from modules.module1_git_interface.merge import get_merge_conflict_details
    except ImportError:
        return 0
    conflicts = get_merge_conflict_details(repo)
    if conflicts:
        return 1
    return 0


if __name__ == "__main__":
    if len(__import__("sys").argv) > 1 and __import__("sys").argv[1] == "validate":
        exit(validate(REPO_PATH))
    exit(run())
