"""Git Notes-backed prompt decomposition cache behavior."""

from __future__ import annotations

import subprocess
import importlib
from pathlib import Path
from unittest.mock import patch

from core.models import DiffResult
from modules.module1_git_interface.notes import read_notes_json, write_notes, write_notes_json
from modules.module1_git_interface.notes import iter_notes
from services.decomposition_cache import (
    decomposition_from_document,
    get_blob_sha,
    get_cached_decomposition,
    get_prompt_document_for_analysis,
    is_decomposition_cache_valid,
    render_prompt_from_document,
    rendered_document_hash,
    rendered_hash_matches_decomposition,
)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _write_prompt(repo: Path, instruction: str = "Classify sentiment.") -> Path:
    prompts = repo / "prompts"
    prompts.mkdir(exist_ok=True)
    path = prompts / "a.yaml"
    path.write_text(
        "\n".join(
            [
                "id: p1",
                "name: Prompt One",
                "system: You are a classifier.",
                f"instruction: {instruction}",
                "output_schema:",
                "  type: string",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _commit_prompt(repo: Path, message: str) -> str:
    _git(repo, "add", "prompts/a.yaml")
    _git(repo, "commit", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def test_cached_decomposition_is_reused_when_blob_sha_matches(repo_path: Path, monkeypatch):
    path = _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    blob_sha = get_blob_sha(repo_path, "prompts/a.yaml", sha)
    raw = path.read_text(encoding="utf-8")

    from modules.module2_yaml_parser.parser import parse_yaml_string

    doc = parse_yaml_string(raw)
    decomposition = decomposition_from_document(doc, raw)
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "source_mode": "raw",
            "source_blob_sha": blob_sha,
            "decomposition": decomposition,
        },
    )

    monkeypatch.setattr(
        "services.decomposition_cache.parse_yaml_text_best_effort",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("should use cache")),
    )

    cached = get_cached_decomposition(repo_path, "prompts/a.yaml", sha)
    assert cached == decomposition
    doc_from_cache, decomp_from_cache, source_blob_sha, used_cache = get_prompt_document_for_analysis(
        repo_path,
        "prompts/a.yaml",
        sha,
    )
    assert used_cache is True
    assert source_blob_sha == blob_sha
    assert decomp_from_cache == decomposition
    assert doc_from_cache is not None
    assert doc_from_cache.system == "You are a classifier."


def test_render_prompt_from_document_is_debug_only():
    from modules.module2_yaml_parser.parser import parse_yaml_string

    raw = "\n".join(
        [
            "id: p1",
            "system: You are a classifier.",
            "instruction: Classify sentiment.",
            "constraints:",
            "  - Return one label.",
            "",
        ]
    )
    doc = parse_yaml_string(raw)
    rendered = render_prompt_from_document(doc)

    assert "system:" in rendered
    assert "You are a classifier." in rendered
    assert "instruction:" in rendered
    assert rendered != raw
    assert rendered_document_hash(doc) != decomposition_from_document(doc, raw)["rendered_hash"]


def test_rendered_hash_matches_decomposition_when_debug_hash_is_used():
    from modules.module2_yaml_parser.parser import parse_yaml_string

    doc = parse_yaml_string("id: p1\nsystem: You are a classifier.\ninstruction: Classify sentiment.\n")
    assert rendered_hash_matches_decomposition(doc, {"rendered_hash": rendered_document_hash(doc)}) is True
    assert rendered_hash_matches_decomposition(doc, {"rendered_hash": "different"}) is False
    assert rendered_hash_matches_decomposition(doc, {}) is None


def test_cached_decomposition_is_invalidated_when_blob_sha_changes():
    stale_note = {
        "source_blob_sha": "old",
        "decomposition": {
            "role": "r",
            "directive": "d",
            "constraints": [],
            "examples": [],
            "output": {},
            "rendered_hash": "abc",
        },
    }
    assert is_decomposition_cache_valid(stale_note, "new") is False


def test_get_cached_decomposition_returns_none_for_stale_blob(repo_path: Path):
    _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "source_blob_sha": "not-the-current-blob",
            "decomposition": {
                "role": "r",
                "directive": "d",
                "constraints": [],
                "examples": [],
                "output": {},
                "rendered_hash": "abc",
            },
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) is None


