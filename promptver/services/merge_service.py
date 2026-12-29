"""Merge workflow service.

Orchestration: analyze branches (M1) -> get semantic diffs for branch tips -> apply merge strategy (M4)
-> detect conflicts -> execute or recommend manual resolution.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.models import PromptDocument
from modules.module1_git_interface.merge import (
    merge_branch,
    get_merge_conflict_details,
)
from modules.module1_git_interface.retriever import retrieve_file_content
from modules.module2_yaml_parser.lenient_prompt_loader import parse_yaml_text_best_effort
from modules.module3_semantic_engine.differ import diff_prompts
from modules.module4_version_graph.merge_algorithm import (
    MergeResult,
    diff_components as merge_diff_components,
    merge as semantic_three_way_merge,
)
from modules.module4_version_graph.cache import invalidate as invalidate_graph_cache


PROMPT_EXTENSIONS = {".yaml", ".yml", ".prompt", ".txt", ".md"}
CASE_NAMES = {
    1: "safe_auto_merge",
    2: "safe_auto_merge_after_consistency_checks",
    3: "same_component_conflict",
    4: "semantic_conflict",
}
COMPONENT_NAMES = {"R": "role", "D": "directive", "C": "constraints", "E": "examples", "O": "output_schema"}


def _empty_doc() -> PromptDocument:
    return PromptDocument(id="", name="", system="")


def _parse(content: str | None) -> PromptDocument:
    if not content:
        return _empty_doc()
    try:
        doc, _used_lenient = parse_yaml_text_best_effort(content)
        return doc
    except Exception:
        return _empty_doc()


def _doc_to_merge_dict(doc: PromptDocument | None) -> Dict[str, Any]:
    doc = doc or _empty_doc()
    return {
        "R": doc.system or "",
        "D": doc.instruction or "",
        "C": doc.constraints or "",
        "E": doc.examples or "",
        "O": doc.output_schema or "",
    }


def _changed_prompt_paths(repo_path: Path, base_sha: str, branch_sha: str) -> list[str]:
    try:
        import git

        repo = git.Repo(repo_path)
        out = repo.git.diff("--name-only", base_sha, branch_sha, "--", "prompts")
        paths = []
        for line in out.splitlines():
            rel = line.strip().replace("\\", "/")
            if not rel:
                continue
            suffix = Path(rel).suffix.lower()
            if rel.startswith("prompts/") and (suffix in PROMPT_EXTENSIONS or suffix in {".yaml", ".yml"}):
                paths.append(rel)
        return paths
    except Exception:
        return []


def load_merge_triple(repo_path: Path, path: str, target_branch: str) -> tuple[PromptDocument, PromptDocument, PromptDocument]:
    """Load base/ours/theirs prompt versions for a semantic three-way merge."""
    try:
        import git

        repo = git.Repo(repo_path)
        base = repo.merge_base("HEAD", target_branch)
        base_sha = base[0].hexsha if base else ""
        theirs_sha = repo.commit(target_branch).hexsha
    except Exception:
        base_sha = ""
        theirs_sha = target_branch

    base_doc = _parse(retrieve_file_content(repo_path, path, base_sha) if base_sha else None)
    ours_doc = _parse(retrieve_file_content(repo_path, path, "HEAD"))
    theirs_doc = _parse(retrieve_file_content(repo_path, path, theirs_sha))
    return base_doc, ours_doc, theirs_doc


def _resolution_options(result: MergeResult) -> list[str]:
    if result.status == "STRUCTURAL_CONFLICT":
        return [
            "Manually combine both edits in the listed component.",
            "Keep ours or theirs for the component, then rerun pv merge.",
            "Split one branch into a separate prompt edit before merging.",
        ]
    if result.status == "SEMANTIC_CONFLICT":
        return [
            "Update examples, constraints, or output schema so the failed rule passes.",
            "Choose one branch's dependent component and discard the incompatible counterpart.",
            "Resolve manually and run pv consistency before committing.",
        ]
    return []


def _merge_report(path: str, base: PromptDocument, ours: PromptDocument, theirs: PromptDocument, result: MergeResult) -> dict[str, Any]:
    base_d = _doc_to_merge_dict(base)
    ours_d = _doc_to_merge_dict(ours)
    theirs_d = _doc_to_merge_dict(theirs)
    changed_ours = sorted(merge_diff_components(base_d, ours_d))
    changed_theirs = sorted(merge_diff_components(base_d, theirs_d))
    failed_rules = [result.failed_check] if result.failed_check else []
    return {
        "path": path,
        "status": result.status,
        "case_id": result.merge_case,
        "case_name": CASE_NAMES.get(result.merge_case, "unknown"),
        "changed_components_ours": [COMPONENT_NAMES.get(c, c) for c in changed_ours],
        "changed_components_theirs": [COMPONENT_NAMES.get(c, c) for c in changed_theirs],
        "conflict_type": result.status if result.status != "AUTO_MERGE" else "",
        "trigger": result.detail,
        "failed_rules": failed_rules,
        "components_involved": [COMPONENT_NAMES.get(c, c) for c in (result.conflict_components or [])],
        "resolution_options": _resolution_options(result),
        "cross_check_ids": list(result.cross_check_ids),
    }


def merge_service(
    repo_path: Path,
    branch: str,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Perform merge workflow: analyze branches, semantic diffs, merge strategy, then merge or recommend.

    Returns dict: success, conflict_paths, strategy, merged_docs, message, etc.
    """
    repo_path = Path(repo_path)
    result: Dict[str, Any] = {
        "success": False,
        "branch": branch,
        "conflict_paths": [],
        "strategy": None,
        "merged_docs": [],
        "requires_manual": False,
        "message": "",
    }
    try:
        import git
        repo = git.Repo(repo_path)
    except Exception as e:
        result["message"] = str(e)
        return result

    # 1. Find merge base and changed prompt paths on both sides.
    try:
        head_sha = repo.head.commit.hexsha
        branch_commit = repo.commit(branch)
        branch_sha = branch_commit.hexsha
        base = repo.merge_base("HEAD", branch)
        base_sha = base[0].hexsha if base else None
    except Exception as e:
        result["message"] = str(e)
        return result
    if not base_sha:
        result["message"] = "Could not find merge base."
        return result

    paths = sorted(set(_changed_prompt_paths(repo_path, base_sha, head_sha)) | set(_changed_prompt_paths(repo_path, base_sha, branch_sha)))
    result["base_sha"] = base_sha
    result["head_sha"] = head_sha
    result["branch_sha"] = branch_sha
    result["strategy"] = "semantic_three_way"

    reports: list[dict[str, Any]] = []
    semantic_results: list[MergeResult] = []
    for rel in paths:
        base_doc, ours_doc, theirs_doc = load_merge_triple(repo_path, rel, branch)
        ops_ours = diff_prompts(base_doc, ours_doc).operators
        ops_theirs = diff_prompts(base_doc, theirs_doc).operators
        merge_result = semantic_three_way_merge(
            _doc_to_merge_dict(base_doc),
            _doc_to_merge_dict(ours_doc),
            _doc_to_merge_dict(theirs_doc),
            ops_ours,
            ops_theirs,
        )
        semantic_results.append(merge_result)
        reports.append(_merge_report(rel, base_doc, ours_doc, theirs_doc, merge_result))

    result["merge_reports"] = reports
    result["analysis"] = {
        "requires_manual_review": any(r.status != "AUTO_MERGE" for r in semantic_results),
        "conflicts": [r.detail for r in semantic_results if r.status != "AUTO_MERGE"],
    }
    result["requires_manual"] = result["analysis"]["requires_manual_review"]

    if dry_run:
        result["message"] = "Dry run; no merge performed."
        return result

    # 3. Check Git-level conflicts
    conflict_details = get_merge_conflict_details(repo_path)
    result["conflict_paths"] = [c["path"] for c in conflict_details]
    if conflict_details:
        result["requires_manual"] = True
        result["message"] = "Merge conflicts in prompt files; resolve manually."
        return result

    if result["requires_manual"]:
        result["message"] = "Semantic conflicts detected; manual resolution recommended."
        return result

    # 4. Execute Git merge only after semantic approval.
    ok = merge_branch(repo_path, branch)
    if not ok:
        result["message"] = "Git merge failed."
        return result
    invalidate_graph_cache(repo_path)
    result["success"] = True
    result["message"] = "Merge completed."
    return result


def get_merge_recommendation(
    repo_path: Path,
    branch: str,
) -> Dict[str, Any]:
    """Analyze and return merge recommendation without performing merge."""
    return merge_service(repo_path, branch, dry_run=True)
