"""Request logging middleware."""

import logging
from fastapi import Request

logger = logging.getLogger("pv.web")


async def log_request(request: Request, call_next):
    logger.info("%s %s", request.method, request.url.path)
    return await call_next(request)
