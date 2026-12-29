"""Web UI operations: repo, enriched diff, version graph, prompt editor + commit."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from config.operators import COMPONENT_DISPLAY_NAMES, OPERATOR_BY_CODE
from config.settings import PROMPTS_DIR, web_default_repo_path
from services.commit_service import CommitOutcome

router = APIRouter()


def _commit_error_payload(out: CommitOutcome) -> dict[str, Any]:
    """Structured JSON for HTTP 409 so the web UI can show a modal with sections."""
    msg = (out.message or "").strip()
    payload: dict[str, Any] = {
        "blocked_by": out.blocked_by,
        "message": msg,
    }
    if out.blocked_by == "risk":
        payload["title"] = "High risk"
        payload["summary"] = msg
    elif out.blocked_by == "aborted":
        payload["title"] = "Commit cancelled"
        payload["summary"] = msg
    elif out.blocked_by == "git":
        payload["title"] = "Git could not finish the commit"
        payload["summary"] = msg
    else:
        payload["title"] = "Commit failed"
        payload["summary"] = msg
    return payload


def _repo_path(repo: Optional[str]) -> Path:
    if repo:
        p = Path(repo).resolve()
    else:
        p = web_default_repo_path()
        if p is None:
            p = Path(os.getcwd()).resolve()
    if not (p / ".git").exists():
        raise HTTPException(status_code=400, detail="Not a Git repository (need .git).")
    return p


def _json_safe(obj: Any) -> Any:
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump(mode="json")
        except Exception:
            return obj.model_dump()
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(x) for x in obj]
    if isinstance(obj, (str, int, float, bool)):
        return obj
    return str(obj)


def _operator_dict(code: str) -> dict[str, str]:
    c = (code or "").strip()
    op = OPERATOR_BY_CODE.get(c)
    if not op:
        return {"code": c or "?", "name": c or "?", "description": ""}
    return {"code": op.code, "name": op.name, "description": op.description}


def _model_to_dict(obj: Any) -> dict[str, Any]:
    """Normalize Pydantic models (e.g. DiffResult) to plain dicts for UI enrichment."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        return obj.model_dump(mode="json")
    return {}


def _enrich_diff_row(row: dict[str, Any]) -> dict[str, Any]:
    """Build UI diff: components with before/after; explicit operators (no risk/distance)."""
    dr = _model_to_dict(row.get("diff_result"))
    details = dr.get("details") or {}
    op_details = details.get("operator_details") or []
    l1 = row.get("layer1") or {}
    cc = l1.get("component_changes")
    if hasattr(cc, "model_dump"):
        cc = cc.model_dump()
    items_out: list[dict[str, Any]] = []
    if cc and cc.get("items"):
        for it in cc["items"]:
            if not it.get("changed"):
                continue
            comp = it.get("component") or ""
            ops_for_comp: list[dict[str, str]] = []
            for od in op_details:
                ck = od.get("component_key") or od.get("component")
                if ck == comp:
                    c = od.get("code")
                    if c:
                        ops_for_comp.append(_operator_dict(str(c)))
            items_out.append(
                {
                    "component": comp,
                    "label": COMPONENT_DISPLAY_NAMES.get(comp, comp),
                    "before": it.get("before_text") or "",
                    "after": it.get("after_text") or "",
                    "formatting_only": bool(it.get("formatting_only")),
                    "operators": ops_for_comp,
                }
            )
    structural_reorder = details.get("structural_reorder") or {}
    if structural_reorder:
        reorder_ops = []
        for od in op_details:
            if od.get("code") == "E18" and od.get("component_key") == "component_order":
                reorder_ops.append(_operator_dict("E18"))
        items_out.append(
            {
                "component": "component_order",
                "label": "Component Order",
                "before": structural_reorder.get("before_text") or "",
                "after": structural_reorder.get("after_text") or "",
                "formatting_only": False,
                "operators": reorder_ops or [_operator_dict("E18")],
            }
        )
    summary = [_operator_dict(str(c)) for c in (dr.get("operators") or [])]
    return {
        "path": row.get("path"),
        "prompt_id": row.get("prompt_id"),
        "operators_summary": summary,
        "components": items_out,
    }


def _validate_prompt_file(root: Path, rel: str) -> Path:
    rel = rel.replace("\\", "/").strip().lstrip("/")
    if ".." in rel or rel.startswith("/"):
        raise HTTPException(status_code=400, detail="Invalid path.")
    pd = (PROMPTS_DIR or "prompts").strip("/")
    if not rel.startswith(f"{pd}/"):
        raise HTTPException(status_code=400, detail=f"Path must be under {pd}/")
    full = (root / rel).resolve()
    if not str(full).startswith(str(root.resolve())):
        raise HTTPException(status_code=400, detail="Path outside repository.")
    if full.suffix.lower() not in (".yaml", ".yml"):
        raise HTTPException(status_code=400, detail="Only .yaml / .yml prompt files.")
    return full


class DecomposeBody(BaseModel):
    """Request body for GPT-4o prompt decomposition."""

    repo: Optional[str] = None
    path: str = Field(..., min_length=1, description="prompts/foo.yaml")


class CommitBody(BaseModel):
    repo: Optional[str] = None
    message: str = Field(..., min_length=1)
    force: bool = False


class CommitSaveBody(BaseModel):
    """Write prompt file then git commit (working tree)."""

    repo: Optional[str] = None
    path: str = Field(..., min_length=1, description="prompts/foo.yaml")
    content: str = Field(..., description="Full YAML text")
    message: str = Field(..., min_length=1)
    force: bool = False
    agreed: Optional[bool] = None


class PromptSaveBody(BaseModel):
    """Write prompt YAML to the working tree without running commit analysis."""

    repo: Optional[str] = None
    path: str = Field(..., min_length=1, description="prompts/foo.yaml")
    content: str = Field(..., description="Full YAML text")


class RollbackBody(BaseModel):
    repo: Optional[str] = None
    file: str = Field(..., min_length=1, description="Repo-relative prompt path, e.g. prompts/x.yaml")
    commit: Optional[str] = None


class ConsistencyBody(BaseModel):
    repo: Optional[str] = None
    file: str = Field(..., min_length=1)


