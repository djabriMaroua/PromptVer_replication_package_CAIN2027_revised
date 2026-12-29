"""Attach a semantic note to a commit (backfill when you used git commit instead of pv commit)."""

import yaml
from pathlib import Path
import typer
from rich.console import Console

from modules.module1_git_interface.commit import attach_notes_to_commit
from modules.module1_git_interface.retriever import retrieve_file_content
from modules.module2_yaml_parser.loader import find_prompt_files
from modules.module3_semantic_engine.differ import diff_prompts
from modules.module4_version_graph.storage import store
from modules.module4_version_graph.cache import invalidate as invalidate_graph_cache
from core.models import PromptDocument

console = Console()


def _parse_yaml(content: str) -> PromptDocument | None:
    try:
        data = yaml.safe_load(content)
        if not data or not isinstance(data, dict):
            return None
        return PromptDocument(
            id=data.get("id", ""),
            name=data.get("name", ""),
            description=data.get("description"),
            system=data.get("system", ""),
            instruction=data.get("instruction"),
            context=data.get("context"),
            examples=data.get("examples"),
            output_schema=data.get("output_schema"),
            hyperparameters=data.get("hyperparameters"),
            model_snapshot=data.get("model_snapshot"),
            context_schema=data.get("context_schema"),
            test_set=data.get("test_set"),
            metrics=data.get("metrics"),
            metadata=data.get("metadata"),
        )
    except Exception:
        return None


def attach_note_to_commit(repo_path: Path, commit_sha: str) -> bool:
    """
    Compute semantic diff vs parent and write Git note for the given commit.
    Returns True if a note was written.
    """
    repo_path = Path(repo_path)
    try:
        import git
        repo = git.Repo(repo_path)
        commit = repo.commit(commit_sha)
    except Exception:
        return False
    parent_sha = commit.parents[0].hexsha if commit.parents else None
    diffs_list = []
    for path in find_prompt_files(repo_path):
        rel = str(path.relative_to(repo_path)).replace("\\", "/")
        old_content = retrieve_file_content(repo_path, rel, parent_sha) if parent_sha else None
        new_content = retrieve_file_content(repo_path, rel, commit_sha)
        old_doc = _parse_yaml(old_content) if old_content else None
        new_doc = _parse_yaml(new_content) if new_content else None
        d = diff_prompts(old_doc, new_doc)
        diffs_list.append(d)
    if not diffs_list:
        return False
    meta = {
        "commit_sha": commit_sha,
        "parent_shas": [parent_sha] if parent_sha else [],
        "diffs": [
            {
                "prompt_id": d.prompt_id,
                "semantic_diff": {
                    "operators": d.operators,
                    "risk_score": d.risk_score,
                    "distance": d.distance,
                },
                "details": d.details,
            }
            for d in diffs_list
        ],
    }
    meta["prompt_id"] = meta["diffs"][0]["prompt_id"]
    meta["semantic_diff"] = meta["diffs"][0]["semantic_diff"]
    ok = attach_notes_to_commit(repo_path, commit_sha, meta)
    if ok:
        store(repo_path, commit_sha, meta)
        invalidate_graph_cache(repo_path)
    return ok


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    commit_sha: str = typer.Argument("HEAD", help="Commit to attach note to (default: HEAD)"),
) -> None:
    """Attach semantic metadata (note) to a commit. Use after a plain git commit so pv history shows operator/risk."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    try:
        import git
        resolved = git.Repo(repo).commit(commit_sha).hexsha
    except Exception:
        console.print(f"[red]Invalid or unknown commit: {commit_sha}[/red]")
        raise typer.Exit(1)
    if attach_note_to_commit(repo, resolved):
        console.print(f"[green]Note attached to [cyan]{resolved[:7]}[/cyan].[/green] Run [bold]pv history[/bold] to see semantic info.")
    else:
        console.print("[yellow]No prompt changes in that commit, or note could not be written.[/yellow]")
        raise typer.Exit(1)
