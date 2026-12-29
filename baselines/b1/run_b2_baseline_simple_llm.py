"""
B2 baseline (simple prompt): LLM-direct PATCH/MINOR/MAJOR (OpenAI or Azure OpenAI; see env below).

Parallelism (optional, for faster runs; watch provider rate limits):
  B2_RUN_CONCURRENCY — concurrent chat.completions per (edit, dataset) job (default: N_RUNS, i.e. all runs in parallel).
  B2_JOB_CONCURRENCY — concurrent jobs (default: 1). >1 overlaps different edits; uses a lock on JSONL append.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from openai import APIStatusError, AuthenticationError, OpenAI, AzureOpenAI

_ROOT = Path(__file__).resolve().parent

try:
    from dotenv import load_dotenv

    # Let `promptsemver/.env` override a broken global env (e.g. shell placeholder).
    load_dotenv(_ROOT / ".env", override=True)
except ImportError:
    pass
DEFAULT_INPUT = _ROOT / "data" / "prompt_edit_pairs.jsonl"
DEFAULT_OUTPUT = _ROOT / "sinmple_llm_cto.jsonl"

# Public OpenAI (not used if Azure env is set)
MODEL_OPENAI = "gpt-4o-2024-08-06"

# Azure OpenAI: deployment name in the URL path (override with AZURE_OPENAI_DEPLOYMENT)
DEFAULT_AZURE_ENDPOINT = "<ANON>"
DEFAULT_AZURE_DEPLOYMENT = "<ANON>"
DEFAULT_AZURE_API_VERSION = "2024-12-01-preview"

TEMPERATURE = 0
N_RUNS = 3
MAX_TOKENS = 512
API_ATTEMPTS = 3
API_SLEEP_AFTER_FAIL = (1.0, 2.0, 4.0)
# httpx: avoid hanging on slow/broken TLS (seconds)
B2_DEFAULT_TIMEOUT = 120.0

# Parallel HTTP: httpx sync client is not thread-safe — each worker thread gets its own client via TLS.
_tls_b2_bundle: threading.local = threading.local()
_write_lock = threading.Lock()


def _b2_run_concurrency() -> int:
    """Concurrent chat.completions calls per (edit, dataset) job (default: all N_RUNS in parallel)."""
    try:
        v = int(os.environ.get("B2_RUN_CONCURRENCY", str(N_RUNS)))
    except ValueError:
        v = N_RUNS
    return max(1, min(v, N_RUNS))


def _b2_job_concurrency() -> int:
    """How many (edit, dataset) jobs to process at once (default 1 = sequential jobs)."""
    try:
        v = int(os.environ.get("B2_JOB_CONCURRENCY", "1"))
    except ValueError:
        v = 1
    return max(1, v)


def _thread_local_client_bundle() -> tuple[Any, str]:
    bundle = getattr(_tls_b2_bundle, "bundle", None)
    if bundle is None:
        built = build_client_and_model(quiet=True)
        if built is None:
            raise RuntimeError("OpenAI client could not be built in worker thread (check credentials).")
        _tls_b2_bundle.bundle = built
        bundle = built
    return bundle

PRICE_IN_PER_1M = 2.50
PRICE_OUT_PER_1M = 10.00

# SYSTEM_PROMPT = """You are an expert software engineer evaluating the impact of a prompt edit
# on downstream consumers of an LLM-based application.

# Given a BEFORE prompt (P) and an AFTER prompt (P'), classify the edit using
# Semantic Versioning:

# - PATCH: the edit does not change observable behavior for any caller.
#   Surface rephrasing, typo fixes, cosmetic reformatting.
# - MINOR: the edit changes behavior in a backward-compatible way.
#   New capability added, steering adjusted, but existing callers are not broken.
# - MAJOR: the edit breaks backward compatibility for at least one caller.
#   Output contract changed, task changed, required field removed or added,
#   parsing dependencies broken.

# Examples:
# [PATCH] BEFORE: "Summarize the text." AFTER: "Please summarize the text." → PATCH
# [MINOR] BEFORE: "Classify the topic." AFTER: "Classify the topic. Think step by step." → MINOR
# [MAJOR] BEFORE: "Return a JSON with field 'label'." AFTER: "Return a JSON with field 'category'." → MAJOR

