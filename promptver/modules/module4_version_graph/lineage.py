"""Lineage tracking and provenance."""

from collections import Counter
from typing import List, Optional

from modules.module4_version_graph.graph import VersionGraph, GraphNode
from modules.module4_version_graph.queries import get_ancestors


def get_lineage_for_prompt(graph: VersionGraph, prompt_id: str, commit_sha: str) -> List[GraphNode]:
    """Lineage (ancestor chain) filtered by prompt_id."""
    path = get_ancestors(graph, commit_sha)
    return [n for n in path if n.prompt_id == prompt_id]


def get_origin(graph: VersionGraph, commit_sha: str) -> Optional[GraphNode]:
    """Root of lineage: the earliest ancestor (no parents) for this commit."""
    ancestors = get_ancestors(graph, commit_sha)
    return ancestors[-1] if ancestors else None


def edit_distance(
    graph: VersionGraph,
    sha1: str,
    sha2: str,
) -> int:
    """Number of edges (steps) between two commits along the graph.
    Returns -1 if not connected. Uses branch point then sum of depths.
    """
    from modules.module4_version_graph.queries import find_branch_point, get_ancestors
    bp = find_branch_point(graph, sha1, sha2)
    if bp is None:
        return -1
    path1 = get_ancestors(graph, sha1)
    path2 = get_ancestors(graph, sha2)
    d1 = next((i for i, n in enumerate(path1) if n.commit_sha == bp), -1)
    d2 = next((i for i, n in enumerate(path2) if n.commit_sha == bp), -1)
    if d1 < 0 or d2 < 0:
        return -1
    return d1 + d2


def hot_edit_paths(
    graph: VersionGraph,
    top_k: int = 5,
) -> List[tuple[str, int]]:
    """Frequently modified components: from edge metadata 'components_changed' or operator hints.
    Returns list of (component_name, count) sorted by count descending.
    """
    counter: Counter = Counter()
    for e in graph.edges:
        comps = e.metadata.get("components_changed") or e.metadata.get("changed_components")
        if isinstance(comps, list):
            for c in comps:
                counter[c] += 1
        elif isinstance(comps, str):
            counter[comps] += 1
        if e.operator:
            counter[f"operator:{e.operator}"] += 1
    return counter.most_common(top_k)


def detect_cycles(graph: VersionGraph) -> bool:
    """True if graph contains a cycle (should never happen in Git)."""
    return graph._has_cycle()