@router.get("/repo")
def ui_repo_status(repo: Optional[str] = None) -> dict[str, Any]:
    path = _repo_path(repo)
    from modules.module2_yaml_parser.loader import find_prompt_files

    init_file = path / ".prompt-version.toml"
    prompts = find_prompt_files(path, PROMPTS_DIR)
    rels = [str(p.relative_to(path)).replace("\\", "/") for p in prompts]
    return {
        "repo": str(path),
        "initialized": init_file.is_file(),
        "prompts_dir": PROMPTS_DIR,
        "prompt_files": rels,
    }


@router.get("/diff")
def ui_diff(
    repo: Optional[str] = None,
    ref: str = "HEAD",
    new_ref: str = "WORKING",
    path: str = Query("", description="Repo-relative prompt path, e.g. prompts/foo.yaml"),
) -> dict[str, Any]:
    """Semantic diff vs ref: components before/after, explicit E-operators (no risk/distance)."""
    root = _repo_path(repo)
    from services.diff_service import diff_service

    only_paths: list[str] | None = None
    rel_path = path.strip().replace("\\", "/")
    if rel_path:
        _validate_prompt_file(root, rel_path)
        only_paths = [rel_path]

    try:
        rows = diff_service.get_diff_with_layers(
            root,
            ref=ref,
            run_layer3=False,
            only_paths=only_paths,
            new_ref=new_ref,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    items = [_enrich_diff_row(r) for r in rows]
    return {"ref": ref, "new_ref": new_ref, "path": rel_path or None, "items": items}


@router.get("/commits")
def ui_commits(
    repo: Optional[str] = None,
    path: Optional[str] = None,
    limit: int = 200,
) -> dict[str, Any]:
    """Commits for UI selectors, with readable labels."""
    root = _repo_path(repo)
    limit = max(1, min(limit, 500))
    args = ["git", "-C", str(root), "log", f"-{limit}", "--pretty=format:%H|%s|%an|%ci"]
    if path:
        args.extend(["--", path.strip().replace("\\", "/")])
    try:
        proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=60)
        if proc.returncode != 0:
            return {"commits": [], "error": (proc.stderr or "").strip()}
        commits: list[dict[str, Any]] = []
        for line in (proc.stdout or "").splitlines():
            parts = line.split("|", 3)
            if len(parts) < 4:
                continue
            sha, subject, author, date = parts
            commits.append(
                {
                    "sha": sha,
                    "short": sha[:7],
                    "message": subject,
                    "author": author,
                    "date": date,
                    "label": f"{sha[:7]} — {subject}",
                }
            )
        return {"commits": commits}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/graph")
def ui_graph(repo: Optional[str] = None) -> dict[str, Any]:
    """Version graph: nodes = prompt versions, edges = operators between commits."""
    path = _repo_path(repo)
    try:
        from modules.module4_version_graph.storage import sync
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    try:
        g = sync(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    nodes: list[dict[str, Any]] = []
    for n in g.nodes:
        pid = (n.prompt_id or "").strip() or "(prompt)"
        sub = (n.commit_sha or "")[:7]
        nodes.append(
            {
                "id": n.commit_sha,
                "label": f"{pid[:32]}\n{sub}",
                "prompt_id": n.prompt_id or "",
                "sha_short": sub,
            }
        )
    edges: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for e in g.edges:
        op = (e.operator or "").strip()
        od = _operator_dict(op) if op else None
        label = f"{od['code']} — {od['name']}" if od and op else ""
        key = (e.parent_sha, e.child_sha)
        if key not in seen:
            seen.add(key)
            edges.append(
                {
                    "from": e.parent_sha,
                    "to": e.child_sha,
                    "operator": op,
                    "operator_label": label,
                }
            )
    if not edges:
        for n in g.nodes:
            for p in n.parent_shas:
                key = (p, n.commit_sha)
                if key not in seen:
                    seen.add(key)
                    edges.append({"from": p, "to": n.commit_sha, "operator": "", "operator_label": ""})
    return {"nodes": nodes, "edges": edges}


def _git_prompt_commits(root: Path, limit: int) -> dict[str, dict[str, Any]]:
    """Git metadata for commits touching prompts/, newest first. No semantic recomputation."""
    args = [
        "git",
        "-C",
        str(root),
        "log",
        f"-{limit}",
        "--pretty=format:%H|%P|%s|%an|%ci",
        "--",
        f"{(PROMPTS_DIR or 'prompts').strip('/')}/",
    ]
    proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=60)
    rows: dict[str, dict[str, Any]] = {}
    if proc.returncode != 0:
        return rows
    for idx, line in enumerate((proc.stdout or "").splitlines()):
        parts = line.split("|", 4)
        if len(parts) < 5:
            continue
        sha, parents, subject, author, date = parts
        rows[sha] = {
            "commit": sha,
            "short": sha[:7],
            "parents": [p for p in parents.split() if p],
            "message": subject,
            "author": author,
            "date": date,
            "order": idx,
        }
    return rows


