"""Web-specific settings."""

from config.web_settings import (
    WEB_HOST,
    WEB_PORT,
    DATABASE_URL,
    SECRET_KEY,
    DEBUG,
    CORS_ORIGINS,
)

__all__ = [
    "WEB_HOST",
    "WEB_PORT",
    "DATABASE_URL",
    "SECRET_KEY",
    "DEBUG",
    "CORS_ORIGINS",
]
