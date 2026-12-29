"""PromptVer policy configuration loaded from promptver.yml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_BLOCK_MAJOR_BRANCHES = ["main", "master", "production"]


@dataclass(frozen=True)
class PromptVerPolicy:
    """Repository-local PromptVer policy."""

    block_major_on_branches: list[str] = field(default_factory=lambda: list(DEFAULT_BLOCK_MAJOR_BRANCHES))


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml

        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_policy(repo_path: Path) -> PromptVerPolicy:
    """Load promptver.yml/promptver.yaml with conservative defaults."""
    repo = Path(repo_path)
    data: dict[str, Any] = {}
    for name in ("promptver.yml", "promptver.yaml"):
        candidate = repo / name
        if candidate.is_file():
            data = _load_yaml(candidate)
            break
    branches = data.get("block_major_on_branches", DEFAULT_BLOCK_MAJOR_BRANCHES)
    if branches is None:
        branches = []
    if isinstance(branches, str):
        branches = [branches]
    if not isinstance(branches, list):
        branches = DEFAULT_BLOCK_MAJOR_BRANCHES
    return PromptVerPolicy(block_major_on_branches=[str(b) for b in branches if str(b).strip()])


def is_major_blocked_on_branch(repo_path: Path, branch: str | None, label: str) -> bool:
    """True when policy blocks a MAJOR edit on the current branch."""
    if (label or "").strip().lower() != "major" or not branch:
        return False
    policy = load_policy(repo_path)
    protected = {b.strip() for b in policy.block_major_on_branches if b.strip()}
    return branch in protected
