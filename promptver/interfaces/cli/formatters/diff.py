"""Colored diff output."""

from rich.console import Console
from rich.panel import Panel

console = Console()


def format_diff(unified_lines: list[str], left_label: str = "old", right_label: str = "new") -> None:
    """Print unified diff with Rich (optional syntax highlight)."""
    text = "\n".join(unified_lines)
    console.print(Panel(text, title=f"{left_label} vs {right_label}"))
