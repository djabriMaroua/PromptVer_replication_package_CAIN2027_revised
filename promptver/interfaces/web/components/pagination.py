"""List pagination."""

from typing import Generic, TypeVar

T = TypeVar("T")


def paginate(items: list[T], page: int = 1, per_page: int = 20) -> tuple[list[T], int, int]:
    """Return (slice, total_pages, total_count)."""
    total = len(items)
    total_pages = max(1, (total + per_page - 1) // per_page)
    start = (page - 1) * per_page
    return items[start : start + per_page], total_pages, total
