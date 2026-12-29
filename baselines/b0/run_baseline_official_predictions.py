#!/usr/bin/env python3
"""Official B0/B1/B2 baseline predictions on the frozen 588-job PromptVer matrix.

Does NOT use human/reference/intended labels.
Does NOT modify frozen PromptVer classifier or PromptVer predictions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env", override=True)
except ImportError:
    pass

from run_b2_baseline_simple_llm import (  # noqa: E402
    N_RUNS,
    SYSTEM_PROMPT,
    TEMPERATURE,
    USER_TEMPLATE,
    VALID_LABELS,
    _b2_job_concurrency,
    _b2_run_concurrency,
    build_client_and_model,
    majority_from_runs,
    normalize_run,
    run_one_completion,
)

_EVAL = _ROOT / "evaluation"
_BASE_DIR = _EVAL / "baselines"
_FREEZE_PATH = _EVAL / "baseline_prediction_freeze.json"
_LEV_FREEZE_PATH = _BASE_DIR / "levenshtein_freeze.json"
_SMOKE_OUT = _BASE_DIR / "direct_llm_smoke.jsonl"
_WRITE_LOCK = threading.Lock()

_JOB_FILES = {
    "TREC": _EVAL / "promptver_prediction_jobs_trec.jsonl",
    "DBPedia": _EVAL / "promptver_prediction_jobs_dbpedia.jsonl",
    "XSum": _EVAL / "promptver_prediction_jobs_xsum.jsonl",
    "SchemaBench": _EVAL / "promptver_prediction_jobs_schemabench.jsonl",
}
_B1_OUT = {
    "TREC": _BASE_DIR / "direct_llm_trec.jsonl",
    "DBPedia": _BASE_DIR / "direct_llm_dbpedia.jsonl",
    "XSum": _BASE_DIR / "direct_llm_xsum.jsonl",
    "SchemaBench": _BASE_DIR / "direct_llm_schemabench.jsonl",
}
_EXPECTED_N = {"TREC": 164, "DBPedia": 164, "XSum": 152, "SchemaBench": 108}
_EXPECTED_UNIQUE = {"TREC": 41, "DBPedia": 41, "XSum": 38, "SchemaBench": 36}
_FORBIDDEN_USER_FRAGMENTS = (
    "changed_components",
    "edit_operator",
    "task_family",
    "capability_tier",
    "executor_family",
    "intended_semver",
    "annotator_label",
    "bertscore",
    "bleurt",
    "valid_old_contract",
    "runtime_impact",
    "contract-validation",
    "observed regression",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_hash() -> str | None:
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=str(_ROOT),
                stderr=subprocess.DEVNULL,
            )
            .decode()
            .strip()
        )
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return None


def _load_jobs(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]


def load_all_jobs() -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for task, path in _JOB_FILES.items():
        rows = _load_jobs(path)
        if len(rows) != _EXPECTED_N[task]:
            raise RuntimeError(f"{task}: expected {_EXPECTED_N[task]} jobs, got {len(rows)}")
        jobs.extend(rows)
    if len(jobs) != 588:
        raise RuntimeError(f"expected 588 jobs, got {len(jobs)}")
    return jobs


def _job_key(job: dict[str, Any]) -> tuple[str, str, str]:
    return (job["edit_id"], job["dataset"], job["executor_model"])


def _append(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as wf:
        wf.write(json.dumps(obj, ensure_ascii=False) + "\n")
        wf.flush()


def _done_keys(path: Path) -> set[tuple[str, str, str]]:
    done: set[tuple[str, str, str]] = set()
    if not path.is_file():
        return done
    for line in path.open(encoding="utf-8"):
        if not line.strip():
            continue
        try:
            o = json.loads(line)
            done.add((o["edit_id"], o["dataset"], o["executor_model"]))
        except (json.JSONDecodeError, KeyError):
            continue
    return done


def _normalized_levenshtein(old_t: str, new_t: str) -> float:
    try:
        import Levenshtein  # type: ignore
    except ImportError as e:
        raise ImportError("python-Levenshtein is required for B2") from e
    mx = max(len(old_t), len(new_t), 1)
    return float(Levenshtein.distance(old_t, new_t)) / float(mx)


def unique_edits_from_jobs(jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One row per (edit_id, dataset) with rendered prompts."""
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for job in jobs:
        key = (job["edit_id"], job["dataset"])
        ci = job["classifier_input"]
        old_t = ci["old_rendered_prompt"]
        new_t = ci["new_rendered_prompt"]
        if key in by_key:
            prev = by_key[key]
            if prev["old_rendered_prompt"] != old_t or prev["new_rendered_prompt"] != new_t:
                raise RuntimeError(f"prompt mismatch across executors for {key}")
            continue
        by_key[key] = {
            "edit_id": job["edit_id"],
            "dataset": job["dataset"],
            "old_rendered_prompt": old_t,
            "new_rendered_prompt": new_t,
        }
    edits = list(by_key.values())
    if len(edits) != 156:
        raise RuntimeError(f"expected 156 unique edits, got {len(edits)}")
    counts = Counter(e["dataset"] for e in edits)
    for ds, n in _EXPECTED_UNIQUE.items():
        if counts[ds] != n:
            raise RuntimeError(f"{ds}: expected {n} unique edits, got {counts[ds]}")
    return edits


