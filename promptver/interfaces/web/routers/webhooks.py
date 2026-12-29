"""CI/CD webhooks."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/ci")
def ci_webhook() -> dict:
    return {"received": True}
