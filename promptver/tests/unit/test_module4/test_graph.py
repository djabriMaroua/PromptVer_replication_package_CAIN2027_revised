"""Unit tests for module4 graph."""

from modules.module4_version_graph.graph import VersionGraph, GraphNode


def test_graph_add_and_get():
    g = VersionGraph()
    n = GraphNode(commit_sha="abc", prompt_id="p1", parent_shas=[])
    g.add_node(n)
    assert g.get_node("abc") is n
