"""Remove Git hooks (delegates to install.uninstall_hooks)."""

from pathlib import Path
from interfaces.hooks.install import uninstall_hooks as _uninstall

def uninstall(repo_path: Path) -> list[str]:
    return _uninstall(repo_path)