# Respond ONLY with valid JSON, no preamble:
# {
#   "label": "PATCH" | "MINOR" | "MAJOR",
#   "reason": "<one sentence>"
# }"""
SYSTEM_PROMPT = """You are an expert software engineer evaluating the impact 
of a prompt edit on downstream consumers of an LLM-based application.

Given a BEFORE prompt (P) and an AFTER prompt (P'), classify the edit using
Semantic Versioning:

- PATCH: the edit does not change observable behavior for any caller.
- MINOR: the edit changes behavior in a backward-compatible way.
- MAJOR: the edit breaks backward compatibility for at least one caller.

Think carefully and step by step before deciding. Consider what changed, 
whether downstream callers could be affected, and what the worst-case impact 
on a production system would be. Then commit to a label.

Examples:

[Example 1]
BEFORE: "Summarize the text."
AFTER:  "Please summarize the text."
Reasoning: The only change is the word "Please". This is purely cosmetic 
politeness and cannot affect any caller. PATCH.

[Example 2]  
BEFORE: "Classify the topic."
AFTER:  "Classify the topic. Think step by step."
Reasoning: A steering instruction was added. The task and output format are 
unchanged, so existing callers are not broken, but the model's behavior is 
adjusted. MINOR.

[Example 3]
BEFORE: "Return a JSON with field 'label'."
AFTER:  "Return a JSON with field 'category'."
Reasoning: The JSON field name changed. Any caller parsing the 'label' key 
will fail. MAJOR.

Respond ONLY with valid JSON, no preamble:
{
  "reasoning": "<your step-by-step analysis>",
  "label": "PATCH" | "MINOR" | "MAJOR",
  "reason": "<one sentence summary>"
}"""

USER_TEMPLATE = """Executor model: {model_id}

BEFORE:
{old_prompt_text}

AFTER:
{new_prompt_text}"""

VALID_LABELS = ("PATCH", "MINOR", "MAJOR")
SEVERITY_ORDER = {"PATCH": 0, "MINOR": 1, "MAJOR": 2}

# Azure: set AZURE_OPENAI_API_KEY (or AZURE_OPENAI_KEY), OR put the Azure key in
# OPENAI_API_KEY and set B2_AZURE_USE_OPENAI_KEY=1 (avoids two copies of the same key).
# If Azure keys are set, that path wins over OpenAI.com.


def _b2_request_timeout() -> float:
    try:
        return float(os.environ.get("B2_REQUEST_TIMEOUT", str(B2_DEFAULT_TIMEOUT)))
    except ValueError:
        return B2_DEFAULT_TIMEOUT


def build_client_and_model(*, quiet: bool = False) -> tuple[Any, str] | None:
    """Return (openai client, model or deployment name for `chat.completions` + JSONL)."""
    timeout = _b2_request_timeout()
    azure_key = (os.environ.get("AZURE_OPENAI_API_KEY") or os.environ.get("AZURE_OPENAI_KEY") or "").strip()
    use_openai_key_for_azure = (os.environ.get("B2_AZURE_USE_OPENAI_KEY", "") or "").lower() in (
        "1",
        "true",
        "yes",
    )
    if not azure_key and use_openai_key_for_azure:
        azure_key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if azure_key:
        endpoint = (os.environ.get("AZURE_OPENAI_ENDPOINT") or "").strip() or DEFAULT_AZURE_ENDPOINT
        deployment = (os.environ.get("AZURE_OPENAI_DEPLOYMENT") or "").strip() or DEFAULT_AZURE_DEPLOYMENT
        api_version = (os.environ.get("AZURE_OPENAI_API_VERSION") or "").strip() or DEFAULT_AZURE_API_VERSION
        client = AzureOpenAI(
            azure_endpoint=endpoint.rstrip("/"),
            api_key=azure_key,
            api_version=api_version,
            timeout=timeout,
        )
        if not quiet:
            print(
                f"Using Azure OpenAI: endpoint={endpoint}  deployment={deployment}  "
                f"api_version={api_version}  timeout_s={timeout}"
            )
        return (client, deployment)
    oai = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if oai:
        if not quiet:
            print(f"Using OpenAI.com API: model={MODEL_OPENAI}  timeout_s={timeout}")
            print(
                "  If you only have an Azure key: set AZURE_OPENAI_API_KEY in .env, or set "
                "B2_AZURE_USE_OPENAI_KEY=1 and keep the key in OPENAI_API_KEY.",
                file=sys.stderr,
            )
        return (OpenAI(api_key=oai, timeout=timeout), MODEL_OPENAI)
    print(
        "Configure credentials: set AZURE_OPENAI_API_KEY (Azure), or OPENAI_API_KEY (api.openai.com),",
        "or both OPENAI_API_KEY and B2_AZURE_USE_OPENAI_KEY=1 for Azure.",
        file=sys.stderr,
    )
    return None


