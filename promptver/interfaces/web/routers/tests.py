"""Test execution API."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/run")
def run_tests(prompt_id: str | None = None) -> dict:
    return {"results": []}
