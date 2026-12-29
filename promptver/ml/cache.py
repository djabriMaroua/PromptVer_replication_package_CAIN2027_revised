"""Embedding cache (Redis/disk)."""

from typing import List, Optional
import hashlib
import json
from pathlib import Path


def cache_key(texts: List[str]) -> str:
    return hashlib.sha256(json.dumps(texts).encode()).hexdigest()[:32]


def get_cached_embeddings(key: str, cache_dir: Path | None = None) -> Optional[bytes]:
    """Load cached embeddings from disk if present."""
    if not cache_dir:
        return None
    path = cache_dir / f"{key}.npy"
    if path.exists():
        return path.read_bytes()
    return None


def set_cached_embeddings(key: str, data: bytes, cache_dir: Path | None = None) -> None:
    if cache_dir:
        (cache_dir / f"{key}.npy").write_bytes(data)
