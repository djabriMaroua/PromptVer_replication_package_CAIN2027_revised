"""Graph query operations."""

from typing import List, Optional

from modules.module4_version_graph.graph import VersionGraph, GraphNode, GraphEdge


def get_ancestors(
    graph: VersionGraph,
    sha: str,
    depth: Optional[int] = None,
) -> List[GraphNode]:
    """Parent chain from sha upward. depth limits number of ancestors."""
    path: List[GraphNode] = []
    node = graph.get_node(sha)
    while node:
        path.append(node)
        if depth is not None and len(path) >= depth:
            break
        if not node.parent_shas:
            break
        node = graph.get_node(node.parent_shas[0]) if node.parent_shas else None
    return path


def get_descendants(graph: VersionGraph, sha: str) -> List[GraphNode]:
    """All nodes reachable from sha following edges (children, grandchildren, ...)."""
    result: List[GraphNode] = []
    stack = [sha]
    seen = {sha}
    while stack:
        current = stack.pop()
        for e in graph.get_edges_from(current):
            child = e.child_sha
            if child not in seen:
                seen.add(child)
                n = graph.get_node(child)
                if n:
                    result.append(n)
                    stack.append(child)
    return result


def get_lineage(graph: VersionGraph, sha: str) -> "VersionGraph":
    """Full ancestry subgraph: all ancestors of sha and edges between them."""
    from modules.module4_version_graph.graph import VersionGraph as VG
    sub = VG()
    node = graph.get_node(sha)
    if not node:
        return sub
    ancestor_shas = {n.commit_sha for n in get_ancestors(graph, sha)}
    for s in ancestor_shas:
        n = graph.get_node(s)
        if n:
            sub.add_node(n.commit_sha, n.prompt_id, metadata=n.metadata, parent_shas=n.parent_shas)
    for e in graph.edges:
        if e.parent_sha in ancestor_shas and e.child_sha in ancestor_shas:
            sub.add_edge(e.parent_sha, e.child_sha, e.operator, e.risk_score, e.metadata)
    return sub


def find_branch_point(graph: VersionGraph, branch_a: str, branch_b: str) -> Optional[str]:
    """Merge base: first common ancestor of branch_a and branch_b."""
    anc_a = {n.commit_sha for n in get_ancestors(graph, branch_a)}
    anc_b = {n.commit_sha for n in get_ancestors(graph, branch_b)}
    common = anc_a & anc_b
    if not common:
        return None
    # Among common, pick the one furthest from root (max depth in branch_a)
    path_a = get_ancestors(graph, branch_a)
    for n in path_a:
        if n.commit_sha in common:
            return n.commit_sha
    return next(iter(common))


def get_prompt_history(
    graph: VersionGraph,
    prompt_id: str,
) -> List[GraphNode]:
    """Chronological list of nodes for prompt_id (order by topology; no timestamps)."""
    nodes = [n for n in graph.nodes if n.prompt_id == prompt_id]
    # Topological order: ancestors before descendants (simple: by depth then by sha)
    depth: dict = {}
    for n in nodes:
        d = 0
        cur = n
        while cur.parent_shas:
            d += 1
            p = graph.get_node(cur.parent_shas[0]) if cur.parent_shas else None
            if not p:
                break
            cur = p
        depth[n.commit_sha] = d
    nodes.sort(key=lambda n: (depth.get(n.commit_sha, 0), n.commit_sha))
    return nodes


def filter_by_risk(
    graph: VersionGraph,
    min_risk: float,
    max_risk: float,
) -> List[GraphNode]:
    """Nodes that have at least one incoming edge with risk in [min_risk, max_risk]."""
    result: List[GraphNode] = []
    seen: set = set()
    for e in graph.edges:
        if min_risk <= e.risk_score <= max_risk:
            n = graph.get_node(e.child_sha)
            if n and n.commit_sha not in seen:
                seen.add(n.commit_sha)
                result.append(n)
    return result


def filter_by_operator(
    graph: VersionGraph,
    operator_id: str,
) -> List[GraphEdge]:
    """Edges with the given operator id (e.g. E1, E17)."""
    return [e for e in graph.edges if e.operator == operator_id]


# Backward compatibility
def lineage(graph: VersionGraph, commit_sha: str) -> List[GraphNode]:
    """Return path from root to commit (ancestors)."""
    return get_ancestors(graph, commit_sha)


def children(graph: VersionGraph, commit_sha: str) -> List[GraphNode]:
    """Return nodes whose parent is commit_sha."""
    return [graph.get_node(e.child_sha) for e in graph.get_edges_from(commit_sha) if graph.get_node(e.child_sha)]