def assign_tertile_label(dist: float, q1: float, q2: float) -> str:
    """Deterministic tie rule matching evaluate_labeler_validity.levenshtein_baseline_labels:
    dist <= q1 → PATCH; dist > q2 → MAJOR; else MINOR.
    Values exactly on q1 → PATCH; exactly on q2 → MINOR.
    """
    if dist <= q1:
        return "PATCH"
    if dist > q2:
        return "MAJOR"
    return "MINOR"


def generate_b0(jobs: list[dict[str, Any]]) -> Path:
    out = _BASE_DIR / "always_patch.jsonl"
    _BASE_DIR.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as wf:
        for job in jobs:
            wf.write(
                json.dumps(
                    {
                        "edit_id": job["edit_id"],
                        "dataset": job["dataset"],
                        "executor_model": job["executor_model"],
                        "predicted_semver": "PATCH",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    return out


def generate_b2(jobs: list[dict[str, Any]]) -> tuple[Path, dict[str, Any]]:
    edits = unique_edits_from_jobs(jobs)
    edit_rows: list[dict[str, Any]] = []
    dists: list[float] = []
    for e in edits:
        d = _normalized_levenshtein(e["old_rendered_prompt"], e["new_rendered_prompt"])
        dists.append(d)
        edit_rows.append(
            {
                "edit_id": e["edit_id"],
                "dataset": e["dataset"],
                "normalized_levenshtein": d,
            }
        )

    arr = np.asarray(dists, dtype=float)
    q1, q2 = (float(x) for x in np.quantile(arr, [1 / 3, 2 / 3]))
    for row in edit_rows:
        row["predicted_semver"] = assign_tertile_label(row["normalized_levenshtein"], q1, q2)

    label_by_edit = {
        (r["edit_id"], r["dataset"]): r["predicted_semver"] for r in edit_rows
    }
    dist_by_edit = {
        (r["edit_id"], r["dataset"]): r["normalized_levenshtein"] for r in edit_rows
    }

    out = _BASE_DIR / "levenshtein.jsonl"
    with out.open("w", encoding="utf-8") as wf:
        for job in jobs:
            key = (job["edit_id"], job["dataset"])
            wf.write(
                json.dumps(
                    {
                        "edit_id": job["edit_id"],
                        "dataset": job["dataset"],
                        "executor_model": job["executor_model"],
                        "predicted_semver": label_by_edit[key],
                        "normalized_levenshtein": dist_by_edit[key],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    edit_dist = Counter(r["predicted_semver"] for r in edit_rows)
    expanded_dist = Counter(
        label_by_edit[(j["edit_id"], j["dataset"])] for j in jobs
    )
    # Histogram buckets for audit (label-free)
    hist_edges = [0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0]
    hist_counts = []
    for i in range(len(hist_edges) - 1):
        lo, hi = hist_edges[i], hist_edges[i + 1]
        c = int(np.sum((arr >= lo) & (arr < hi if i < len(hist_edges) - 2 else arr <= hi)))
        hist_counts.append({"lo": lo, "hi": hi, "n": c})

    freeze = {
        "distance_implementation": (
            "python-Levenshtein.distance(old, new) / max(len(old), len(new), 1) "
            "— same as evaluate_labeler_validity.load_levenshtein_map"
        ),
        "distance_function_module": "evaluate_labeler_validity.load_levenshtein_map / Levenshtein.distance",
        "distance_type": "normalized",
        "n_unique_edits": 156,
        "unique_edits_by_dataset": dict(_EXPECTED_UNIQUE),
        "q1": q1,
        "q2": q2,
        "quantile_method": "numpy.quantile(distances, [1/3, 2/3]) over 156 unique-edit distances",
        "tie_handling": (
            "dist <= q1 → PATCH; dist > q2 → MAJOR; else MINOR "
            "(exact q1 → PATCH; exact q2 → MINOR). "
            "Matches evaluate_labeler_validity.levenshtein_baseline_labels."
        ),
        "edit_level_label_distribution": {k: edit_dist[k] for k in VALID_LABELS},
        "expanded_label_distribution": {k: expanded_dist[k] for k in VALID_LABELS},
        "distance_summary": {
            "min": float(arr.min()),
            "max": float(arr.max()),
            "mean": float(arr.mean()),
            "median": float(np.median(arr)),
            "std": float(arr.std(ddof=0)),
        },
        "distance_histogram": hist_counts,
        "edit_level_distances": edit_rows,
        "labels_used_for_thresholds": False,
        "human_reference_intended_labels_used": False,
        "thresholds_computed_on": "156 unique edits (not 588 executor-expanded jobs)",
    }
    _LEV_FREEZE_PATH.write_text(
        json.dumps(freeze, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return out, freeze


def write_baseline_freeze(b2_freeze: dict[str, Any], judge_model: str) -> dict[str, Any]:
    job_hashes = {name: _sha256_file(path) for name, path in _JOB_FILES.items()}
    freeze = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_hash(),
        "prediction_job_file_sha256": job_hashes,
        "baselines": ["B0_Always_PATCH", "B1_Direct_LLM", "B2_Levenshtein_tertiles"],
        "baseline_definitions": {
            "B0_Always_PATCH": {
                "prediction": "PATCH for every job",
                "inputs": "none",
                "api": False,
            },
            "B1_Direct_LLM": {
                "implementation": "run_b2_baseline_simple_llm.py",
                "inputs": [
                    "OLD rendered prompt",
                    "NEW rendered prompt",
                    "exact executor model ID",
                ],
                "forbidden_inputs": [
                    "task_family",
                    "changed_components",
                    "edit_operator",
                    "structured OLD/NEW components",
                    "executor family",
                    "capability tier",
                    "runtime/contract/BERTScore/BLEURT/drift",
                    "human/reference/intended labels",
                ],
                "system_prompt_source": "run_b2_baseline_simple_llm.SYSTEM_PROMPT",
                "user_template_source": "run_b2_baseline_simple_llm.USER_TEMPLATE",
                "judge_model_deployment": judge_model,
                "temperature": TEMPERATURE,
                "n_runs": N_RUNS,
                "majority_vote_rule": (
                    "majority over PATCH/MINOR/MAJOR among successful runs; "
                    "ties broken by higher severity (MAJOR > MINOR > PATCH); "
                    "all-ERROR → ERROR"
                ),
                "application_level_cache_as_independent_runs": False,
            },
            "B2_Levenshtein_tertiles": {
                "distance": b2_freeze["distance_implementation"],
                "distance_type": "normalized",
                "thresholds_from": "156 unique edits",
                "q1": b2_freeze["q1"],
                "q2": b2_freeze["q2"],
                "tie_handling": b2_freeze["tie_handling"],
                "expansion": "edit-level label copied to all executor rows for that edit",
            },
        },
        "B1_judge_model_deployment": judge_model,
        "B1_temperature": TEMPERATURE,
        "B1_runs": N_RUNS,
        "B1_majority_vote_rule": (
            "majority over PATCH/MINOR/MAJOR among successful runs; "
            "ties broken by higher severity (MAJOR > MINOR > PATCH); "
            "all-ERROR → ERROR"
        ),
        "B2_distance_definition": b2_freeze["distance_implementation"],
        "B2_frozen_cutpoints": {"q1": b2_freeze["q1"], "q2": b2_freeze["q2"]},
        "B2_levenshtein_freeze_path": str(
            _LEV_FREEZE_PATH.relative_to(_ROOT)
        ).replace("\\", "/"),
        "total_jobs": 588,
        "unique_edits": 156,
        "expected_B1_judge_calls": 588 * N_RUNS,
        "human_labels_not_used": True,
        "reference_intended_labels_not_used": True,
        "runtime_outputs_not_used": True,
        "promptver_classifier_and_predictions_unmodified": True,
        "note": "Do not modify baseline definitions after this freeze for this run.",
    }
    _FREEZE_PATH.write_text(
        json.dumps(freeze, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return freeze


def build_b1_user_content(job: dict[str, Any]) -> str:
    ci = job["classifier_input"]
    old_t = ci["old_rendered_prompt"]
    new_t = ci["new_rendered_prompt"]
    model_id = job["executor_model"]
    if not isinstance(old_t, str) or not isinstance(new_t, str):
        raise RuntimeError(f"missing rendered prompts for {_job_key(job)}")
    user = USER_TEMPLATE.format(
        model_id=model_id, old_prompt_text=old_t, new_prompt_text=new_t
    )
    low = user.lower()
    for frag in _FORBIDDEN_USER_FRAGMENTS:
        if frag in low:
            raise RuntimeError(f"leakage fragment {frag!r} in B1 user prompt")
    # Ensure PromptVer structured blobs are not present
    if "changed_components" in user or "edit_operator" in user:
        raise RuntimeError("PromptVer metadata leaked into B1 user prompt")
    return user


def audit_b1_prompt() -> None:
    """Confirm SYSTEM_PROMPT remains a generic SemVer judge (no PromptVer structure)."""
    low = SYSTEM_PROMPT.lower()
    for frag in (
        "changed_components",
        "edit_operator",
        "capability_tier",
        "task_family",
        "promptver",
    ):
        if frag in low:
            raise RuntimeError(f"B1 SYSTEM_PROMPT contains forbidden fragment {frag!r}")
    for required in ("PATCH", "MINOR", "MAJOR", "backward"):
        if required.lower() not in low and required not in SYSTEM_PROMPT:
            raise RuntimeError(f"B1 SYSTEM_PROMPT missing expected concept {required!r}")
    print("B1 prompt audit: PASS (generic SemVer; no PromptVer structure)")


def predict_b1_job(
    job: dict[str, Any],
    client: Any | None,
    judge_model: str,
    *,
    parallel_runs: bool,
) -> dict[str, Any]:
    user_content = build_b1_user_content(job)
    run_conc = _b2_run_concurrency() if parallel_runs else 1
    run_records: list[dict[str, Any]] = []
    failed_slots = 0
    parse_fail = 0

    if run_conc <= 1:
        for _ in range(N_RUNS):
            parsed, raw, _usage = run_one_completion(client, user_content, judge_model)
            if raw.startswith("<API error:"):
                failed_slots += 1
            rec = normalize_run(parsed, raw)
            if rec["label"] == "ERROR" and not raw.startswith("<API error:"):
                parse_fail += 1
            run_records.append(rec)
    else:

        def _one(_i: int) -> tuple[dict[str, Any] | None, str, dict[str, int] | None]:
            return run_one_completion(None, user_content, judge_model)

        with ThreadPoolExecutor(max_workers=run_conc) as ex:
            batch = list(ex.map(_one, range(N_RUNS)))
        for parsed, raw, _usage in batch:
            if raw.startswith("<API error:"):
                failed_slots += 1
            rec = normalize_run(parsed, raw)
            if rec["label"] == "ERROR" and not raw.startswith("<API error:"):
                parse_fail += 1
            run_records.append(rec)

    final_label, counts = majority_from_runs(run_records)
    return {
        "edit_id": job["edit_id"],
        "dataset": job["dataset"],
        "executor_model": job["executor_model"],
        "predicted_semver": final_label,
        "vote_counts": {k: counts[k] for k in ("PATCH", "MINOR", "MAJOR")},
        "runs": run_records,
        "judge_model": judge_model,
        "temperature": TEMPERATURE,
        "n_runs": N_RUNS,
        "failed_run_slots": failed_slots,
        "parse_failures": parse_fail,
    }


def run_b1_smoke(client: Any, judge_model: str) -> dict[str, Any]:
    smoke_jobs = []
    for task, path in _JOB_FILES.items():
        jobs = _load_jobs(path)
        smoke_jobs.append(jobs[0])

    if _SMOKE_OUT.exists():
        _SMOKE_OUT.unlink()

    results = []
    api_fail = 0
    bad = 0
    for job in smoke_jobs:
        # Leakage check on constructed input before call
        user = build_b1_user_content(job)
        assert job["executor_model"] in user
        assert "changed_components" not in user
        out = predict_b1_job(job, client, judge_model, parallel_runs=False)
        _append(_SMOKE_OUT, out)
        results.append(out)
        api_fail += int(out.get("failed_run_slots") or 0)
        if out["predicted_semver"] not in VALID_LABELS:
            bad += 1
        if len(out["runs"]) != 3:
            bad += 1
        if out["executor_model"] != job["executor_model"]:
            bad += 1
        for r in out["runs"]:
            if r.get("label") not in VALID_LABELS:
                bad += 1

    ok = api_fail == 0 and bad == 0
    return {
        "ok": ok,
        "n_jobs": 4,
        "n_calls": 12,
        "api_failures": api_fail,
        "issues": bad,
        "results_summary": [
            {
                "dataset": r["dataset"],
                "edit_id": r["edit_id"],
                "executor_model": r["executor_model"],
                "predicted_semver": r["predicted_semver"],
                "vote_counts": r["vote_counts"],
            }
            for r in results
        ],
    }


def _task_file_stats(out_path: Path) -> dict[str, Any]:
    rows = [json.loads(l) for l in out_path.open(encoding="utf-8") if l.strip()]
    dist: Counter[str] = Counter(r["predicted_semver"] for r in rows)
    api = sum(int(r.get("failed_run_slots") or 0) for r in rows)
    parse = sum(int(r.get("parse_failures") or 0) for r in rows)
    err = sum(1 for r in rows if r["predicted_semver"] not in VALID_LABELS)
    dis = sum(1 for r in rows if _is_disagreement(r))
    return {
        "n": len(rows),
        "distribution": {k: dist[k] for k in VALID_LABELS},
        "api_failures": api,
        "parse_failures": parse,
        "error_final_labels": err,
        "majority_disagreements": dis,
    }


def run_b1_full(client: Any, judge_model: str) -> dict[str, Any]:
    stats: dict[str, Any] = {
        "by_task": {},
        "judge_calls_attempted": 0,
        "api_failures": 0,
        "parse_failures": 0,
        "error_final_labels": 0,
        "majority_disagreements": 0,
        "overall_distribution": {k: 0 for k in VALID_LABELS},
    }
    job_conc = _b2_job_concurrency()
    print(
        f"B1 full run parallelism: B2_RUN_CONCURRENCY={_b2_run_concurrency()} "
        f"B2_JOB_CONCURRENCY={job_conc}",
        flush=True,
    )

    for task, path in _JOB_FILES.items():
        jobs = _load_jobs(path)
        out_path = _B1_OUT[task]
        done = _done_keys(out_path)
        pending = [j for j in jobs if _job_key(j) not in done]
        print(
            f"[{task}] {len(done)} already done, {len(pending)} pending -> {out_path.name}",
            flush=True,
        )

        def _process(job: dict[str, Any]) -> dict[str, Any]:
            return predict_b1_job(
                job, None if job_conc > 1 else client, judge_model, parallel_runs=True
            )

        if pending and job_conc <= 1:
            for i, job in enumerate(pending, 1):
                out = _process(job)
                with _WRITE_LOCK:
                    _append(out_path, out)
                if i % 20 == 0 or i == len(pending):
                    print(f"  [{task}] {i}/{len(pending)}", flush=True)
        elif pending:
            with ThreadPoolExecutor(max_workers=job_conc) as ex:
                futs = {ex.submit(_process, j): j for j in pending}
                done_n = 0
                for fut in as_completed(futs):
                    out = fut.result()
                    with _WRITE_LOCK:
                        _append(out_path, out)
                    done_n += 1
                    if done_n % 20 == 0 or done_n == len(pending):
                        print(f"  [{task}] {done_n}/{len(pending)}", flush=True)

        task_stats = _task_file_stats(out_path)
        stats["by_task"][task] = task_stats
        stats["api_failures"] += task_stats["api_failures"]
        stats["parse_failures"] += task_stats["parse_failures"]
        stats["error_final_labels"] += task_stats["error_final_labels"]
        stats["majority_disagreements"] += task_stats["majority_disagreements"]
        stats["judge_calls_attempted"] += task_stats["n"] * N_RUNS

    overall: Counter[str] = Counter()
    for path in _B1_OUT.values():
        for line in path.open(encoding="utf-8"):
            if not line.strip():
                continue
            o = json.loads(line)
            overall[o["predicted_semver"]] += 1
    stats["overall_distribution"] = {
        k: overall[k] for k in list(VALID_LABELS) + ["ERROR"]
    }
    stats["n_predictions"] = sum(overall.values())
    return stats


def _is_disagreement(out: dict[str, Any]) -> bool:
    vc = out.get("vote_counts") or {}
    nonzero = sum(1 for k in VALID_LABELS if int(vc.get(k, 0)) > 0)
    return nonzero > 1


def integrity_check(jobs: list[dict[str, Any]], b2_freeze: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []

    # B0
    b0_path = _BASE_DIR / "always_patch.jsonl"
    b0 = [json.loads(l) for l in b0_path.open(encoding="utf-8") if l.strip()]
    if len(b0) != 588:
        issues.append(f"B0 rows {len(b0)} != 588")
    if any(r["predicted_semver"] != "PATCH" for r in b0):
        issues.append("B0 non-PATCH present")
    b0_keys = {(r["edit_id"], r["dataset"], r["executor_model"]) for r in b0}
    job_keys = {_job_key(j) for j in jobs}
    if b0_keys != job_keys:
        issues.append("B0 keys mismatch job matrix")

    # B2
    b2_path = _BASE_DIR / "levenshtein.jsonl"
    b2 = [json.loads(l) for l in b2_path.open(encoding="utf-8") if l.strip()]
    if len(b2) != 588:
        issues.append(f"B2 rows {len(b2)} != 588")
    if len(b2_freeze.get("edit_level_distances") or []) != 156:
        issues.append("B2 unique distances != 156")
    by_edit: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in b2:
        by_edit[(r["edit_id"], r["dataset"])].add(r["predicted_semver"])
    for k, labs in by_edit.items():
        if len(labs) != 1:
            issues.append(f"B2 inconsistent labels across executors for {k}: {labs}")
            break
    b2_keys = {(r["edit_id"], r["dataset"], r["executor_model"]) for r in b2}
    if b2_keys != job_keys:
        issues.append("B2 keys mismatch job matrix")
    if b2_freeze.get("human_reference_intended_labels_used"):
        issues.append("B2 freeze claims label use")

    # B1
    b1_all: list[dict[str, Any]] = []
    for task, path in _B1_OUT.items():
        if not path.is_file():
            issues.append(f"missing B1 file {path.name}")
            continue
        rows = [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]
        if len(rows) != _EXPECTED_N[task]:
            issues.append(f"B1 {task} rows {len(rows)} != {_EXPECTED_N[task]}")
        b1_all.extend(rows)
    if len(b1_all) != 588:
        issues.append(f"B1 total {len(b1_all)} != 588")
    b1_keys = {(r["edit_id"], r["dataset"], r["executor_model"]) for r in b1_all}
    if len(b1_keys) != len(b1_all):
        issues.append("B1 duplicate (edit_id, executor_model) keys")
    if b1_keys != job_keys:
        issues.append("B1 keys mismatch job matrix")
    for r in b1_all:
        if r.get("predicted_semver") not in VALID_LABELS:
            issues.append(f"B1 invalid final label {r.get('predicted_semver')}")
            break
        if int(r.get("n_runs") or 0) != 3 or len(r.get("runs") or []) != 3:
            issues.append("B1 run count != 3")
            break
        if r.get("judge_model") != "<ANON>":
            issues.append("B1 judge_model mismatch")
            break
        if float(r.get("temperature", -1)) != 0:
            issues.append("B1 temperature != 0")
            break

    return {
        "ok": len(issues) == 0,
        "issues": issues,
        "b0_n": len(b0),
        "b2_n": len(b2),
        "b1_n": len(b1_all),
        "b2_unique_distances": len(b2_freeze.get("edit_level_distances") or []),
    }


def write_summary(
    freeze: dict[str, Any],
    b2_freeze: dict[str, Any],
    smoke: dict[str, Any],
    b1_stats: dict[str, Any],
    integrity: dict[str, Any],
) -> Path:
    b0 = [json.loads(l) for l in (_BASE_DIR / "always_patch.jsonl").open(encoding="utf-8") if l.strip()]
    b0_dist = Counter(r["predicted_semver"] for r in b0)
    summary = {
        "freeze_path": str(_FREEZE_PATH.relative_to(_ROOT)).replace("\\", "/"),
        "B0": {
            "predictions": len(b0),
            "distribution": {k: b0_dist[k] for k in VALID_LABELS},
        },
        "B1": {
            "predictions": b1_stats.get("n_predictions"),
            "judge_calls": b1_stats.get("judge_calls_attempted"),
            "api_failures": b1_stats.get("api_failures"),
            "parse_failures": b1_stats.get("parse_failures"),
            "majority_disagreements": b1_stats.get("majority_disagreements"),
            "error_final_labels": b1_stats.get("error_final_labels"),
            "by_dataset": b1_stats.get("by_task"),
            "overall_distribution": b1_stats.get("overall_distribution"),
            "smoke": smoke,
        },
        "B2": {
            "unique_distances": b2_freeze["n_unique_edits"],
            "distance_type": b2_freeze["distance_type"],
            "q1": b2_freeze["q1"],
            "q2": b2_freeze["q2"],
            "edit_level_distribution": b2_freeze["edit_level_label_distribution"],
            "expanded_predictions": 588,
            "expanded_distribution": b2_freeze["expanded_label_distribution"],
        },
        "integrity": integrity,
        "leakage_status": "PASS — no human/reference/intended/runtime labels used",
        "git_commit": freeze.get("git_commit"),
    }
    out = _BASE_DIR / "baseline_official_run_summary.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        choices=("freeze_b0_b2", "smoke", "full", "all", "integrity"),
        default="all",
    )
    args = parser.parse_args()

    jobs = load_all_jobs()
    audit_b1_prompt()

    if args.stage in ("freeze_b0_b2", "all"):
        print("Generating B0 Always-PATCH…", flush=True)
        generate_b0(jobs)
        print("Generating B2 Levenshtein (156 unique edits)…", flush=True)
        _, b2_freeze = generate_b2(jobs)
        built = build_client_and_model(quiet=False)
        judge = built[1] if built else "<ANON>"
        # Force freeze to record the PromptVer judge deployment name even if
        # credentials resolve differently — official requirement.
        judge_model = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "").strip() or (
            judge if judge == "<ANON>" else "<ANON>"
        )
        freeze = write_baseline_freeze(b2_freeze, judge_model)
        print(
            f"Freeze written: {_FREEZE_PATH}  q1={b2_freeze['q1']:.6f} q2={b2_freeze['q2']:.6f}",
            flush=True,
        )
        print(
            f"B2 edit-level dist: {b2_freeze['edit_level_label_distribution']}",
            flush=True,
        )

    if args.stage == "freeze_b0_b2":
        return 0

    if args.stage in ("smoke", "full", "all"):
        built = build_client_and_model(quiet=False)
        if built is None:
            print("ERROR: no API credentials for B1", file=sys.stderr)
            return 1
        client, resolved = built
        judge_model = (
            os.environ.get("AZURE_OPENAI_DEPLOYMENT", "").strip() or resolved
        )
        if judge_model != "<ANON>":
            print(
                f"WARNING: resolved judge={judge_model!r}; forcing <ANON> "
                "to match PromptVer freeze.",
                flush=True,
            )
            judge_model = "<ANON>"

        print("B1 smoke (4 jobs × 3 = 12 calls)…", flush=True)
        smoke = run_b1_smoke(client, judge_model)
        print(json.dumps(smoke, indent=2), flush=True)
        if not smoke["ok"]:
            print("SMOKE FAILED — STOP", file=sys.stderr)
            return 2
        print("Smoke PASS", flush=True)

        if args.stage == "smoke":
            return 0

        print("B1 full run (588 × 3 = 1764 calls)…", flush=True)
        b1_stats = run_b1_full(client, judge_model)
        b2_freeze = json.loads(_LEV_FREEZE_PATH.read_text(encoding="utf-8"))
        freeze = json.loads(_FREEZE_PATH.read_text(encoding="utf-8"))
        integrity = integrity_check(jobs, b2_freeze)
        summary_path = write_summary(freeze, b2_freeze, smoke, b1_stats, integrity)
        print(json.dumps({"integrity": integrity, "summary": str(summary_path)}, indent=2))
        if not integrity["ok"]:
            print("INTEGRITY FAILED", file=sys.stderr)
            return 3
        return 0

    if args.stage == "integrity":
        b2_freeze = json.loads(_LEV_FREEZE_PATH.read_text(encoding="utf-8"))
        integrity = integrity_check(jobs, b2_freeze)
        print(json.dumps(integrity, indent=2))
        return 0 if integrity["ok"] else 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
