"""Post-merge: update version graph with merge commit, record merge strategy."""

from pathlib import Path
from typing import Optional

REPO_PATH = Path.cwd()


def run(repo_path: Optional[Path] = None) -> int:
    """Update version graph after merge. Return 0."""
    repo = Path(repo_path) if repo_path else REPO_PATH
    if not (repo / ".git").exists():
        return 0
    try:
        from modules.module4_version_graph.storage import sync
        from modules.module4_version_graph.cache import invalidate
    except ImportError:
        return 0
    try:
        sync(repo)
        invalidate(repo)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    exit(run())
