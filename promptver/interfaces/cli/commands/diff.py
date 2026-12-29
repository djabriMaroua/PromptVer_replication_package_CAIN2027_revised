"""Semantic diff (Layer 1–2) + full versioning preview (Layer 3: η, ξ, δ, diagnostic)."""

from pathlib import Path
import typer
from rich.console import Console
from rich.panel import Panel

from interfaces.cli.analysis_agreement import (
    prompt_agree_with_analysis_diff,
    skip_interactive_prompts,
)
from services.diff_service import diff_service
from services.versioning_workflow import build_previews_for_repo, format_preview_panel_text

console = Console()


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    file: str = typer.Argument(None, help="Optional prompt file path to limit output"),
    ref: str = typer.Option(
        "HEAD",
        "--ref",
        help="Git ref to compare against (base). Default: HEAD = last commit.",
    ),
    layer: int = typer.Option(
        3,
        "--layer",
        "-l",
        help="1=syntactic only, 2=operators+risk, 3=full versioning preview (default).",
    ),
    legacy: bool = typer.Option(
        False,
        "--legacy",
        help="With -l3: show old rich diff instead of versioning preview.",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Skip the 'agree with this analysis?' prompt after layer-3 preview.",
    ),
) -> None:
    """Show **working tree** vs **ref** (default HEAD). **Layer 3** runs the full versioning pipeline (preview before commit)."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)

    console.print(f"[dim]Comparing: working tree ↔ {ref}[/dim]\n")

    if layer >= 3 and not legacy:
        try:
            previews = build_previews_for_repo(repo, ref)
        except RuntimeError as err:
            console.print(f"[red]{err}[/red]")
            raise typer.Exit(1)
        if file:
            previews = [p for p in previews if file in p.path]
        if not previews:
            console.print("[dim]No prompt changes detected (or no prompt files under prompts/).[/dim]")
            return
        for p in previews:
            console.print(Panel(format_preview_panel_text(p), title=p.path or p.prompt_id, border_style="cyan"))
        if not skip_interactive_prompts(yes) and not prompt_agree_with_analysis_diff(
            console, repo=repo, ref=ref, previews=previews
        ):
            console.print("[yellow]Exiting — you do not agree with this analysis.[/yellow]")
            raise typer.Exit(2)
        return

    result = diff_service.get_diff_with_layers(repo, ref=ref, run_layer3=False)
    if not result:
        console.print("[dim]No diffs or no prompt files.[/dim]")
        return
    if file:
        result = [r for r in result if file in r.get("path", "")]
    for r in result:
        path = r.get("path", "")
        prompt_id = r.get("prompt_id", "")
        if layer == 1 and r.get("layer1"):
            l1 = r["layer1"]
            comps = l1.get("components_changed", [])
            console.print(Panel(f"Components changed: {', '.join(comps) or 'none'}", title=f"{path or prompt_id} (Layer 1)"))
        elif layer == 2 and r.get("layer2"):
            l2 = r["layer2"]
            ops = l2.get("operator_codes", [])
            risk = l2.get("risk_score", 0)
            console.print(Panel(f"Operators: {', '.join(ops) or 'none'}\nRisk: {risk:.3f}", title=f"{path or prompt_id} (Layer 2)"))
        else:
            dr = r.get("diff_result")
            if dr:
                if not dr.operators and not (dr.details and dr.details.get("component_changes", {}).get("changed_component_names")):
                    console.print(f"[dim]{path or prompt_id}: no changes (working tree matches {ref}).[/dim]")
                else:
                    text = diff_service.format_for_display_rich(dr)
                    console.print(Panel(text, title=path or prompt_id))
