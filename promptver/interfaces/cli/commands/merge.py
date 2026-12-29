"""Semantic merge."""

from pathlib import Path
import typer
from rich.console import Console

from services.merge_service import merge_service

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    branch: str = typer.Argument(..., help="Branch to merge"),
    strategy: str = typer.Option("semantic", "--strategy", "-s", help="union, ours, theirs, manual"),
) -> None:
    """Perform semantic merge of prompt versions."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    result = merge_service(repo, branch, dry_run=False)
    if result.get("requires_manual"):
        console.print("[yellow]Manual resolution recommended.[/yellow]")
        for report in result.get("merge_reports", []) or []:
            if report.get("status") == "AUTO_MERGE":
                continue
            console.print(f"  [red]{report.get('path')}[/red] — {report.get('case_name')}")
            components = ", ".join(report.get("components_involved") or []) or "—"
            console.print(f"    [dim]Components:[/dim] {components}")
            if report.get("failed_rules"):
                console.print(f"    [dim]Failed rule:[/dim] {', '.join(report['failed_rules'])}")
            trigger = report.get("trigger") or ""
            if trigger:
                console.print(f"    [dim]Trigger:[/dim] {trigger}")
            for option in report.get("resolution_options") or []:
                console.print(f"    [cyan]Fix:[/cyan] {option}")
        for c in result.get("conflict_paths", []) or []:
            console.print(f"  [red]Git conflict: {c}[/red]")
    if not result.get("success"):
        console.print(f"[red]{result.get('message', 'Merge failed')}[/red]")
        raise typer.Exit(1)
    console.print(f"[green]{result.get('message', 'Merge completed')}[/green]")
