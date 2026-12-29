"""Core settings, constants, and environment variables."""

import os
from pathlib import Path
from typing import Optional


def _env(key: str, default: Optional[str] = None) -> Optional[str]:
    return os.environ.get(key, default)


# Repository
REPO_CONFIG_FILE = ".prompt-version.toml"
PROMPTS_DIR = _env("PV_PROMPTS_DIR", "prompts")
GIT_NOTES_REF = "refs/notes/prompt-version"

# Paths
DEFAULT_REPO_PATH = Path.cwd()

# Logging
LOG_LEVEL = _env("PV_LOG_LEVEL", "INFO")
LOG_FORMAT = _env("PV_LOG_FORMAT", "default")

# ML / Risk
EMBEDDING_MODEL = _env("PV_EMBEDDING_MODEL", "all-MiniLM-L6-v2")
RISK_MODEL_PATH = _env("PV_RISK_MODEL_PATH", "ml/weights/risk_model.pkl")
REDIS_URL = _env("REDIS_URL", "")
CACHE_EMBEDDINGS = _env("PV_CACHE_EMBEDDINGS", "true").lower() in ("1", "true", "yes")

# Web
WEB_HOST = _env("PV_WEB_HOST", "0.0.0.0")
WEB_PORT = int(_env("PV_WEB_PORT", "8000"))
DATABASE_URL = _env("DATABASE_URL", "sqlite:///./pv.db")


def web_default_repo_path() -> Optional[Path]:
    """Default Git repo for the web UI when API calls omit ``repo`` (e.g. ``pvt serve -r /path`` sets ``PV_WEB_REPO``)."""
    raw = (_env("PV_WEB_REPO") or "").strip()
    if not raw:
        return None
    p = Path(raw).expanduser().resolve()
    if (p / ".git").exists():
        return p
    return None


def get_settings() -> dict:
    """Return current settings as a dict (for compatibility)."""
    wd = web_default_repo_path()
    return {
        "repo_config_file": REPO_CONFIG_FILE,
        "prompts_dir": PROMPTS_DIR,
        "git_notes_ref": GIT_NOTES_REF,
        "log_level": LOG_LEVEL,
        "embedding_model": EMBEDDING_MODEL,
        "risk_model_path": RISK_MODEL_PATH,
        "redis_url": REDIS_URL,
        "cache_embeddings": CACHE_EMBEDDINGS,
        "web_host": WEB_HOST,
        "web_port": WEB_PORT,
        "database_url": DATABASE_URL,
        "web_default_repo": str(wd) if wd else None,
    }