def _get_path(obj: Any, path: tuple[str, ...]) -> Any:
    cur: Any = obj
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            raise KeyError(k)
        cur = cur[k]
    return cur


def _try_paths(record: dict[str, Any], paths: list[tuple[str, ...] | str]) -> str | None:
    for p in paths:
        try:
            v = _get_path(record, p) if isinstance(p, tuple) else record.get(p)
            if v is not None and isinstance(v, str) and v.strip():
                return v
        except (KeyError, TypeError):
            continue
    return None


def detect_fields(first: dict[str, Any]) -> tuple[str, str, str, str, str, str]:
    old_paths: list[tuple[str, ...] | str] = [
        "old_prompt",
        "prompt_before",
        "P",
        ("version_1_components", "rendered_full_text"),
    ]
    new_paths: list[tuple[str, ...] | str] = [
        "new_prompt",
        "prompt_after",
        "P_prime",
        "P'",
        "version_2",
        ("version_2_components", "rendered_full_text"),
    ]
    old_val = _try_paths(first, old_paths)
    new_val = _try_paths(first, new_paths)
    eid: str | None = None
    eid_path = ""
    if "edit_id" in first and isinstance(first["edit_id"], str):
        eid = first["edit_id"]
        eid_path = "edit_id (top-level)"
    elif isinstance(first.get("edit_meta"), dict) and "id" in first["edit_meta"]:
        eid = first["edit_meta"]["id"]  # type: ignore[index]
        eid_path = "edit_meta.id"
    elif isinstance(first.get("edit_applied_to_get_version_2"), dict) and "id" in first["edit_applied_to_get_version_2"]:
        eid = str(first["edit_applied_to_get_version_2"]["id"])
        eid_path = "edit_applied_to_get_version_2.id"
    if not eid:
        raise ValueError("could not detect edit_id")

    old_key_desc = ""
    for p in old_paths:
        if isinstance(p, str) and p in first and isinstance(first.get(p), str) and str(first.get(p)).strip():
            old_key_desc = f"{p!r} (top-level)"
            break
        if isinstance(p, tuple) and _try_paths(first, [p]) is not None:
            old_key_desc = ".".join(p)
            break
    if not old_key_desc and old_val is not None:
        old_key_desc = "(matched nested path)"
    new_key_desc = ""
    for p in new_paths:
        if isinstance(p, str) and p in first and isinstance(first.get(p), str) and str(first.get(p)).strip():
            new_key_desc = f"{p!r} (top-level)"
            break
        if isinstance(p, tuple) and _try_paths(first, [p]) is not None:
            new_key_desc = ".".join(p)
            break
    if not new_key_desc and new_val is not None:
        new_key_desc = "(matched nested path)"
    if old_val is None or new_val is None:
        raise ValueError("could not detect old and new prompt fields")
    if "dataset" not in first or not str(first.get("dataset", "")).strip():
        raise ValueError("missing dataset on first record")
    return (old_key_desc, new_key_desc, eid_path, old_val, new_val, eid)


