# -*- coding: utf-8 -*-
"""Build B1.5 jobs, audit, smoke, then full execution."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[3]
_OUT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
if str(_OUT) not in sys.path:
    sys.path.insert(0, str(_OUT))

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env", override=True)
except ImportError:
    pass

from b15_core import (  # noqa: E402
    CLASSIFIER_SYSTEM_PROMPT_B15,
    PRIVATE_JUDGE_DEPLOYMENT,
    PUBLIC_JUDGE_NAME,
    audit_b15_vs_full,
    format_user_message_b15,
    leakage_scan,
    make_b15_classifier_input,
    normalize_classifier_run_v2,
    sha256_obj,
    sha256_text,
)

if __name__ == "__main__" and "--help" in sys.argv:
    print("Usage: python baselines/b15/run_b15.py")
    print("B1.5 parser imports from baselines/b15/b15_core.py.")
    raise SystemExit(0)

from openai import APIStatusError, AuthenticationError  # noqa: E402
from run_b2_baseline import (  # noqa: E402
    API_ATTEMPTS,
    API_SLEEP_AFTER_FAIL,
    N_RUNS,
    TEMPERATURE,
    VALID_LABELS,
    _b2_job_concurrency,
    _b2_run_concurrency,
    _thread_local_client_bundle,
    build_client_and_model,
    majority_from_runs,
    parse_model_json,
)

MAX_TOKENS = 1400
_WRITE_LOCK = threading.Lock()
_JOB_FILES = [
    _ROOT / "evaluation/promptver_prediction_jobs_trec.jsonl",
    _ROOT / "evaluation/promptver_prediction_jobs_dbpedia.jsonl",
    _ROOT / "evaluation/promptver_prediction_jobs_xsum.jsonl",
    _ROOT / "evaluation/promptver_prediction_jobs_schemabench.jsonl",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    with _WRITE_LOCK:
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()


def load_full_jobs() -> list[dict[str, Any]]:
    jobs = []
    for p in _JOB_FILES:
        jobs.extend(load_jsonl(p))
    jobs.sort(key=lambda j: (j["dataset"], j["edit_id"], j["executor_model"]))
    return jobs


def build_jobs() -> list[dict[str, Any]]:
    full = load_full_jobs()
    assert len(full) == 588, len(full)
    out = []
    leak_issues = []
    integ_issues = []
    for j in full:
        full_ci = j["classifier_input"]
        b15_ci = make_b15_classifier_input(full_ci)
        leak_issues.extend(leakage_scan(b15_ci))
        integ_issues.extend(audit_b15_vs_full(full_ci, b15_ci))
        msg = format_user_message_b15(b15_ci)
        # ensure removed fields not in message header
        header = msg.split("=== RENDERED")[0]
        for frag in (
            "task_family",
            "changed_components",
            "edit_operator",
            "capability_tier",
            "STRUCTURED",
        ):
            if frag in header or (frag == "STRUCTURED" and "STRUCTURED OLD" in msg):
                integ_issues.append(f"message contains {frag}")
        out.append(
            {
                "dataset": j["dataset"],
                "edit_id": j["edit_id"],
                "executor_model": j["executor_model"],
                "baseline": "B1.5_hierarchy_only",
                "classifier_input": b15_ci,
                "user_message_sha256": sha256_text(msg),
                "ci_sha256": sha256_obj(b15_ci),
            }
        )
    if leak_issues or integ_issues:
        (_OUT / "b15_pre_execution_audit_FAIL.json").write_text(
            json.dumps(
                {
                    "n_leak": len(leak_issues),
                    "n_integ": len(integ_issues),
                    "leak_sample": leak_issues[:20],
                    "integ_sample": integ_issues[:20],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        raise SystemExit("B1.5 leakage/integrity FAIL — STOP")
    write_jsonl(_OUT / "b15_jobs.jsonl", out)
    design = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "baseline": "B1.5_hierarchy_only",
        "public_judge_name": PUBLIC_JUDGE_NAME,
        "private_judge_deployment": PRIVATE_JUDGE_DEPLOYMENT,
        "temperature": TEMPERATURE,
        "n_runs": N_RUNS,
        "kept_fields": ["old_rendered_prompt", "new_rendered_prompt", "executor.model_id"],
        "removed_fields": [
            "task_family",
            "changed_components",
            "edit_operator",
            "structured old/new",
            "capability_tier",
            "executor.family",
        ],
        "hierarchy": "BREAKING → EXTENSION → PRESERVATION",
        "n_jobs": len(out),
        "expected_judge_calls": len(out) * N_RUNS,
        "leakage_audit": "PASS",
        "integrity_audit": "PASS",
        "jobs_sha256": sha256_file(_OUT / "b15_jobs.jsonl"),
        "system_prompt_sha256": sha256_text(CLASSIFIER_SYSTEM_PROMPT_B15),
        "human_labels_used": False,
        "empirical_labels_classifier_input": False,
        "runtime_outputs_classifier_input": False,
        "execution_started": False,
    }
    (_OUT / "b15_design_freeze.json").write_text(
        json.dumps(design, indent=2) + "\n", encoding="utf-8"
    )
    print("B1.5 jobs built:", len(out), "audits PASS")
    return out


def run_one(client: Any | None, user_content: str, model_id: str) -> tuple[dict | None, str, dict | None]:
    if client is None:
        client, _ = _thread_local_client_bundle()
    last_err = None
    t0 = time.perf_counter()
    for attempt in range(API_ATTEMPTS):
        try:
            resp = client.chat.completions.create(
                model=model_id,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                messages=[
                    {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT_B15},
                    {"role": "user", "content": user_content},
                ],
            )
            raw = (resp.choices[0].message.content or "").strip()
            usage = None
            if resp.usage is not None:
                usage = {
                    "prompt_tokens": resp.usage.prompt_tokens,
                    "completion_tokens": resp.usage.completion_tokens,
                    "total_tokens": resp.usage.total_tokens,
                }
            latency_s = time.perf_counter() - t0
            return parse_model_json(raw), raw, {**(usage or {}), "latency_s": latency_s}
        except AuthenticationError as e:
            return None, f"<API error: {e!r}>", {"latency_s": time.perf_counter() - t0}
        except APIStatusError as e:
            if getattr(e, "status_code", None) == 401:
                return None, f"<API error: {e!r}>", {"latency_s": time.perf_counter() - t0}
            last_err = e
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
        except Exception as e:  # noqa: BLE001
            last_err = e
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
    return None, f"<API error: {last_err!r}>", {"latency_s": time.perf_counter() - t0}


def predict_one(job: dict, client: Any | None, judge: str) -> dict:
    ci = job["classifier_input"]
    user_content = format_user_message_b15(ci)
    run_conc = _b2_run_concurrency()
    runs = []
    usages = []
    failed = 0
    parse_fail = 0
    t_job0 = time.perf_counter()

    def _one(_i: int):
        return run_one(None if run_conc > 1 else client, user_content, judge)

    if run_conc <= 1:
        batch = [_one(i) for i in range(N_RUNS)]
    else:
        with ThreadPoolExecutor(max_workers=run_conc) as ex:
            batch = list(ex.map(_one, range(N_RUNS)))
    for parsed, raw, usage in batch:
        if raw.startswith("<API error:"):
            failed += 1
        elif parsed is None:
            parse_fail += 1
        rec = normalize_classifier_run_v2(parsed, raw)
        if usage:
            rec["usage"] = usage
            usages.append(usage)
        runs.append(rec)
    final, counts = majority_from_runs(runs)
    labels = [r.get("label") for r in runs if r.get("label") in VALID_LABELS]
    return {
        "dataset": job["dataset"],
        "edit_id": job["edit_id"],
        "executor_model": job["executor_model"],
        "baseline": "B1.5_hierarchy_only",
        "predicted_semver": final,
        "vote_counts": {k: counts[k] for k in ("PATCH", "MINOR", "MAJOR")},
        "runs": runs,
        "judge_public_name": PUBLIC_JUDGE_NAME,
        "judge_model": judge,
        "n_runs": N_RUNS,
        "temperature": TEMPERATURE,
        "failed_run_slots": failed,
        "parse_fail_slots": parse_fail,
        "unanimous": len(set(labels)) == 1 and len(labels) == N_RUNS,
        "end_to_end_latency_s": time.perf_counter() - t_job0,
        "usage_per_run": usages,
        "user_message_sha256": job.get("user_message_sha256"),
    }


def run_jobs(jobs: list[dict], client, judge: str, out_path: Path, label: str) -> list[dict]:
    done = {}
    for r in load_jsonl(out_path):
        k = (r["dataset"], r["edit_id"], r["executor_model"])
        if r.get("predicted_semver") in VALID_LABELS:
            done[k] = r
    pending = [
        j
        for j in jobs
        if (j["dataset"], j["edit_id"], j["executor_model"]) not in done
    ]
    print(f"{label}: {len(jobs)} jobs, {len(pending)} pending")
    job_conc = _b2_job_concurrency()

    def _do(j):
        return predict_one(j, None if job_conc > 1 else client, judge)

    if job_conc <= 1:
        for i, j in enumerate(pending, 1):
            r = _do(j)
            append_jsonl(out_path, r)
            if i % 10 == 0 or i == len(pending):
                print(f"  {label} {i}/{len(pending)} {r['predicted_semver']}")
    else:
        with ThreadPoolExecutor(max_workers=job_conc) as ex:
            futs = {ex.submit(_do, j): j for j in pending}
            n = 0
            for fut in as_completed(futs):
                r = fut.result()
                append_jsonl(out_path, r)
                n += 1
                if n % 20 == 0 or n == len(pending):
                    print(f"  {label} {n}/{len(pending)}")
    by = {(r["dataset"], r["edit_id"], r["executor_model"]): r for r in load_jsonl(out_path)}
    ordered = [by[(j["dataset"], j["edit_id"], j["executor_model"])] for j in jobs]
    write_jsonl(out_path, ordered)
    return ordered


def smoke_sample(jobs: list[dict]) -> list[dict]:
    by_ds = {}
    for j in jobs:
        by_ds.setdefault(j["dataset"], []).append(j)
    out = []
    for ds in sorted(by_ds):
        seen = set()
        for j in by_ds[ds]:
            if j["executor_model"] in seen:
                continue
            out.append(j)
            seen.add(j["executor_model"])
            if len(seen) >= 1:
                break
    return out


def summarize(preds: list[dict]) -> dict:
    return {
        "n_predictions": len(preds),
        "n_valid": sum(1 for r in preds if r.get("predicted_semver") in VALID_LABELS),
        "n_error": sum(1 for r in preds if r.get("predicted_semver") not in VALID_LABELS),
        "api_failed_run_slots": sum(int(r.get("failed_run_slots") or 0) for r in preds),
        "parse_failed_run_slots": sum(int(r.get("parse_fail_slots") or 0) for r in preds),
        "judge_calls_nominal": len(preds) * N_RUNS,
        "unanimous": sum(1 for r in preds if r.get("unanimous")),
        "non_unanimous": sum(
            1
            for r in preds
            if r.get("predicted_semver") in VALID_LABELS and not r.get("unanimous")
        ),
        "label_distribution": dict(Counter(r.get("predicted_semver") for r in preds)),
    }


def main() -> None:
    mode = os.environ.get("B15_MODE", "all")
    jobs = build_jobs()
    built = build_client_and_model(quiet=False)
    if built is None:
        raise SystemExit("no client")
    client, judge = built
    if judge != PRIVATE_JUDGE_DEPLOYMENT:
        print(f"WARNING resolved={judge}; forcing {PRIVATE_JUDGE_DEPLOYMENT}")
        judge = PRIVATE_JUDGE_DEPLOYMENT

    if mode in ("smoke", "all"):
        smoke_path = _OUT / "b15_smoke.jsonl"
        if smoke_path.exists():
            smoke_path.unlink()
        sm = smoke_sample(jobs)
        preds = run_jobs(sm, client, judge, smoke_path, "SMOKE")
        valid = sum(1 for r in preds if r["predicted_semver"] in VALID_LABELS)
        if valid < max(1, len(preds) // 2):
            raise SystemExit("SMOKE FAIL")
        print("SMOKE PASS")
        if mode == "smoke":
            return

    design = json.loads((_OUT / "b15_design_freeze.json").read_text(encoding="utf-8"))
    design["execution_started"] = True
    design["execution_started_utc"] = datetime.now(timezone.utc).isoformat()
    (_OUT / "b15_design_freeze.json").write_text(
        json.dumps(design, indent=2) + "\n", encoding="utf-8"
    )

    pred_path = _OUT / "b15_predictions.jsonl"
    if not pred_path.exists():
        pred_path.write_text("", encoding="utf-8")
    preds = run_jobs(jobs, client, judge, pred_path, "FULL")
    write_jsonl(
        _OUT / "b15_raw_runs.jsonl",
        [
            {
                "dataset": r["dataset"],
                "edit_id": r["edit_id"],
                "executor_model": r["executor_model"],
                "predicted_semver": r["predicted_semver"],
                "vote_counts": r["vote_counts"],
                "runs": r["runs"],
                "usage_per_run": r.get("usage_per_run"),
                "end_to_end_latency_s": r.get("end_to_end_latency_s"),
            }
            for r in preds
        ],
    )
    stats = summarize(preds)
    (_OUT / "b15_execution_summary.json").write_text(
        json.dumps(
            {
                "public_judge_name": PUBLIC_JUDGE_NAME,
                "private_judge_deployment": judge,
                "temperature": TEMPERATURE,
                "n_runs": N_RUNS,
                **stats,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    try:
        git_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=str(_ROOT), text=True
        ).strip()
    except Exception:
        git_commit = "unknown"
    freeze = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_commit,
        "public_judge_name": PUBLIC_JUDGE_NAME,
        "predictions_sha256": sha256_file(pred_path),
        "raw_runs_sha256": sha256_file(_OUT / "b15_raw_runs.jsonl"),
        "jobs_sha256": sha256_file(_OUT / "b15_jobs.jsonl"),
        "do_not_regenerate_for_poor_results": True,
        **stats,
    }
    (_OUT / "b15_freeze.json").write_text(json.dumps(freeze, indent=2) + "\n", encoding="utf-8")
    print("B1.5 freeze written", stats)


if __name__ == "__main__":
    main()
