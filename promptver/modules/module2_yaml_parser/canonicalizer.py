"""Compute canonical hash for deduplication (normalize component order, hash, optional cache)."""

import hashlib
import json
from typing import Any, Optional

from core.models import PromptDocument
from config.schema import COMPONENT_KEYS
from modules.module2_yaml_parser.normalizer import normalize_for_comparison, sort_list_canonical


# Canonical key order for stable hashing
CANONICAL_ORDER = [
    "id", "name", "description",
    "system", "instruction", "context", "examples",
    "output_schema", "hyperparameters", "model_snapshot", "test_set",
    "metadata",
]


def _normalize_value(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, str):
        return normalize_for_comparison(v)
    if isinstance(v, dict):
        return {k: _normalize_value(val) for k, val in sorted(v.items())}
    if isinstance(v, list):
        return sort_list_canonical([_normalize_value(x) for x in v])
    return v


def _document_to_canonical_dict(doc: PromptDocument) -> dict:
    """Build a dict in canonical key order with normalized values (no line_number)."""
    raw = doc.model_dump(exclude_none=True, exclude={"line_number"})
    out = {}
    for k in CANONICAL_ORDER:
        if k in raw:
            out[k] = _normalize_value(raw[k])
    for k, v in raw.items():
        if k not in out and k != "line_number":
            out[k] = _normalize_value(v)
    return out


def _canonical_repr(doc: PromptDocument) -> bytes:
    """Stable byte representation for hashing."""
    d = _document_to_canonical_dict(doc)
    return json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8")


def canonical_hash(
    doc: PromptDocument,
    algorithm: str = "sha256",
    length: Optional[int] = 16,
) -> str:
    """Compute stable hash of normalized prompt content for deduplication.

    Uses canonical key order and normalized text. Supports different hash algorithms.
    """
    h = hashlib.new(algorithm)
    h.update(_canonical_repr(doc))
    digest = h.hexdigest()
    if length is not None:
        return digest[:length]
    return digest


# Simple in-memory cache: doc canonical repr -> hash (optional)
_canonical_cache: dict[str, str] = {}
_CACHE_MAX = 1000


def canonical_hash_cached(
    doc: PromptDocument,
    algorithm: str = "sha256",
    length: Optional[int] = 16,
) -> str:
    """Compute canonical hash with optional caching by canonical repr."""
    rep = _canonical_repr(doc).decode("utf-8")
    key = f"{algorithm}:{length}:{rep}"
    if key in _canonical_cache:
        return _canonical_cache[key]
    h = canonical_hash(doc, algorithm=algorithm, length=length)
    if len(_canonical_cache) >= _CACHE_MAX:
        _canonical_cache.clear()
    _canonical_cache[key] = h
    return h


def clear_canonical_cache() -> None:
    """Clear the canonical hash cache."""
    _canonical_cache.clear()
