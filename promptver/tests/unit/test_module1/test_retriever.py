"""Unit tests for module1 retriever (retrieve_file_content, metadata, parent commit)."""

import subprocess
from pathlib import Path

from config.settings import PROMPTS_DIR
from modules.module1_git_interface.retriever import (
    retrieve_file_content,
    retrieve_file_content_with_metadata,
    retrieve_from_parent_commit,
    RetrievalMetadata,
)


def test_retrieve_file_content_missing_ref(repo_path):
    """Invalid ref -> None."""
    assert (
        retrieve_file_content(repo_path, "prompts/any.yaml", "nonexistent-ref")
        is None
    )


def test_retrieve_file_content_missing_path(repo_path):
    """Path not in repo -> None."""
    (repo_path / "prompts").mkdir(parents=True, exist_ok=True)
    (repo_path / "prompts" / "other.yaml").write_text("id: o\nname: O\nsystem: O.")
    subprocess.run(
        ["git", "add", f"{PROMPTS_DIR}/other.yaml"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "init"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    assert (
        retrieve_file_content(repo_path, "prompts/not-committed.yaml", "HEAD")
        is None
    )


def test_retrieve_file_content_after_commit(repo_path):
    """Committed file can be retrieved at HEAD."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    p = prompt_dir / "committed.yaml"
    content = "id: c\nname: C\nsystem: Content."
    p.write_text(content)
    rel = f"{PROMPTS_DIR}/committed.yaml"  # Git uses forward slashes
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "add"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    retrieved = retrieve_file_content(repo_path, rel, "HEAD")
    assert retrieved is not None
    assert "Content." in retrieved


def test_retrieve_file_content_uses_ref(repo_path):
    """Content at a specific ref is returned (e.g. HEAD)."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/v1.yaml"  # Git uses forward slashes
    (repo_path / PROMPTS_DIR / "v1.yaml").write_text("version: 1")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "v1"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    (repo_path / PROMPTS_DIR / "v1.yaml").write_text("version: 2")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-m", "v2"],
        cwd=repo_path,
        check=True,
        capture_output=True,
    )
    first_commit = subprocess.run(
        ["git", "rev-parse", "HEAD~1"],
        cwd=repo_path,
        capture_output=True,
        text=True,
    ).stdout.strip()
    retrieved = retrieve_file_content(repo_path, rel, first_commit)
    assert retrieved is not None
    assert "version: 1" in retrieved


def test_retrieve_file_content_with_metadata_head(repo_path):
    """With metadata: HEAD returns content and metadata (commit_sha, author, etc.)."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/meta.yaml"
    (prompt_dir / "meta.yaml").write_text("id: m\nsystem: Meta.")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "meta commit"], cwd=repo_path, check=True, capture_output=True)
    result = retrieve_file_content_with_metadata(repo_path, rel, "HEAD")
    assert result is not None
    content, meta = result
    assert "Meta." in content
    assert isinstance(meta, RetrievalMetadata)
    assert meta.commit_sha is not None
    assert meta.ref == "HEAD"


def test_retrieve_file_content_working_ref(repo_path):
    """WORKING ref returns current file on disk (no commit)."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/working.yaml"
    (prompt_dir / "working.yaml").write_text("working content")
    result = retrieve_file_content_with_metadata(repo_path, rel, "WORKING")
    assert result is not None
    content, meta = result
    assert content == "working content"
    assert meta.ref == "WORKING"


def test_retrieve_file_content_staged_ref(repo_path):
    """STAGED ref returns index version after add."""
    subprocess.run(["git", "commit", "--allow-empty", "-m", "init"], cwd=repo_path, check=True, capture_output=True)
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/staged.yaml"
    (prompt_dir / "staged.yaml").write_text("staged content")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    result = retrieve_file_content_with_metadata(repo_path, rel, "STAGED")
    assert result is not None
    content, _ = result
    assert "staged content" in content


def test_retrieve_from_parent_commit(repo_path):
    """Parent of HEAD has previous version of file."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/parent.yaml"
    (prompt_dir / "parent.yaml").write_text("v1")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "v1"], cwd=repo_path, check=True, capture_output=True)
    (prompt_dir / "parent.yaml").write_text("v2")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "v2"], cwd=repo_path, check=True, capture_output=True)
    result = retrieve_from_parent_commit(repo_path, rel, "HEAD")
    assert result is not None
    content, _ = result
    assert "v1" in content


def test_retrieve_from_parent_commit_no_parent(repo_path):
    """First commit has no parent -> None."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/only.yaml"
    (prompt_dir / "only.yaml").write_text("only")
    subprocess.run(["git", "add", rel], cwd=repo_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "first"], cwd=repo_path, check=True, capture_output=True)
    result = retrieve_from_parent_commit(repo_path, rel, "HEAD")
    assert result is None


def test_retrieve_file_content_binary_rejected(repo_path):
    """Binary content (null byte) is rejected when reject_binary=True."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/bin.prompt.yaml"
    (prompt_dir / "bin.prompt.yaml").write_bytes(b"text\x00binary")
    result = retrieve_file_content_with_metadata(repo_path, rel, "WORKING", reject_binary=True)
    assert result is None


def test_retrieve_file_content_max_size(repo_path):
    """File larger than max_size returns None."""
    prompt_dir = repo_path / PROMPTS_DIR
    prompt_dir.mkdir(parents=True, exist_ok=True)
    rel = f"{PROMPTS_DIR}/big.yaml"
    (prompt_dir / "big.yaml").write_text("x" * (1025 * 1024))  # > 1 MiB
    result = retrieve_file_content_with_metadata(repo_path, rel, "WORKING", max_size=1000)
    assert result is None
