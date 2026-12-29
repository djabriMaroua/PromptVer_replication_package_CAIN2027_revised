"""File loading utilities: multiple prompts, watch, encoding, include/merge."""

from pathlib import Path
from typing import Callable, List, Tuple

from config.settings import PROMPTS_DIR
from core.models import PromptDocument
from core.exceptions import ParseError
from modules.module2_yaml_parser.parser import parse_prompt_file, parse_yaml_string, load_yaml_to_raw_dict


def _detect_encoding(path: Path) -> str:
    """Detect file encoding; default to utf-8."""
    try:
        path.read_text(encoding="utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            path.read_text(encoding=enc)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue
    return "utf-8"


def find_prompt_files(repo_path: Path, prompts_dir: str | None = None) -> List[Path]:
    """Find all .yaml/.yml files under the prompts directory."""
    base = prompts_dir if prompts_dir is not None else PROMPTS_DIR
    prompt_dir = repo_path / base
    if not prompt_dir.exists():
        return []
    return [
        p
        for p in prompt_dir.rglob("*")
        if p.suffix.lower() in (".yaml", ".yml") and p.is_file()
    ]


def load_prompt_files(
    repo_path: Path,
    prompts_dir: str | None = None,
) -> List[Tuple[Path, PromptDocument]]:
    """Load all prompt files from the prompts directory. Returns (path, doc) pairs.

    Uses encoding detection per file. Does not resolve include/merge; use load_prompt_file_with_includes for that.
    """
    files = find_prompt_files(repo_path, prompts_dir)
    result = []
    for path in sorted(files):
        try:
            enc = _detect_encoding(path)
            text = path.read_text(encoding=enc)
            doc = parse_yaml_string(text)
            result.append((path, doc))
        except ParseError:
            raise
        except Exception as e:
            raise ParseError(f"Failed to load {path}: {e}") from e
    return result


def load_prompt_file_with_includes(
    path: Path,
    base_dir: Path | None = None,
    seen: set | None = None,
) -> PromptDocument:
    """Load a single prompt file and resolve include/merge directives.

    If the parsed YAML has top-level keys 'include' (list of paths) or 'merge' (path),
    those files are loaded and merged (merge overwrites earlier keys). Paths are relative to the file's directory or base_dir.
    """
    base_dir = base_dir or path.parent
    seen = seen or set()
    resolved = path.resolve()
    if resolved in seen:
        return parse_prompt_file(path)
    seen.add(resolved)

    enc = _detect_encoding(path)
    text = path.read_text(encoding=enc)
    data = load_yaml_to_raw_dict(text)
    line_number = data.pop("__line__", None)

    include_paths = data.pop("include", None) or data.pop("includes", None)
    merge_path = data.pop("merge", None)

    if include_paths and isinstance(include_paths, list):
        for p in include_paths:
            if not isinstance(p, str):
                continue
            sub = (path.parent / p).resolve()
            if sub.exists() and sub not in seen:
                sub_doc = load_prompt_file_with_includes(sub, base_dir=base_dir, seen=seen)
                sub_data = sub_doc.model_dump(exclude_none=True, exclude={"line_number"})
                for k, v in sub_data.items():
                    if k not in data:
                        data[k] = v
    if merge_path and isinstance(merge_path, str):
        sub = (path.parent / merge_path).resolve()
        if sub.exists() and sub not in seen:
            merge_doc = load_prompt_file_with_includes(sub, base_dir=base_dir, seen=seen)
            merge_data = merge_doc.model_dump(exclude_none=True, exclude={"line_number"})
            data.update(merge_data)

    from modules.module2_yaml_parser.components import extract_components
    components = extract_components(data)
    if line_number is not None:
        components["line_number"] = line_number
    return PromptDocument(**components)


def watch_prompt_files(
    repo_path: Path,
    callback: Callable[[List[Path]], None],
    prompts_dir: str | None = None,
    interval_seconds: float = 2.0,
) -> None:
    """Watch prompt files for changes and call callback with current list of paths.

    Simple polling implementation. For production, consider using 'watchdog' package.
    """
    import time
    last: List[Path] = []
    while True:
        current = find_prompt_files(repo_path, prompts_dir)
        if current != last:
            last = current
            try:
                callback(current)
            except Exception:
                pass
        time.sleep(interval_seconds)
