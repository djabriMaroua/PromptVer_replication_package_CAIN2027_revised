"""Command-line interface.

Avoid importing ``main`` at package import time: ``python -m interfaces.cli.main`` would
otherwise load ``main`` twice and trigger a RuntimeWarning from ``runpy``.
"""

from typing import Any

__all__ = ["app"]


def __getattr__(name: str) -> Any:
    if name == "app":
        from interfaces.cli.main import app as _app

        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
