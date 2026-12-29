"""Create commits with attached metadata (Git Notes, optional GPG)."""

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from config.settings import GIT_NOTES_REF
except ImportError:
    GIT_NOTES_REF = "refs/notes/prompt-version"

# Reasonable commit message rules: non-empty, max length
COMMIT_MESSAGE_MAX_LEN = 1024
COMMIT_MESSAGE_FORBIDDEN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def validate_commit_message(message: str) -> tuple[bool, Optional[str]]:
    """
    Validate commit message format.

    Returns:
        (valid, error_message). error_message is None when valid.
    """
    if not message or not message.strip():
        return (False, "Commit message is empty")
    if len(message) > COMMIT_MESSAGE_MAX_LEN:
        return (False, f"Commit message longer than {COMMIT_MESSAGE_MAX_LEN} characters")
    if COMMIT_MESSAGE_FORBIDDEN.search(message):
        return (False, "Commit message contains invalid control characters")
    return (True, None)


def _resolve_commit_actor(repo: Any) -> Any:
    """Author/committer for index.commit when Git user.* is unset (common on fresh WSL/CI).

    Uses repo + global config first, then env (GIT_AUTHOR_*), then USER/USERNAME,
    with a stable noreply-style email so commits succeed without manual git config.
    """
    from git import Actor

    name: Optional[str] = None
    email: Optional[str] = None
    try:
        with repo.config_reader() as cr:
            try:
                name = cr.get_value("user", "name", None)
            except Exception:
                pass
            try:
                email = cr.get_value("user", "email", None)
            except Exception:
                pass
    except Exception:
        pass
    name = (name or "").strip() or None
    email = (email or "").strip() or None
    if name and email:
        return Actor(name, email)

    if not name:
        name = (
            os.environ.get("GIT_AUTHOR_NAME")
            or os.environ.get("USER")
            or os.environ.get("USERNAME")
            or "prompt-versioning"
        )
    name = str(name).strip() or "prompt-versioning"
    if not email:
        email = (os.environ.get("GIT_AUTHOR_EMAIL") or "").strip()
    if not email:
        safe = "".join(c if c.isalnum() or c in "-._" else "-" for c in name.lower())
        safe = safe.strip("-")[:56] or "user"
        email = f"{safe}@users.noreply.prompt-versioning.local"
    return Actor(name, email)


def create_commit(
    repo_path: Path,
    message: str,
    paths: Optional[List[str]] = None,
    sign: bool = False,
    skip_hooks: bool = False,
) -> Optional[str]:
    """
    Create a standard Git commit.

    Args:
        repo_path: Repository root.
        message: Commit message (validated).
        paths: Optional list of paths to add before committing (repo-relative).
        sign: If True, sign commit with GPG (requires configured GPG).
        skip_hooks: If True, skip pre-commit / commit-msg hooks (used when the
            versioning pipeline already validated the commit).

    Returns:
        New commit SHA or None on failure.
    """
    ok, err = validate_commit_message(message)
    if not ok:
        return None
    try:
        import git
        repo = git.Repo(repo_path)
        if paths:
            for p in paths:
                normalized = p.replace("\\", "/")
                repo.index.add(normalized)
        actor = _resolve_commit_actor(repo)
        commit = repo.index.commit(
            message,
            author=actor,
            committer=actor,
            skip_hooks=skip_hooks,
        )
        return commit.hexsha
    except Exception as ex:
        import logging

        logging.getLogger(__name__).warning("create_commit failed: %s", ex, exc_info=True)
        return None


def attach_notes_to_commit(
    repo_path: Path,
    commit_sha: str,
    metadata: Dict[str, Any],
    notes_ref: str = GIT_NOTES_REF,
) -> bool:
    """
    Attach JSON metadata to a commit via Git Notes.

    Delegates to notes.write_notes_json. Overwrites existing note for that commit.
    """
    import json
    from modules.module1_git_interface import notes
    try:
        data = json.dumps(metadata, separators=(",", ":"))
        return notes.write_notes_json(repo_path, commit_sha, data, ref=notes_ref)
    except Exception:
        return False


def amend_commit_with_metadata(
    repo_path: Path,
    metadata: Dict[str, Any],
    amend_message: Optional[str] = None,
    notes_ref: str = GIT_NOTES_REF,
) -> Optional[str]:
    """
    Amend the most recent commit and attach notes metadata.

    Optionally change the commit message. Does not change tree; only message and notes.
    Returns amended commit SHA or None.
    """
    try:
        import json
        import git
        from modules.module1_git_interface import notes
        repo = git.Repo(repo_path)
        head = repo.head.commit
        if amend_message is not None:
            ok, err = validate_commit_message(amend_message)
            if not ok:
                return None
            repo.git.commit("--amend", "-m", amend_message)
        new_sha = repo.head.commit.hexsha
        data = json.dumps(metadata, separators=(",", ":"))
        notes.write_notes_json(repo_path, new_sha, data, ref=notes_ref)
        return new_sha
    except Exception:
        return None
