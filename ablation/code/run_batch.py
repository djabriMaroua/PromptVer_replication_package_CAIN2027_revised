# -*- coding: utf-8 -*-
"""Checkpointed C0–C3 runner. Refuses to call the API unless --execute is set."""
from __future__ import annotations

import argparse
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from configs import (
    CONFIGS,
    EXPERIMENT_ID,
    OUT,
    PRIMARY_PARSER,
    ROOT,
    SYSTEM_BY_CONFIG,
    build_repository_cases,
    extract_explicit_label,
    render_config,
)

RAW = OUT / "raw" / "CALLS.jsonl"
EXPECTED_SNAPSHOT = "gpt-4o-2024-11-20"
DEFAULT_WORKERS = 4
APPEND_LOCK = threading.Lock()
PRINT_LOCK = threading.Lock()


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def frozen_hashes() -> dict[tuple[str, str], str]:
    freeze = json.loads((OUT / "INPUT_FREEZE.json").read_text(encoding="utf-8"))
    if freeze["experiment_id"] != EXPERIMENT_ID:
        raise SystemExit("freeze experiment id mismatch")
    if freeze.get("primary_parser") != PRIMARY_PARSER:
        raise SystemExit("freeze does not use the shared explicit-label parser")
    return {(row["case_id"], row["configuration"]): row["user_sha256"] for row in freeze["inputs"]}


def completed_keys() -> set[tuple[str, str, int]]:
    done = set()
    for row in load_jsonl(RAW):
        if row.get("experiment_id") not in (None, EXPERIMENT_ID):
            raise SystemExit("raw log contains a different experiment id; refusing to append")
        if row.get("status") == "SUCCESS":
            done.add((row["case_id"], row["configuration"], int(row["vote_index"])))
    return done


def append_call(record: dict[str, Any]) -> None:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with APPEND_LOCK:
        with RAW.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line)
            handle.flush()


