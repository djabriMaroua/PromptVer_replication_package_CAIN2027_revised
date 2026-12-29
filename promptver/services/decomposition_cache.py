"""Prompt decomposition cache stored in Git Notes.

The raw prompt file remains the source of truth for developers and runtime code.
This module is only for PromptVer developer-time analysis (diff/commit/history):
Git Notes hold generated metadata/cache tied to the Git blob SHA of the raw prompt.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Optional

from core.models import PromptDocument
from modules.module1_git_interface.notes import read_notes_json
from modules.module1_git_interface.retriever import retrieve_file_content
from modules.module2_yaml_parser.lenient_prompt_loader import parse_yaml_text_best_effort

DECOMPOSITION_REQUIRED_KEYS = {
    "role",
    "directive",
    "constraints",
    "examples",
    "output",
    "rendered_hash",
}
PROMPTVER_METADATA_VERSION = "0.1"


def rendered_hash(raw_content: str) -> str:
    """Hash of the raw prompt text used to produce the generated decomposition."""
    return hashlib.sha256((raw_content or "").encode("utf-8")).hexdigest()


def render_prompt_from_document(doc: PromptDocument | None) -> str:
    """Best-effort debug rendering from PromptDocument components.

    Raw prompt files remain the source of truth. This helper is intentionally
    only for tests/debugging and does not try to reproduce the original YAML.
    """
    if doc is None:
        return ""
    sections: list[tuple[str, Any]] = [
        ("system", doc.system),
        ("instruction", doc.instruction),
        ("context", doc.context),
        ("constraints", doc.constraints),
        ("examples", doc.examples),
        ("output_schema", doc.output_schema),
    ]
    parts: list[str] = []
    for name, value in sections:
        if value is None or value == "":
            continue
        if isinstance(value, (dict, list)):
            rendered = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)
        else:
            rendered = str(value).strip()
        if rendered:
            parts.append(f"{name}:\n{rendered}")
    return "\n\n".join(parts).strip()


def rendered_document_hash(doc: PromptDocument | None) -> str:
    """Hash the debug rendering of a PromptDocument."""
    return rendered_hash(render_prompt_from_document(doc))


def rendered_hash_matches_decomposition(
    doc: PromptDocument | None,
    decomposition: dict[str, Any] | None,
) -> Optional[bool]:
    """Compare debug-rendered hash with cached decomposition hash when available."""
    if not isinstance(decomposition, dict):
        return None
    expected = decomposition.get("rendered_hash")
    if not isinstance(expected, str) or not expected:
        return None
    return rendered_document_hash(doc) == expected


def get_blob_sha(repo_path: Path, relative_path: str, ref: str = "HEAD") -> Optional[str]:
    """Return the Git blob SHA for a prompt at ref, STAGED, or WORKING.

    For WORKING, this computes the blob object ID from the file contents without
    writing anything to Git. It is still only metadata/cache validation.
    """
    try:
        import git

        repo = git.Repo(Path(repo_path).resolve())
        rel = relative_path.replace("\\", "/").strip().lstrip("./")
        if ref == "WORKING":
            full = Path(repo_path).resolve() / rel
            if not full.is_file():
                return None
            return str(repo.git.hash_object(str(full))).strip() or None
        if ref == "STAGED":
            out = repo.git.ls_files("-s", "--", rel)
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 3 and parts[2] == "0":
                    return parts[1]
            return None
        commit = repo.commit(ref)
        blob = commit.tree / rel
        return str(blob.hexsha)
    except Exception:
        return None


def _commit_sha(repo_path: Path, commit_ref: str) -> Optional[str]:
    try:
        import git

        return git.Repo(Path(repo_path).resolve()).commit(commit_ref).hexsha
    except Exception:
        return None


def is_decomposition_schema_complete(decomposition: Any) -> bool:
    """True when a note decomposition has the minimal generated-cache schema."""
    if not isinstance(decomposition, dict):
        return False
    if not DECOMPOSITION_REQUIRED_KEYS.issubset(decomposition.keys()):
        return False
    if not isinstance(decomposition.get("constraints"), list):
        return False
    if not isinstance(decomposition.get("examples"), list):
        return False
    return isinstance(decomposition.get("rendered_hash"), str)


def is_decomposition_cache_valid(note: dict[str, Any] | None, current_blob_sha: str | None) -> bool:
    """Validate a note entry against the raw prompt Git blob SHA."""
    if not isinstance(note, dict) or not current_blob_sha:
        return False
    if note.get("source_blob_sha") != current_blob_sha:
        return False
    return is_decomposition_schema_complete(note.get("decomposition"))


def _note_entry_for_path(note: dict[str, Any] | None, path: str) -> Optional[dict[str, Any]]:
    """Return the note entry for a prompt path from new or legacy note shapes."""
    if not isinstance(note, dict):
        return None
    rel = path.replace("\\", "/").strip().lstrip("./")
    if note.get("path") == rel and "decomposition" in note:
        return note
    diffs = note.get("diffs")
    if isinstance(diffs, list):
        for item in diffs:
            if isinstance(item, dict) and str(item.get("path") or "").replace("\\", "/") == rel:
                return item
    return None


def get_cached_decomposition(
    repo_path: Path,
    path: str,
    commit_ref: str = "HEAD",
) -> Optional[dict[str, Any]]:
    """Return cached decomposition for path/ref when the note matches the blob SHA.

    Missing notes, malformed JSON, old notes without decomposition, or stale blob
    SHAs all return None so callers can recompute without crashing.
    """
    sha = _commit_sha(repo_path, commit_ref)
    if not sha:
        return None
    current_blob_sha = get_blob_sha(repo_path, path, commit_ref)
    note = read_notes_json(repo_path, commit_sha=sha)
    entry = _note_entry_for_path(note, path)
    if not is_decomposition_cache_valid(entry, current_blob_sha):
        return None
    decomposition = entry.get("decomposition")
    return decomposition if isinstance(decomposition, dict) else None


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    return [value]


def _join_list(value: Any) -> str | None:
    if not isinstance(value, list):
        return str(value) if value is not None else None
    parts = [str(v).strip() for v in value if str(v).strip()]
    return "\n".join(parts) if parts else None


def decomposition_from_document(doc: PromptDocument, raw_content: str) -> dict[str, Any]:
    """Serialize generated PromptDocument components into the Git Notes cache shape."""
    return {
        "role": doc.system or "",
        "directive": doc.instruction or "",
        "context": doc.context or "",
        "constraints": _as_list(doc.constraints),
        "examples": _as_list(doc.examples),
        "output": doc.output_schema if doc.output_schema is not None else {},
        "model_snapshot": doc.model_snapshot or "",
        "rendered_hash": rendered_hash(raw_content),
    }


def document_from_decomposition(
    decomposition: dict[str, Any],
    *,
    prompt_id: str = "",
    name: str = "",
) -> PromptDocument:
    """Rebuild enough of PromptDocument for semantic diff from cached components."""
    return PromptDocument(
        id=prompt_id or "",
        name=name or "",
        system=str(decomposition.get("role") or ""),
        instruction=str(decomposition.get("directive") or "") or None,
        context=str(decomposition.get("context") or "") or None,
        constraints=_join_list(decomposition.get("constraints")),
        examples=_join_list(decomposition.get("examples")),
        output_schema=decomposition.get("output") or None,
        model_snapshot=str(decomposition.get("model_snapshot") or "") or None,
    )


def get_prompt_document_for_analysis(
    repo_path: Path,
    path: str,
    ref: str,
    *,
    raw_content: str | None = None,
) -> tuple[PromptDocument | None, dict[str, Any] | None, str | None, bool]:
    """Return (doc, decomposition, blob_sha, used_cache) for developer-time analysis.

    Runtime prompt loading must keep reading raw prompt files directly; this helper is
    intentionally used only by PromptVer diff/commit/history-style inspection paths.
    """
    source_blob_sha = get_blob_sha(repo_path, path, ref)
    if ref not in {"WORKING", "STAGED"}:
        cached = get_cached_decomposition(repo_path, path, ref)
        if cached is not None:
            return (
                document_from_decomposition(
                    cached,
                    prompt_id=_prompt_id_from_note(repo_path, path, ref),
                ),
                cached,
                source_blob_sha,
                True,
            )
    content = raw_content if raw_content is not None else retrieve_file_content(repo_path, path, ref)
    if content is None:
        return None, None, source_blob_sha, False
    doc, _used_lenient = parse_yaml_text_best_effort(content)
    decomp = decomposition_from_document(doc, content)
    return doc, decomp, source_blob_sha, False


def _prompt_id_from_note(repo_path: Path, path: str, commit_ref: str) -> str:
    sha = _commit_sha(repo_path, commit_ref)
    if not sha:
        return ""
    note = read_notes_json(repo_path, commit_sha=sha)
    entry = _note_entry_for_path(note, path)
    if isinstance(entry, dict):
        return str(entry.get("prompt_id") or "")
    if isinstance(note, dict):
        return str(note.get("prompt_id") or "")
    return ""


def analysis_note(
    *,
    label: str,
    reasoning: str,
    operators: list[str],
    violations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compact PromptVer analysis block stored beside the decomposition cache."""
    return {
        "label": (label or "").lower(),
        "reasoning": reasoning or "",
        "operators": list(operators),
        "violations": list(violations),
    }


def json_safe(data: Any) -> Any:
    """Return a JSON-compatible value for note payloads."""
    try:
        json.dumps(data)
        return data
    except (TypeError, ValueError):
        return str(data)
