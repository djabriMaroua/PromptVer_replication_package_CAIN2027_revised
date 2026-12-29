"""Progress bars for long operations."""

from typing import TypeVar, Iterator
from rich.progress import Progress, SpinnerColumn

T = TypeVar("T")


def with_progress(iterable: Iterator[T], description: str = "Working...") -> Iterator[T]:
    """Wrap an iterator with a Rich progress spinner."""
    with Progress(SpinnerColumn(), expand=True) as progress:
        task = progress.add_task(description, total=None)
        for item in iterable:
            yield item
