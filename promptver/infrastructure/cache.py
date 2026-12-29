"""Redis/cache configuration."""

from typing import Optional
from config.settings import REDIS_URL

_redis = None


def get_redis():
    global _redis
    if _redis is None and REDIS_URL:
        try:
            import redis
            _redis = redis.from_url(REDIS_URL)
        except Exception:
            pass
    return _redis
