"""Authentication/authorization middleware."""

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Optional: validate token, set request.state.user
        return await call_next(request)
