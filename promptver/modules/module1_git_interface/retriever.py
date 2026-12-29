"""Retrieve content of prompt files at specific Git states."""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

# Max size (bytes) to treat as text; larger rejected for string return
MAX_TEXT_SIZE = 1024 * 1024  # 1 MiB

# Bytes that suggest binary content
BINARY_INDICATORS = (b"\x00",)


@dataclass
class RetrievalMetadata:
    """Metadata for a retrieved file version."""

    author: Optional[str] = None
    timestamp: Optional[str] = None
    message: Optional[str] = None
    commit_sha: Optional[str] = None
    ref: Optional[str] = None


def _is_binary(content: bytes) -> bool:
    """Heuristic: null byte or high proportion of non-text bytes."""
    if not content:
        return False
    if any(b in content for b in BINARY_INDICATORS):
        return True
    try:
        content.decode("utf-8")
        return False
    except UnicodeDecodeError:
        return True


def retrieve_file_content(
    repo_path: Path,
    relative_path: str,
    ref: str = "HEAD",
) -> Optional[str]:
    """
    Get file content at ref (commit SHA, "HEAD", "STAGED", "WORKING").

    Rejects binary files (returns None). For large files see retrieve_file_content_with_metadata
    which can enforce size limits.

    Returns:
        Raw file content as string, or None if not found / binary / error.
    """
    result = retrieve_file_content_with_metadata(repo_path, relative_path, ref)
    return result[0] if result else None


def retrieve_file_content_with_metadata(
    repo_path: Path,
    relative_path: str,
    ref: str = "HEAD",
    max_size: int = MAX_TEXT_SIZE,
    reject_binary: bool = True,
) -> Optional[tuple[str, RetrievalMetadata]]:
    """
    Get file content at ref with metadata (author, timestamp, message).

    Handles ref one of: commit SHA, "HEAD", "STAGED", "WORKING".
    For "WORKING", metadata may be partial (no commit).

    Args:
        repo_path: Repository root.
        relative_path: Repo-relative file path (forward slashes).
        ref: "HEAD", "STAGED", "WORKING", or a commit SHA.
        max_size: Max bytes to read; larger returns None.
        reject_binary: If True, binary content returns None.

    Returns:
        (content_str, metadata) or None if file missing, binary, or too large.
    """
    try:
        import git
    except ImportError:
        return None

    repo_path = Path(repo_path).resolve()
    relative_path = relative_path.replace("\\", "/")
    full_path = repo_path / relative_path

    try:
        repo = git.Repo(repo_path)
    except Exception:
        return None

    content: Optional[str] = None
    meta = RetrievalMetadata(ref=ref)

    if ref == "WORKING":
        if not full_path.is_file():
            return None
        try:
            raw = full_path.read_bytes()
        except Exception:
            return None
        if len(raw) > max_size:
            return None
        if reject_binary and _is_binary(raw):
            return None
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
        # No commit for working copy
        return (content, meta)

    if ref == "STAGED":
        try:
            raw = repo.git.show(f":{relative_path}")
            raw_bytes = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(raw_bytes) > max_size:
                return None
            if reject_binary and _is_binary(raw_bytes):
                return None
            content = raw if isinstance(raw, str) else raw.decode("utf-8")
            meta.commit_sha = repo.head.commit.hexsha
            meta.author = repo.head.commit.author.name if repo.head.commit.author else None
            meta.timestamp = str(repo.head.commit.committed_datetime) if repo.head.commit.committed_datetime else None
            meta.message = repo.head.commit.message
            return (content, meta)
        except Exception:
            return None

    # HEAD or commit SHA
    try:
        commit = repo.commit(ref)
        blob = commit.tree / relative_path
        raw = blob.data_stream.read()
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > max_size:
            return None
        if reject_binary and _is_binary(raw):
            return None
        content = raw.decode("utf-8")
        meta.commit_sha = commit.hexsha
        meta.author = commit.author.name if commit.author else None
        meta.timestamp = str(commit.committed_datetime) if commit.committed_datetime else None
        meta.message = commit.message
        return (content, meta)
    except (KeyError, ValueError, Exception):
        return None


def retrieve_from_parent_commit(
    repo_path: Path,
    relative_path: str,
    commit_ref: str = "HEAD",
) -> Optional[tuple[str, RetrievalMetadata]]:
    """
    Retrieve file content from the parent of the given commit.

    Args:
        repo_path: Repository root.
        relative_path: Repo-relative file path.
        commit_ref: Commit ref (default HEAD).

    Returns:
        (content, metadata) or None.
    """
    try:
        import git
    except ImportError:
        return None
    try:
        repo = git.Repo(repo_path)
        commit = repo.commit(commit_ref)
        if not commit.parents:
            return None
        parent = commit.parents[0]
        return retrieve_file_content_with_metadata(
            repo_path,
            relative_path,
            ref=parent.hexsha,
        )
    except Exception:
        return None
