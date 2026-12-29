# -*- coding: utf-8 -*-
"""Retrospective follow-up: B0/B1/B1.5/B2/B3 on the 44 repository cases.

Not part of the frozen evaluation. Does not modify frozen predictions.
B1 and B1.5 use the original prompts. Repository cases have no executor, so
model_id is the sentinel NO_EXECUTOR_ID. Labels, rationales, and artifact_scope
are not supplied.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(r"<ANON>\promptsemver")
BLIND = ROOT / "evaluation" / "promptver_blind_input"
V4_PRED = ROOT / "evaluation" / "promptver_v4_results" / "PROMPTVER_V4_PREDICTIONS.jsonl"
GT = Path(r"<ANON>\externalvalidation\evaluation\frozen_reference\EMPIRICAL_GROUND_TRUTH.csv")
LEV_FREEZE = ROOT / "evaluation" / "baselines" / "levenshtein_freeze.json"
OUT = Path(r"<ANON>\paper_audit\followup_experiments")
RAW_PATH = OUT / "repository_baseline_raw.jsonl"

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "b15"))
sys.path.insert(0, str(ROOT / "evaluation" / "final_nonhuman_completion" / "b15"))
sys.path.insert(0, str(ROOT / "evaluation" / "final_reviewer_completion" / "structural_baseline"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env", override=True)

import Levenshtein  # noqa: E402
from b15_core import (  # noqa: E402
    CLASSIFIER_SYSTEM_PROMPT_B15,
    format_user_message_b15,
    normalize_classifier_run_v2,
)
from b3_structural_checker import B3_RULESET_ID, classify_edit  # noqa: E402
from run_b2_baseline import (  # noqa: E402
    API_ATTEMPTS,
    API_SLEEP_AFTER_FAIL,
    N_RUNS,
    TEMPERATURE,
    majority_from_runs,
    parse_model_json,
)
from run_b2_baseline_simple_llm import (  # noqa: E402
    MAX_TOKENS as B1_MAX_TOKENS,
    SYSTEM_PROMPT as B1_SYSTEM,
    USER_TEMPLATE as B1_USER,
    build_client_and_model,
    normalize_run,
)

B15_MAX_TOKENS = 1400
MODEL_ID_SENTINEL = "NO_EXECUTOR_ID"
STUDY_LABEL = "retrospective_followup_not_frozen_evaluation"


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def assign_b2(dist: float, q1: float, q2: float) -> str:
    if dist <= q1:
        return "PATCH"
    if dist > q2:
        return "MAJOR"
    return "MINOR"


def call_chat(client: Any, model: str, system: str, user: str, max_tokens: int) -> tuple[str | None, dict[str, int] | None, str | None]:
    """Return (raw, usage, error_code). Error text never includes exception bodies."""
    last = "FAILED"
    for attempt in range(API_ATTEMPTS):
        try:
            resp = client.chat.completions.create(
                model=model,
                temperature=TEMPERATURE,
                max_tokens=max_tokens,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            raw = (resp.choices[0].message.content or "").strip()
            usage = None
            if resp.usage is not None:
                usage = {
                    "prompt_tokens": int(resp.usage.prompt_tokens or 0),
                    "completion_tokens": int(resp.usage.completion_tokens or 0),
                }
            return raw, usage, None
        except Exception as e:  # noqa: BLE001
            status = getattr(e, "status_code", None)
            last = f"{type(e).__name__}:{status}" if status is not None else type(e).__name__
            if last.startswith("AuthenticationError") or status == 401:
                return None, None, "AUTH_FAILED"
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
    return None, None, last


def predict_method(
    client: Any,
    model: str,
    method: str,
    system: str,
    user: str,
    max_tokens: int,
    normalizer,
) -> dict[str, Any]:
    runs = []
    prompt_tokens = 0
    completion_tokens = 0
    failed = 0
    for _ in range(N_RUNS):
        raw, usage, err = call_chat(client, model, system, user, max_tokens)
        if usage:
            prompt_tokens += usage["prompt_tokens"]
            completion_tokens += usage["completion_tokens"]
        if err or raw is None:
            failed += 1
            parsed = None
            raw_for_norm = "<API error: sanitized>"
            rec = normalizer(parsed, raw_for_norm)
            rec["error_code"] = err or "EMPTY"
            rec.pop("raw_response", None)
        else:
            parsed = parse_model_json(raw)
            rec = normalizer(parsed, raw)
            rec.pop("raw_response", None)
            if len(raw) > 4000:
                rec["raw_response_truncated"] = raw[:4000]
            else:
                rec["raw_response"] = raw
        runs.append(rec)
    label, counts = majority_from_runs(runs)
    return {
        "predicted_semver": label,
        "vote_counts": {k: counts[k] for k in ("PATCH", "MINOR", "MAJOR")},
        "votes": [r.get("label") for r in runs],
        "failed_run_slots": failed,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "runs": runs,
        "max_tokens": max_tokens,
        "method": method,
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cases = load_jsonl(BLIND / "PROMPTVER_CASES.jsonl")
    if len(cases) != 44 or len({c["case_id"] for c in cases}) != 44:
        raise SystemExit(f"expected 44 unique cases, got {len(cases)}")
    gt_rows = list(csv.DictReader(GT.open(encoding="utf-8")))
    if len(gt_rows) != 44 or len({r["case_id"] for r in gt_rows}) != 44:
        raise SystemExit("ground-truth case count is not 44 unique")
    gt = {r["case_id"]: r for r in gt_rows}
    v4_rows = load_jsonl(V4_PRED)
    if len(v4_rows) != 44 or len({r["case_id"] for r in v4_rows}) != 44:
        raise SystemExit("v4 prediction count is not 44 unique")
    v4 = {r["case_id"]: r for r in v4_rows}
    missing_gt = [c["case_id"] for c in cases if c["case_id"] not in gt]
    missing_v4 = [c["case_id"] for c in cases if c["case_id"] not in v4]
    if missing_gt or missing_v4:
        raise SystemExit(f"join gaps gt={missing_gt} v4={missing_v4}")

    lev = json.loads(LEV_FREEZE.read_text(encoding="utf-8"))
    q1, q2 = float(lev["q1"]), float(lev["q2"])

    done = {(r["case_id"], r["method"]) for r in load_jsonl(RAW_PATH) if r.get("status") == "SUCCESS"}
    client = None
    model = None
    llm_blocker = None
    if any((c["case_id"], m) not in done for c in cases for m in ("B1", "B1.5")):
        built = build_client_and_model(quiet=True)
        if built is None:
            llm_blocker = "NO_CLIENT"
        else:
            client, model = built

    prompt_tokens = 0
    completion_tokens = 0
    auth_failed = False
    for case in cases:
        cid = case["case_id"]
        old = (BLIND / case["old_prompt_path"]).read_text(encoding="utf-8")
        new = (BLIND / case["new_prompt_path"]).read_text(encoding="utf-8")
        old_hash = sha256_text(old)
        new_hash = sha256_text(new)
        if old_hash != case["old_sha256"] or new_hash != case["new_sha256"]:
            raise SystemExit(f"hash mismatch for {cid}")
        base = {
            "study_label": STUDY_LABEL,
            "case_id": cid,
            "repository": case["repository"],
            "old_sha256": old_hash,
            "new_sha256": new_hash,
            "old_chars": len(old),
            "new_chars": len(new),
            "old_empty": len(old) == 0,
            "new_empty": len(new) == 0,
            "conclusive": gt[cid]["conclusive"],
            "empirical_label": gt[cid]["empirical_label"],
            "source_cohort": gt[cid].get("source_cohort", ""),
        }
        # Deterministic methods are rewritten each full pass from artifacts; LLM rows resume.
        if (cid, "B0") not in done:
            row = {**base, "method": "B0", "status": "SUCCESS", "predicted_semver": "PATCH", "note": "always PATCH"}
            with RAW_PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            done.add((cid, "B0"))
        if (cid, "B2") not in done:
            dist = Levenshtein.distance(old, new) / max(len(old), len(new), 1)
            row = {
                **base,
                "method": "B2",
                "status": "SUCCESS",
                "predicted_semver": assign_b2(dist, q1, q2),
                "normalized_levenshtein": dist,
                "q1": q1,
                "q2": q2,
                "thresholds_refit": False,
            }
            with RAW_PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            done.add((cid, "B2"))
        if (cid, "B3") not in done:
            b3 = classify_edit(old_art={}, new_art={}, old_rendered=old, new_rendered=new)
            row = {
                **base,
                "method": "B3",
                "status": "SUCCESS",
                "predicted_semver": b3["predicted_semver"],
                "ruleset_id": b3["ruleset_id"],
                "major_rules_fired": b3["major_rules_fired"],
                "minor_rules_fired": b3["minor_rules_fired"],
                "structured_artifacts": "absent; output_schema rules cannot fire",
            }
            with RAW_PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            done.add((cid, "B3"))
        if (cid, "PromptVer_v4") not in done:
            pred = v4[cid]
            row = {
                **base,
                "method": "PromptVer_v4",
                "status": "REUSED_FROZEN",
                "predicted_semver": pred.get("predicted_label"),
                "votes": pred.get("votes"),
                "source": "evaluation/promptver_v4_results/PROMPTVER_V4_PREDICTIONS.jsonl",
            }
            with RAW_PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            done.add((cid, "PromptVer_v4"))

        if auth_failed or client is None:
            continue
        b1_user = B1_USER.format(model_id=MODEL_ID_SENTINEL, old_prompt_text=old, new_prompt_text=new)
        b15_user = format_user_message_b15(
            {
                "old_rendered_prompt": old,
                "new_rendered_prompt": new,
                "executor": {"model_id": MODEL_ID_SENTINEL},
            }
        )
        for method, system, user, max_tokens, normalizer in (
            ("B1", B1_SYSTEM, b1_user, B1_MAX_TOKENS, normalize_run),
            ("B1.5", CLASSIFIER_SYSTEM_PROMPT_B15, b15_user, B15_MAX_TOKENS, normalize_classifier_run_v2),
        ):
            if (cid, method) in done:
                continue
            print(f"CALL {method} {cid}", flush=True)
            pred = predict_method(client, model, method, system, user, max_tokens, normalizer)
            status = "SUCCESS" if pred["predicted_semver"] in {"PATCH", "MINOR", "MAJOR"} else "FAILED"
            if any(r.get("error_code") == "AUTH_FAILED" for r in pred["runs"]):
                status = "AUTH_FAILED"
                auth_failed = True
                llm_blocker = "AUTH_FAILED"
            row = {
                **base,
                "method": method,
                "status": status,
                "judge_deployment": model,
                "temperature": TEMPERATURE,
                "n_runs": N_RUNS,
                "max_tokens": max_tokens,
                "model_id_sentinel": MODEL_ID_SENTINEL,
                "input_sha256": sha256_text(system + "\n" + user),
                **{k: pred[k] for k in ("predicted_semver", "vote_counts", "votes", "failed_run_slots", "prompt_tokens", "completion_tokens", "runs")},
            }
            prompt_tokens += pred["prompt_tokens"]
            completion_tokens += pred["completion_tokens"]
            with RAW_PATH.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            if status == "SUCCESS":
                done.add((cid, method))
            print(f"DONE {method} {cid} {pred['predicted_semver']} failed_slots={pred['failed_run_slots']}", flush=True)
            if auth_failed:
                break
        if auth_failed:
            break

    manifest = {
        "study_label": STUDY_LABEL,
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_cases": 44,
        "judge_deployment_requested": model,
        "temperature": TEMPERATURE,
        "n_runs": N_RUNS,
        "b1_max_tokens": B1_MAX_TOKENS,
        "b15_max_tokens": B15_MAX_TOKENS,
        "model_id_sentinel": MODEL_ID_SENTINEL,
        "llm_blocker": llm_blocker,
        "prompt_tokens_this_process": prompt_tokens,
        "completion_tokens_this_process": completion_tokens,
        "b2_q1": q1,
        "b2_q2": q2,
        "b2_thresholds_source": "evaluation/baselines/levenshtein_freeze.json",
        "b2_refit_on_repository": False,
        "b3_ruleset": B3_RULESET_ID,
        "b3_structured_artifacts": "not supplied; repository available_context_schema is null",
        "labels_supplied_to_baselines": False,
        "rationales_supplied_to_baselines": False,
        "artifact_scope_supplied_to_b1_b15": False,
        "v4_source": "evaluation/promptver_v4_results/PROMPTVER_V4_PREDICTIONS.jsonl",
        "prompt_hashes": {
            "b1_system": sha256_text(B1_SYSTEM),
            "b15_system": sha256_text(CLASSIFIER_SYSTEM_PROMPT_B15),
        },
        "source_hashes": {
            "PROMPTVER_CASES.jsonl": sha256_file(BLIND / "PROMPTVER_CASES.jsonl"),
            "PROMPTVER_V4_PREDICTIONS.jsonl": sha256_file(V4_PRED),
            "EMPIRICAL_GROUND_TRUTH.csv": sha256_file(GT),
            "levenshtein_freeze.json": sha256_file(LEV_FREEZE),
        },
    }
    (OUT / "repository_baseline_run_manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    print("MANIFEST_WRITTEN", llm_blocker, flush=True)
    return 0 if llm_blocker is None else 2


if __name__ == "__main__":
    raise SystemExit(main())
