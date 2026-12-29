"""FastAPI dependencies (DB, auth)."""

from typing import Generator
from fastapi import Depends, HTTPException

# Placeholder: inject DB session, optional auth


def get_db() -> Generator[None, None, None]:
    yield None


def get_current_user() -> None:
    """Optional auth: raise if not authenticated."""
    return None
