"""Prompt CRUD operations."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_prompts() -> list:
    return []


@router.get("/{prompt_id}")
def get_prompt(prompt_id: str) -> dict:
    return {"id": prompt_id}
