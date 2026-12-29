"""Version history (graph visualization)."""

from pathlib import Path
import typer
from rich.console import Console
from rich.tree import Tree

from modules.module4_version_graph.storage import sync
from modules.module4_version_graph.queries import get_prompt_history, get_ancestors
from modules.module4_version_graph.exporters import to_dot

console = Console()


def _operator_label(operator_code: str) -> str:
    """Resolve operator code to name for display."""
    try:
        from config.operators import OPERATOR_BY_CODE
        op = OPERATOR_BY_CODE.get(operator_code)
        if op:
            return f"{op.code} {op.name}"
    except Exception:
        pass
    return operator_code or "—"


def _semantic_summary(graph, node) -> str:
    """One-line semantic summary from Git Notes only; never recomputes decomposition."""
    edges_to = graph.get_edges_to(node.commit_sha)
    if edges_to:
        e = edges_to[0]
        parts = []
        if e.operator:
            parts.append(_operator_label(e.operator))
        if parts:
            return "  ".join(parts)
    analysis = (node.metadata or {}).get("analysis") or {}
    if isinstance(analysis, dict):
        parts = []
        label = str(analysis.get("label") or "").upper()
        if label:
            parts.append(f"label {label}")
        ops = analysis.get("operators") or []
        if isinstance(ops, list) and ops:
            parts.extend(_operator_label(str(c)) for c in ops)
        reasoning = str(analysis.get("reasoning") or "").strip()
        if reasoning:
            parts.append(reasoning[:90] + ("..." if len(reasoning) > 90 else ""))
        if parts:
            return "  ".join(parts)
    # Fallback: legacy semantic diff stored on the node (from Git note)
    sem = (node.metadata or {}).get("semantic_diff") or {}
    if isinstance(sem, dict):
        parts = []
        op = sem.get("operators", [])
        if isinstance(op, list) and op:
            # Show all operators (e.g. E12 RoleAddition, E7 ExampleAddition)
            parts.extend(_operator_label(c) for c in op)
        elif op:
            parts.append(_operator_label(str(op)))
        if parts:
            return "  ".join(parts)
    return ""


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    file: str = typer.Argument(None, help="Optional prompt file or prompt ID"),
    ascii: bool = typer.Option(False, "--ascii", "-a", help="ASCII tree output"),
    dot: bool = typer.Option(False, "--dot", "-d", help="Output Graphviz DOT"),
    web: bool = typer.Option(False, "--web", "-w", help="Open in web dashboard (hint)"),
) -> None:
    """Show version graph for prompt(s). Includes semantic info (operator, risk) between versions."""
    repo = Path(repo)
    if not (repo / ".git").exists():
        console.print("[red]Not a Git repository.[/red]")
        raise typer.Exit(1)
    try:
        graph = sync(repo)
    except Exception:
        graph = None
    if graph is None or not graph.nodes:
        console.print("[dim]No version data. Commit some prompt changes first.[/dim]")
        if web:
            console.print("[dim]Run 'pv serve' and open /dashboard for graph.[/dim]")
        return
    if dot:
        console.print(to_dot(graph, name="versions"))
        return
    if web:
        console.print("[green]Run [bold]pv serve[/bold] and open http://localhost:8000/ for the graph.[/green]")
        return
    prompt_id = file
    if prompt_id:
        nodes = get_prompt_history(graph, prompt_id)
    else:
        nodes = graph.nodes[:30]
    if not nodes:
        console.print("[dim]No history for that prompt.[/dim]")
        return
    if ascii or not dot:
        tree = Tree("versions")
        for n in nodes[:25]:
            line = f"[cyan]{n.commit_sha[:7]}[/cyan] [dim]{n.prompt_id or '—'}[/dim]"
            summary = _semantic_summary(graph, n)
            if summary:
                line += f"  [green]({summary})[/green]"
            tree.add(line)
        console.print(tree)
