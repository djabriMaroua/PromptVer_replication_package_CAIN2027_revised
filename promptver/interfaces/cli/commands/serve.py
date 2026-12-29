"""Launch web dashboard."""

import os
import threading
import time
import webbrowser
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

console = Console()


def run_server(
    host: str = "0.0.0.0",
    port: int = 8000,
    reload: bool = False,
) -> None:
    """Start uvicorn with the FastAPI app (blocking)."""
    import uvicorn
    from interfaces.web.app import create_app

    uvicorn.run(create_app(), host=host, port=port, reload=reload)


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address (127.0.0.1 for local only)"),
    port: int = typer.Option(8000, "--port", "-p"),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload on code change"),
    open_browser: bool = typer.Option(
        False,
        "--open",
        "-o",
        help="Open the dashboard in your default browser when the server is ready.",
    ),
) -> None:
    """Start the web dashboard and API server."""
    repo = Path(repo).resolve()
    if (repo / ".git").exists():
        os.environ["PV_WEB_REPO"] = str(repo)
        console.print(
            f"[dim]Web UI → repo[/dim] [cyan]{repo}[/cyan]  "
            f"[dim](set via [bold]PV_WEB_REPO[/bold] or [bold]--repo[/bold]; tests/prompts live here)[/dim]"
        )
    _maybe_warn_repo(repo)
    if open_browser:
        url = f"http://127.0.0.1:{port}/"

        def _open() -> None:
            time.sleep(0.6)
            webbrowser.open(url)

        threading.Thread(target=_open, daemon=True).start()
        console.print(f"[green]Opening[/green] [bold]{url}[/bold] in your browser…")
    console.print(f"[green]Dashboard:[/green] http://{host}:{port}/  [dim](Ctrl+C to stop)[/dim]")
    run_server(host=host, port=port, reload=reload)


def _maybe_warn_repo(repo: Path) -> None:
    repo = Path(repo).resolve()
    if not (repo / ".git").exists():
        console.print("[yellow]Warning:[/yellow] not a Git repository — some features need .git.")
        return
    if not (repo / ".prompt-version.toml").exists():
        console.print(
            "[dim]Tip:[/dim] run [bold]pv init[/bold] in this repo for full prompt-versioning integration."
        )
