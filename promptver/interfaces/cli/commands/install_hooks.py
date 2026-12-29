"""Hook management: install | uninstall | status."""

from pathlib import Path
import typer
from rich.console import Console
from rich.table import Table

from interfaces.hooks.install import install_hooks
from interfaces.hooks.uninstall import uninstall

console = Console()

hooks_app = typer.Typer(help="Install, uninstall, or show status of Git hooks.")


@hooks_app.command("install")
def install_cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
) -> None:
    """Install Git hooks for prompt versioning."""
    repo = Path(repo)
    if not (repo / ".git" / "hooks").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    installed = install_hooks(repo)
    console.print(f"[green]Installed: {', '.join(installed)}[/green]")


@hooks_app.command("uninstall")
def uninstall_cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
) -> None:
    """Uninstall Git hooks."""
    repo = Path(repo)
    removed = uninstall(repo)
    console.print(f"[green]Removed: {', '.join(removed) or 'none'}[/green]")


@hooks_app.command("status")
def status_cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
) -> None:
    """Show hook status."""
    repo = Path(repo)
    hooks_dir = repo / ".git" / "hooks"
    if not hooks_dir.exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    names = ("pre-commit", "prepare-commit-msg", "post-commit", "pre-push", "post-merge")
    table = Table(title="Hooks")
    table.add_column("Hook", style="cyan")
    table.add_column("Installed", style="green")
    for n in names:
        table.add_row(n, "yes" if (hooks_dir / n).exists() else "no")
    console.print(table)


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    run_install: bool = typer.Option(False, "--run-install", "-i", help="Install hooks"),
    run_uninstall: bool = typer.Option(False, "--run-uninstall", "-u", help="Uninstall hooks"),
    run_status: bool = typer.Option(False, "--run-status", "-s", help="Show hook status"),
) -> None:
    """Install, uninstall, or show status of Git hooks (legacy flags)."""
    repo = Path(repo)
    if not (repo / ".git" / "hooks").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    if run_uninstall:
        removed = uninstall(repo)
        console.print(f"[green]Removed: {', '.join(removed) or 'none'}[/green]")
        return
    if run_status:
        names = ("pre-commit", "prepare-commit-msg", "post-commit", "pre-push", "post-merge")
        table = Table(title="Hooks")
        table.add_column("Hook", style="cyan")
        table.add_column("Installed", style="green")
        for n in names:
            table.add_row(n, "yes" if (repo / ".git" / "hooks" / n).exists() else "no")
        console.print(table)
        return
    installed = install_hooks(repo)
    console.print(f"[green]Installed: {', '.join(installed)}[/green]")
