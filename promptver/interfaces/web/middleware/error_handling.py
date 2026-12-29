"""Global error handlers."""

from fastapi import Request
from fastapi.responses import JSONResponse

from core.exceptions import PromptVersioningError


async def prompt_versioning_exception_handler(request: Request, exc: PromptVersioningError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})
