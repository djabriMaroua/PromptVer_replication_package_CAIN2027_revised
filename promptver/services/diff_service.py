"""Diff generation service.

Orchestration: retrieve versions (M1) -> parse both (M2) -> three-layer analysis (M3) -> format output.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.models import DiffResult, PromptDocument
from config.operators import COMPONENT_DISPLAY_NAMES, OPERATOR_BY_CODE, OPERATOR_CHANGE_TYPE
from modules.module1_git_interface.retriever import retrieve_file_content
from modules.module2_yaml_parser.lenient_prompt_loader import parse_prompt_file_best_effort
from modules.module2_yaml_parser.loader import find_prompt_files
from modules.module3_semantic_engine.differ import compare_components, diff_prompts
from modules.module3_semantic_engine.layers import run_pipeline
from services.decomposition_cache import get_prompt_document_for_analysis

# Operator codes that indicate rephrase/formatting only (no meaning shift)
REPHRASE_ONLY_CODES = {"E15", "E16", "E17", "E18", "E20"}

MAX_SNIPPET_LEN = 200


@dataclass
class PromptDiffEntry:
    """One prompt file: old/new documents and semantic diff (operators, distance, etc.)."""

    path: str
    old_doc: PromptDocument | None
    new_doc: PromptDocument | None
    diff_result: DiffResult
    old_source_blob_sha: str | None = None
    new_source_blob_sha: str | None = None
    old_decomposition: dict[str, Any] | None = None
    new_decomposition: dict[str, Any] | None = None
    old_decomposition_from_cache: bool = False
    new_decomposition_from_cache: bool = False
    old_component_order: list[str] | None = None
    new_component_order: list[str] | None = None


_TOP_LEVEL_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*:")
_ORDER_COMPONENTS = frozenset(
    {
        "system",
        "instruction",
        "context",
        "constraints",
        "examples",
        "output_schema",
        "hyperparameters",
        "model_snapshot",
        "context_schema",
        "test_set",
        "metrics",
        "metadata",
    }
)
_ORDER_ALIASES = {
    "role": "system",
    "directive": "instruction",
    "background": "context",
    "knowledge": "context",
    "rules": "constraints",
    "output": "output_schema",
    "hyperparams": "hyperparameters",
    "model": "model_snapshot",
    "tests": "test_set",
}


def _strip_line_metadata(obj: Any) -> Any:
    """Recursively remove __line__ from dicts and dicts inside lists. Ensures diff
    compares content only, not parser metadata (e.g. from _LineLoader)."""
    if isinstance(obj, dict):
        return {k: _strip_line_metadata(v) for k, v in obj.items() if k != "__line__"}
    if isinstance(obj, list):
        return [_strip_line_metadata(x) for x in obj]
    return obj


def _normalize_doc_for_diff(doc: PromptDocument | None) -> PromptDocument | None:
    """Return a copy of the document with __line__ stripped from dict/list components.
    Use before diff so parser metadata does not show up as content changes."""
    if doc is None:
        return None
    return PromptDocument(
        id=doc.id,
        name=doc.name,
        description=doc.description,
        system=doc.system,
        instruction=doc.instruction,
        context=doc.context,
        constraints=doc.constraints,
        examples=doc.examples,
        output_schema=_strip_line_metadata(doc.output_schema) if doc.output_schema is not None else None,
        hyperparameters=_strip_line_metadata(doc.hyperparameters) if doc.hyperparameters is not None else None,
        model_snapshot=doc.model_snapshot,
        context_schema=_strip_line_metadata(doc.context_schema) if doc.context_schema is not None else None,
        test_set=[_strip_line_metadata(x) for x in doc.test_set] if doc.test_set else None,
        metrics=_strip_line_metadata(doc.metrics) if doc.metrics is not None else None,
        metadata=_strip_line_metadata(doc.metadata) if doc.metadata is not None else None,
    )


def _prompt_content_for_order(repo_path: Path, rel: str, ref: str, fallback_path: Path | None = None) -> str | None:
    """Read raw prompt text solely to detect top-level component order."""
    if ref == "WORKING" and fallback_path is not None and fallback_path.exists():
        try:
            return fallback_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    return retrieve_file_content(repo_path, rel, ref)


def _component_order_from_content(content: str | None) -> list[str]:
    """Return canonical top-level prompt component order from raw YAML-like text."""
    if not content:
        return []
    order: list[str] = []
    seen: set[str] = set()
    for line in content.splitlines():
        if not line or line[0].isspace():
            continue
        m = _TOP_LEVEL_KEY_RE.match(line)
        if not m:
            continue
        key = _ORDER_ALIASES.get(m.group(1), m.group(1))
        if key in _ORDER_COMPONENTS and key not in seen:
            seen.add(key)
            order.append(key)
    return order


def _format_component_order(order: list[str]) -> str:
    return " -> ".join(COMPONENT_DISPLAY_NAMES.get(k, k) for k in order)


def _augment_diff_result_with_reorder(
    diff_result: DiffResult,
    old_order: list[str] | None,
    new_order: list[str] | None,
) -> DiffResult:
    """Emit E18 when existing components are reordered without requiring text changes."""
    old_order = old_order or []
    new_order = new_order or []
    common_old = [k for k in old_order if k in new_order]
    common_new = [k for k in new_order if k in old_order]
    if len(common_old) < 2 or common_old == common_new:
        return diff_result

    if "E18" not in diff_result.operators:
        diff_result.operators.append("E18")
    details = dict(diff_result.details or {})
    details["structural_reorder"] = {
        "before_order": old_order,
        "after_order": new_order,
        "before_text": _format_component_order(old_order),
        "after_text": _format_component_order(new_order),
    }
    operator_details = list(details.get("operator_details") or [])
    if not any(od.get("code") == "E18" and od.get("component_key") == "component_order" for od in operator_details):
        op_info = OPERATOR_BY_CODE.get("E18")
        operator_details.append(
            {
                "code": "E18",
                "name": op_info.name if op_info else "Structural Reorder",
                "change_type": OPERATOR_CHANGE_TYPE.get("E18", "Restructure"),
                "target_component": "Component Order",
                "component_key": "component_order",
                "distance": 0.0,
                "is_rephrase": False,
            }
        )
    details["operator_details"] = operator_details
    diff_result.details = details
    return diff_result


def _prompt_doc_for_analysis(
    repo_path: Path,
    rel: str,
    ref: str,
    *,
    fallback_path: Path | None = None,
) -> tuple[PromptDocument | None, dict[str, Any] | None, str | None, bool]:
    """Load PromptDocument for PromptVer analysis, using Git Notes cache when valid."""
    try:
        return get_prompt_document_for_analysis(repo_path, rel, ref)
    except Exception:
        if ref == "WORKING" and fallback_path is not None and fallback_path.exists():
            doc, _, _ = parse_prompt_file_best_effort(fallback_path)
            return _normalize_doc_for_diff(doc), None, None, False
        content = retrieve_file_content(repo_path, rel, ref)
        if not content:
            return None, None, None, False
        from modules.module2_yaml_parser.lenient_prompt_loader import parse_yaml_text_best_effort

        doc, _used_lenient = parse_yaml_text_best_effort(content)
        return _normalize_doc_for_diff(doc), None, None, False


class DiffService:
    """Orchestrates diff generation and three-layer analysis."""

    def get_prompt_diff_entries(
        self,
        repo_path: Path,
        ref: str = "HEAD",
        *,
        only_paths: Optional[List[str]] = None,
        new_ref: str = "WORKING",
    ) -> List[PromptDiffEntry]:
        """Working tree vs ``ref`` for each prompt: paths, parsed old/new docs, and ``diff_prompts`` result.

        ``only_paths``: optional repo-relative paths (e.g. ``prompts/a.yaml``). When set, only those
        files are loaded and diffed — avoids scanning the whole prompts tree on single-file commits.
        """
        repo_path = Path(repo_path).resolve()
        results: List[PromptDiffEntry] = []

        def _one(rel: str, path: Path) -> PromptDiffEntry:
            old_doc, old_decomp, old_blob, old_cached = _prompt_doc_for_analysis(
                repo_path,
                rel,
                ref,
            )
            new_doc, new_decomp, new_blob, new_cached = _prompt_doc_for_analysis(
                repo_path,
                rel,
                new_ref,
                fallback_path=path,
            )
            old_doc = _normalize_doc_for_diff(old_doc)
            new_doc = _normalize_doc_for_diff(new_doc)
            old_order = _component_order_from_content(_prompt_content_for_order(repo_path, rel, ref))
            new_order = _component_order_from_content(_prompt_content_for_order(repo_path, rel, new_ref, path))
            dr = diff_prompts(old_doc, new_doc)
            dr = _augment_diff_result_with_reorder(dr, old_order, new_order)
            return PromptDiffEntry(
                path=rel,
                old_doc=old_doc,
                new_doc=new_doc,
                diff_result=dr,
                old_source_blob_sha=old_blob,
                new_source_blob_sha=new_blob,
                old_decomposition=old_decomp,
                new_decomposition=new_decomp,
                old_decomposition_from_cache=old_cached,
                new_decomposition_from_cache=new_cached,
                old_component_order=old_order,
                new_component_order=new_order,
            )

        if only_paths:
            seen: set[str] = set()
            for raw in only_paths:
                rel = raw.replace("\\", "/").strip().lstrip("./")
                if not rel or rel in seen:
                    continue
                seen.add(rel)
                path = (repo_path / rel).resolve()
                try:
                    path.relative_to(repo_path)
                except ValueError:
                    continue
                if path.suffix.lower() not in (".yaml", ".yml"):
                    continue
                if not path.is_file() and new_ref == "WORKING":
                    continue
                rel_norm = str(path.relative_to(repo_path)).replace("\\", "/")
                results.append(_one(rel_norm, path))
            return results

        for path in find_prompt_files(repo_path):
            rel = str(path.relative_to(repo_path))
            results.append(_one(rel, path))
        return results

    def get_diffs(
        self,
        repo_path: Path,
        ref: str = "HEAD",
        *,
        only_paths: Optional[List[str]] = None,
        new_ref: str = "WORKING",
    ) -> List[DiffResult]:
        """Diffs between working tree and ref for all prompts."""
        return [
            e.diff_result
            for e in self.get_prompt_diff_entries(
                repo_path,
                ref,
                only_paths=only_paths,
                new_ref=new_ref,
            )
        ]

    def get_diff_with_layers(
        self,
        repo_path: Path,
        ref: str = "HEAD",
        run_layer3: bool = False,
        risk_threshold: float = 0.33,
        *,
        only_paths: Optional[List[str]] = None,
        new_ref: str = "WORKING",
    ) -> List[Dict[str, Any]]:
        """
        Run three-layer analysis per prompt and return structured output.
        Each item: path, old_doc, new_doc, layer1, layer2, layer3 (if run), diff_result.

        ``only_paths``: when set, diff only those repo-relative prompt paths (e.g. one file in the UI).
        """
        output: List[Dict[str, Any]] = []
        for entry in self.get_prompt_diff_entries(
            repo_path,
            ref,
            only_paths=only_paths,
            new_ref=new_ref,
        ):
            old_doc = entry.old_doc
            new_doc = entry.new_doc
            pipeline = run_pipeline(
                old_doc,
                new_doc,
                risk_threshold=risk_threshold,
                run_layer3=run_layer3,
            )
            if pipeline.get("diff_result") is not None:
                pipeline["diff_result"] = _augment_diff_result_with_reorder(
                    pipeline["diff_result"],
                    entry.old_component_order,
                    entry.new_component_order,
                )
            output.append(
                {
                    "path": entry.path,
                    "prompt_id": (new_doc or old_doc).id if (new_doc or old_doc) else "",
                    "layer1": pipeline.get("layer1"),
                    "layer2": pipeline.get("layer2"),
                    "layer3": pipeline.get("layer3"),
                    "diff_result": pipeline.get("diff_result"),
                }
            )
        return output

    def format_for_display(
        self,
        diffs: List[DiffResult],
        style: str = "text",
    ) -> str:
        """Format diff list for CLI/display. style: 'text' | 'json'."""
        if style == "json":
            import json
            return json.dumps(
                [
                    {
                        "prompt_id": d.prompt_id,
                        "operators": d.operators,
                        "distance": d.distance,
                        "risk_score": d.risk_score,
                    }
                    for d in diffs
                ],
                indent=2,
            )
        lines = []
        for d in diffs:
            lines.append(f"Prompt: {d.prompt_id}")
            lines.append(f"  Operators: {', '.join(d.operators) or 'none'}")
            lines.append(f"  Distance: {d.distance:.3f}  Risk: {d.risk_score:.3f}")
        return "\n".join(lines) if lines else "No diffs."

    def format_for_display_rich(self, diff_result: DiffResult) -> str:
        """Format a single diff: component changed, semantic distance, operator used (E1-E20)."""
        from config.operators import COMPONENT_DISPLAY_NAMES

        lines = []
        d = diff_result

        # --- 1) Components changed ---
        comp_names = []
        if d.details:
            comp_changes = d.details.get("component_changes")
            if comp_changes is None and isinstance(d.details.get("layer1"), dict):
                comp_changes = d.details["layer1"].get("component_changes")
            if hasattr(comp_changes, "model_dump"):
                comp_changes = comp_changes.model_dump() if comp_changes else None
            if comp_changes and comp_changes.get("changed_component_names"):
                comp_names = comp_changes["changed_component_names"]
        comp_display = [COMPONENT_DISPLAY_NAMES.get(c, c) for c in comp_names]
        lines.append("[bold]Components changed[/bold]")
        if not comp_display:
            lines.append("  none")
        else:
            for c in comp_display:
                lines.append(f"  • {c}")

        # --- 2) Semantic distance (overall + per-component when available) ---
        lines.append("")
        lines.append("[bold]Semantic distance[/bold]")
        lines.append(f"  Overall: {d.distance:.3f}  (0 = identical, 1 = max)")
        per_comp = (d.details or {}).get("per_component_distance") or {}
        if per_comp:
            for comp_key, dist in per_comp.items():
                label = COMPONENT_DISPLAY_NAMES.get(comp_key, comp_key)
                lines.append(f"  • {label}: {dist:.3f}")

        # --- 3) Operator used (E1-E20: code, name, change type, target component, distance) ---
        lines.append("")
        lines.append("[bold]Operators used[/bold]")
        op_details = (d.details or {}).get("operator_details") or []
        if not op_details and d.operators:
            # Fallback: only codes available
            for code in d.operators:
                op = OPERATOR_BY_CODE.get(code)
                name = op.name if op else code
                lines.append(f"  • {code}: {name}")
        else:
            for row in op_details:
                code = row.get("code", "")
                name = row.get("name", code)
                if code == "E13" and row.get("is_rephrase") and (row.get("component_key") == "system"):
                    name = "Role rephrase"
                change_type = row.get("change_type", "")
                target = row.get("target_component", "")
                dist = row.get("distance", 0.0)
                line = f"  • [cyan]{code}[/cyan] {name}"
                if change_type:
                    line += f"  [dim]({change_type})[/dim]"
                if target:
                    line += f"  → {target}"
                if dist is not None and isinstance(dist, (int, float)):
                    line += f"  [yellow]distance: {dist:.3f}[/yellow]"
                lines.append(line)

        # --- Semantic interpretation ---
        if d.operators:
            lines.append("")
            op_details = (d.details or {}).get("operator_details") or []
            if op_details:
                # Rephrase-only: code in REPHRASE_ONLY_CODES OR is_rephrase (e.g. Role rephrase)
                all_rephrase = all(
                    row.get("code") in REPHRASE_ONLY_CODES or row.get("is_rephrase")
                    for row in op_details
                )
            else:
                all_rephrase = all(c in REPHRASE_ONLY_CODES for c in d.operators)
            if all_rephrase:
                lines.append("[dim]Semantic: No meaning shift (rephrase or formatting only).[/dim]")
            else:
                lines.append("[dim]Semantic: Meaning shift (content or intent changed).[/dim]")

        # --- Component before/after (optional detail) ---
        comp_changes = None
        if d.details:
            comp_changes = d.details.get("component_changes")
            if comp_changes is None and isinstance(d.details.get("layer1"), dict):
                comp_changes = d.details["layer1"].get("component_changes")
            if hasattr(comp_changes, "model_dump"):
                comp_changes = comp_changes.model_dump()
        if comp_changes and comp_changes.get("items"):
            lines.append("")
            lines.append("[bold]Before → After[/bold]")
            for item in comp_changes["items"]:
                if not item.get("changed"):
                    continue
                comp = item.get("component", "?")
                label = COMPONENT_DISPLAY_NAMES.get(comp, comp)
                before = (item.get("before_text") or "").strip()
                after = (item.get("after_text") or "").strip()
                if len(before) > MAX_SNIPPET_LEN:
                    before = before[:MAX_SNIPPET_LEN] + "..."
                if len(after) > MAX_SNIPPET_LEN:
                    after = after[:MAX_SNIPPET_LEN] + "..."
                if not before:
                    before = "(empty)"
                if not after:
                    after = "(empty)"
                lines.append(f"  [cyan]{label}[/cyan]:")
                lines.append(f"    [red]-[/red] {before}")
                lines.append(f"    [green]+[/green] {after}")

        # --- Summary ---
        lines.append("")
        lines.append(f"[bold]Risk score[/bold]: {d.risk_score:.3f}")
        return "\n".join(lines)


diff_service = DiffService()
