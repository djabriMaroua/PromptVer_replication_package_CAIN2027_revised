"""Data export (CSV, JSON)."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/json")
def export_json() -> dict:
    return {"prompts": [], "versions": []}


@router.get("/csv")
def export_csv() -> str:
    return "id,name\n"
