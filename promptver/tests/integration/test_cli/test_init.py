"""Integration tests for CLI init."""

from pathlib import Path
from typer.testing import CliRunner
from interfaces.cli.main import app

runner = CliRunner()


def test_pv_init(repo_path):
    result = runner.invoke(app, ["init", "--repo", str(repo_path)])
    assert result.exit_code == 0
    assert (repo_path / ".prompt-version.toml").exists()
