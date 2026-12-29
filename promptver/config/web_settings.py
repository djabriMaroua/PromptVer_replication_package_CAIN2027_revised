"""Web server specific configuration."""

import os
from typing import Optional

from config.settings import get_settings

_settings = get_settings()

WEB_HOST: str = _settings.get("web_host", "0.0.0.0")
WEB_PORT: int = int(_settings.get("web_port", 8000))
DATABASE_URL: str = _settings.get("database_url", "sqlite:///./pv.db")
SECRET_KEY: Optional[str] = os.environ.get("PV_SECRET_KEY")
DEBUG: bool = os.environ.get("PV_DEBUG", "false").lower() in ("1", "true", "yes")
CORS_ORIGINS: list = os.environ.get("PV_CORS_ORIGINS", "*").split(",")
