"""Pre-commit hook: run PromptVer staged analysis and block on policy failures."""

import json
import sys
from pathlib import Path
from typing import Optional

# When run as git hook, repo root is cwd
REPO_PATH = Path.cwd()


def run(repo_path: Optional[Path] = None) -> int:
    """Run pre-commit checks. Return 0 on success, 1 to block commit."""
    repo = Path(repo_path) if repo_path else REPO_PATH
    if not (repo / ".git").exists():
        return 0
    try:
        from modules.module1_git_interface import detect_changed_prompt_files
        from interfaces.cli.commands.analyze_staged import _outcome_to_dict
        from services.commit_service import commit_service
    except ImportError:
        return 0
    changed = detect_changed_prompt_files(repo)
    if not changed:
        return 0
    out = commit_service(
        repo,
        "PromptVer pre-commit analysis",
        dry_run=True,
        skip_human_confirm=True,
        stage_for_analysis=False,
    )
    payload = _outcome_to_dict(out)
    if not payload.get("ok", True):
        print("PromptVer pre-commit blocked this commit:", file=sys.stderr)
        print(json.dumps(payload, indent=2, sort_keys=True), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    exit(run())
