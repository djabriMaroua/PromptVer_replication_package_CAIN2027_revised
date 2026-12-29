"""Pytest fixtures and configuration."""

import pytest
from pathlib import Path


@pytest.fixture
def repo_path(tmp_path: Path) -> Path:
    """Create a minimal Git repo in tmp_path."""
    import subprocess
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    return tmp_path


@pytest.fixture
def sample_prompt_yaml() -> str:
    return """
id: test-prompt
name: Test Prompt
system: You are a helpful assistant.
instruction: Answer briefly.
"""
