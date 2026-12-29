"""Restore a prompt YAML file from a Git commit (full file = all components)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config.settings import PROMPTS_DIR
from modules.module1_git_interface.retriever import retrieve_file_content_with_metadata


class RollbackError(RuntimeError):
    """Rollback could not read the file at the given ref or path is invalid."""


@dataclass
class RollbackResult:
    """Outcome of restoring the working-tree file from Git."""

    relative_path: str
    ref_used: str
    commit_sha: str
    commit_message: str
    bytes_written: int


def resolve_prompt_relative_path(
    repo_path: Path,
    file_arg: str,
    prompts_dir: str | None = None,
) -> str:
    """Resolve user input to a repo-relative path under ``prompts_dir`` (default ``prompts``)."""
    pd = (prompts_dir or PROMPTS_DIR).strip().replace("\\", "/").strip("/")
    repo_path = Path(repo_path).resolve()
    raw = (file_arg or "").strip().replace("\\", "/")
    if not raw:
        raise RollbackError("No file path given.")

    p = Path(raw)
    if p.is_absolute():
        try:
            rel = p.resolve().relative_to(repo_path)
        except ValueError as e:
            raise RollbackError(f"Path must be inside the repository: {file_arg}") from e
    else:
        rel = Path(raw)

    rel_s = rel.as_posix().lstrip("/")
    # Single filename → under prompts dir; already "pd/..." → use as-is; nested paths must start with pd/
    if rel_s.startswith(f"{pd}/"):
        pass
    elif "/" not in rel_s:
        rel_s = f"{pd}/{rel_s}"
    else:
        raise RollbackError(
            f"Use a path starting with '{pd}/' (e.g. {pd}/my-prompt.yaml or {pd}/sub/prompt.yaml), "
            f"not {file_arg!r}"
        )

    prompts_root = (repo_path / pd).resolve()
    full = (repo_path / rel_s).resolve()
    try:
        full.relative_to(prompts_root)
    except ValueError as e:
        raise RollbackError(
            f"Prompt file must be under '{pd}/' (resolved: {rel_s}). "
            f"Set PV_PROMPTS_DIR if your prompts live elsewhere."
        ) from e

    suffix = Path(rel_s).suffix.lower()
    if suffix not in (".yaml", ".yml"):
        raise RollbackError(f"Expected a .yaml or .yml prompt file, got: {rel_s}")

    return rel_s


def _default_rollback_ref() -> str:
    """Restore from the commit before the current HEAD (previous revision)."""
    return "HEAD~1"


def rollback_prompt_to_commit(
    repo_path: Path,
    file_arg: str,
    *,
    commit: Optional[str] = None,
    prompts_dir: str | None = None,
    dry_run: bool = False,
) -> RollbackResult:
    """
    Overwrite the working-tree prompt file with the exact blob from Git at ``commit``.

    If ``commit`` is None, uses ``HEAD~1`` (previous commit), i.e. undo the last commit's
    change to this file when that commit only touched this prompt — or more generally,
    restore the file as it was in the parent of HEAD.

    The full YAML is written back, so all prompt components (R/D/C/E/O, etc.) match that commit.

    Args:
        repo_path: Repository root.
        file_arg: Path as given by the user (e.g. ``prompts/chat.yaml`` or ``chat.yaml``).
        commit: Git ref (SHA, branch, tag, ``HEAD~1``, …). Default: previous commit.
        prompts_dir: Override prompts directory (default from config / ``PV_PROMPTS_DIR``).
        dry_run: If True, do not write; still validates ref and reads content.

    Raises:
        RollbackError: Path invalid, file missing at ref, or Git error.
    """
    repo_path = Path(repo_path).resolve()
    rel = resolve_prompt_relative_path(repo_path, file_arg, prompts_dir)
    ref_used = (commit or "").strip() or _default_rollback_ref()

    got = retrieve_file_content_with_metadata(repo_path, rel, ref=ref_used)
    if not got:
        raise RollbackError(
            f"Could not read '{rel}' at ref '{ref_used}'. "
            "The path may not exist in that commit, may be binary, or the ref may be invalid "
            "(e.g. no parent commit for HEAD~1 on a single-commit repo)."
        )

    content, meta = got
    sha = (meta.commit_sha or ref_used)[:40]
    msg = (meta.message or "").strip().split("\n")[0][:200]

    if dry_run:
        return RollbackResult(
            relative_path=rel,
            ref_used=ref_used,
            commit_sha=sha,
            commit_message=msg,
            bytes_written=len(content.encode("utf-8")),
        )

    dest = repo_path / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return RollbackResult(
        relative_path=rel,
        ref_used=ref_used,
        commit_sha=sha,
        commit_message=msg,
        bytes_written=len(content.encode("utf-8")),
    )