def _prompt_paths_for_commit(root: Path, sha: str) -> list[str]:
    """Prompt paths touched by one commit; used for missing-note rows."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", "--pretty=format:", "--name-only", sha, "--", f"{(PROMPTS_DIR or 'prompts').strip('/')}/"],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        if proc.returncode != 0:
            return []
        return sorted({p.strip().replace("\\", "/") for p in (proc.stdout or "").splitlines() if p.strip()})
    except Exception:
        return []


def _extract_changed_components(details: Any) -> list[str]:
    if not isinstance(details, dict):
        return []
    cc = details.get("component_changes") if isinstance(details.get("component_changes"), dict) else {}
    names = cc.get("changed_component_names") if isinstance(cc, dict) else []
    if isinstance(names, list):
        return [str(x) for x in names if str(x)]
    return []


def _history_label_color(label: str, has_note: bool) -> str:
    if not has_note:
        return "#8c959f"
    lab = (label or "").lower()
    if lab == "major":
        return "#d1242f"
    if lab == "minor":
        return "#bf8700"
    if lab == "patch":
        return "#1f883d"
    return "#8c959f"


def _history_item_from_note(
    sha: str,
    git_info: dict[str, Any],
    meta: dict[str, Any],
    diff_entry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    entry = diff_entry if isinstance(diff_entry, dict) else meta
    versioning = entry.get("versioning") if isinstance(entry.get("versioning"), dict) else {}
    analysis = entry.get("analysis") if isinstance(entry.get("analysis"), dict) else {}
    if not analysis and isinstance(meta.get("analysis"), dict):
        analysis = meta["analysis"]
    sem = entry.get("semantic_diff") if isinstance(entry.get("semantic_diff"), dict) else {}
    if not sem and isinstance(meta.get("semantic_diff"), dict):
        sem = meta["semantic_diff"]
    ops = analysis.get("operators") or versioning.get("operators") or sem.get("operators") or []
    if isinstance(ops, str):
        ops = [ops] if ops else []
    operators = [str(o) for o in ops if str(o)]
    label = str(
        entry.get("label")
        or meta.get("label")
        or analysis.get("label")
        or versioning.get("label")
        or ""
    ).lower()
    path = str(entry.get("path") or meta.get("path") or "").replace("\\", "/")
    prompt_id = str(entry.get("prompt_id") or meta.get("prompt_id") or "")
    violations = analysis.get("violations") or versioning.get("violations") or []
    if not isinstance(violations, list):
        violations = []
    reasoning = str(
        analysis.get("reasoning")
        or versioning.get("diagnostic")
        or versioning.get("delta_reasoning")
        or ""
    )
    details = entry.get("details") if isinstance(entry.get("details"), dict) else {}
    return {
        "node_id": f"{sha}::{path or prompt_id or 'prompt'}",
        "commit": sha,
        "short": sha[:7],
        "parents": git_info.get("parents") or meta.get("parent_shas") or [],
        "date": git_info.get("date") or meta.get("timestamp") or "",
        "author": git_info.get("author") or meta.get("author") or "",
        "message": git_info.get("message") or meta.get("message") or "",
        "order": git_info.get("order", 10**9),
        "prompt_id": prompt_id,
        "path": path,
        "label": label,
        "operators": operators,
        "operator_names": [_operator_dict(code).get("name", code) for code in operators],
        "operator_details": [_operator_dict(code) for code in operators],
        "reasoning": reasoning,
        "violations": violations,
        "changed_components": _extract_changed_components(details),
        "source_blob_sha": str(entry.get("source_blob_sha") or meta.get("source_blob_sha") or ""),
        "has_note": True,
        "color": _history_label_color(label, True),
    }


def _history_item_missing_note(sha: str, git_info: dict[str, Any], path: str = "") -> dict[str, Any]:
    return {
        "node_id": f"{sha}::{path or 'unknown'}",
        "commit": sha,
        "short": sha[:7],
        "parents": git_info.get("parents") or [],
        "date": git_info.get("date") or "",
        "author": git_info.get("author") or "",
        "message": git_info.get("message") or "",
        "order": git_info.get("order", 10**9),
        "prompt_id": "",
        "path": path,
        "label": "unknown",
        "operators": [],
        "operator_names": [],
        "operator_details": [],
        "reasoning": "",
        "violations": [],
        "changed_components": [],
        "source_blob_sha": "",
        "has_note": False,
        "color": _history_label_color("", False),
    }


@router.get("/history")
def ui_history(
    repo: Optional[str] = None,
    limit: int = 300,
    prompt_id: Optional[str] = None,
    path: Optional[str] = None,
    label: Optional[str] = None,
    operator: Optional[str] = None,
    search: Optional[str] = None,
) -> dict[str, Any]:
    """Clean PromptVer history JSON from Git metadata + Git Notes only."""
    root = _repo_path(repo)
    limit = max(1, min(limit, 1000))
    from modules.module4_version_graph.storage import list_all

    git_by_sha = _git_prompt_commits(root, limit)
    meta_by_sha = {m.get("commit_sha"): m for m in list_all(root) if m.get("commit_sha")}
    all_shas = set(git_by_sha) | set(meta_by_sha)
    items: list[dict[str, Any]] = []
    for sha in all_shas:
        git_info = git_by_sha.get(sha, {})
        meta = meta_by_sha.get(sha)
        if isinstance(meta, dict):
            diffs = meta.get("diffs")
            if isinstance(diffs, list) and diffs:
                for d in diffs:
                    if isinstance(d, dict):
                        items.append(_history_item_from_note(sha, git_info, meta, d))
            else:
                items.append(_history_item_from_note(sha, git_info, meta, None))
        else:
            paths = _prompt_paths_for_commit(root, sha)
            if paths:
                items.extend(_history_item_missing_note(sha, git_info, p) for p in paths)
            else:
                items.append(_history_item_missing_note(sha, git_info))

    def _matches(item: dict[str, Any]) -> bool:
        if prompt_id and item.get("prompt_id") != prompt_id:
            return False
        if path and item.get("path") != path:
            return False
        if label and str(item.get("label") or "").lower() != label.lower():
            return False
        if operator and operator not in (item.get("operators") or []):
            return False
        if search:
            q = search.lower()
            hay = " ".join([item.get("commit", ""), item.get("short", ""), item.get("message", "")]).lower()
            if q not in hay:
                return False
        return True

    items = [item for item in items if _matches(item)]
    items.sort(key=lambda x: (x.get("order", 10**9), -(len(x.get("date") or "")), x.get("commit") or ""))
    path_options = sorted({i.get("path") for i in items if i.get("path")})
    prompt_options = sorted({i.get("prompt_id") for i in items if i.get("prompt_id")})
    operator_options = [f"E{i}" for i in range(1, 21)]
    labels_summary = {"patch": 0, "minor": 0, "major": 0, "unknown": 0}
    for item in items:
        lab = str(item.get("label") or "unknown").lower()
        labels_summary[lab if lab in labels_summary else "unknown"] += 1
    summary = {
        "total": len(items),
        "prompt_count": len(prompt_options),
        "labels": labels_summary,
    }
    nodes = [
        {
            **item,
            "id": item.get("node_id") or item["commit"],
            "title": "\n".join(
                [
                    item.get("prompt_id") or item.get("path") or "(prompt)",
                    item.get("short") or "",
                    " · ".join(
                        [
                            str(item.get("label") or "unknown").upper(),
                            ",".join((item.get("operators") or [])[:3]) or "—",
                        ]
                    ),
                ]
            ),
            "label": "\n".join(
                [
                    item.get("prompt_id") or item.get("path") or "(prompt)",
                    item.get("short") or "",
                    " · ".join(
                        [
                            str(item.get("label") or "unknown").upper(),
                            ",".join((item.get("operators") or [])[:3]) or "—",
                        ]
                    ),
                ]
            ),
        }
        for item in reversed(items)
    ]
    edges: list[dict[str, Any]] = []
    node_ids = {n["id"] for n in nodes}
    for item in nodes:
        for parent in item.get("parents") or []:
            parent_id = f"{parent}::{item.get('path') or item.get('prompt_id') or 'prompt'}"
            if parent_id not in node_ids and parent in node_ids:
                parent_id = parent
            if parent_id in node_ids:
                edge_label = " · ".join(
                    [
                        str(item.get("label") or "unknown").upper(),
                        ",".join((item.get("operators") or [])[:3]) or "—",
                    ]
                )
                target = item.get("node_id") or item["commit"]
                edges.append(
                    {
                        "from": parent_id,
                        "to": target,
                        "source": parent_id,
                        "target": target,
                        "kind": "parent",
                        "label": edge_label,
                        "title": edge_label,
                    }
                )
    return {
        "ok": True,
        "summary": summary,
        "items": items,
        "nodes": nodes,
        "edges": edges,
        "graph": {
            "nodes": nodes,
            "edges": edges,
        },
        "filters": {
            "prompt_ids": prompt_options,
            "paths": path_options,
            "labels": ["patch", "minor", "major", "unknown"],
            "operators": operator_options,
        },
        "has_notes": any(i.get("has_note") for i in items),
    }


def _load_decompose_system_prompt() -> str:
    """Load the decomposition system prompt from config/decompose_system_prompt.txt."""
    here = Path(__file__).resolve()
    config_file = here.parent.parent.parent.parent / "config" / "decompose_system_prompt.txt"
    if not config_file.is_file():
        raise HTTPException(
            status_code=500,
            detail="Decompose system prompt not found at config/decompose_system_prompt.txt",
        )
    return config_file.read_text(encoding="utf-8").strip()


def _extract_prompt_text_from_yaml(raw: str) -> str:
    """Reconstruct raw prompt text from structured YAML for the decomposer."""
    import yaml as pyyaml

    try:
        data = pyyaml.safe_load(raw)
    except Exception:
        return raw.strip()
    if not isinstance(data, dict):
        return raw.strip()
    parts: list[str] = []
    for key in ("system", "instruction", "context", "constraints", "examples", "output_schema"):
        val = data.get(key)
        if val is None:
            continue
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
        elif isinstance(val, (dict, list)):
            parts.append(pyyaml.safe_dump(val, default_flow_style=False, allow_unicode=True).strip())
    return "\n\n".join(parts) if parts else raw.strip()


def _load_dotenv_once() -> None:
    """Load prompt-versioning-tool/.env so Azure keys are available without manual export."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
    if env_path.is_file():
        load_dotenv(env_path, override=False)


