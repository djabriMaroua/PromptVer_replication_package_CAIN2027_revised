"""In-memory graph data structure (page 35).

Nodes = prompt versions (commits), Edges = changes with semantic metadata.
"""

from typing import Any, Dict, List, Optional

from dataclasses import dataclass, field


@dataclass
class GraphNode:
    """Represents a prompt version (commit)."""

    commit_sha: str
    prompt_id: str
    parent_shas: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


# Alias for spec naming
Node = GraphNode


@dataclass
class GraphEdge:
    """Represents a change from parent to child with semantic metadata."""

    parent_sha: str
    child_sha: str
    operator: str = ""
    risk_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


# Alias for spec naming
Edge = GraphEdge


class VersionGraph:
    """Main graph container for version history with semantic metadata."""

    def __init__(self) -> None:
        self.nodes: List[GraphNode] = []
        self.edges: List[GraphEdge] = []
        self._by_sha: Dict[str, GraphNode] = {}
        self._edges_from: Dict[str, List[GraphEdge]] = {}
        self._edges_to: Dict[str, List[GraphEdge]] = {}

    def add_node(
        self,
        commit_sha: str | GraphNode,
        prompt_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        parent_shas: Optional[List[str]] = None,
    ) -> GraphNode:
        """Add a node by (commit_sha, prompt_id, metadata) or pass a GraphNode."""
        if isinstance(commit_sha, GraphNode):
            node = commit_sha
            existing = self._by_sha.get(node.commit_sha)
            if existing:
                return existing
            self.nodes.append(node)
            self._by_sha[node.commit_sha] = node
            return node
        existing = self._by_sha.get(commit_sha)
        if existing:
            if metadata is not None:
                existing.metadata = dict(metadata)
            if parent_shas is not None:
                existing.parent_shas = list(parent_shas)
            return existing
        node = GraphNode(
            commit_sha=commit_sha,
            prompt_id=prompt_id or "",
            parent_shas=parent_shas or [],
            metadata=metadata or {},
        )
        self.nodes.append(node)
        self._by_sha[commit_sha] = node
        return node

    def add_edge(
        self,
        parent_sha: str,
        child_sha: str,
        operator: str = "",
        risk_score: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> GraphEdge:
        """Add an edge (parent -> child) with operator and risk_score."""
        edge = GraphEdge(
            parent_sha=parent_sha,
            child_sha=child_sha,
            operator=operator,
            risk_score=risk_score,
            metadata=metadata or {},
        )
        self.edges.append(edge)
        self._edges_from.setdefault(parent_sha, []).append(edge)
        self._edges_to.setdefault(child_sha, []).append(edge)
        return edge

    def get_node(self, sha: str) -> Optional[GraphNode]:
        """Return node by commit_sha or None."""
        return self._by_sha.get(sha)

    def get_edges_from(self, sha: str) -> List[GraphEdge]:
        """Return edges whose parent is sha (outgoing)."""
        return list(self._edges_from.get(sha, []))

    def get_edges_to(self, sha: str) -> List[GraphEdge]:
        """Return edges whose child is sha (incoming)."""
        return list(self._edges_to.get(sha, []))

    def validate(self) -> List[str]:
        """Run integrity checks. Returns list of error messages (empty if valid)."""
        errors: List[str] = []
        seen_shas: set = set()
        for n in self.nodes:
            if n.commit_sha in seen_shas:
                errors.append(f"Duplicate node sha: {n.commit_sha}")
            seen_shas.add(n.commit_sha)
        for e in self.edges:
            if e.parent_sha not in self._by_sha:
                errors.append(f"Edge parent missing: {e.parent_sha}")
            if e.child_sha not in self._by_sha:
                errors.append(f"Edge child missing: {e.child_sha}")
        if self._has_cycle():
            errors.append("Graph contains a cycle")
        return errors

    def _has_cycle(self) -> bool:
        """Detect cycle via DFS."""
        WHITE, GRAY, BLACK = 0, 1, 2
        color: Dict[str, int] = {n.commit_sha: WHITE for n in self.nodes}

        def dfs(sha: str) -> bool:
            color[sha] = GRAY
            for e in self.get_edges_from(sha):
                child = e.child_sha
                if color.get(child) == GRAY:
                    return True
                if color.get(child) == WHITE and dfs(child):
                    return True
            color[sha] = BLACK
            return False

        for n in self.nodes:
            if color[n.commit_sha] == WHITE and dfs(n.commit_sha):
                return True
        return False
