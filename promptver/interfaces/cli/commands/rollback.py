"""Restore a prompt file from a Git commit (full YAML = all components)."""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from modules.module1_git_interface.rollback import RollbackError, rollback_prompt_to_commit

console = Console()


def cmd(
    file: str = typer.Argument(
        ...,
        help="Prompt file path (e.g. prompts/chat.yaml or chat.yaml under prompts/)",
    ),
    commit: Optional[str] = typer.Option(
        None,
        "--commit",
        "-c",
        help="Git ref to restore from (commit SHA, branch, HEAD~1, …). "
        "Default: previous commit (HEAD~1).",
    ),
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r", help="Repository root"),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show source commit and size without writing the file.",
    ),
) -> None:
    """Restore the prompt YAML on disk to match a revision in Git (entire file, all components).

    Without ``--commit``, the file is restored from **HEAD~1** (the parent of the current HEAD),
    i.e. typically “undo the last commit” for that file when HEAD is the tip.

    Examples:

        pv rollback prompts/assistant.yaml

        pv rollback prompts/assistant.yaml --commit abc1234

        pv rollback chat.yaml -c main --repo /path/to/repo
    """
    repo = Path(repo).resolve()
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)

    try:
        result = rollback_prompt_to_commit(
            repo,
            file,
            commit=commit,
            dry_run=dry_run,
        )
    except RollbackError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)

    action = "Would restore" if dry_run else "Restored"
    console.print(
        f"[green]{action}[/green] [bold]{result.relative_path}[/bold] "
        f"from [cyan]{result.ref_used}[/cyan] → {result.commit_sha[:8]}…"
    )
    if result.commit_message:
        console.print(f"[dim]{result.commit_message}[/dim]")
    console.print(f"[dim]{result.bytes_written} bytes[/dim]")
    if dry_run:
        console.print("[yellow]Dry run: no file written.[/yellow]")
