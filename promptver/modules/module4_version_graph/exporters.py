"""Export graph to various formats: DOT, JSON, CSV, static visualization."""

import csv
import io
import json
from typing import Optional

from modules.module4_version_graph.graph import VersionGraph


def to_json(graph: VersionGraph, include_metadata: bool = False) -> str:
    """Export to JSON: nodes and edges. include_metadata adds full metadata dicts."""
    nodes_payload = [
        {
            "id": n.commit_sha,
            "prompt_id": n.prompt_id,
            "parents": n.parent_shas,
            **(n.metadata if include_metadata else {}),
        }
        for n in graph.nodes
    ]
    if graph.edges:
        edges_payload = [
            {"parent": e.parent_sha, "child": e.child_sha, "operator": e.operator, "risk_score": e.risk_score}
            for e in graph.edges
        ]
    else:
        edges_payload = [{"parent": p, "child": n.commit_sha} for n in graph.nodes for p in n.parent_shas]
    return json.dumps({"nodes": nodes_payload, "edges": edges_payload}, indent=2)


def to_dot(graph: VersionGraph, name: str = "versions") -> str:
    """Export to Graphviz DOT format."""
    lines = [f"digraph {name} {{", "  rankdir=LR;"]
    for n in graph.nodes:
        label = f"{n.prompt_id}\\n{n.commit_sha[:7]}" if n.commit_sha else n.prompt_id
        lines.append(f'  "{n.commit_sha}" [label="{label}"];')
    if graph.edges:
        for e in graph.edges:
            lines.append(f'  "{e.parent_sha}" -> "{e.child_sha}" [label="{e.operator or ""}"];')
    else:
        for n in graph.nodes:
            for p in n.parent_shas:
                lines.append(f'  "{p}" -> "{n.commit_sha}";')
    lines.append("}")
    return "\n".join(lines)


def to_csv(graph: VersionGraph) -> str:
    """Export nodes and edges to CSV for analysis (two tables: nodes, edges)."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["commit_sha", "prompt_id", "parent_shas"])
    for n in graph.nodes:
        w.writerow([n.commit_sha, n.prompt_id, "|".join(n.parent_shas)])
    buf.write("\n")
    w.writerow(["parent_sha", "child_sha", "operator", "risk_score"])
    for e in graph.edges:
        w.writerow([e.parent_sha, e.child_sha, e.operator, e.risk_score])
    return buf.getvalue()


def to_csv_nodes(graph: VersionGraph) -> str:
    """CSV of nodes only."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["commit_sha", "prompt_id", "parent_shas"])
    for n in graph.nodes:
        w.writerow([n.commit_sha, n.prompt_id, "|".join(n.parent_shas)])
    return buf.getvalue()


def to_csv_edges(graph: VersionGraph) -> str:
    """CSV of edges only."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["parent_sha", "child_sha", "operator", "risk_score"])
    for e in graph.edges:
        w.writerow([e.parent_sha, e.child_sha, e.operator, e.risk_score])
    return buf.getvalue()


def generate_static_visualization(
    graph: VersionGraph,
    format: str = "dot",
    name: str = "versions",
) -> str:
    """Generate static visualization: returns DOT string. For SVG/PNG you need graphviz installed."""
    if format.lower() == "dot":
        return to_dot(graph, name=name)
    if format.lower() == "json":
        return to_json(graph)
    return to_dot(graph, name=name)