@router.post("/decompose")
def ui_decompose_prompt(body: DecomposeBody) -> dict[str, Any]:
    """Decompose a prompt file into R/D/C_tx/E/O/C/H/M/T using GPT-4o (in-memory only)."""
    import json as _json

    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    if not full.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    raw_content = full.read_text(encoding="utf-8")
    prompt_text = _extract_prompt_text_from_yaml(raw_content)
    if not prompt_text.strip():
        raise HTTPException(status_code=400, detail="Prompt file is empty — nothing to decompose.")

    system_prompt = _load_decompose_system_prompt()

    _load_dotenv_once()

    try:
        from openai import AzureOpenAI
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="OpenAI SDK not installed. Run: pip install openai",
        ) from exc

    api_key = (os.environ.get("AZURE_OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise HTTPException(status_code=500, detail="AZURE_OPENAI_API_KEY not set in environment.")

    endpoint = (os.environ.get("AZURE_OPENAI_ENDPOINT") or "").strip().rstrip("/")
    api_version = os.environ.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview"
    deployment = (os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip()
    if not endpoint or not deployment:
        raise HTTPException(
            status_code=500,
            detail="Set AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT.",
        )

    client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version)

    try:
        response = client.chat.completions.create(
            model=deployment,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt_text[:12000]},
            ],
            temperature=0.1,
        )
        content = (response.choices[0].message.content or "").strip()
        if content.startswith("```"):
            lines = content.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        parsed = _json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("Model output is not a JSON object")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Decomposition failed: {exc}") from exc

    return {
        "ok": True,
        "components": parsed,
    }


def _prompt_components_from_file(full: Path) -> dict[str, Any]:
    """Split prompt YAML into labeled components for the web UI (structured preview)."""
    import yaml as pyyaml

    from modules.module2_yaml_parser.lenient_prompt_loader import parse_prompt_file_best_effort

    try:
        doc, used_lenient, lenient_msg = parse_prompt_file_best_effort(full)
    except Exception as e:
        return {
            "components": {},
            "component_labels": COMPONENT_DISPLAY_NAMES,
            "parse_error": str(e),
        }
    out: dict[str, str] = {}
    pairs: list[tuple[str, Any]] = [
        ("system", doc.system),
        ("instruction", doc.instruction),
        ("context", doc.context),
        ("constraints", doc.constraints),
        ("examples", doc.examples),
        ("output_schema", doc.output_schema),
        ("hyperparameters", doc.hyperparameters),
        ("model_snapshot", doc.model_snapshot),
        ("context_schema", doc.context_schema),
        ("test_set", doc.test_set),
    ]
    for key, val in pairs:
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        if isinstance(val, (dict, list)):
            out[key] = pyyaml.safe_dump(val, default_flow_style=False, allow_unicode=True).strip()
        else:
            out[key] = str(val)
    result: dict[str, Any] = {"components": out, "component_labels": COMPONENT_DISPLAY_NAMES}
    if used_lenient and lenient_msg:
        result["parse_warning"] = lenient_msg
    return result


