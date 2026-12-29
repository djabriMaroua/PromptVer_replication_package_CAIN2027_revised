"""Write a PromptVer decision trace to refs/notes/promptver.

Uses modules.module1_git_interface.notes. The ref argument already exists
there; the historical default remains refs/notes/prompt-version.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from modules.module1_git_interface.notes import write_notes_json

from promptver import NOTES_REF


def resolve_commit(repo_path: Path, commit: str = "HEAD") -> str:
    out = subprocess.run(
        ["git", "rev-parse", commit],
        cwd=repo_path,
        check=True,
        capture_output=True,
        text=True,
    )
    return out.stdout.strip()


def attach_trace(repo_path: Path, commit: str, trace: dict[str, Any]) -> str:
    sha = resolve_commit(repo_path, commit)
    ok = write_notes_json(repo_path, sha, trace, ref=NOTES_REF)
    if not ok:
        raise RuntimeError(f"Could not write git note {NOTES_REF} on {sha}")
    return sha
