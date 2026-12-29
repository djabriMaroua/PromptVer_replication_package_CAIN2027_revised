"""Run consistency checks (C↔C, R↔D, etc.) on prompt files."""

from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from modules.module2_yaml_parser.loader import find_prompt_files
from modules.module2_yaml_parser.parser import parse_prompt_file
from modules.module3_semantic_engine.consistency import run_consistency_checks

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r", help="Repository path"),
    file: str = typer.Argument(None, help="Optional: run only on this prompt file path"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show all checks; otherwise only failures"),
    heuristic: bool = typer.Option(
        False,
        "--heuristic",
        help="Use built-in rule-based checks only (no GPT-4o). Default: Azure GPT-4o when configured.",
    ),
) -> None:
    """Run consistency checks (C↔C, R↔D, D↔O, etc.) on prompt files in the repo."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)

    paths = find_prompt_files(repo)
    if not paths:
        console.print("[dim]No prompt files found.[/dim]")
        return
    if file:
        paths = [p for p in paths if file in str(p)]
    if not paths:
        console.print(f"[dim]No prompt file matching '{file}'.[/dim]")
        return

    any_failed = False
    for path in paths:
        rel = str(path.relative_to(repo))
        try:
            doc = parse_prompt_file(path)
        except Exception as e:
            console.print(f"[red]{rel}: parse error — {e}[/red]")
            any_failed = True
            continue

        result = run_consistency_checks(doc, use_llm=(not heuristic))
        if result.all_passed:
            if verbose:
                console.print(Panel(f"[green]All {len(result.issues)} checks passed.[/green]", title=rel))
                for i in result.issues:
                    console.print(f"  [dim]{i.case} ({i.components}): {i.message}[/dim]")
            else:
                console.print(f"[green]{rel}: all checks passed[/green]")
        else:
            any_failed = True
            console.print(Panel(f"[red]Some checks failed[/red]", title=rel))
            for i in result.issues:
                if not i.passed:
                    console.print(f"  [red]✗ {i.case} ({i.components})[/red]")
                    console.print(f"    [dim]{i.detection_method}[/dim]")
                    console.print(f"    {i.message}")
            if verbose:
                for i in result.issues:
                    if i.passed:
                        console.print(f"  [green]✓ {i.case}: {i.message}[/green]")

    if any_failed:
        raise typer.Exit(1)
