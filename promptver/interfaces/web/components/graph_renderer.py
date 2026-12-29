"""Server-side graph rendering (e.g. to DOT/JSON for client)."""

from typing import Any


def render_graph_nodes_edges(nodes: list[dict], edges: list[tuple[str, str]]) -> dict[str, Any]:
    return {"nodes": nodes, "edges": [{"from": a, "to": b} for a, b in edges]}
