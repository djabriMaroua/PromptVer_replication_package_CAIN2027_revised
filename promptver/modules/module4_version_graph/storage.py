"""Persistence backend using Git Notes (refs/notes/prompt-version)."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from modules.module4_version_graph.graph import VersionGraph, GraphNode, GraphEdge
from modules.module1_git_interface import notes
from modules.module1_git_interface.git_utils import get_commits_touching_path

try:
    from config.settings import GIT_NOTES_REF, PROMPTS_DIR
except ImportError:
    GIT_NOTES_REF = "refs/notes/prompt-version"
    PROMPTS_DIR = "prompts"


def store(repo_path: Path, commit_sha: str, metadata: Dict[str, Any], ref: str = GIT_NOTES_REF) -> bool:
    """Write metadata for a commit to Git Notes."""
    return notes.write_notes_json(repo_path, commit_sha, metadata, ref=ref)


def retrieve(repo_path: Path, commit_sha: str, ref: str = GIT_NOTES_REF) -> Optional[Dict[str, Any]]:
    """Read metadata for a commit from Git Notes."""
    return notes.read_notes_json(repo_path, commit_sha=commit_sha, ref=ref)


def batch_store(
    repo_path: Path,
    metadata_list: List[tuple[str, Dict[str, Any]]],
    ref: str = GIT_NOTES_REF,
) -> int:
    """Efficient bulk write: list of (commit_sha, metadata). Returns count written."""
    count = 0
    for commit_sha, metadata in metadata_list:
        if notes.write_notes_json(repo_path, commit_sha, metadata, ref=ref):
            count += 1
    return count


def list_all(
    repo_path: Path,
    prompt_id: Optional[str] = None,
    ref: str = GIT_NOTES_REF,
) -> List[Dict[str, Any]]:
    """List metadata for all versions; optionally filter by prompt_id."""
    raw_list = notes.list_notes(repo_path, ref=ref)
    result: List[Dict[str, Any]] = []
    for item in raw_list:
        sha = item.get("commit_sha")
        if not sha:
            continue
        meta = retrieve(repo_path, sha, ref=ref)
        if meta is None:
            continue
        if prompt_id is not None and meta.get("prompt_id") != prompt_id:
            continue
        meta["commit_sha"] = sha
        result.append(meta)
    return result


def sync(repo_path: Path, ref: str = GIT_NOTES_REF) -> VersionGraph:
    """Rebuild graph from Git Notes + all Git commits touching prompts/. Every such commit is a node."""
    g = VersionGraph()
    # Metadata from notes (commit_sha -> meta)
    all_meta = list_all(repo_path, prompt_id=None, ref=ref)
    note_by_sha: Dict[str, Dict[str, Any]] = {}
    for meta in all_meta:
        sha = meta.get("commit_sha")
        if sha:
            note_by_sha[sha] = meta

    # All commits that touch prompts/ (so we show full history even without notes)
    prompts_dir = PROMPTS_DIR if PROMPTS_DIR else "prompts"
    git_commits = get_commits_touching_path(repo_path, str(prompts_dir))

    # Build nodes: prefer note metadata, else git parent + minimal meta
    for c in git_commits:
        sha = c.get("sha")
        if not sha:
            continue
        meta = note_by_sha.get(sha)
        if meta:
            prompt_id = meta.get("prompt_id", "")
            parent_shas = meta.get("parent_shas") or (meta.get("parent_commit") and [meta["parent_commit"]]) or []
            if isinstance(parent_shas, str):
                parent_shas = [parent_shas]
            if not parent_shas and c.get("parent_sha"):
                parent_shas = [c["parent_sha"]]
        else:
            prompt_id = ""
            parent_shas = [c["parent_sha"]] if c.get("parent_sha") else []
            meta = {"commit_sha": sha, "parent_shas": parent_shas, "message": c.get("message", "")}
        g.add_node(sha, prompt_id, metadata=meta, parent_shas=parent_shas)

    # Edges with semantic info when we have it from notes (only if parent is in graph)
    for c in git_commits:
        sha = c.get("sha")
        if not sha:
            continue
        meta = note_by_sha.get(sha)
        node = g.get_node(sha)
        if not node:
            continue
        parent_shas = node.parent_shas
        if not parent_shas:
            continue
        p = parent_shas[0]
        if g.get_node(p) is None:
            continue
        if meta:
            sem = meta.get("semantic_diff") or {}
            if isinstance(sem, dict):
                op = sem.get("operators", [])
                operator = op[0] if isinstance(op, list) and op else ""
                risk = float(sem.get("risk_score", 0))
                g.add_edge(p, sha, operator=operator, risk_score=risk, metadata=sem)
            else:
                g.add_edge(p, sha, operator="", risk_score=0.0)
        else:
            g.add_edge(p, sha, operator="", risk_score=0.0)
    return g


class GraphStorage:
    """Legacy wrapper: load/save graph (save writes current graph to HEAD note)."""

    def __init__(self, repo_path: Path) -> None:
        self.repo_path = repo_path

    def load(self, ref: str = GIT_NOTES_REF) -> VersionGraph:
        """Load graph: try single HEAD note first, else sync from all notes."""
        try:
            import git
            repo = git.Repo(self.repo_path)
            head_sha = repo.head.commit.hexsha
        except Exception:
            return sync(self.repo_path, ref=ref)
        raw = notes.read_notes_json(self.repo_path, commit_sha=head_sha, ref=ref)
        if raw and "nodes" in raw:
            g = VersionGraph()
            for n in raw.get("nodes", []):
                g.add_node(
                    n.get("commit_sha", ""),
                    n.get("prompt_id", ""),
                    metadata=n.get("metadata", {}),
                    parent_shas=n.get("parent_shas", n.get("parents", [])),
                )
            for e in raw.get("edges", []):
                g.add_edge(
                    e.get("parent_sha", e.get("parent", "")),
                    e.get("child_sha", e.get("child", "")),
                    operator=e.get("operator", ""),
                    risk_score=float(e.get("risk_score", 0)),
                    metadata=e.get("metadata", {}),
                )
            return g
        return sync(self.repo_path, ref=ref)

    def save(self, graph: VersionGraph, ref: str = GIT_NOTES_REF) -> bool:
        """Persist graph: write each node as a note on its commit_sha; requires repo HEAD for default."""
        try:
            import git
            repo = git.Repo(self.repo_path)
            head_sha = repo.head.commit.hexsha
        except Exception:
            return False
        # Serialize full graph into HEAD note for single-note format
        data = {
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
        return notes.write_notes_json(self.repo_path, head_sha, data, ref=ref)
