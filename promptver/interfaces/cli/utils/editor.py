"""Launch external editor."""

import os
import subprocess
import tempfile
from pathlib import Path


def open_editor(path: Path, editor: str | None = None) -> None:
    """Open path in $EDITOR or default editor."""
    editor = editor or os.environ.get("EDITOR", "notepad" if os.name == "nt" else "vi")
    subprocess.run([editor, str(path)], check=True)


def edit_string(initial: str, suffix: str = ".txt") -> str:
    """Edit string in temp file; return new content after save."""
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(initial.encode())
        f.flush()
    try:
        open_editor(Path(f.name))
        return Path(f.name).read_text()
    finally:
        Path(f.name).unlink(missing_ok=True)
