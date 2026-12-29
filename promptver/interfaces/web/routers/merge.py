"""Merge operations API."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/")
def merge(branch: str) -> dict:
    return {"merged": branch}
