"""Prepare-commit-msg: append risk summary and changed components."""

import sys
from pathlib import Path
from typing import Optional

REPO_PATH = Path.cwd()


def run(repo_path: Optional[Path] = None, commit_msg_file: Optional[Path] = None) -> int:
    """Append prompt-version summary to commit message. Return 0."""
    repo = Path(repo_path) if repo_path else REPO_PATH
    if not (repo / ".git").exists():
        return 0
    if not commit_msg_file or not Path(commit_msg_file).exists():
        return 0
    try:
        from modules.module1_git_interface import detect_changed_prompt_files
        from services.diff_service import diff_service
        from services.risk_service import risk_service
    except ImportError:
        return 0
    changed = detect_changed_prompt_files(repo)
    if not changed:
        return 0
    diffs = diff_service.get_diffs(repo, "HEAD")
    risk_result = risk_service.compute(diffs)
    path = Path(commit_msg_file)
    content = path.read_text(encoding="utf-8", errors="replace")
    if "prompt-version" in content or "risk:" in content.lower():
        return 0
    prompt_ids = [d.prompt_id for d in diffs if d.prompt_id]
    level = risk_result.get("level", "low")
    summary = f"\n\n# Prompt versioning: {', '.join(prompt_ids) or 'prompts'} (risk: {level})"
    path.write_text(content.rstrip() + summary + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    commit_file = sys.argv[2] if len(sys.argv) > 2 else None
    exit(run(commit_msg_file=Path(commit_file) if commit_file else None))
