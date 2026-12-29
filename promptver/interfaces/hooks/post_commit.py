"""Post-commit: store semantic metadata in Git Notes, update version graph cache."""

import yaml
from pathlib import Path
from typing import Optional

REPO_PATH = Path.cwd()


def _parse_yaml(content: str):
    try:
        data = yaml.safe_load(content)
        if not data or not isinstance(data, dict):
            return None
        from core.models import PromptDocument
        return PromptDocument(
            id=data.get("id", ""),
            name=data.get("name", ""),
            description=data.get("description"),
            system=data.get("system", ""),
            instruction=data.get("instruction"),
            context=data.get("context"),
            examples=data.get("examples"),
            output_schema=data.get("output_schema"),
            hyperparameters=data.get("hyperparameters"),
            model_snapshot=data.get("model_snapshot"),
            context_schema=data.get("context_schema"),
            test_set=data.get("test_set"),
            metrics=data.get("metrics"),
            metadata=data.get("metadata"),
        )
    except Exception:
        return None


def run(repo_path: Optional[Path] = None) -> int:
    """Store version graph node in Git Notes for the new commit. Return 0."""
    repo = Path(repo_path) if repo_path else REPO_PATH
    if not (repo / ".git").exists():
        return 0
    try:
        import git
        from modules.module1_git_interface.commit import attach_notes_to_commit
        from modules.module1_git_interface.notes import read_notes_json
        from modules.module1_git_interface.retriever import retrieve_file_content
        from modules.module2_yaml_parser.loader import find_prompt_files
        from modules.module3_semantic_engine.differ import diff_prompts
        from modules.module4_version_graph.storage import store
        from modules.module4_version_graph.cache import invalidate
    except ImportError:
        return 0
    try:
        repo_git = git.Repo(repo)
        new_sha = repo_git.head.commit.hexsha
        parents = repo_git.head.commit.parents
        parent_sha = parents[0].hexsha if parents else None
    except Exception:
        return 0
    if read_notes_json(repo, commit_sha=new_sha) is not None:
        invalidate(repo)
        return 0
    diffs_list = []
    for path in find_prompt_files(repo):
        rel = str(path.relative_to(repo))
        old_content = retrieve_file_content(repo, rel, parent_sha) if parent_sha else None
        new_content = retrieve_file_content(repo, rel, new_sha)
        old_doc = _parse_yaml(old_content) if old_content else None
        new_doc = _parse_yaml(new_content) if new_content else None
        d = diff_prompts(old_doc, new_doc)
        diffs_list.append(d)
    if not diffs_list:
        invalidate(repo)
        return 0
    meta = {
        "commit_sha": new_sha,
        "parent_shas": [parent_sha] if parent_sha else [],
        "diffs": [
            {"prompt_id": d.prompt_id, "semantic_diff": {"operators": d.operators, "risk_score": d.risk_score, "distance": d.distance}, "details": d.details}
            for d in diffs_list
        ],
    }
    if meta["diffs"]:
        meta["prompt_id"] = meta["diffs"][0]["prompt_id"]
        meta["semantic_diff"] = meta["diffs"][0]["semantic_diff"]
    attach_notes_to_commit(repo, new_sha, meta)
    store(repo, new_sha, meta)
    invalidate(repo)
    return 0


if __name__ == "__main__":
    exit(run())
