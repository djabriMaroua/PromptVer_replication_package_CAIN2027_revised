"""Graph construction utilities: build from Git, incremental updates, import/export, statistics."""

import json
from pathlib import Path
from typing import Any, Dict, List

from modules.module4_version_graph.graph import VersionGraph, GraphNode, GraphEdge
from modules.module4_version_graph.storage import sync, store


def build_from_repo(repo_path: Path) -> VersionGraph:
    """Build graph from Git repository (sync from Git Notes)."""
    return sync(repo_path)


def incremental_update(
    graph: VersionGraph,
    repo_path: Path,
    new_commit_sha: str,
    prompt_id: str,
    parent_shas: List[str],
    metadata: Dict[str, Any],
    edge_operator: str = "",
    edge_risk_score: float = 0.0,
) -> VersionGraph:
    """Add one new commit to the graph and persist to Git Notes."""
    graph.add_node(new_commit_sha, prompt_id, metadata=metadata, parent_shas=parent_shas)
    for p in parent_shas:
        if p:
            graph.add_edge(p, new_commit_sha, operator=edge_operator, risk_score=edge_risk_score, metadata=metadata)
    meta_for_notes = {
        "commit_sha": new_commit_sha,
        "prompt_id": prompt_id,
        "parent_shas": parent_shas,
        **metadata,
    }
    if edge_operator or edge_risk_score:
        meta_for_notes["semantic_diff"] = {"operators": [edge_operator] if edge_operator else [], "risk_score": edge_risk_score}
    store(repo_path, new_commit_sha, meta_for_notes)
    return graph


def import_graph(data: Dict[str, Any]) -> VersionGraph:
    """Import graph from dict: keys 'nodes' (list of {commit_sha, prompt_id, parent_shas?, metadata?}), 'edges' (list of {parent_sha, child_sha, operator?, risk_score?})."""
    g = VersionGraph()
    for n in data.get("nodes", []):
        g.add_node(
            n["commit_sha"],
            n.get("prompt_id", ""),
            metadata=n.get("metadata", {}),
            parent_shas=n.get("parent_shas", n.get("parents", [])),
        )
    for e in data.get("edges", []):
        g.add_edge(
            e["parent_sha"],
            e["child_sha"],
            operator=e.get("operator", ""),
            risk_score=float(e.get("risk_score", 0)),
            metadata=e.get("metadata", {}),
        )
    return g


def export_graph(graph: VersionGraph) -> Dict[str, Any]:
    """Export graph to dict for JSON/file."""
    return {
        "nodes": [
            {
                "commit_sha": n.commit_sha,
                "prompt_id": n.prompt_id,
                "parent_shas": n.parent_shas,
                "metadata": n.metadata,
            }
            for n in graph.nodes
        ],
        "edges": [
            {
                "parent_sha": e.parent_sha,
                "child_sha": e.child_sha,
                "operator": e.operator,
                "risk_score": e.risk_score,
                "metadata": e.metadata,
            }
            for e in graph.edges
        ],
    }


def graph_statistics(graph: VersionGraph) -> Dict[str, Any]:
    """Basic graph metrics."""
    prompt_ids = {n.prompt_id for n in graph.nodes if n.prompt_id}
    return {
        "node_count": len(graph.nodes),
        "edge_count": len(graph.edges),
        "prompt_count": len(prompt_ids),
        "prompt_ids": list(prompt_ids),
    }


def node_from_commit(commit_sha: str, prompt_id: str, parent_shas: list) -> GraphNode:
    """Create a GraphNode from commit info (backward compat)."""
    return GraphNode(commit_sha=commit_sha, prompt_id=prompt_id, parent_shas=parent_shas)
