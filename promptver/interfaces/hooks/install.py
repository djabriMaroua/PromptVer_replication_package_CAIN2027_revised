"""Hook installer: write Git hook scripts from templates."""

import shlex
import sys
from pathlib import Path

# Placeholder in templates; replaced with the interpreter used to run `pvt hooks install`
# so Git (non-interactive) uses the same venv as the CLI, not system `python`.
_PYTHON_PLACEHOLDER = "__PV_PYTHON__"


def install_hooks(repo_path: Path) -> list[str]:
    """Install hook scripts into .git/hooks. Returns list of installed hook names."""
    hooks_dir = repo_path / ".git" / "hooks"
    if not hooks_dir.exists():
        raise FileNotFoundError(f"Not a Git repo: {repo_path}")
    python_exe = shlex.quote(sys.executable)
    installed = []
    for name in ("pre-commit", "prepare-commit-msg", "post-commit", "pre-push", "post-merge", "pre-rebase"):
        template = Path(__file__).parent / "templates" / f"{name}.sh"
        if template.exists():
            dest = hooks_dir / name
            text = template.read_text()
            if _PYTHON_PLACEHOLDER not in text:
                raise ValueError(f"Hook template {name}.sh must contain {_PYTHON_PLACEHOLDER}")
            dest.write_text(text.replace(_PYTHON_PLACEHOLDER, python_exe))
            dest.chmod(0o755)
            installed.append(name)
    return installed


def uninstall_hooks(repo_path: Path) -> list[str]:
    """Remove our hook scripts (by name). Returns list of removed names."""
    hooks_dir = repo_path / ".git" / "hooks"
    if not hooks_dir.exists():
        return []
    removed = []
    for name in ("pre-commit", "prepare-commit-msg", "post-commit", "pre-push", "post-merge", "pre-rebase"):
        dest = hooks_dir / name
        if dest.exists():
            dest.unlink()
            removed.append(name)
    return removed
