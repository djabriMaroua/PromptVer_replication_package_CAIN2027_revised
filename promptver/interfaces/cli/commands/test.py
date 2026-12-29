"""Run tests (targeted or full)."""

from pathlib import Path
import typer
from rich.console import Console

from services.diff_service import diff_service
from services.test_service import test_service

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    prompt: str = typer.Option(None, "--prompt", "-p", help="Limit to prompt ID"),
    targeted: bool = typer.Option(False, "--targeted", help="Force targeted scope (0.3–0.5 risk)"),
    full: bool = typer.Option(False, "--full", help="Force full test suite"),
    estimate_cost: bool = typer.Option(False, "--estimate-cost", help="Only show cost estimate"),
    suite: str = typer.Option("default", "--suite", "-s"),
) -> None:
    """Run tests for changed or specified prompts."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    diffs = diff_service.get_diffs(repo, "HEAD")
    scope_override = None
    if targeted:
        scope_override = "targeted"
    elif full:
        scope_override = "full"
    summary = test_service.run_tests_for_diffs(repo, diffs)
    if scope_override:
        summary["scope"] = scope_override
    if estimate_cost:
        console.print(f"Estimated cost: ${summary.get('cost', 0):.0f} (scope: {summary.get('scope', 'skip')})")
        return
    results = test_service.run_tests(repo, prompt_id=prompt, suite=suite, risk_score=summary.get("max_risk", 0), scope_override=scope_override)
    console.print(f"Scope: [cyan]{summary.get('scope', 'skip')}[/cyan]  Cost: ${summary.get('cost', 0):.0f}")
    for r in results:
        console.print(f"  [dim]{r}[/dim]")