def test_legacy_diffs_note_decomposition_is_reused(repo_path: Path):
    path = _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    blob_sha = get_blob_sha(repo_path, "prompts/a.yaml", sha)
    raw = path.read_text(encoding="utf-8")

    from modules.module2_yaml_parser.parser import parse_yaml_string

    doc = parse_yaml_string(raw)
    decomposition = decomposition_from_document(doc, raw)
    write_notes_json(
        repo_path,
        sha,
        {
            "promptver_version": "legacy",
            "diffs": [
                {
                    "path": "prompts/a.yaml",
                    "prompt_id": "p1",
                    "source_blob_sha": blob_sha,
                    "decomposition": decomposition,
                }
            ],
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) == decomposition


def test_note_without_analysis_still_provides_cache(repo_path: Path):
    path = _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    blob_sha = get_blob_sha(repo_path, "prompts/a.yaml", sha)
    raw = path.read_text(encoding="utf-8")

    from modules.module2_yaml_parser.parser import parse_yaml_string

    decomposition = decomposition_from_document(parse_yaml_string(raw), raw)
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "source_blob_sha": blob_sha,
            "decomposition": decomposition,
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) == decomposition


def test_note_without_decomposition_is_ignored(repo_path: Path):
    _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    blob_sha = get_blob_sha(repo_path, "prompts/a.yaml", sha)
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "source_blob_sha": blob_sha,
            "analysis": {"label": "patch"},
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) is None


def test_note_without_rendered_hash_is_ignored(repo_path: Path):
    _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    blob_sha = get_blob_sha(repo_path, "prompts/a.yaml", sha)
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "source_blob_sha": blob_sha,
            "decomposition": {
                "role": "r",
                "directive": "d",
                "constraints": [],
                "examples": [],
                "output": {},
            },
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) is None


def test_note_without_source_blob_sha_is_ignored(repo_path: Path):
    raw_path = _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")

    from modules.module2_yaml_parser.parser import parse_yaml_string

    raw = raw_path.read_text(encoding="utf-8")
    write_notes_json(
        repo_path,
        sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "decomposition": decomposition_from_document(parse_yaml_string(raw), raw),
        },
    )

    assert get_cached_decomposition(repo_path, "prompts/a.yaml", sha) is None


def test_malformed_git_note_is_ignored_and_recomputed(repo_path: Path):
    _write_prompt(repo_path)
    sha = _commit_prompt(repo_path, "init")
    write_notes(repo_path, sha, b"not json {{{")

    doc, decomposition, _blob, used_cache = get_prompt_document_for_analysis(
        repo_path,
        "prompts/a.yaml",
        sha,
    )

    assert used_cache is False
    assert doc is not None
    assert decomposition is not None
    assert decomposition["role"] == "You are a classifier."


def test_iter_notes_filters_legacy_and_current_notes(repo_path: Path):
    path = _write_prompt(repo_path)
    first_sha = _commit_prompt(repo_path, "init")
    first_blob = get_blob_sha(repo_path, "prompts/a.yaml", first_sha)
    raw = path.read_text(encoding="utf-8")

    from modules.module2_yaml_parser.parser import parse_yaml_string

    write_notes_json(
        repo_path,
        first_sha,
        {
            "diffs": [
                {
                    "path": "prompts/a.yaml",
                    "prompt_id": "p1",
                    "source_blob_sha": first_blob,
                    "decomposition": decomposition_from_document(parse_yaml_string(raw), raw),
                }
            ],
        },
    )
    _write_prompt(repo_path, instruction="Classify sentiment. Return JSON.")
    second_sha = _commit_prompt(repo_path, "update")
    write_notes_json(
        repo_path,
        second_sha,
        {
            "path": "prompts/a.yaml",
            "prompt_id": "p1",
            "analysis": {"label": "minor"},
        },
    )

    rows = list(iter_notes(repo_path, prompt_id="p1", path="prompts/a.yaml"))
    assert [r.commit_sha for r in rows] == [first_sha, second_sha]
    assert rows[0].metadata["source_blob_sha"] == first_blob
    assert rows[1].metadata["analysis"]["label"] == "minor"


def test_incomplete_decomposition_is_invalid():
    note = {"source_blob_sha": "same", "decomposition": {"role": "r"}}
    assert is_decomposition_cache_valid(note, "same") is False



def test_runtime_prompt_loading_does_not_read_git_notes(repo_path: Path, monkeypatch):
    _write_prompt(repo_path)
    monkeypatch.setattr(
        "modules.module1_git_interface.notes.read_notes_json",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("runtime loader read Git Notes")),
    )

    from modules.module2_yaml_parser.loader import load_prompt_files

    prompts = load_prompt_files(repo_path)
    assert len(prompts) == 1
    assert prompts[0][1].id == "p1"
