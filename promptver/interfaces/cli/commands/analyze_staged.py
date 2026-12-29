"""Analyze staged prompt edits without creating a commit."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console

from services.commit_service import commit_service

console = Console()


def _outcome_to_dict(out) -> dict:
    data = {
        "ok": not bool(out.blocked_by),
        "blocked_by": out.blocked_by,
        "message": out.message,
        "label": out.label,
        "version_summary": out.version_summary,
        "preview_data": out.preview_data or {},
    }
    preview = data["preview_data"]
    if preview.get("has_policy_block"):
        data["ok"] = False
        data["blocked_by"] = "policy"
    return data


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON."),
) -> None:
    """Run PromptVer analysis/policy checks on staged prompt changes only."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)

    out = commit_service(
        repo,
        "PromptVer analyze staged",
        dry_run=True,
        skip_human_confirm=True,
        stage_for_analysis=False,
    )
    payload = _outcome_to_dict(out)
    if json_output:
        typer.echo(json.dumps(payload, separators=(",", ":"), sort_keys=True))
    else:
        status = "OK" if payload["ok"] else "BLOCK"
        console.print(f"[bold]{status}[/bold] {payload['message']}")
    if not payload["ok"]:
        raise typer.Exit(1)
