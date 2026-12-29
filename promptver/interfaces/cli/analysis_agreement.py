"""Human-in-the-loop: ask whether the developer agrees with the versioning analysis (diff + commit)."""

from __future__ import annotations

import os
from pathlib import Path

from rich.console import Console
from rich.prompt import Confirm
from rich.table import Table

from services.commit_service import CommitConfirmationRequest
from services.feedback_log import log_commit_agreement, log_diff_agreement
from services.versioning_workflow import PromptVersionPreview


def skip_interactive_prompts(yes_flag: bool = False) -> bool:
    """Skip Confirm dialogs (CI, automation, or explicit -y)."""
    if yes_flag:
        return True
    if os.environ.get("CI", "").strip().lower() in {"1", "true", "yes", "on"}:
        return True
    if os.environ.get("PV_NON_INTERACTIVE", "").strip().lower() in {"1", "true", "yes", "on"}:
        return True
    return False


def prompt_agree_with_analysis_commit(
    console: Console,
    req: CommitConfirmationRequest,
    *,
    repo: Path | None = None,
) -> bool:
    """Show assessment summary then ask if the developer agrees (used before commit / override steps)."""
    console.print("\n[bold]Versioning analysis[/bold] [dim](operators, label, version bump, diagnostic)[/dim]")
    console.print(f"[dim]Commit message:[/dim] {req.commit_message}\n")
    table = Table(show_header=True, header_style="bold")
    table.add_column("File")
    table.add_column("Label")
    table.add_column("Version")
    for p in req.previews:
        table.add_row(
            p.path,
            p.label.upper(),
            f"v{p.version_before} → v{p.version_after}",
        )
    console.print(table)
    for p in req.previews:
        if p.diagnostic:
            console.print(f"\n[dim]{p.path} — Diagnostic:[/dim]\n  {p.diagnostic}")
    console.print("")
    agreed = Confirm.ask(
        "Do you agree with this analysis?",
        default=True,
    )
    log_commit_agreement(repo, req, agreed)
    return agreed


def prompt_agree_with_analysis_diff(
    console: Console,
    *,
    repo: Path,
    ref: str,
    previews: list[PromptVersionPreview],
) -> bool:
    """After `pv diff` panels are shown, ask if the developer agrees (read-only; exit code reflects answer)."""
    agreed = Confirm.ask(
        "\n[bold]Do you agree with this analysis?[/bold]",
        default=True,
    )
    log_diff_agreement(repo, ref, previews, agreed)
    return agreed