@router.get("/prompt")
def ui_get_prompt(
    repo: Optional[str] = None,
    path: str = "",
    include_components: bool = Query(False, description="Include parsed components map for structured preview"),
) -> dict[str, Any]:
    """Read current working-tree prompt YAML for the editor."""
    root = _repo_path(repo)
    if not path.strip():
        raise HTTPException(status_code=400, detail="Query param path= required (e.g. prompts/chat.yaml)")
    full = _validate_prompt_file(root, path)
    if not full.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    text = full.read_text(encoding="utf-8")
    out: dict[str, Any] = {"path": path.replace("\\", "/"), "content": text}
    # Git Notes decomposition is PromptVer metadata/cache only. The UI may show it
    # for inspection, but the runtime app and raw prompt editor keep using the file.
    try:
        from services.decomposition_cache import get_blob_sha, get_cached_decomposition

        rel_path = path.replace("\\", "/")
        working_blob = get_blob_sha(root, rel_path, "WORKING")
        head_blob = get_blob_sha(root, rel_path, "HEAD")
        cached_decomposition = get_cached_decomposition(root, rel_path, "HEAD")
        if cached_decomposition is not None and working_blob and working_blob == head_blob:
            out["cached_decomposition"] = cached_decomposition
            out["cached_decomposition_source_blob_sha"] = head_blob
            out["cached_decomposition_source_mode"] = "raw"
        elif cached_decomposition is not None:
            out["cached_decomposition_stale"] = True
    except Exception:
        pass
    if include_components:
        extra = _prompt_components_from_file(full)
        out["components"] = extra.get("components") or {}
        out["component_labels"] = extra.get("component_labels") or COMPONENT_DISPLAY_NAMES
        if extra.get("parse_error"):
            out["parse_error"] = extra["parse_error"]
        if extra.get("parse_warning"):
            out["parse_warning"] = extra["parse_warning"]
    return out


@router.post("/prompt-save")
def ui_prompt_save(body: PromptSaveBody) -> dict[str, Any]:
    """Save the edited prompt to the working tree without committing."""
    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(body.content, encoding="utf-8")
    rel = body.path.replace("\\", "/")
    return {"ok": True, "path": rel}


@router.post("/commit")
def ui_commit(body: CommitBody) -> dict[str, Any]:
    """Commit staged prompt changes only (no file body)."""
    path = _repo_path(body.repo)
    from services.commit_service import commit_service

    out = commit_service(path, body.message.strip(), allow_high_risk=body.force)
    if not out.sha:
        raise HTTPException(status_code=409, detail=_commit_error_payload(out))
    return {
        "ok": True,
        "sha": out.sha,
        "short": out.sha[:7],
        "version_summary": out.version_summary,
        "label": out.label,
        "label_breakdown": _json_safe(out.label_breakdown),
    }


@router.post("/commit-preview")
def ui_commit_preview(body: CommitSaveBody) -> dict[str, Any]:
    """Save YAML to disk and run the assessment pipeline, but do NOT create a commit.

    Returns the analysis so the UI can ask the developer to agree before committing.
    """
    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(body.content, encoding="utf-8")
    from services.commit_service import commit_service

    committed_path = body.path.replace("\\", "/")
    out = commit_service(
        root,
        body.message.strip(),
        allow_high_risk=body.force,
        specific_paths=[committed_path],
        dry_run=True,
    )
    if out.blocked_by:
        raise HTTPException(status_code=409, detail=_commit_error_payload(out))

    preview_files = (out.preview_data or {}).get("files", [])
    for pf in preview_files:
        op_codes = [str(x) for x in (pf.get("operators") or [])]
        pf["operator_details"] = [_operator_dict(c) for c in op_codes]

    return {
        "ok": True,
        "is_preview": True,
        "path": committed_path,
        "label": out.label,
        "version_summary": out.version_summary,
        "label_breakdown": _json_safe(out.label_breakdown),
        "files": preview_files,
        "has_policy_block": (out.preview_data or {}).get("has_policy_block", False),
        "edit_preview": (out.preview_data or {}).get("edit_preview", []),
        "violations": (out.preview_data or {}).get("violations", []),
    }


@router.post("/commit-save")
def ui_commit_save(body: CommitSaveBody) -> dict[str, Any]:
    """Save YAML to working tree, then run the same commit workflow as the CLI."""
    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(body.content, encoding="utf-8")
    from services.commit_service import commit_service

    committed_path = body.path.replace("\\", "/")
    out = commit_service(
        root,
        body.message.strip(),
        allow_high_risk=body.force,
        specific_paths=[committed_path],
    )
    if not out.sha:
        raise HTTPException(status_code=409, detail=_commit_error_payload(out))
    import logging
    if body.agreed is not None:
        logging.getLogger("pvt.ui").info(
            "[developer_agreement] path=%r agreed=%s sha=%s",
            body.path, body.agreed, out.sha[:7],
        )
    return {
        "ok": True,
        "sha": out.sha,
        "short": out.sha[:7],
        "path": body.path.replace("\\", "/"),
        "version_summary": out.version_summary,
        "label": out.label,
        "label_breakdown": _json_safe(out.label_breakdown),
        "agreed": body.agreed,
    }


@router.post("/rollback")
def ui_rollback(body: RollbackBody) -> dict[str, Any]:
    path = _repo_path(body.repo)
    from modules.module1_git_interface.rollback import RollbackError, rollback_prompt_to_commit

    try:
        result = rollback_prompt_to_commit(
            path,
            body.file.strip(),
            commit=body.commit.strip() if body.commit else None,
            dry_run=False,
        )
    except RollbackError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {
        "ok": True,
        "relative_path": result.relative_path,
        "ref_used": result.ref_used,
        "commit_sha": result.commit_sha,
        "message": result.commit_message,
        "bytes_written": result.bytes_written,
    }


@router.get("/git-log")
def ui_git_log(
    repo: Optional[str] = None,
    path: Optional[str] = None,
    limit: int = 40,
) -> dict[str, Any]:
    root = _repo_path(repo)
    limit = max(1, min(limit, 200))
    try:
        args = ["git", "-C", str(root), "log", f"-{limit}", "--pretty=format:%H|%s|%an|%ci"]
        if path:
            args.append("--")
            args.append(path)
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if proc.returncode != 0:
            return {"commits": [], "error": (proc.stderr or proc.stdout or "git log failed").strip()}
        commits = []
        for line in (proc.stdout or "").splitlines():
            parts = line.split("|", 3)
            if len(parts) >= 4:
                commits.append(
                    {
                        "sha": parts[0],
                        "subject": parts[1],
                        "author": parts[2],
                        "date": parts[3],
                    }
                )
        return {"commits": commits}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/commit-history")