def call_chat(client: Any, model: str, system: str, user: str) -> dict[str, Any]:
    from run_b2_baseline import API_ATTEMPTS, API_SLEEP_AFTER_FAIL, TEMPERATURE
    from run_promptver_v4 import MAX_TOKENS_V4

    last = "FAILED"
    for attempt in range(API_ATTEMPTS):
        try:
            resp = client.chat.completions.create(
                model=model,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS_V4,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            usage = getattr(resp, "usage", None)
            return {
                "ok": True,
                "raw_response": (resp.choices[0].message.content or "").strip(),
                "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0) if usage else 0,
                "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0) if usage else 0,
                "model_snapshot": getattr(resp, "model", None),
                "system_fingerprint": getattr(resp, "system_fingerprint", None),
                "response_id": getattr(resp, "id", None),
                "error": None,
            }
        except Exception as exc:  # noqa: BLE001
            status = getattr(exc, "status_code", None)
            last = f"{type(exc).__name__}:{status}" if status is not None else type(exc).__name__
            if status == 401 or "Authentication" in last:
                return {"ok": False, "error": "AUTH_FAILED", "raw_response": ""}
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
    return {"ok": False, "error": last, "raw_response": ""}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--case", default=None, help="Send only this frozen case id.")
    parser.add_argument("--max-new-calls", type=int, default=None, help="Cap newly sent calls. Completed calls stay skipped.")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    args = parser.parse_args()
    expected = frozen_hashes()
    cases = build_repository_cases()
    rendered = {}
    for case in cases:
        for config in CONFIGS:
            item = render_config(case, config)
            key = (case["case_id"], config)
            if item["user_sha256"] != expected[key]:
                raise SystemExit(f"rebuilt prompt does not match the freeze for {key}")
            if item["system"] != SYSTEM_BY_CONFIG[config]:
                raise SystemExit(f"system prompt mismatch for {config}")
            rendered[key] = item
    if not args.execute:
        print("Locked. No API call was made. Pass --execute only after approval.")
        return 2

    from dotenv import load_dotenv
    from run_b2_baseline import (
        DEFAULT_AZURE_API_VERSION,
        DEFAULT_AZURE_DEPLOYMENT,
        parse_model_json,
        build_client_and_model,
    )

    load_dotenv(ROOT / "promptsemver" / ".env", override=True)
    os.environ.setdefault("B2_REQUEST_TIMEOUT", "180")
    client_model = build_client_and_model(quiet=True)
    if client_model is None:
        raise SystemExit("no Azure client")
    client, deployment = client_model
    if deployment != DEFAULT_AZURE_DEPLOYMENT:
        raise SystemExit(f"deployment is {deployment}, expected {DEFAULT_AZURE_DEPLOYMENT}")
    api_version = (os.environ.get("AZURE_OPENAI_API_VERSION") or "").strip() or DEFAULT_AZURE_API_VERSION
    selected = cases
    if args.case:
        selected = [case for case in cases if case["case_id"] == args.case]
        if len(selected) != 1:
            raise SystemExit(f"frozen case not found: {args.case}")
    done = completed_keys()
    workers = max(1, min(int(args.workers), 6))
    tasks = []
    skipped = 0
    for case in selected:
        for vote_index in range(3):
            for config in CONFIGS:
                slot = (case["case_id"], config, vote_index)
                if slot in done:
                    skipped += 1
                    continue
                if args.max_new_calls is not None and len(tasks) >= args.max_new_calls:
                    break
                tasks.append((case, config, vote_index))
            else:
                continue
            break
        else:
            continue
        break
    if not tasks:
        print(json.dumps({
            "newly_attempted": 0,
            "skipped_completed": skipped,
            "stopped_at_cap": False,
            "raw": str(RAW),
        }), flush=True)
        return 0

    stop_event = threading.Event()
    progress = {"done": 0, "problems": []}
    local_clients = threading.local()

    def client_for_thread() -> Any:
        client = getattr(local_clients, "client", None)
        if client is None:
            built = build_client_and_model(quiet=True)
            if built is None:
                raise RuntimeError("no Azure client")
            thread_client, thread_deployment = built
            if thread_deployment != deployment:
                raise RuntimeError(f"deployment is {thread_deployment}, expected {deployment}")
            local_clients.client = thread_client
            client = thread_client
        return client

    def run_slot(task: tuple[dict[str, Any], str, int]) -> str:
        case, config, vote_index = task
        if stop_event.is_set():
            return "NOT_STARTED"
        item = rendered[(case["case_id"], config)]
        result: dict[str, Any] | None = None
        primary: dict[str, Any] | None = None
        status = "FAILED"
        for attempt in range(3):
            if stop_event.is_set() and attempt > 0:
                break
            result = call_chat(client_for_thread(), deployment, item["system"], item["user"])
            if not result["ok"]:
                status = "FAILED"
                primary = extract_explicit_label(None, "<API error: sanitized>")
                break
            parsed = parse_model_json(result["raw_response"])
            if not isinstance(parsed, dict):
                parsed = None
            primary = extract_explicit_label(parsed, result["raw_response"])
            snapshot = result.get("model_snapshot")
            if snapshot != EXPECTED_SNAPSHOT:
                status = "SNAPSHOT_MISMATCH"
                break
            if primary["label_adjusted_for_witness"]:
                status = "PARSER_PROBLEM"
                break
            if primary["label"] == "ERROR":
                status = "PARSE_PROBLEM"
                if attempt < 2:
                    time.sleep(1.0 + attempt)
                    continue
                break
            status = "SUCCESS"
            break
        if result is None or primary is None:
            primary = extract_explicit_label(None, "<API error: sanitized>")
            result = result or {"ok": False, "error": "FAILED", "raw_response": ""}
        record = {
            "experiment_id": EXPERIMENT_ID,
            "case_id": case["case_id"],
            "repository": case["repository"],
            "configuration": config,
            "vote_index": vote_index,
            "timestamp_utc": utc_now(),
            "deployment": deployment,
            "api_version": api_version,
            "temperature": 0,
            "max_tokens": 1600,
            "model_snapshot": result.get("model_snapshot"),
            "system_fingerprint": result.get("system_fingerprint"),
            "response_id": result.get("response_id"),
            "system_sha256": item["system_sha256"],
            "user_sha256": item["user_sha256"],
            "parser": PRIMARY_PARSER,
            "user_message": item["user"],
            "raw_response": result.get("raw_response") or "",
            "explicit_label": primary["label"],
            "explicit_reasoning": primary["reasoning"],
            "witness_evidence": primary["witness_evidence"],
            "contract_witness_complete": primary["contract_witness_complete"],
            "availability_witness_complete": primary["availability_witness_complete"],
            "label_adjusted_for_witness": primary["label_adjusted_for_witness"],
            "prompt_tokens": result.get("prompt_tokens") or 0,
            "completion_tokens": result.get("completion_tokens") or 0,
            "status": status,
            "error": result.get("error"),
        }
        if status != "NOT_STARTED":
            append_call(record)
        if status in {"SNAPSHOT_MISMATCH", "PARSER_PROBLEM", "PARSE_PROBLEM"} or result.get("error") == "AUTH_FAILED":
            stop_event.set()
        with PRINT_LOCK:
            if status != "SUCCESS":
                progress["problems"].append({
                    "case_id": case["case_id"],
                    "configuration": config,
                    "vote_index": vote_index,
                    "status": status,
                    "model_snapshot": result.get("model_snapshot"),
                    "error": result.get("error"),
                })
            progress["done"] += 1
            finished = progress["done"]
            if finished % 20 == 0 or status != "SUCCESS":
                print(json.dumps({
                    "progress": finished,
                    "planned_new_calls": len(tasks),
                    "last_status": status,
                    "case_id": case["case_id"],
                    "configuration": config,
                }), flush=True)
        return status

    statuses: list[str] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_slot, task) for task in tasks]
        for future in as_completed(futures):
            statuses.append(future.result())
    attempted = sum(1 for status in statuses if status != "NOT_STARTED")
    print(json.dumps({
        "newly_attempted": attempted,
        "skipped_completed": skipped,
        "success": sum(1 for status in statuses if status == "SUCCESS"),
        "stopped_at_cap": args.max_new_calls is not None and len(tasks) >= args.max_new_calls,
        "problems": progress["problems"],
        "workers": workers,
        "raw": str(RAW),
    }), flush=True)
    return 0 if not progress["problems"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
