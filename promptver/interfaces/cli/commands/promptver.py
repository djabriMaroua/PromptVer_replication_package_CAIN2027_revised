"""`pv promptver check` — compatibility label and Git note."""

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(help="PromptVer compatibility check (BREAK, EXTENSION, PRESERVATION).")


def _print_trace(trace: dict) -> None:
    typer.echo(str(trace.get("label", "")))
    stage = trace.get("decisive_stage") or ""
    if stage:
        typer.echo(f"decisive stage: {stage}")
    typer.echo("witness:")
    witness = trace.get("witness") or {}
    if isinstance(witness, dict):
        for key, value in witness.items():
            typer.echo(f"  {key}: {value}")
    else:
        typer.echo(f"  {witness}")


@app.command("check")
def check(
    old_file: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="OLD prompt file"),
    new_file: Path = typer.Argument(..., exists=True, dir_okay=False, readable=True, help="NEW prompt file"),
    commit: str = typer.Option("HEAD", "--commit", help="Commit that receives the git note"),
    from_trace: Optional[Path] = typer.Option(
        None,
        "--from-trace",
        help="Stored decision trace JSON. No API call.",
    ),
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r", help="Git repository"),
    change: str = typer.Option("unspecified", "--change", help="Components and operator, or unspecified"),
    region: str = typer.Option("full file", "--region", help="full file or isolated region"),
) -> None:
    """Print the label and witness, and attach the trace as a git note."""
    from promptver.gitnotes import attach_trace
    from promptver.run import check_files

    scope = {"region": region}
    trace = check_files(
        old_file,
        new_file,
        change_description=change,
        scope=scope,
        from_trace=from_trace,
    )
    sha = attach_trace(repo, commit, trace)
    _print_trace(trace)
    typer.echo(f"note: refs/notes/promptver {sha}")