def ui_commit_history(
    repo: Optional[str] = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Full commit history with versioning metadata (labels, operators, versions)."""
    root = _repo_path(repo)
    limit = max(1, min(limit, 500))
    from modules.module4_version_graph.storage import list_all

    all_meta = list_all(root)

    args = ["git", "-C", str(root), "log", f"-{limit}", "--pretty=format:%H|%s|%an|%ci", "--", "prompts/"]
    try:
        proc = subprocess.run(args, capture_output=True, text=True, check=False, timeout=60)
    except Exception:
        proc = None
    git_by_sha: dict[str, dict[str, str]] = {}
    if proc and proc.returncode == 0:
        for line in (proc.stdout or "").splitlines():
            parts = line.split("|", 3)
            if len(parts) >= 4:
                git_by_sha[parts[0]] = {"subject": parts[1], "author": parts[2], "date": parts[3]}

    meta_by_sha: dict[str, dict[str, Any]] = {}
    for m in all_meta:
        sha = m.get("commit_sha")
        if sha:
            meta_by_sha[sha] = m

    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for sha, info in git_by_sha.items():
        seen.add(sha)
        meta = meta_by_sha.get(sha, {})
        rows.append(_commit_history_row(sha, info, meta))

    for sha, meta in meta_by_sha.items():
        if sha not in seen:
            rows.append(_commit_history_row(sha, {}, meta))

    rows.sort(key=lambda r: r.get("date", ""), reverse=True)

    prompt_files: list[str] = []
    try:
        from modules.module2_yaml_parser.loader import find_prompt_files

        for p in find_prompt_files(root):
            prompt_files.append(str(p.relative_to(root)).replace("\\", "/"))
        prompt_files.sort()
    except Exception:
        prompt_files = []

    return {"commits": rows[:limit], "prompt_files": prompt_files}


def _commit_history_row(sha: str, git_info: dict[str, str], meta: dict[str, Any]) -> dict[str, Any]:
    versioning = {}
    diffs = meta.get("diffs")
    paths_unique: list[str] = []
    if isinstance(diffs, list):
        seen_paths: set[str] = set()
        for d in diffs:
            if not isinstance(d, dict):
                continue
            raw = d.get("path")
            if not raw:
                continue
            p = str(raw).replace("\\", "/")
            if p not in seen_paths:
                seen_paths.add(p)
                paths_unique.append(p)
    prompt_file = paths_unique[0] if paths_unique else ""
    if isinstance(diffs, list) and diffs:
        versioning = diffs[0].get("versioning") or {}
    analysis = meta.get("analysis") if isinstance(meta.get("analysis"), dict) else {}
    sem = meta.get("semantic_diff") or {}
    ops = analysis.get("operators") or (sem.get("operators", []) if isinstance(sem, dict) else [])
    if isinstance(ops, str):
        ops = [ops] if ops else []

    op_details = []
    for code in ops:
        od = _operator_dict(str(code))
        if od:
            op_details.append(od)

    label = (meta.get("label") or analysis.get("label") or versioning.get("label") or "").upper()
    v_before = versioning.get("prompt_version_before", "")
    v_after = versioning.get("prompt_version_after", meta.get("prompt_version", ""))
    prompt_id = meta.get("prompt_id", "")

    scores = versioning.get("scores") or {}
    lb = versioning.get("label_breakdown") or {}

    consistency_violations: list[dict[str, Any]] = []
    if isinstance(diffs, list):
        for d in diffs:
            if not isinstance(d, dict):
                continue
            rel_path = str(d.get("path") or "").replace("\\", "/")
            vers = d.get("versioning") if isinstance(d.get("versioning"), dict) else {}
            for v in vers.get("violations") or []:
                if not isinstance(v, dict):
                    continue
                consistency_violations.append(
                    {
                        "check_id": str(v.get("check_id") or ""),
                        "severity": str(v.get("severity") or ""),
                        "message": str(v.get("message") or ""),
                        "xi_floor": v.get("xi_floor"),
                        "path": rel_path,
                    }
                )

    return {
        "sha": sha,
        "sha_short": sha[:7],
        "subject": git_info.get("subject") or meta.get("message", ""),
        "author": git_info.get("author") or meta.get("author", ""),
        "date": git_info.get("date") or meta.get("timestamp", ""),
        "prompt_id": prompt_id,
        "prompt_file": prompt_file,
        "paths": paths_unique,
        "label": label,
        "version_before": v_before,
        "version_after": v_after,
        "operators": ops,
        "operator_details": op_details,
        "scores": {
            "eta": scores.get("eta", ""),
            "mu": scores.get("mu", ""),
            "xi": scores.get("xi", ""),
            "delta": scores.get("delta", ""),
        },
        "score_labels": {
            "eta": lb.get("eta", ""),
            "mu": lb.get("mu", ""),
            "xi": lb.get("xi", ""),
            "delta": lb.get("delta", ""),
        },
        "diagnostic": analysis.get("reasoning") or versioning.get("diagnostic", ""),
        "decomposition_summary": {
            "source_blob_sha": meta.get("source_blob_sha", ""),
            "source_mode": meta.get("source_mode", ""),
        },
        "delta_dimension": versioning.get("delta_dimension", ""),
        "delta_reasoning": versioning.get("delta_reasoning", ""),
        "consistency_violations": consistency_violations,
        "violation_count": len(consistency_violations),
    }


@router.get("/merge/branches")
def ui_merge_branches(repo: Optional[str] = None) -> dict[str, Any]:
    """List Git branches and prompt files for the merge page."""
    root = _repo_path(repo)
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "branch", "--format=%(refname:short)"],
            capture_output=True, text=True, check=False, timeout=30,
        )
        branches = [b.strip() for b in (proc.stdout or "").splitlines() if b.strip()]
    except Exception:
        branches = []
    from modules.module2_yaml_parser.loader import find_prompt_files
    prompts = find_prompt_files(root, PROMPTS_DIR)
    rels = [str(p.relative_to(root)).replace("\\", "/") for p in prompts]
    return {"branches": branches, "prompt_files": rels}


class MergeBaseBody(BaseModel):
    repo: Optional[str] = None
    branch_a: str = Field(..., min_length=1)
    branch_b: str = Field(..., min_length=1)


@router.post("/merge/merge-base")
def ui_merge_base(body: MergeBaseBody) -> dict[str, Any]:
    """Find the common ancestor (merge-base) of two branches."""
    root = _repo_path(body.repo)
    ref_a = body.branch_a.strip()
    ref_b = body.branch_b.strip()
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "merge-base", ref_a, ref_b],
            capture_output=True, text=True, check=False, timeout=30,
        )
        if proc.returncode != 0:
            return {"found": False, "error": f"No common ancestor between {ref_a} and {ref_b}.", "sha": None, "label": None}
        sha = (proc.stdout or "").strip()
        if not sha:
            return {"found": False, "error": "No common ancestor found.", "sha": None, "label": None}
        label_proc = subprocess.run(
            ["git", "-C", str(root), "log", "-1", "--format=%s", sha],
            capture_output=True, text=True, check=False, timeout=10,
        )
        subject = (label_proc.stdout or "").strip() if label_proc.returncode == 0 else ""
        branch_proc = subprocess.run(
            ["git", "-C", str(root), "branch", "--contains", sha, "--format=%(refname:short)"],
            capture_output=True, text=True, check=False, timeout=10,
        )
        branches = [b.strip() for b in (branch_proc.stdout or "").splitlines() if b.strip()]
        pd = (PROMPTS_DIR or "prompts").strip("/")
        changed_a = _git_changed_files(root, sha, ref_a, pd)
        changed_b = _git_changed_files(root, sha, ref_b, pd)
        all_changed = sorted(set(changed_a + changed_b))
        return {
            "found": True,
            "sha": sha,
            "sha_short": sha[:7],
            "subject": subject,
            "branches_containing": branches,
            "label": f"{sha[:7]} — {subject}" if subject else sha[:7],
            "changed_files_a": changed_a,
            "changed_files_b": changed_b,
            "changed_prompt_files": all_changed,
        }
    except Exception as e:
        return {"found": False, "error": str(e), "sha": None, "label": None}


def _git_changed_files(root: Path, base_sha: str, branch: str, prompts_prefix: str) -> list[str]:
    """Return prompt files changed between base_sha and branch."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "diff", "--name-only", f"{base_sha}..{branch}"],
            capture_output=True, text=True, check=False, timeout=15,
        )
        if proc.returncode != 0:
            return []
        return [
            f.strip() for f in (proc.stdout or "").splitlines()
            if f.strip().startswith(f"{prompts_prefix}/") and f.strip().endswith((".yaml", ".yml"))
        ]
    except Exception:
        return []


