"""Detect changed prompt files (staged, working tree, merge conflicts)."""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence

try:
    from config.settings import PROMPTS_DIR
except ImportError:
    PROMPTS_DIR = "prompts"

# Default prompt file extension
PROMPT_EXTENSION = ".prompt.yaml"


@dataclass
class FileChange:
    """Represents a single file change for a prompt file."""

    path: str
    change_type: str  # "added", "deleted", "renamed", "modified"
    staged: bool
    old_path: Optional[str] = None  # Set for renames
    merge_conflict: bool = False

    @property
    def name(self) -> str:
        """Filename only (e.g. 'prompt.yaml')."""
        return Path(self.path).name

    @property
    def suffix(self) -> str:
        """File extension (e.g. '.yaml')."""
        return Path(self.path).suffix


def _normalize_path(path: Path, repo_path: Path) -> str:
    """Return path as repo-relative string with forward slashes."""
    try:
        rel = path.resolve().relative_to(repo_path.resolve())
        return str(rel).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _matches_filters(
    relative_path: str,
    extensions: Optional[Sequence[str]] = None,
    path_patterns: Optional[Sequence[str]] = None,
    prompts_dir: str = PROMPTS_DIR,
) -> bool:
    relative_path = (relative_path or "").replace("\\", "/")
    if extensions is None:
        extensions = (PROMPT_EXTENSION, ".prompt.yml", ".yaml", ".yml")
    if path_patterns is not None and path_patterns:
        if not any(p in relative_path or relative_path.startswith(p) for p in path_patterns):
            return False
    elif prompts_dir:
        if not relative_path.startswith(prompts_dir + "/") and relative_path != prompts_dir:
            return False
    return any(relative_path.endswith(ext) or ext in relative_path for ext in extensions)


def _has_conflict_markers(content: str) -> bool:
    return "<<<<<<< " in content or "=======" in content or ">>>>>>> " in content


def _path_in_index(repo, relative_path: str) -> bool:
    """True if path exists in the index."""
    try:
        repo.index.get(relative_path)
        return True
    except Exception:
        pass
    try:
        for key in repo.index.entries:
            if isinstance(key, (list, tuple)) and key[0] == relative_path:
                return True
            if getattr(key, "path", None) == relative_path:
                return True
        return False
    except Exception:
        return False


def _path_in_head_tree(repo, relative_path: str) -> bool:
    """True if path exists in HEAD commit tree. False if no commit yet."""
    try:
        if not repo.head.is_valid() or not repo.head.commit:
            return False
        repo.head.commit.tree / relative_path
        return True
    except (KeyError, ValueError, TypeError):
        return False


