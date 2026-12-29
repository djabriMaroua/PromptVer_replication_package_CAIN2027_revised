"""Commit workflow orchestration (page 34).

Git notes include versioning assessment per prompt: label, diagnostic (η/μ/ξ/δ pipeline).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from modules.module1_git_interface import detect_changed_prompt_files, get_current_branch
from modules.module1_git_interface.commit import COMMIT_MESSAGE_MAX_LEN, attach_notes_to_commit, create_commit
from modules.module4_version_graph.storage import store
from modules.module4_version_graph.cache import invalidate as invalidate_graph_cache

from services.diff_service import diff_service
from services.risk_service import risk_service
from services.decomposition_cache import (
    PROMPTVER_METADATA_VERSION,
    analysis_note,
    json_safe,
)
from modules.module3_semantic_engine.versioning_pipeline import _final_versioning_score
from services.versioning_workflow import (
    _azure_client_for_versioning,
    assessment_to_note_dict,
    bump_semver,
    get_semver_from_doc,
    note_dict_with_operators,
    run_assessment_for_pair,
)
from services.policy_config import is_major_blocked_on_branch


@dataclass
class CommitConfirmationPreview:
    """One prompt file: assessment snapshot shown to the developer before commit."""

    path: str
    operators: List[str]
    label: str
    version_before: str
    version_after: str
    diagnostic: str


@dataclass
class CommitConfirmationRequest:
    """Full preview passed to the human-in-the-loop callback."""

    commit_message: str
    previews: List[CommitConfirmationPreview]


@dataclass
class CommitOutcome:
    """Result of ``commit_service`` (success, risk block, policy block, or git failure)."""

    sha: Optional[str] = None
    blocked_by: Optional[str] = None  # "risk" | "policy" | "aborted" | "git" | None when success
    message: str = ""
    git_note: Optional[Dict[str, Any]] = None
    version_summary: str = ""  # e.g. "v1.2.0 → v2.0.0"
    label: str = ""  # e.g. "MAJOR", "MINOR", "PATCH"
    label_breakdown: Optional[Dict[str, Any]] = None
    # Preview-only (dry_run=True): assessment ran but no commit was created
    is_preview: bool = False
    preview_data: Optional[Dict[str, Any]] = None


def _label_name(score: int | None) -> str:
    if score is None:
        return "patch"
    s = int(score)
    if s <= 0:
        return "patch"
    if s == 1:
        return "minor"
    return "major"


def _escalation_source(
    final_score: int,
    eta_sc: int,
    mu_sc: int,
    xi_sc: int,
    delta_sc: int,
) -> str:
    from config.calibration import include_mu_in_final_label

    winners: list[str] = []
    if eta_sc == final_score:
        winners.append("eta")
    if include_mu_in_final_label() and mu_sc == final_score:
        winners.append("mu")
    if xi_sc == final_score:
        winners.append("xi")
    if delta_sc == final_score:
        winners.append("delta")
    if len(winners) == 1:
        return winners[0]
    return "tie:" + ",".join(winners)


def _score_from_label(label: str) -> int:
    lab = (label or "patch").lower().strip()
    if lab == "major":
        return 2
    if lab == "minor":
        return 1
    return 0


def _build_label_breakdown(
    va: Any | None,
    fb: dict[str, Any] | None,
) -> dict[str, Any]:
    if va is not None:
        eta_sc = int(va.eta_score)
        mu_sc = int(va.mu_score)
        xi_sc = int(va.xi_score)
        delta_sc = int(va.delta_score)
        br = va.breakdown if isinstance(va.breakdown, dict) else {}
        decision_mode = str(va.final_decision_mode or br.get("final_decision_mode") or "")
        final_source = str(va.final_label_source or br.get("final_label_source") or "")
        final_label = str(va.label or br.get("final_label") or "patch").lower().strip()
        if final_label not in ("patch", "minor", "major"):
            final_label = "patch"
        final_sc = int(br.get("final_score", _score_from_label(final_label)))
        dim = str((va.delta_raw or {}).get("dimension") or va.structured_dimension or br.get("structured_dimension") or "").strip()
        legacy_final_sc = _final_versioning_score(eta_sc, mu_sc, xi_sc, delta_sc)
        if decision_mode == "structured_context":
            escalation = final_source or "structured_context"
        else:
            escalation = _escalation_source(legacy_final_sc, eta_sc, mu_sc, xi_sc, delta_sc)
        return {
            "eta_score": eta_sc,
            "eta_label": _label_name(eta_sc),
            "eta_mu_label": str(va.eta_mu_label or br.get("eta_mu_label") or ""),
            "mu_score": mu_sc,
            "mu_label": _label_name(mu_sc),
            "xi_score": xi_sc,
            "xi_label": _label_name(xi_sc),
            "xi_violations": [
                {
                    "check_id": v.check_id,
                    "severity": v.severity,
                    "message": v.message,
                    "xi_floor": v.xi_floor,
                }
                for v in (va.violations or [])
            ],
            "delta_score": delta_sc,
            "delta_label": _label_name(delta_sc),
            "delta_dimension": dim.replace("_", " ").title() if dim else "",
            "delta_reasoning": str(
                (va.delta_raw or {}).get("reasoning")
                or va.structured_reasoning
                or br.get("structured_reasoning")
                or ""
            ),
            "final_score": final_sc,
            "final_label": final_label,
            "escalation_source": escalation,
            "final_decision_mode": decision_mode,
            "final_label_source": final_source,
            "structured_label": va.structured_label or br.get("structured_label"),
            "structured_step_triggered": va.structured_step_triggered or br.get("structured_step_triggered"),
            "structured_constraint_type": va.structured_constraint_type or br.get("structured_constraint_type"),
            "structured_reasoning": va.structured_reasoning or br.get("structured_reasoning") or "",
            "structured_dimension": dim,
            "structured_confidence": va.structured_confidence,
            "direct_label": va.direct_label,
            "direct_reasoning": va.direct_reasoning,
            "direct_confidence": va.direct_confidence,
        }

    fb = fb or {}
    eta_sc = int((fb.get("scores") or {}).get("eta") or 0)
    mu_sc = int((fb.get("scores") or {}).get("mu") or 0)
    xi_raw = (fb.get("scores") or {}).get("xi")
    delta_raw = (fb.get("scores") or {}).get("delta")
    xi_sc = int(xi_raw) if isinstance(xi_raw, int) else 0
    delta_sc = int(delta_raw) if isinstance(delta_raw, int) else 0
    final_sc = _final_versioning_score(eta_sc, mu_sc, xi_sc, delta_sc)
    dim = str((fb.get("delta_detail") or {}).get("dimension") or fb.get("delta_dimension") or "").strip()
    final_label = str(fb.get("label") or _label_name(final_sc)).lower().strip()
    if final_label not in ("patch", "minor", "major"):
        final_label = _label_name(final_sc)
    decision_mode = str(fb.get("final_decision_mode") or "")
    final_source = str(fb.get("final_label_source") or "")
    return {
        "eta_score": eta_sc,
        "eta_label": _label_name(eta_sc),
        "eta_mu_label": str(fb.get("eta_mu_label") or ""),
        "mu_score": mu_sc,
        "mu_label": _label_name(mu_sc),
        "xi_score": xi_sc,
        "xi_label": _label_name(xi_sc),
        "xi_violations": list(fb.get("violations") or []),
        "delta_score": delta_sc,
        "delta_label": _label_name(delta_sc),
        "delta_dimension": dim.replace("_", " ").title() if dim else "",
        "delta_reasoning": str((fb.get("delta_detail") or {}).get("reasoning") or fb.get("delta_reasoning") or ""),
        "final_score": _score_from_label(final_label),
        "final_label": final_label,
        "escalation_source": final_source or _escalation_source(final_sc, eta_sc, mu_sc, xi_sc, delta_sc),
        "final_decision_mode": decision_mode,
        "final_label_source": final_source,
        "structured_label": fb.get("structured_label"),
        "structured_step_triggered": fb.get("structured_step_triggered"),
        "structured_constraint_type": fb.get("structured_constraint_type"),
        "structured_reasoning": str(fb.get("structured_reasoning") or fb.get("direct_reasoning") or ""),
        "structured_dimension": fb.get("structured_dimension") or fb.get("delta_dimension"),
        "structured_confidence": fb.get("structured_confidence"),
        "direct_label": fb.get("direct_label"),
        "direct_reasoning": fb.get("direct_reasoning"),
        "direct_confidence": fb.get("direct_confidence"),
    }


def _edit_preview_from_diff_result(d: Any) -> List[Dict[str, Any]]:
    """Structured lines for web UI: changed components + detected operators (same info as pv diff preview)."""
    from config.operators import COMPONENT_DISPLAY_NAMES

    out: List[Dict[str, Any]] = []
    details = getattr(d, "details", None) or {}
    if not isinstance(details, dict):
        return out
    cc = details.get("component_changes") or {}
    if hasattr(cc, "model_dump"):
        cc = cc.model_dump()
    items = cc.get("items") or []
    for it in items:
        if not it.get("changed"):
            continue
        comp = it.get("component") or ""
        lbl = COMPONENT_DISPLAY_NAMES.get(comp, comp or "component")
        after = (it.get("after_text") or "").strip()
        before = (it.get("before_text") or "").strip()
        if after and not before:
            kind = "add"
            text = after
        elif before and not after:
            kind = "remove"
            text = before
        else:
            kind = "change"
            text = after or before
        max_len = 240
        if len(text) > max_len:
            text = text[: max_len - 1] + "…"
        out.append(
            {
                "kind": "component",
                "component_key": comp,
                "label": lbl,
                "change": kind,
                "text": text,
            }
        )
    seen_codes: set[str] = set()
    for od in details.get("operator_details") or []:
        code = str(od.get("code") or "").strip()
        if not code or code in seen_codes:
            continue
        seen_codes.add(code)
        name = str(od.get("name") or code)
        out.append({"kind": "operator", "code": code, "name": name})
        if len(seen_codes) >= 8:
            break
    return out


def _best_label_breakdown_from_cached(
    cached: List[tuple[Any, Any, Any, Any]],
) -> Optional[Dict[str, Any]]:
    """Pick the breakdown for the assessment with the highest (final_score, xi_score).

    The commit UI shows a single label breakdown; when several prompt files change,
    using only the first file in iteration order can show ξ=0 while another file
    (e.g. the one the user edited) has consistency failures logged for that path.
    """
    best: Optional[Dict[str, Any]] = None
    best_key = (-1, -1)
    best_path = ""
    for e, _d, va, fb in cached:
        lb = _build_label_breakdown(va, fb)
        fs = int(lb.get("final_score", 0))
        xs = int(lb.get("xi_score", 0))
        key = (fs, xs)
        if key > best_key:
            best_key = key
            best = lb
            best_path = str(e.path).replace("\\", "/")
    if best is None:
        return None
    if best_path:
        return {**best, "source_path": best_path}
    return best


def _violations_rows_for_commit_footer(
    cached: list[tuple[Any, Any, Any, Any]],
) -> list[tuple[str, str, str, str]]:
    """(path, check_id, severity, message) for Git commit message footer."""
    out: list[tuple[str, str, str, str]] = []
    for e, _d, va, fb in cached:
        path = str(e.path).replace("\\", "/")
        if va and getattr(va, "violations", None):
            for v in va.violations:
                out.append(
                    (
                        path,
                        str(v.check_id),
                        str(v.severity),
                        (v.message or "").strip(),
                    )
                )
            continue
        if fb:
            for v in fb.get("violations") or []:
                if isinstance(v, dict):
                    out.append(
                        (
                            path,
                            str(v.get("check_id") or ""),
                            str(v.get("severity") or ""),
                            str(v.get("message") or "").strip(),
                        )
                    )
    return out


def _compose_git_message_with_footer(
    user_message: str,
    cached: list[tuple[Any, Any, Any, Any]],
) -> str:
    """Append versioning summary and ξ inconsistency lines to the user subject; cap length."""
    base = (user_message or "").strip()
    if not cached:
        return base[:COMMIT_MESSAGE_MAX_LEN]

    e0, _d0, va0, fb0 = cached[0]
    if va0:
        lab = str(va0.label).upper()
        label_for_bump = va0.label
    else:
        label_for_bump = str((fb0 or {}).get("label", "patch"))
        lab = label_for_bump.upper()
    vb = get_semver_from_doc(e0.old_doc)
    vafter = bump_semver(vb, label_for_bump)

    viol_rows = _violations_rows_for_commit_footer(cached)
    lines: list[str] = [
        base,
        "",
        "[prompt-versioning]",
        f"Label: {lab} | Version: v{vb} → v{vafter}",
    ]
    if viol_rows:
        lines.append(f"Consistency (ξ): {len(viol_rows)} issue(s)")
        for path, cid, sev, msg in viol_rows:
            one = (msg or "").replace("\n", " ").strip()
            if len(one) > 240:
                one = one[:237] + "..."
            lines.append(f"- [{cid}] {sev.upper()} {path}: {one}")
    else:
        lines.append("Consistency (ξ): no violations")

    out = "\n".join(lines)
    if len(out) <= COMMIT_MESSAGE_MAX_LEN:
        return out
    suffix = "\n... [truncated: prompt-versioning commit message limit]"
    room = COMMIT_MESSAGE_MAX_LEN - len(suffix)
    if room < 1:
        return base[:COMMIT_MESSAGE_MAX_LEN]
    return (out[:room] + suffix)[:COMMIT_MESSAGE_MAX_LEN]


def _stage_prompt_paths_for_analysis(repo_path: Path, paths: list[str]) -> None:
    """Stage prompt paths before analysis so commit compares HEAD vs STAGED.

    The raw prompt file remains the source of truth. Staging here only mirrors the
    eventual commit tree so generated decomposition metadata is tied to the blob
    that will actually be committed.
    """
    if not paths:
        return
    try:
        import git

        repo = git.Repo(repo_path)
        for p in paths:
            repo.index.add(p.replace("\\", "/"))
    except Exception:
        # Existing commit error handling will report invalid repository/index state.
        return


def _analysis_from_assessment(
    va: Any | None,
    fb: dict[str, Any] | None,
    operators: list[str],
) -> dict[str, Any]:
    """Compact label-attribution block for Git Notes."""
    if va is not None:
        violations = [
            {
                "check_id": v.check_id,
                "severity": v.severity,
                "message": v.message,
                "xi_floor": v.xi_floor,
            }
            for v in (va.violations or [])
        ]
        return analysis_note(
            label=va.label,
            reasoning=(va.structured_reasoning or va.direct_reasoning or va.diagnostic or ""),
            operators=operators,
            violations=violations,
        )
    fb = fb or {}
    return analysis_note(
        label=str(fb.get("label") or "patch"),
        reasoning=str(
            fb.get("structured_reasoning")
            or fb.get("direct_reasoning")
            or fb.get("diagnostic")
            or fb.get("delta_reasoning")
            or ""
        ),
        operators=operators,
        violations=[v for v in (fb.get("violations") or []) if isinstance(v, dict)],
    )


def commit_service(
    repo_path: Path,
    message: str,
    allow_high_risk: bool = False,
    risk_threshold: float = 0.66,
    *,
    specific_paths: Optional[List[str]] = None,
    dry_run: bool = False,
    skip_human_confirm: bool = False,
    stage_for_analysis: bool = True,
    agree_with_analysis: Optional[Callable[[CommitConfirmationRequest], bool]] = None,
    human_confirm: Optional[Callable[[CommitConfirmationRequest], bool]] = None,
) -> CommitOutcome:
    """
    Full commit workflow: validate, compute risk, versioning assessment, then commit.

    ``allow_high_risk`` (e.g. ``--force``): bypass high-risk block.

    ``specific_paths``: if set, only consider these repo-relative paths (e.g. from the UI
    editor which commits a single file at a time).

    ``stage_for_analysis``: pv commit uses True to stage prompt paths before analysis.
    Hooks/analyze-staged use False so pre-commit checks never mutate the Git index.

    ``agree_with_analysis``: if set and ``skip_human_confirm`` is False, called right after
    previews are built; ask whether the developer **agrees with the analysis**. False → abort.

    ``human_confirm``: if set and ``skip_human_confirm`` is False, called after agreement to
    confirm proceeding with commit. Return False to abort without committing.
    """
    repo_path = Path(repo_path)
    changed = detect_changed_prompt_files(
        repo_path,
        staged_only=not stage_for_analysis,
        specific_paths=specific_paths,
    )
    if not changed:
        sha = create_commit(repo_path, message)
        if not sha:
            return CommitOutcome(message="Git commit failed (empty paths?).")
        return CommitOutcome(
            sha=sha,
            message=(
                "Git commit succeeded, but the prompt versioning pipeline did not run: "
                "no changes under prompts/ were in this commit (stage files with "
                "`git add prompts/…`, or use `-r` pointing at your prompts repository)."
            ),
        )

    changed_paths_for_commit = [c.path.replace("\\", "/") for c in changed]
    if stage_for_analysis:
        _stage_prompt_paths_for_analysis(repo_path, changed_paths_for_commit)
    is_first_commit = not _repo_has_commits(repo_path)

    diff_path_filter = specific_paths if specific_paths else None
    if not is_first_commit:
        entries = diff_service.get_prompt_diff_entries(
            repo_path, "HEAD", only_paths=diff_path_filter, new_ref="STAGED"
        )
        diffs = [e.diff_result for e in entries]
        risk_result = risk_service.compute(diffs)
        score = risk_result.get("score", 0.0)
        level = risk_result.get("level", "low")

        if level == "high" and not allow_high_risk:
            return CommitOutcome(
                blocked_by="risk",
                message="Commit blocked: high risk. Use --force to bypass.",
            )
        if score >= risk_threshold and not allow_high_risk:
            return CommitOutcome(
                blocked_by="risk",
                message=f"Commit blocked: risk score {score:.2f} >= {risk_threshold}. Use --force to bypass.",
            )
        diff_entries_for_meta = entries
    else:
        diff_entries_for_meta = diff_service.get_prompt_diff_entries(
            repo_path, "HEAD", only_paths=diff_path_filter, new_ref="STAGED"
        )

    try:
        _azure_client_for_versioning()
    except RuntimeError as e:
        return CommitOutcome(
            blocked_by="aborted",
            message=f"Azure OpenAI is required for versioning but is not configured: {e}",
        )

    run_llm = True
    cached: list[tuple[Any, Any, Any, Any]] = []
    # Only assess files Git reports as changed for this commit — not every YAML under prompts/.
    changed_paths = set(changed_paths_for_commit)
    for e in diff_entries_for_meta:
        if e.path.replace("\\", "/") not in changed_paths:
            continue
        d = e.diff_result
        try:
            va, fb = run_assessment_for_pair(
                e.old_doc,
                e.new_doc,
                d.operators,
                source_path=e.path.replace("\\", "/"),
            )
        except RuntimeError as err:
            return CommitOutcome(
                blocked_by="aborted",
                message=f"Assessment failed: {err}",
            )
        # Keep DiffResult structure from run_pipeline/diff intact, but ensure the label
        # persisted to metadata/notes reflects the full η+μ+ξ+δ assessment result.
        if va:
            d.version_label = va.label
        else:
            d.version_label = str((fb or {}).get("label", d.version_label or "patch"))
        cached.append((e, d, va, fb))

    previews: List[CommitConfirmationPreview] = []
    for e, d, va, fb in cached:
        if va:
            label_for_bump = va.label
        else:
            label_for_bump = str((fb or {}).get("label", "patch"))
        vb = get_semver_from_doc(e.old_doc)
        vafter = bump_semver(vb, label_for_bump)
        diag = ""
        lab = label_for_bump
        if va:
            diag = (va.diagnostic or "").strip()
            lab = va.label
        previews.append(
            CommitConfirmationPreview(
                path=e.path,
                operators=list(d.operators),
                label=str(lab),
                version_before=vb,
                version_after=vafter,
                diagnostic=diag,
            )
        )

    current_branch = get_current_branch(repo_path)
    branch_policy_context: Optional[Dict[str, Any]] = None
    for pv in previews:
        if is_major_blocked_on_branch(repo_path, current_branch, pv.label):
            branch_policy_context = {
                "branch": current_branch,
                "path": pv.path,
                "label": pv.label,
                "operators": list(pv.operators),
                "version_before": pv.version_before,
                "version_after": pv.version_after,
                "reason": "MAJOR prompt edit is blocked on protected branch",
            }
            break

    if dry_run:
        best_lb = _best_label_breakdown_from_cached(cached)
        p = previews[0] if previews else None
        preview_files = []
        for pv in previews:
            preview_files.append({
                "path": pv.path,
                "operators": pv.operators,
                "label": pv.label,
                "version_before": pv.version_before,
                "version_after": pv.version_after,
                "diagnostic": pv.diagnostic,
            })
        edit_preview_lines: List[Dict[str, Any]] = []
        if cached:
            _e0, d0, _va0, _fb0 = cached[0]
            edit_preview_lines = _edit_preview_from_diff_result(d0)
        viol_preview: List[Dict[str, Any]] = []
        for _e, _d, va, _fb in cached:
            if va and va.violations:
                viol_preview.extend(
                    {
                        "check_id": v.check_id,
                        "severity": v.severity,
                        "message": v.message,
                    }
                    for v in va.violations
                )
                break

        return CommitOutcome(
            is_preview=True,
            label=((p.label if p else "") or "").upper(),
            version_summary=f"v{p.version_before} → v{p.version_after}" if p and p.version_before else "",
            label_breakdown=best_lb,
            preview_data={
                "files": preview_files,
                "has_policy_block": branch_policy_context is not None,
                "policy_block": branch_policy_context,
                "edit_preview": edit_preview_lines,
                "violations": viol_preview,
            },
            message="Assessment complete — awaiting confirmation.",
        )

    if branch_policy_context and not allow_high_risk:
        return CommitOutcome(
            blocked_by="policy",
            message=(
                "Commit blocked: MAJOR prompt edit on protected branch "
                f"{branch_policy_context['branch']!r}. Use --force to bypass."
            ),
            preview_data={"policy_block": branch_policy_context},
        )

    if (
        agree_with_analysis is not None
        and not skip_human_confirm
        and previews
        and not agree_with_analysis(
            CommitConfirmationRequest(commit_message=message, previews=previews)
        )
    ):
        return CommitOutcome(
            blocked_by="aborted",
            message="Commit aborted: you do not agree with the analysis.",
        )

    if (
        human_confirm is not None
        and not skip_human_confirm
        and previews
        and not human_confirm(CommitConfirmationRequest(commit_message=message, previews=previews))
    ):
        return CommitOutcome(
            blocked_by="aborted",
            message="Commit aborted: versioning assessment was not confirmed.",
        )

    paths = [p.path.replace("\\", "/") for p in changed]
    git_message = _compose_git_message_with_footer(message, cached)
    new_sha = create_commit(repo_path, git_message, paths, skip_hooks=True)
    if not new_sha:
        git_msg = "Git could not create the commit (hooks, lock, or repository state). Check the server log."
        if allow_high_risk:
            git_msg += (
                " If you used Force commit, consistency (ξ) was bypassed — server logs may still show "
                "FAILED checks from the assessment that ran before Git."
            )
        return CommitOutcome(blocked_by="git", message=git_msg)

    try:
        import git

        repo = git.Repo(repo_path)
        parent_sha = repo.head.commit.parents[0].hexsha if repo.head.commit.parents else None
        author = repo.git.config("user.name") or ""
        try:
            commit_ts = repo.head.commit.committed_datetime.astimezone(timezone.utc).isoformat()
        except Exception:
            commit_ts = datetime.now(timezone.utc).isoformat()
    except Exception:
        parent_sha = None
        author = ""
        commit_ts = datetime.now(timezone.utc).isoformat()

    parent_shas = [parent_sha] if parent_sha else []
    diffs_meta: List[Dict[str, Any]] = []
    version_summary = ""

    for e, d, va, fb in cached:
        if va:
            note = assessment_to_note_dict(va, run_llm)
            versioning = note_dict_with_operators(note, d.operators)
            label_for_bump = va.label
        else:
            versioning = note_dict_with_operators(fb or {}, d.operators)
            label_for_bump = str((fb or {}).get("label", "patch"))
        vb = get_semver_from_doc(e.old_doc)
        vafter = bump_semver(vb, label_for_bump)
        versioning["prompt_version_before"] = vb
        versioning["prompt_version_after"] = vafter
        if not version_summary:
            version_summary = f"v{vb} → v{vafter}"

        analysis = _analysis_from_assessment(va, fb, list(d.operators))
        decomposition = json_safe(getattr(e, "new_decomposition", None) or {})
        source_blob_sha = getattr(e, "new_source_blob_sha", None)
        diffs_meta.append({
            "path": e.path,
            "prompt_id": d.prompt_id,
            "promptver_version": PROMPTVER_METADATA_VERSION,
            "source_mode": "raw",
            "source_blob_sha": source_blob_sha,
            "decomposition": decomposition,
            "analysis": analysis,
            "semantic_diff": {
                "operators": d.operators,
                "distance": d.distance,
            },
            "details": d.details,
            "versioning": versioning,
        })

    meta: Dict[str, Any] = {
        "commit_sha": new_sha,
        "parent_shas": parent_shas,
        "diffs": diffs_meta,
        "timestamp": commit_ts,
        "author": author,
        "message": git_message,
    }
    if diffs_meta:
        first = diffs_meta[0]
        meta["promptver_version"] = PROMPTVER_METADATA_VERSION
        meta["path"] = first.get("path", "")
        meta["prompt_id"] = first.get("prompt_id", "")
        meta["source_mode"] = "raw"
        meta["source_blob_sha"] = first.get("source_blob_sha")
        meta["decomposition"] = first.get("decomposition") or {}
        meta["analysis"] = first.get("analysis") or {}
        meta["semantic_diff"] = first.get("semantic_diff", {})
        v0 = first.get("versioning") or {}
        meta["prompt_version"] = v0.get("prompt_version_after")
        meta["prompt_version_parent"] = v0.get("prompt_version_before")
        meta["label"] = (v0.get("label") or "").upper()

    attach_notes_to_commit(repo_path, new_sha, meta)
    store(repo_path, new_sha, meta)
    invalidate_graph_cache(repo_path)

    git_note = meta
    best_lb = _best_label_breakdown_from_cached(cached)
    return CommitOutcome(
        sha=new_sha,
        message="Committed.",
        git_note=git_note,
        version_summary=version_summary,
        label=meta.get("label", ""),
        label_breakdown=best_lb,
    )


def _repo_has_commits(repo_path: Path) -> bool:
    try:
        import git
        repo = git.Repo(str(repo_path.resolve()))
        repo.commit("HEAD")
        return True
    except Exception:
        return False


def commit_workflow_with_analysis(
    repo_path: Path,
    message: str,
    allow_high_risk: bool = False,
) -> Dict[str, Any]:
    repo_path = Path(repo_path)
    changed = detect_changed_prompt_files(repo_path)
    result: Dict[str, Any] = {
        "changed_files": [{"path": c.path, "change_type": c.change_type} for c in changed],
        "diffs": [],
        "risk_score": 0.0,
        "risk_level": "low",
        "decision": "allow",
        "commit_sha": None,
    }
    if not changed:
        sha = create_commit(repo_path, message)
        result["commit_sha"] = sha
        return result

    diffs = diff_service.get_diffs(repo_path, "HEAD")
    result["diffs"] = [
        {"prompt_id": d.prompt_id, "operators": d.operators, "distance": d.distance, "risk_score": d.risk_score}
        for d in diffs
    ]
    risk_result = risk_service.compute(diffs)
    result["risk_score"] = risk_result["score"]
    result["risk_level"] = risk_result["level"]
    result["explanations"] = risk_result.get("explanations", [])

    if result["risk_level"] == "high" and not allow_high_risk:
        result["decision"] = "block"
        return result

    out = commit_service(repo_path, message, allow_high_risk=allow_high_risk)
    result["commit_sha"] = out.sha
    result["blocked_by"] = out.blocked_by
    if out.blocked_by:
        result["decision"] = "block"
        result["block_message"] = out.message
    elif not out.sha:
        result["decision"] = "block"
    else:
        result["git_note"] = out.git_note
        result["version_summary"] = out.version_summary
    return result
