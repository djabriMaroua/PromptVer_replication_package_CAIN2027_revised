"""Version graph API."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/graph")
def version_graph() -> dict:
    return {"nodes": [], "edges": []}
