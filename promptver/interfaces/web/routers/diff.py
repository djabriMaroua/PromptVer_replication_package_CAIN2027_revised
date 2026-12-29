"""Semantic diff API."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def diff(ref: str = "HEAD") -> dict:
    return {"ref": ref, "diffs": []}
