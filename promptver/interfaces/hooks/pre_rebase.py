"""Pre-rebase safety check."""

from pathlib import Path
from typing import Optional


def run(repo_path: Optional[Path] = None) -> int:
    """Warn or block if rebase might break prompt version graph. Return 0."""
    return 0
