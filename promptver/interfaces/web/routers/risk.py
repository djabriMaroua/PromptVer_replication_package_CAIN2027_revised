"""Risk analysis API."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def risk() -> dict:
    return {"score": 0.0, "level": "low"}
