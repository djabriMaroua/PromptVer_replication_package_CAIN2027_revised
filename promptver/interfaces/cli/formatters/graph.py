"""Graph visualization (ASCII/DOT)."""

from typing import Any


def to_ascii(nodes: list[str], edges: list[tuple[str, str]]) -> str:
    """Simple ASCII graph: nodes and edges."""
    lines = ["digraph {"]
    for n in nodes:
        lines.append(f"  {n};")
    for a, b in edges:
        lines.append(f"  {a} -> {b};")
    lines.append("}")
    return "\n".join(lines)


def to_dot(nodes: list[dict[str, Any]], edges: list[tuple[str, str]], name: str = "versions") -> str:
    """Generate DOT format for Graphviz."""
    lines = [f"digraph {name} {{"]
    for n in nodes:
        nid = n.get("id", str(n))
        label = n.get("label", nid)
        lines.append(f'  "{nid}" [label="{label}"];')
    for a, b in edges:
        lines.append(f'  "{a}" -> "{b}";')
    lines.append("}")
    return "\n".join(lines)