def _git_path_exists(root: Path, ref: str, rel: str) -> bool:
    """Return whether rel exists at ref without invoking a shell."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "cat-file", "-e", f"{ref}:{rel}"],
            capture_output=True, text=True, check=False, timeout=15,
        )
        return proc.returncode == 0
    except Exception:
        return False


class MergePromptBody(BaseModel):
    repo: Optional[str] = None
    branch: str = Field(..., min_length=1)
    path: str = Field(..., min_length=1)


class MergeFileStatusBody(BaseModel):
    repo: Optional[str] = None
    base: str = Field(..., min_length=1)
    branch_a: str = Field(..., min_length=1)
    branch_b: str = Field(..., min_length=1)
    path: str = Field(..., min_length=1)


@router.post("/merge/file-status")
def ui_merge_file_status(body: MergeFileStatusBody) -> dict[str, Any]:
    """Tell the merge UI whether the selected prompt exists at base/A/B."""
    root = _repo_path(body.repo)
    rel = body.path.strip().replace("\\", "/")
    _validate_prompt_file(root, rel)
    base = body.base.strip()
    branch_a = body.branch_a.strip()
    branch_b = body.branch_b.strip()
    return {
        "path": rel,
        "base": base,
        "branch_a": branch_a,
        "branch_b": branch_b,
        "exists_base": _git_path_exists(root, base, rel),
        "exists_a": _git_path_exists(root, branch_a, rel),
        "exists_b": _git_path_exists(root, branch_b, rel),
    }


@router.post("/merge/prompt")
def ui_merge_prompt(body: MergePromptBody) -> dict[str, Any]:
    """Read a prompt file from a specific Git branch and return it as R/D/C/E/O components."""
    root = _repo_path(body.repo)
    import yaml as pyyaml

    ref = body.branch.strip()
    rel = body.path.strip().replace("\\", "/")
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "show", f"{ref}:{rel}"],
            capture_output=True, text=True, check=False, timeout=30,
        )
        if proc.returncode != 0:
            raise HTTPException(
                status_code=404,
                detail=f"Cannot read {rel} from branch {ref}: {(proc.stderr or '').strip()}"
            )
        raw = proc.stdout or ""
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    try:
        data = pyyaml.safe_load(raw) or {}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"YAML parse error: {e}") from e

    return {
        "branch": ref,
        "path": rel,
        "raw": raw,
        "prompt": _yaml_to_merge_prompt(data),
    }


def _yaml_to_merge_prompt(data: dict[str, Any]) -> dict[str, Any]:
    """Convert parsed YAML dict to the R/D/C/E/O model used by the merge page."""
    role = data.get("system") or data.get("role") or None
    directive = data.get("instruction") or data.get("directive") or ""
    raw_constraints = data.get("constraints") or ""
    raw_examples = data.get("examples") or ""
    raw_schema = data.get("output_schema") or None

    constraints: list[str] = []
    if isinstance(raw_constraints, list):
        constraints = [str(c) for c in raw_constraints if c]
    elif isinstance(raw_constraints, str):
        for line in raw_constraints.splitlines():
            stripped = line.strip().lstrip("-").strip()
            if stripped:
                constraints.append(stripped)

    examples: list[dict[str, str]] = []
    if isinstance(raw_examples, list):
        for ex in raw_examples:
            if isinstance(ex, dict):
                examples.append({
                    "input": str(ex.get("input") or ex.get("Input") or ""),
                    "output": str(ex.get("output") or ex.get("Output") or ""),
                })
    elif isinstance(raw_examples, str):
        current_input, current_output = "", ""
        for line in raw_examples.splitlines():
            s = line.strip()
            lower = s.lower()
            if lower.startswith("input:"):
                if current_input or current_output:
                    examples.append({"input": current_input.strip(), "output": current_output.strip()})
                current_input = s[s.index(":") + 1:].strip().strip('"').strip("'")
                current_output = ""
            elif lower.startswith("output:"):
                current_output = s[s.index(":") + 1:].strip().strip('"').strip("'")
            elif current_output is not None and current_output != "":
                current_output += " " + s.strip().strip('"').strip("'")
            elif current_input is not None and current_input != "":
                current_input += " " + s.strip().strip('"').strip("'")
        if current_input or current_output:
            examples.append({"input": current_input.strip(), "output": current_output.strip()})

    schema_str = None
    if isinstance(raw_schema, dict):
        import json
        schema_str = json.dumps(raw_schema)
    elif isinstance(raw_schema, str):
        schema_str = raw_schema
    elif raw_schema is not None:
        schema_str = str(raw_schema)

    return {
        "role": role,
        "directive": directive,
        "constraints": constraints,
        "examples": examples,
        "outputSchema": schema_str,
    }


class MergeResolveBody(BaseModel):
    repo: Optional[str] = None
    path: str = Field(..., min_length=1)
    prompt: dict = Field(..., description="Merged prompt {role, directive, constraints, examples, outputSchema}")
    message: str = Field(..., min_length=1)
    force: bool = False
    preview_only: bool = False
    branch: Optional[str] = None


def _merge_prompt_to_yaml(prompt: dict[str, Any]) -> str:
    """Convert the R/D/C/E/O model back to YAML text."""
    import yaml as pyyaml

    doc: dict[str, Any] = {}
    role = prompt.get("role")
    if role:
        doc["system"] = role
    directive = prompt.get("directive") or ""
    if directive:
        doc["instruction"] = directive
    constraints = prompt.get("constraints") or []
    if constraints:
        doc["constraints"] = list(constraints)
    examples = prompt.get("examples") or []
    if examples:
        doc["examples"] = [
            {"input": ex.get("input", ""), "output": ex.get("output", "")}
            for ex in examples
        ]
    schema = prompt.get("outputSchema")
    if schema is not None:
        try:
            import json
            doc["output_schema"] = json.loads(schema)
        except (json.JSONDecodeError, TypeError):
            doc["output_schema"] = schema
    return pyyaml.dump(doc, allow_unicode=True, default_flow_style=False, sort_keys=False)


@router.post("/merge/resolve-preview")
def ui_merge_resolve_preview(body: MergeResolveBody) -> dict[str, Any]:
    """Write resolved merge prompt to disk and run full validation (dry-run)."""
    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    yaml_content = _merge_prompt_to_yaml(body.prompt)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(yaml_content, encoding="utf-8")
    from services.commit_service import commit_service

    committed_path = body.path.replace("\\", "/")
    out = commit_service(
        root,
        body.message.strip(),
        allow_high_risk=body.force,
        specific_paths=[committed_path],
        dry_run=True,
    )
    if out.blocked_by:
        raise HTTPException(status_code=409, detail=_commit_error_payload(out))
    preview_files = (out.preview_data or {}).get("files", [])
    for pf in preview_files:
        op_codes = [str(x) for x in (pf.get("operators") or [])]
        pf["operator_details"] = [_operator_dict(c) for c in op_codes]
    return {
        "ok": True,
        "is_preview": True,
        "path": committed_path,
        "yaml_content": yaml_content,
        "label": out.label,
        "version_summary": out.version_summary,
        "label_breakdown": _json_safe(out.label_breakdown),
        "files": preview_files,
        "has_policy_block": (out.preview_data or {}).get("has_policy_block", False),
        "edit_preview": (out.preview_data or {}).get("edit_preview", []),
        "violations": (out.preview_data or {}).get("violations", []),
    }


@router.post("/merge/resolve-commit")
def ui_merge_resolve_commit(body: MergeResolveBody) -> dict[str, Any]:
    """Write resolved merge prompt and commit with full validation checks."""
    root = _repo_path(body.repo)
    full = _validate_prompt_file(root, body.path)
    yaml_content = _merge_prompt_to_yaml(body.prompt)
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(yaml_content, encoding="utf-8")
    from services.commit_service import commit_service

    committed_path = body.path.replace("\\", "/")
    out = commit_service(
        root,
        body.message.strip(),
        allow_high_risk=body.force,
        specific_paths=[committed_path],
    )
    if not out.sha:
        raise HTTPException(status_code=409, detail=_commit_error_payload(out))
    return {
        "ok": True,
        "sha": out.sha,
        "short": out.sha[:7],
        "path": committed_path,
        "version_summary": out.version_summary,
        "label": out.label,
        "label_breakdown": _json_safe(out.label_breakdown),
    }


@router.post("/consistency")
def ui_consistency(body: ConsistencyBody) -> dict[str, Any]:
    root = _repo_path(body.repo)
    from modules.module2_yaml_parser.parser import parse_prompt_file
    from modules.module3_semantic_engine.consistency import run_consistency_checks

    rel = body.file.strip().replace("\\", "/")
    full = (root / rel).resolve()
    try:
        full.relative_to(root.resolve())
    except ValueError as e:
        raise HTTPException(status_code=400, detail="Path outside repository") from e

    if not full.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {rel}")

    doc = parse_prompt_file(full)
    result = run_consistency_checks(doc, use_llm=None)
    return {
        "prompt_id": doc.id,
        "all_passed": result.all_passed,
        "issues": [
            {
                "case": i.case,
                "components": i.components,
                "method": i.detection_method,
                "passed": i.passed,
                "message": i.message,
                "severity": i.severity,
            }
            for i in result.issues
        ],
        "blocks": [
            {
                "case": i.case,
                "message": i.message,
                "severity": i.severity,
            }
            for i in result.blocks
        ],
    }
