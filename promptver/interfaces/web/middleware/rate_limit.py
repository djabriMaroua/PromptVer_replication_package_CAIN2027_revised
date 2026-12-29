"""Rate limiting middleware."""

from typing import Callable

# Placeholder: use slowapi or custom counter per IP
def rate_limit_middleware(max_requests: int = 100) -> Callable:
    async def _middleware(request, call_next):
        return await call_next(request)
    return _middleware
