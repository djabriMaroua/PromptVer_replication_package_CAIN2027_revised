"""Interactive yes/no prompts."""

from typing import Callable

import typer


def confirm(
    message: str,
    default: bool = False,
    abort: bool = True,
) -> bool:
    """Ask user yes/no. If abort=True and user says no, raise Exit."""
    return typer.confirm(message, default=default, abort=abort)
