"""JSON output formatter."""

import json
from typing import Any
from rich.console import Console

console = Console()


def format_json(data: Any, indent: int = 2) -> None:
    """Print data as JSON."""
    console.print(json.dumps(data, indent=indent, default=str))
