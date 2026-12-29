"""Caching layer."""

from typing import TypeVar, Optional, Callable

T = TypeVar("T")
_cache: dict = {}


def get_or_set(key: str, factory: Callable[[], T]) -> T:
    if key not in _cache:
        _cache[key] = factory()
    return _cache[key]


def invalidate(key: str) -> None:
    _cache.pop(key, None)
