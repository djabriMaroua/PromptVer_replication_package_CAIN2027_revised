"""CLI context object (repo path, verbose, etc.)."""

from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class CliContext:
    """Context passed to CLI commands."""

    repo_path: Path
    verbose: bool = False
    output_format: str = "table"  # table, json, etc.
    no_color: bool = False

    def ensure_repo(self) -> Path:
        """Return repo path; raise if not a Git repo."""
        if not (self.repo_path / ".git").exists():
            raise FileNotFoundError(f"Not a Git repository: {self.repo_path}")
        return self.repo_path
