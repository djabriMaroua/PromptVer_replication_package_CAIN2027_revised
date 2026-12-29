"""Evaluation results API."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
def list_evaluations() -> list:
    return []
