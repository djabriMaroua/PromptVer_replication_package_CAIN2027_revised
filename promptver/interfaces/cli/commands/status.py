"""Show repository status with risk preview."""

from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table

from modules.module1_git_interface import detect_changed_prompt_files
from services.diff_service import diff_service
from services.risk_service import risk_service

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    short: bool = typer.Option(False, "--short", "-s"),
) -> None:
    """Show repository status and risk preview for uncommitted prompt changes."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    changed = detect_changed_prompt_files(repo)
    if not changed:
        if short:
            console.print("")
        else:
            console.print("[dim]No prompt changes detected.[/dim]")
        return
    if short:
        for c in changed:
            console.print(f" {c.change_type}: {c.path}")
        return
    diffs = diff_service.get_diffs(repo, "HEAD")
    risk_result = risk_service.compute(diffs)
    console.print("[dim]Uncommitted changes vs. last commit (HEAD)[/dim]\n")
    table = Table(title="Status (with risk)")
    table.add_column("Path", style="cyan")
    table.add_column("Change", style="yellow")
    table.add_column("Risk", style="red" if risk_result["level"] == "high" else "green")
    for c in changed:
        table.add_row(c.path, c.change_type, f"{risk_result['score']:.2f} ({risk_result['level']})")
    console.print(table)
    if risk_result.get("explanations"):
        console.print("\n[bold]Explanations:[/bold]")
        for line in risk_result["explanations"][:5]:
            console.print(f"  [dim]{line}[/dim]")
