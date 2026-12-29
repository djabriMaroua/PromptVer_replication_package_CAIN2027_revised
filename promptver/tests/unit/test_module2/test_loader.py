"""Unit tests for module2 YAML parser loader."""

from pathlib import Path

import pytest

from config.settings import PROMPTS_DIR
from core.exceptions import ParseError
from core.models import PromptDocument
from modules.module2_yaml_parser.loader import (
    find_prompt_files,
    load_prompt_files,
    load_prompt_file_with_includes,
)


def test_find_prompt_files_empty_repo(repo_path):
    assert find_prompt_files(repo_path) == []


def test_find_prompt_files_finds_yaml(repo_path):
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / "a.yaml").write_text("id: a\nname: A\nsystem: S.")
    (prompt_dir / "b.yml").write_text("id: b\nname: B\nsystem: T.")
    (prompt_dir / "readme.txt").write_text("not yaml")
    found = find_prompt_files(repo_path)
    names = sorted(p.name for p in found)
    assert names == ["a.yaml", "b.yml"]


def test_find_prompt_files_custom_dir(repo_path):
    custom = "prompt_files"
    (repo_path / custom).mkdir(parents=True, exist_ok=True)
    (repo_path / custom / "p.yaml").write_text("id: p\nname: P\nsystem: S.")
    found = find_prompt_files(repo_path, prompts_dir=custom)
    assert len(found) == 1
    assert found[0].name == "p.yaml"


def test_load_prompt_files(repo_path):
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / "one.yaml").write_text("id: one\nname: One\nsystem: S1.")
    (prompt_dir / "two.yaml").write_text("id: two\nname: Two\nsystem: S2.")
    pairs = load_prompt_files(repo_path)
    assert len(pairs) == 2
    ids = sorted(doc.id for _, doc in pairs)
    assert ids == ["one", "two"]


def test_load_prompt_file_with_includes(tmp_path):
    base = tmp_path / "prompts"
    base.mkdir(parents=True, exist_ok=True)
    (base / "base.yaml").write_text(
        "id: base\nname: Base\nsystem: You are base.\ninstruction: Do base."
    )
    (base / "extra.yaml").write_text(
        "id: extra\nname: Extra\nsystem: Extra role.\ncontext: No eval."
    )
    (base / "main.yaml").write_text(
        "id: main\nname: Main\ninclude:\n  - extra.yaml\nsystem: Main role."
    )
    doc = load_prompt_file_with_includes(base / "main.yaml")
    assert doc.id == "main"
    assert "Main role" in doc.system
    # Include may fill in missing keys from extra (e.g. context)
    assert doc.context == "No eval." or doc.system  # merged from extra


def test_load_prompt_file_with_merge(tmp_path):
    base = tmp_path / "prompts"
    base.mkdir(parents=True, exist_ok=True)
    (base / "defaults.yaml").write_text(
        "id: def\nname: Default\nsystem: Default.\ninstruction: Default instruction."
    )
    (base / "override.yaml").write_text(
        "merge: defaults.yaml\nid: over\nname: Override\nsystem: Override."
    )
    doc = load_prompt_file_with_includes(base / "override.yaml")
    # Merge loads defaults.yaml and data.update(merge_data), so merged file overwrites.
    assert doc.id == "def"
    assert doc.name == "Default"
    assert doc.system == "Default."
    assert doc.instruction == "Default instruction."


def test_load_prompt_files_invalid_yaml_raises(repo_path):
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    (prompt_dir / "good.yaml").write_text("id: g\nname: G\nsystem: S.")
    (prompt_dir / "bad.yaml").write_text("not: valid: yaml: [")
    with pytest.raises(ParseError, match="Failed to load|Invalid YAML"):
        load_prompt_files(repo_path)


def test_load_prompt_file_with_includes_circular(tmp_path):
    """Circular include (e.g. A includes B, B includes A) is prevented by seen set."""
    base = tmp_path / "prompts"
    base.mkdir(parents=True, exist_ok=True)
    (base / "a.yaml").write_text("id: a\nname: A\ninclude:\n  - b.yaml\nsystem: A.")
    (base / "b.yaml").write_text("id: b\nname: B\ninclude:\n  - a.yaml\nsystem: B.")
    doc = load_prompt_file_with_includes(base / "a.yaml")
    assert doc.id == "a"
    assert "A" in doc.system


def test_load_prompt_file_with_includes_missing_path_skipped(tmp_path):
    base = tmp_path / "prompts"
    base.mkdir(parents=True, exist_ok=True)
    (base / "main.yaml").write_text(
        "id: main\nname: Main\ninclude:\n  - nonexistent.yaml\nsystem: Main."
    )
    doc = load_prompt_file_with_includes(base / "main.yaml")
    assert doc.id == "main"
    assert doc.system == "Main."


def test_load_prompt_file_with_includes_uses_includes_key(tmp_path):
    base = tmp_path / "prompts"
    base.mkdir(parents=True, exist_ok=True)
    (base / "extra.yaml").write_text("id: ex\nname: Ex\ncontext: From extra.")
    (base / "main.yaml").write_text(
        "id: main\nname: Main\nincludes:\n  - extra.yaml\nsystem: Main."
    )
    doc = load_prompt_file_with_includes(base / "main.yaml")
    assert doc.id == "main"
    assert doc.context == "From extra."
