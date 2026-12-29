"""Output paging."""

import subprocess
import sys
from typing import TextIO


def page_output(text: str, pager: str | None = None) -> None:
    """Print text through pager (less/more)."""
    pager = pager or "less"
    proc = subprocess.Popen(
        [pager],
        stdin=subprocess.PIPE,
        stdout=sys.stdout,
        stderr=sys.stderr,
    )
    proc.communicate(input=text.encode())
    sys.exit(proc.returncode)
