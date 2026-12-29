"""Git Notes read/write for version graph storage (refs/notes/prompt-version)."""

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

try:
    from config.settings import GIT_NOTES_REF
except ImportError:
    GIT_NOTES_REF = "refs/notes/prompt-version"

# Storage format (semantic metadata/cache on commits).
# Raw prompt files remain the source of truth. Git Notes are PromptVer audit/history/cache
# only; production prompt loading should not read this metadata during normal LLM calls.
# {
#   "promptver_version": "...",
#   "path": "prompts/foo.yaml",
#   "commit_sha": "...",
#   "parent_shas": ["..."],
#   "prompt_id": "string",
#   "source_mode": "raw",
#   "source_blob_sha": "<git blob sha>",
#   "decomposition": {
#     "role": "...",
#     "directive": "...",
#     "constraints": ["..."],
#     "examples": [],
#     "output": {},
#     "rendered_hash": "sha256..."
#   },
#   "analysis": {
#     "label": "patch|minor|major",
#     "reasoning": "...",
#     "operators": ["E4"],
#     "disposition": "allow|warn|block",
#     "violations": []
#   },
#   "diffs": [
#     {
#       "path": "prompts/foo.yaml",
#       "prompt_id": "...",
#       "source_mode": "raw",
#       "source_blob_sha": "<git blob sha>",
#       "decomposition": { ... },
#       "analysis": { ... },
#       "semantic_diff": { "operators": ["E4"], "distance": 0.1 },
#       "details": { ... },
#       "versioning": {
#         "label": "minor|major|patch",
#         "disposition": "allow|warn|block",
#         "diagnostic": "...",
#         "scores": { "eta", "mu", "xi", "delta" },
#         "operators": ["E4"],
#         "violations": [...],
#         "llm": true
#       }
#     }
#   ],
#   "evaluation": null
# }


@dataclass(frozen=True)
class PromptNote:
    """One PromptVer note entry for a commit/path pair."""

    commit_sha: str
    prompt_id: str = ""
    path: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    commit_timestamp: int = 0


def read_notes(repo_path: Path, commit_sha: Optional[str] = None, ref: str = GIT_NOTES_REF) -> Optional[bytes]:
    """Read raw notes blob for a commit (default HEAD)."""
    try:
        import git
        repo = git.Repo(repo_path)
        sha = commit_sha or (repo.head.commit.hexsha if repo.head.is_valid() else None)
        if not sha:
            return None
        return repo.git.notes("--ref", ref, "show", sha).encode("utf-8")
    except Exception:
        return None


def read_notes_json(
    repo_path: Path,
    commit_sha: Optional[str] = None,
    ref: str = GIT_NOTES_REF,
) -> Optional[Dict[str, Any]]:
    """Read metadata from commit notes as JSON. Returns dict or None."""
    raw = read_notes(repo_path, commit_sha=commit_sha, ref=ref)
    if raw is None:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def write_notes(repo_path: Path, commit_sha: str, data: bytes, ref: str = GIT_NOTES_REF) -> bool:
    """Write raw note for commit (overwrites existing)."""
    try:
        import git
        repo = git.Repo(repo_path)
        repo.git.notes("--ref", ref, "add", "-f", "-m", data.decode("utf-8"), commit_sha)
        return True
    except Exception:
        return False


def write_notes_json(
    repo_path: Path,
    commit_sha: str,
    data: Any,
    ref: str = GIT_NOTES_REF,
) -> bool:
    """
    Write JSON metadata to commit notes.

    data can be dict (serialized to JSON) or already JSON string.
    """
    if isinstance(data, dict):
        payload = json.dumps(data, separators=(",", ":"))
    else:
        payload = str(data)
    return write_notes(repo_path, commit_sha, payload.encode("utf-8"), ref=ref)


def list_notes(repo_path: Path, ref: str = GIT_NOTES_REF) -> List[Dict[str, str]]:
    """
    List all notes in the repository for the given notes ref.

    Returns list of {"commit_sha": "..."} for each commit that has a note.
    """
    try:
        import git
        repo = git.Repo(repo_path)
        out = repo.git.notes("--ref", ref, "list")
        result = []
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            # git notes list format: <note-object> <annotated-object> (commit sha)
            if len(parts) >= 2:
                result.append({"commit_sha": parts[1]})
            elif parts:
                result.append({"commit_sha": parts[0]})
        return result
    except Exception:
        return []


def _topological_order(repo_path: Path) -> dict[str, int]:
    """Return commit -> topo index; fall back to empty order on non-Git errors."""
    try:
        import git

        repo = git.Repo(repo_path)
        out = repo.git.rev_list("--topo-order", "--reverse", "--all")
        return {sha.strip(): i for i, sha in enumerate(out.splitlines()) if sha.strip()}
    except Exception:
        return {}


def _commit_timestamp(repo_path: Path, commit_sha: str) -> int:
    try:
        import git

        return int(git.Repo(repo_path).commit(commit_sha).committed_date)
    except Exception:
        return 0


def _note_entries_for_filters(meta: Dict[str, Any], prompt_id: str | None, path: str | None) -> list[Dict[str, Any]]:
    """Return top-level or legacy diffs[] entries matching optional filters."""
    path_filter = path.replace("\\", "/").strip().lstrip("./") if path else None
    entries: list[Dict[str, Any]] = []
    if "diffs" in meta and isinstance(meta.get("diffs"), list):
        for item in meta["diffs"]:
            if isinstance(item, dict):
                entry = {**meta, **item}
                entry.setdefault("commit_sha", meta.get("commit_sha"))
                entries.append(entry)
    else:
        entries.append(meta)

    matched: list[Dict[str, Any]] = []
    for entry in entries:
        entry_prompt_id = str(entry.get("prompt_id") or "")
        entry_path = str(entry.get("path") or "").replace("\\", "/").strip().lstrip("./")
        if prompt_id is not None and entry_prompt_id != prompt_id:
            continue
        if path_filter is not None and entry_path != path_filter:
            continue
        matched.append(entry)
    return matched


def iter_notes(
    repo_path: Path,
    prompt_id: str | None = None,
    path: str | None = None,
    ref: str = GIT_NOTES_REF,
) -> Iterator[PromptNote]:
    """Iterate PromptVer notes ordered by commit topology, then commit timestamp.

    Supports both the current one-note-per-prompt shape and legacy notes that store
    per-file metadata in a ``diffs`` array.
    """
    topo_order = _topological_order(repo_path)
    rows: list[PromptNote] = []
    for item in list_notes(repo_path, ref=ref):
        sha = item.get("commit_sha", "")
        if not sha:
            continue
        meta = read_notes_json(repo_path, commit_sha=sha, ref=ref)
        if not isinstance(meta, dict):
            continue
        meta.setdefault("commit_sha", sha)
        ts = _commit_timestamp(repo_path, sha)
        for entry in _note_entries_for_filters(meta, prompt_id, path):
            rows.append(
                PromptNote(
                    commit_sha=sha,
                    prompt_id=str(entry.get("prompt_id") or ""),
                    path=str(entry.get("path") or ""),
                    metadata=entry,
                    commit_timestamp=ts,
                )
            )
    rows.sort(key=lambda n: (topo_order.get(n.commit_sha, 10**12), n.commit_timestamp, n.commit_sha, n.path))
    yield from rows


def delete_notes(repo_path: Path, commit_sha: str, ref: str = GIT_NOTES_REF) -> bool:
    """Remove note for the given commit."""
    try:
        import git
        repo = git.Repo(repo_path)
        repo.git.notes("--ref", ref, "remove", commit_sha)
        return True
    except Exception:
        return False