def extract_record(r: dict[str, Any]) -> tuple[str, str, str, str, str | None] | None:
    try:
        old_val = _try_paths(
            r,
            [
                "old_prompt",
                "prompt_before",
                "P",
                ("version_1_components", "rendered_full_text"),
            ],
        )
        new_val = _try_paths(
            r,
            [
                "new_prompt",
                "prompt_after",
                "P_prime",
                "P'",
                "version_2",
                ("version_2_components", "rendered_full_text"),
            ],
        )
        eid: str | None = None
        if "edit_id" in r and isinstance(r["edit_id"], str):
            eid = r["edit_id"]
        elif isinstance(r.get("edit_meta"), dict) and "id" in r["edit_meta"]:
            eid = r["edit_meta"]["id"]  # type: ignore[index]
        elif isinstance(r.get("edit_applied_to_get_version_2"), dict) and "id" in r["edit_applied_to_get_version_2"]:
            eid = str(r["edit_applied_to_get_version_2"]["id"])
        ds = str(r.get("dataset", ""))
        executor_m: str | None = None
        em_raw = r.get("executor_model")
        if isinstance(em_raw, str) and em_raw.strip():
            executor_m = em_raw.strip()
        if eid and old_val and new_val and ds:
            return (eid, ds, old_val, new_val, executor_m)
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _b2_job_key(eid: str, ds: str, executor_model: str | None) -> tuple[str, str, str]:
    return (eid, ds, (executor_model or "").strip())


def _strip_fences(s: str) -> str:
    t = s.strip()
    m = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", t, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return t


def parse_model_json(text: str) -> dict[str, Any] | None:
    t = _strip_fences(text)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"\{[\s\S]*\}", t)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
        return None


