"""Tool version info."""

import typer
from rich.console import Console

console = Console()

__version__ = "0.1.0"


def cmd() -> None:
    """Print prompt-versioning-tool version."""
    console.print(f"prompt-versioning-tool {__version__}")
