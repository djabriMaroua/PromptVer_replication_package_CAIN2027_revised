"""Rich table formatting."""

from typing import Any
from rich.table import Table
from rich.console import Console

console = Console()


def format_table(headers: list[str], rows: list[list[Any]], title: str | None = None) -> None:
    """Print a Rich table."""
    t = Table(title=title)
    for h in headers:
        t.add_column(h)
    for row in rows:
        t.add_row(*[str(x) for x in row])
    console.print(t)