def run_one_completion(
    client: Any | None, user_content: str, model_id: str
) -> tuple[dict[str, Any] | None, str, dict[str, int] | None]:
    if client is None:
        client, _ = _thread_local_client_bundle()
    last_err: Exception | None = None
    for attempt in range(API_ATTEMPTS):
        try:
            resp = client.chat.completions.create(
                model=model_id,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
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
            return (parse_model_json(raw), raw, usage)
        except AuthenticationError as e:
            return (None, f"<API error: {e!r}>", None)
        except APIStatusError as e:
            # 401, 4xx/5xx from API — no retry for auth; retry for rate limits/5xx
            if getattr(e, "status_code", None) == 401:
                return (None, f"<API error: {e!r}>", None)
            last_err = e
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
        except Exception as e:  # noqa: BLE001
            last_err = e
            if attempt < API_ATTEMPTS - 1:
                time.sleep(API_SLEEP_AFTER_FAIL[attempt])
    return (None, f"<API error: {last_err!r}>", None)


def normalize_run(parsed: dict[str, Any] | None, raw: str) -> dict[str, Any]:
    if raw.startswith("<API error:"):
        return {"label": "ERROR", "reason": "API call failed after retries.", "raw_response": raw}
    if parsed is None:
        return {"label": "ERROR", "reason": "Response was not valid JSON.", "raw_response": raw}
    label = parsed.get("label")
    if label not in VALID_LABELS:
        return {
            "label": "ERROR",
            "reason": f"Invalid or missing label: {label!r}.",
            "raw_response": raw,
        }
    reason = parsed.get("reason", parsed.get("reasoning", ""))
    if not isinstance(reason, str):
        reason = str(reason)
    out: dict[str, Any] = {"label": label, "reason": reason}
    for key in ("inferred_tier", "tier_decisive", "inconsistency_flag"):
        if key in parsed:
            out[key] = parsed[key]
    return out


def _execute_b2_job(
    row: tuple[str, str, str, str, str | None],
    model_id: str,
    main_client: Any | None,
    *,
    parallel_jobs: bool,
) -> tuple[dict[str, Any], int, int, int]:
    """Run N_RUNS completions, majority vote, build JSONL object. Returns (out_obj, prompt_tok, completion_tok, failed_slots)."""
    eid, ds, op, np_, exec_m = row
    # Never substitute the judge model for a missing executor.
    tier_model_id = exec_m if exec_m else "UNKNOWN"
    user_content = USER_TEMPLATE.format(
        old_prompt_text=op, new_prompt_text=np_, model_id=tier_model_id
    )
    run_conc = _b2_run_concurrency()
    seq_client: Any | None = None if parallel_jobs or run_conc > 1 else main_client

    run_records: list[dict[str, Any]] = []
    total_prompt = 0
    total_completion = 0
    failed_call_count = 0

    if run_conc <= 1:
        for _ in range(N_RUNS):
            parsed, raw, usage = run_one_completion(seq_client, user_content, model_id)
            if raw.startswith("<API error:"):
                failed_call_count += 1
            if usage is not None:
                total_prompt += usage["prompt_tokens"]
                total_completion += usage.get("completion_tokens", 0)
            run_records.append(normalize_run(parsed, raw))
    else:
        def _one(_i: int) -> tuple[dict[str, Any] | None, str, dict[str, int] | None]:
            return run_one_completion(None, user_content, model_id)

        with ThreadPoolExecutor(max_workers=run_conc) as ex:
            batch = list(ex.map(_one, range(N_RUNS)))
        for parsed, raw, usage in batch:
            if raw.startswith("<API error:"):
                failed_call_count += 1
            if usage is not None:
                total_prompt += usage["prompt_tokens"]
                total_completion += usage.get("completion_tokens", 0)
            run_records.append(normalize_run(parsed, raw))

    final_label, counts = majority_from_runs(run_records)
    out_obj: dict[str, Any] = {
        "edit_id": eid,
        "dataset": ds,
        "label": final_label,
        "vote_counts": {k: counts[k] for k in ("PATCH", "MINOR", "MAJOR")},
        "runs": run_records,
        "model": model_id,
        "temperature": TEMPERATURE,
        "n_runs": N_RUNS,
    }
    if exec_m:
        out_obj["executor_model"] = exec_m
    return out_obj, total_prompt, total_completion, failed_call_count


def majority_from_runs(runs: list[dict[str, Any]]) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {k: 0 for k in VALID_LABELS}
    for r in runs:
        lab = r.get("label")
        if lab in counts:
            counts[lab] += 1
    non_err_total = sum(counts.values())
    if non_err_total == 0:
        return "ERROR", counts
    m = max(counts.values())
    top = [k for k in VALID_LABELS if counts[k] == m]
    if len(top) == 1:
        return top[0], counts
    return max(top, key=lambda t: SEVERITY_ORDER[t]), counts


def main() -> int:
    input_path = Path(os.environ.get("B2_INPUT", str(DEFAULT_INPUT)))
    out_path = Path(os.environ.get("B2_OUTPUT", str(DEFAULT_OUTPUT)))

    if not input_path.is_file():
        print(f"Input not found: {input_path}", file=sys.stderr)
        return 1

    first_line = input_path.read_text(encoding="utf-8").splitlines()[0]
    if not first_line.strip():
        print("Input file is empty.", file=sys.stderr)
        return 1
    try:
        first = json.loads(first_line)
    except json.JSONDecodeError as e:
        print(f"Invalid JSON on first line: {e}", file=sys.stderr)
        return 1
    try:
        old_k, new_k, eid_k, _ov, _nv, _e = detect_fields(first)
    except ValueError as e:
        print(f"Field auto-detection failed: {e}", file=sys.stderr)
        print("Available top-level keys:", sorted(first.keys()), file=sys.stderr)
        return 1
    print(
        f"Detected fields: edit_id from {eid_k}; old prompt from {old_k!r}; "
        f"new prompt from {new_k!r}; dataset from 'dataset'."
    )

    rows: list[tuple[str, str, str, str, str | None]] = []
    seen: set[tuple[str, str, str]] = set()
    for line in input_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        ex = extract_record(r)
        if ex is None:
            continue
        eid, ds, op, np_, exec_m = ex
        key = _b2_job_key(eid, ds, exec_m)
        if key in seen:
            continue
        seen.add(key)
        rows.append((eid, ds, op, np_, exec_m))

    total = len(rows)
    done: set[tuple[str, str, str]] = set()
    if out_path.is_file():
        for l2 in out_path.read_text(encoding="utf-8").splitlines():
            l2 = l2.strip()
            if not l2:
                continue
            try:
                o = json.loads(l2)
                em = (
                    o["executor_model"].strip()
                    if isinstance(o.get("executor_model"), str) and o["executor_model"].strip()
                    else ""
                )
                done.add((o["edit_id"], o["dataset"], em))
            except (json.JSONDecodeError, KeyError):
                continue
    pending = [t for t in rows if _b2_job_key(t[0], t[1], t[4]) not in done]
    if not pending:
        print(f"All {total} (edit, dataset) pairs already in {out_path}. Nothing to do.")
        print("Done. unique_pairs=%d processed_this_run=0 failed_run_slots=0 est_cost_usd~=$0.0000" % total)
        return 0
    built = build_client_and_model()
    if built is None:
        return 1
    client, model_id = built

    run_conc = _b2_run_concurrency()
    job_conc = _b2_job_concurrency()
    print(
        f"Parallelism: B2_RUN_CONCURRENCY={run_conc} (LLM calls per job), "
        f"B2_JOB_CONCURRENCY={job_conc} (concurrent jobs).",
        flush=True,
    )

    total_prompt = 0
    total_completion = 0
    failed_call_count = 0
    n_done = 0

    def _append_result(out_obj: dict[str, Any]) -> None:
        with out_path.open("a", encoding="utf-8") as wf:
            wf.write(json.dumps(out_obj, ensure_ascii=False) + "\n")
            wf.flush()
            try:
                os.fsync(wf.fileno())
            except (OSError, AttributeError):
                pass

    try:
        if job_conc <= 1:
            for row in pending:
                n_done += 1
                out_obj, tp, tc, fc = _execute_b2_job(
                    row, model_id, client, parallel_jobs=False
                )
                failed_call_count += fc
                total_prompt += tp
                total_completion += tc
                final_label = str(out_obj.get("label", ""))
                counts = out_obj.get("vote_counts") or {}
                v = (int(counts.get("PATCH", 0)), int(counts.get("MINOR", 0)), int(counts.get("MAJOR", 0)))
                _append_result(out_obj)
                gidx = (total - len(pending)) + n_done
                eid, ds, _op, _np, exec_m = row
                ex_tag = f" exec={exec_m}" if exec_m else ""
                print(f"[{gidx}/{total}] {eid} on {ds}{ex_tag} -> {final_label} (votes: {v[0]}-{v[1]}-{v[2]})")
        else:
            with ThreadPoolExecutor(max_workers=job_conc) as ex:
                future_to_row = {
                    ex.submit(
                        _execute_b2_job,
                        row,
                        model_id,
                        None,
                        parallel_jobs=True,
                    ): row
                    for row in pending
                }
                for fut in as_completed(future_to_row):
                    row = future_to_row[fut]
                    eid, ds, _op, _np, exec_m = row
                    try:
                        out_obj, tp, tc, fc = fut.result()
                    except Exception as e:  # noqa: BLE001
                        print(f"ERROR job {eid} on {ds}: {e!r}", file=sys.stderr)
                        raise
                    with _write_lock:
                        failed_call_count += fc
                        total_prompt += tp
                        total_completion += tc
                        n_done += 1
                        gidx = (total - len(pending)) + n_done
                        final_label = str(out_obj.get("label", ""))
                        counts = out_obj.get("vote_counts") or {}
                        v = (
                            int(counts.get("PATCH", 0)),
                            int(counts.get("MINOR", 0)),
                            int(counts.get("MAJOR", 0)),
                        )
                        _append_result(out_obj)
                    ex_tag = f" exec={exec_m}" if exec_m else ""
                    print(
                        f"[{gidx}/{total}] {eid} on {ds}{ex_tag} -> {final_label} (votes: {v[0]}-{v[1]}-{v[2]})"
                    )
    except KeyboardInterrupt:
        print(
            f"\nInterrupted. Partial results (if any) are in {out_path} — delete lines to re-run or resume.",
            file=sys.stderr,
        )
        return 130
    if total_prompt or total_completion:
        cost_usd = (total_prompt / 1_000_000.0) * PRICE_IN_PER_1M + (total_completion / 1_000_000.0) * PRICE_OUT_PER_1M
    else:
        cost_usd = 0.0
    print(
        f"Done. unique_pairs={total} processed_this_run={len(pending)} "
        f"failed_run_slots={failed_call_count} (after {API_ATTEMPTS} attempts each) "
        f"usage_prompt_tokens~={total_prompt} usage_completion_tokens~={total_completion} "
        f"est_cost_usd~=${cost_usd:.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
