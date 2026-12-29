"""Open the professional web UI in the browser (same server as `pv serve`)."""

from pathlib import Path

import typer
from rich.console import Console

from interfaces.cli.commands.serve import _maybe_warn_repo, run_server

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r", help="Git repository root"),
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address"),
    port: int = typer.Option(8000, "--port", "-p"),
    reload: bool = typer.Option(False, "--reload", help="Dev: auto-reload on code change"),
) -> None:
    """Start the dashboard and open it in your browser.

    Requires a Git repo. Run `pv init` first in this project for the best experience.

    Equivalent to: `pv serve --open` (served at http://127.0.0.1:8000 by default).
    """
    import threading
    import time
    import webbrowser

    repo = Path(repo).resolve()
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red] Initialize git or run from a repo root.")
        raise typer.Exit(1)

    _maybe_warn_repo(repo)
    url = f"http://127.0.0.1:{port}/"

    def _open() -> None:
        time.sleep(0.6)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()
    console.print(f"[green]Prompt Versioning UI[/green] → [bold]{url}[/bold]")
    console.print("[dim]Ctrl+C to stop the server[/dim]")
    run_server(host=host, port=port, reload=reload)
