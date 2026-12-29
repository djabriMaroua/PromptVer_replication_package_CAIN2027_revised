"""Commit with validation (risk, versioning metadata)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.prompt import Confirm

from interfaces.cli.analysis_agreement import (
    prompt_agree_with_analysis_commit,
    skip_interactive_prompts,
)
from services.commit_service import (
    CommitConfirmationRequest,
    commit_service,
)

console = Console()


def _print_no_prompt_versioning_hint(repo: Path) -> None:
    """Explain why label/version are missing and how to get the full pipeline."""
    repo = repo.resolve()
    prompts = repo / "prompts"
    console.print(
        "\n  [yellow]Prompt versioning was skipped[/yellow] — this commit did not include any "
        "[cyan]prompts/**/*.yaml[/cyan] changes the tool could see."
    )
    if not prompts.is_dir():
        console.print(
            f"  [dim]• This repo has no [cyan]{prompts.name}/[/cyan] folder. "
            "Work in a repo that stores prompts there (e.g. the bundled test repo).[/dim]"
        )
    else:
        console.print(
            "  [dim]• If you edited prompts but did not stage them, run "
            "[cyan]git add prompts/[/cyan] and commit again from that repo.[/dim]"
        )
        console.print(
            "  [dim]• Or pass the repo explicitly: "
            "[cyan]pvt commit -r /path/to/your-prompts-repo -m \"…\"[/cyan][/dim]"
        )
    sibling = repo.parent / "pv-test-repo"
    if sibling.is_dir() and (sibling / "prompts").is_dir():
        console.print(
            f"\n  [dim]Example (sibling test repo):[/dim]\n"
            f"    [cyan]cd {sibling}[/cyan]\n"
            f"    [cyan]git add prompts/ && pvt commit -r . -m \"Your message\"[/cyan]"
        )


def _make_agree_with_analysis(repo: Path) -> Any:
    """First step: developer agrees (or not) with η/μ/ξ/δ analysis before commit continues."""

    def _agree(req: CommitConfirmationRequest) -> bool:
        return prompt_agree_with_analysis_commit(console, req, repo=repo)

    return _agree


def _make_commit_confirm() -> Any:
    """Second step: confirm creating the commit (table already shown in agree step)."""

    def _confirm(req: CommitConfirmationRequest) -> bool:
        console.print("")
        return Confirm.ask(
            "Proceed with this commit? (versioning metadata will be stored in Git notes)",
            default=True,
        )

    return _confirm


def _primary_versioning(git_note: dict[str, Any] | None) -> dict[str, Any]:
    if not git_note:
        return {}
    diffs = git_note.get("diffs") or []
    if not diffs:
        return {}
    return diffs[0].get("versioning") or {}


def _label_escalation_suffix(ver: dict[str, Any]) -> str:
    lab = (ver.get("label") or "").lower()
    eta_mu = (ver.get("eta_mu_label") or "").lower()
    scores = ver.get("scores") or {}
    try:
        eta_s = scores.get("eta")
        delta_s = scores.get("delta")
        eta_i = int(eta_s) if eta_s is not None else None
        delta_i = int(delta_s) if delta_s is not None else None
    except (TypeError, ValueError):
        eta_i, delta_i = None, None
    dim = (ver.get("delta_dimension") or "").strip()
    if not lab:
        return ""
    if delta_i is not None and eta_i is not None and delta_i > eta_i and dim:
        return f" [dim](escalated by δ — {dim} shift detected)[/dim]"
    if lab != eta_mu and eta_mu:
        return " [dim](escalated vs η-only)[/dim]"
    return ""


def _violation_counts(ver: dict[str, Any]) -> tuple[int, int, int]:
    viol = ver.get("violations") or []
    n = len(viol)
    n_block = sum(1 for x in viol if str(x.get("severity", "")).lower() == "block")
    n_warn = sum(1 for x in viol if str(x.get("severity", "")).lower() == "warn")
    return n, n_block, n_warn


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    message: str = typer.Option(..., "-m", "--message", help="Commit message"),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Bypass high-risk block.",
    ),
    skip_tests: bool = typer.Option(False, "--skip-tests", help="Same as --force for risk (legacy)."),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Skip interactive confirmation before commit (otherwise you are prompted).",
    ),
) -> None:
    """Commit prompt changes: same pipeline as ``pv diff`` (stages 1–11), then Git + Git notes."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    allow_bypass = force or skip_tests
    skip_confirm = skip_interactive_prompts(yes)
    agree_cb = None if skip_confirm else _make_agree_with_analysis(repo)
    human_cb = None if skip_confirm else _make_commit_confirm()
    out = commit_service(
        repo,
        message,
        allow_high_risk=allow_bypass,
        skip_human_confirm=skip_confirm,
        agree_with_analysis=agree_cb,
        human_confirm=human_cb,
    )

    if out.blocked_by == "aborted":
        if out.message and "do not agree with the analysis" in out.message:
            console.print("[yellow]✗ Commit cancelled[/yellow] — you do not agree with the analysis.")
        else:
            console.print("[yellow]✗ Commit cancelled[/yellow] — versioning step was not confirmed.")
        raise typer.Exit(1)

    if out.sha:
        ver = _primary_versioning(out.git_note)
        vb = ver.get("prompt_version_before") or ""
        va = ver.get("prompt_version_after") or ""
        meta = out.git_note or {}
        lab = (ver.get("label") or meta.get("label") or "").upper() or "—"

        if ver and vb and va:
            esc = _label_escalation_suffix(ver)
            console.print(
                f"[green]✓ Committed as v{va}[/green] [dim](was v{vb})[/dim]  "
                f"[dim]{out.sha[:7]}[/dim]"
            )
            console.print(f"  [dim]Label:[/dim] [bold]{lab}[/bold]{esc}")
            n_tot, n_blk, n_warn = _violation_counts(ver)
            console.print(f"\n  {n_tot} violations | {n_blk} blocked | {n_warn} warnings")
            diag = (ver.get("diagnostic") or "").strip()
            if diag:
                console.print("\n  [dim]Diagnostic:[/dim]")
                console.print(f"  {diag}")
        elif out.git_note:
            console.print(f"[green]✓ Committed:[/green] {out.sha[:7]}")
            if out.version_summary:
                console.print(f"  [dim]Version:[/dim] {out.version_summary}")
            console.print(f"  [dim]Label:[/dim] {lab}")
            diag = (ver.get("diagnostic") or "").strip()
            if diag:
                console.print(f"  [dim]Diagnostic:[/dim] {diag}")
        else:
            console.print(f"[green]✓ Git commit OK:[/green] {out.sha[:7]}")
            if out.message:
                console.print(f"  {out.message}")
            _print_no_prompt_versioning_hint(repo)
        raise typer.Exit(0)

    if out.blocked_by == "risk":
        console.print("[red]✗ Commit blocked[/red] (high risk).")
        console.print(out.message or "Use --force to bypass.")
        raise typer.Exit(1)

    if allow_bypass:
        console.print(
            "[red]Commit failed.[/red] Check Git config (user.name, user.email) "
            "and that the repository is valid."
        )
    else:
        console.print(
            "[red]Commit failed or blocked.[/red] Use --force if blocked by risk, or fix issues above."
        )
    if out.message:
        console.print(f"[dim]{out.message}[/dim]")
    raise typer.Exit(1)
