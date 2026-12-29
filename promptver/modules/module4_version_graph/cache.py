"""In-memory caching for graph (LRU eviction, thread-safe, invalidation)."""

import threading
from collections import OrderedDict
from pathlib import Path
from typing import Optional

from modules.module4_version_graph.graph import VersionGraph


_LOCK = threading.RLock()
# Path -> (graph, access_order_key); OrderedDict by key for LRU
_CACHE: OrderedDict[int, tuple[Path, VersionGraph]] = OrderedDict()
_ACCESS: int = 0
_MAX_SIZE = 128


def _next_access() -> int:
    global _ACCESS
    _ACCESS += 1
    return _ACCESS


def get_cached(repo_path: Path) -> Optional[VersionGraph]:
    """Return cached graph for repo_path if present; thread-safe."""
    key = hash(repo_path.resolve())
    with _LOCK:
        if key in _CACHE:
            _, graph = _CACHE[key]
            del _CACHE[key]
            _CACHE[key] = (repo_path, graph)
            return graph
        return None


def set_cached(repo_path: Path, graph: VersionGraph) -> None:
    """Cache graph for repo_path; evict oldest if over max size; thread-safe."""
    path = repo_path.resolve()
    key = hash(path)
    with _LOCK:
        if key in _CACHE:
            del _CACHE[key]
        while len(_CACHE) >= _MAX_SIZE and _CACHE:
            _CACHE.popitem(last=False)
        _CACHE[key] = (path, graph)


def invalidate(repo_path: Path) -> None:
    """Remove cache entry for repo_path (e.g. on new commit); thread-safe."""
    key = hash(repo_path.resolve())
    with _LOCK:
        _CACHE.pop(key, None)


def invalidate_all() -> None:
    """Clear entire cache; thread-safe."""
    with _LOCK:
        _CACHE.clear()
