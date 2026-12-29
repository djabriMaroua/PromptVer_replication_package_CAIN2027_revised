"""Initialize repository for prompt versioning."""

from pathlib import Path
import typer
from rich.console import Console

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    force: bool = typer.Option(False, "--force", "-f"),
) -> None:
    """Initialize the current (or given) repo for prompt versioning."""
    config_file = repo / ".prompt-version.toml"
    if config_file.exists() and not force:
        console.print("[yellow]Already initialized. Use --force to overwrite.[/yellow]")
        raise typer.Exit(1)
    config_file.write_text(
        "[prompt-version]\n"
        "prompts_dir = \"prompts\"\n"
        "git_notes_ref = \"refs/notes/prompt-version\"\n"
    )
    (repo / "prompts").mkdir(exist_ok=True)
    console.print(f"[green]Initialized prompt versioning in {repo}[/green]")
    console.print(
        "[dim]Open the UI (with venv activated):[/dim] [bold]pvt ui[/bold] "
        "[dim]or[/dim] [bold]prompt-version ui[/bold]  "
        "[dim]— avoids confusion with Ubuntu's unrelated `pv` pipe tool[/dim]"
    )