def detect_changed_prompt_files(
    repo_path: Path,
    staged_only: bool = False,
    unstaged_only: bool = False,
    specific_paths: Optional[List[str]] = None,
    extensions: Optional[Sequence[str]] = None,
    path_patterns: Optional[Sequence[str]] = None,
) -> List[FileChange]:
    """
    Identify which prompt files have changed.

    Detects modified .prompt.yaml files in working directory; distinguishes
    staged vs unstaged; identifies added, deleted, renamed, and modified files;
    supports merge conflict detection.

    Args:
        repo_path: Repository root path.
        staged_only: If True, only report staged changes.
        unstaged_only: If True, only report unstaged/working tree changes.
        specific_paths: If set, only consider these repo-relative paths.
        extensions: File extensions to consider (default: .prompt.yaml, .prompt.yml).
        path_patterns: Include only paths containing or starting with one of these.

    Returns:
        List of FileChange objects with change_type and path.
    """
    try:
        import git
    except ImportError:
        return []

    repo_path = Path(repo_path).resolve()
    if not (repo_path / ".git").exists():
        return []

    try:
        repo = git.Repo(repo_path)
    except Exception:
        return []

    changes: List[FileChange] = []
    prompt_dir = repo_path / PROMPTS_DIR
    if not prompt_dir.exists() and not specific_paths:
        return []

    def include_path(rel_path: str) -> bool:
        if specific_paths is not None and specific_paths:
            norm = rel_path.replace("\\", "/")
            if not any(norm == p or norm.startswith(p.rstrip("/") + "/") for p in specific_paths):
                return False
        return _matches_filters(
            rel_path,
            extensions=extensions,
            path_patterns=path_patterns,
            prompts_dir=PROMPTS_DIR,
        )

    # Staged changes (index vs HEAD)
    # Note: GitPython has a known bug where new staged files appear as "deleted" in index.diff(HEAD).
    # When there is no commit yet (new repo), only use fallback for staged files.
    if not unstaged_only:
        try:
            head_commit = repo.head.commit if repo.head.is_valid() and repo.head.commit else None
            if head_commit is not None:
                for diff in repo.index.diff(head_commit, R=True, create_patch=False):
                    a_path = (diff.a_path or "").replace("\\", "/")
                    b_path = (diff.b_path or "").replace("\\", "/") if diff.renamed_file else None
                    if not a_path and b_path:
                        a_path = b_path
                    if not include_path(a_path) and (not b_path or not include_path(b_path)):
                        continue
                    change_type = "renamed" if diff.renamed_file else ("deleted" if diff.deleted_file else "modified")
                    if diff.new_file:
                        change_type = "added"
                    path_out = (b_path or a_path).replace("\\", "/")
                    if diff.deleted_file and path_out and _path_in_index(repo, path_out):
                        change_type = "added"
                    old = (a_path if diff.renamed_file else None)
                    conflict = False
                    if path_out and (repo_path / path_out).exists():
                        try:
                            conflict = _has_conflict_markers((repo_path / path_out).read_text(encoding="utf-8", errors="replace"))
                        except Exception:
                            pass
                    changes.append(
                        FileChange(
                            path=path_out,
                            change_type=change_type,
                            staged=True,
                            old_path=old,
                            merge_conflict=conflict,
                        )
                    )
            # Fallback: staged new files (in index but not in HEAD) via git diff --cached --name-only
            try:
                import subprocess
                out = subprocess.run(
                    ["git", "diff", "--cached", "--name-only", "--diff-filter=A"],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if out.returncode == 0 and out.stdout:
                    for line in out.stdout.strip().splitlines():
                        rel_path = line.replace("\\", "/")
                        if not include_path(rel_path):
                            continue
                        if _path_in_head_tree(repo, rel_path):
                            continue
                        if any(c.path == rel_path and c.staged for c in changes):
                            continue
                        conflict = False
                        full = repo_path / rel_path
                        if full.exists():
                            try:
                                conflict = _has_conflict_markers(full.read_text(encoding="utf-8", errors="replace"))
                            except Exception:
                                pass
                        changes.append(
                            FileChange(path=rel_path, change_type="added", staged=True, merge_conflict=conflict)
                        )
            except Exception:
                pass
        except Exception:
            pass

    # Unstaged / working tree changes (index vs working tree)
    if not staged_only:
        try:
            for diff in repo.index.diff(None, R=True, create_patch=False):
                a_path = diff.a_path if diff.a_path else diff.b_path
                b_path = diff.b_path if diff.renamed_file else None
                if not include_path(a_path) and (not b_path or not include_path(b_path)):
                    continue
                change_type = "renamed" if diff.renamed_file else ("deleted" if diff.deleted_file else "modified")
                if diff.new_file:
                    change_type = "added"
                path_out = b_path or a_path
                old = a_path if diff.renamed_file else None
                conflict = False
                if path_out and (repo_path / path_out).exists():
                    try:
                        conflict = _has_conflict_markers((repo_path / path_out).read_text(encoding="utf-8", errors="replace"))
                    except Exception:
                        pass
                # Avoid duplicate with staged (same path); prefer staging state
                if not any(c.path == path_out and c.staged for c in changes):
                    changes.append(
                        FileChange(
                            path=path_out,
                            change_type=change_type,
                            staged=False,
                            old_path=old,
                            merge_conflict=conflict,
                        )
                    )
        except Exception:
            pass

    # Untracked files (considered added, unstaged)
    try:
        for path_str in repo.untracked_files:
            if not include_path(path_str):
                continue
            full = repo_path / path_str
            if not full.is_file():
                continue
            conflict = False
            try:
                conflict = _has_conflict_markers(full.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                pass
            if not any(c.path == path_str for c in changes):
                changes.append(
                    FileChange(path=path_str, change_type="added", staged=False, merge_conflict=conflict)
                )
    except Exception:
        pass

    # Merge conflict detection: any unmerged (conflicted) paths in index
    try:
        for path_str, stage_bits in repo.index.unmerged_items():
            if not include_path(path_str):
                continue
            if not any(c.path == path_str for c in changes):
                changes.append(
                    FileChange(
                        path=path_str,
                        change_type="modified",
                        staged=True,
                        merge_conflict=True,
                    )
                )
            else:
                for c in changes:
                    if c.path == path_str:
                        c.merge_conflict = True
                        break
    except Exception:
        pass

    return changes


def detect_merge_conflicts_in_prompts(
    repo_path: Path,
    extensions: Optional[Sequence[str]] = None,
) -> List[str]:
    """
    Return list of prompt file paths that currently have merge conflict markers
    or are in unmerged state.
    """
    changes = detect_changed_prompt_files(
        repo_path,
        staged_only=False,
        unstaged_only=False,
        extensions=extensions,
    )
    return [c.path for c in changes if c.merge_conflict]
