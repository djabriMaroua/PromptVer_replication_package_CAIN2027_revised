"""Startup/shutdown events for FastAPI."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator


@asynccontextmanager
async def lifespan(app) -> AsyncGenerator[None, None]:
    """Handle startup: connect DB, load cache. Shutdown: cleanup."""
    # Startup
    yield
    # Shutdown
