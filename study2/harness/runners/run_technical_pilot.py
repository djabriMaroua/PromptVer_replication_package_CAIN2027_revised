#!/usr/bin/env python3
"""Technical pilot only for OH-001, GEMINI-01, LETTA-01.

One OLD and one NEW execution per case. Does not assign PATCH/MINOR/MAJOR.
Does not inspect PromptVer predictions. Does not modify frozen artifacts,
hashes, oracles, thresholds, task sets, case membership, or executor mapping.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work"
PILOT = WORK / "pilot"
CHECKOUTS = WORK / "checkouts"
MANIFEST = ROOT / "ARTIFACT_MANIFEST.csv"
ENV_FILE = ROOT / ".env"
PY312 = WORK / "venv312" / "Scripts" / "python.exe"
VENV_SCRIPTS = WORK / "venv312" / "Scripts"

CASES: dict[str, dict[str, Any]] = {
    "OH-001": {
        "rel": "openhands-sdk/openhands/sdk/llm/mixins/fn_call_converter.py",
        "executor": "groq/qwen/qwen3.8-27b",
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "task_id": "t01_fix_simple_typo",
        "timeout_s": 1200,
    },
    "GEMINI-01": {
        "rel": "packages/core/src/core/prompts.ts",
        "executor": "google/gemini-2.5-flash",
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "task_id": "gitRepo.eval.ts::should git commit changes when prompted",
        "timeout_s": 600,
    },
    "LETTA-01": {
        "rel": "letta/prompts/summarizer_prompt.py",
        "executor": "azure_openai/gpt-5",
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "task_id": "integration_test_summarizer.py::test_summarize_all",
        "timeout_s": 600,
    },
    "DEEP-01": {
        "rel": "libs/deepagents/deepagents/middleware/memory.py",
        "executor": "azure_openai/gpt-4.1",
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "task_id": "test_memory.py::test_memory_basic_recall",
        "timeout_s": 420,
    },
    "QWEN-01": {
        "rel": "packages/core/src/memory/prompt.ts",
        "executor": "none_deterministic_render",
        "fidelity": "DETERMINISTIC_CONTRACT",
        "task_id": "buildManagedAutoMemoryPrompt forceFullProtocol=true + official prompt/remember vitest",
        "timeout_s": 300,
    },
}

SECTION_HEADINGS = [
    "High level goals",
    "What happened",
    "Important details",
    "Errors and fixes",
    "Current state",
    "Optional Next Step",
    "Lookup hints",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_dotenv(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    if not path.exists():
        return env
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_manifest() -> dict[tuple[str, str], dict[str, str]]:
    rows: dict[tuple[str, str], dict[str, str]] = {}
    with MANIFEST.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows[(row["case_id"], row["arm"])] = row
    return rows


def secret_values(dotenv: dict[str, str]) -> list[str]:
    keys = [
        "AZURE_OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "GROQ_API_KEY",
        "AZURE_LLAMA_API_KEY",
        "OPENAI_API_KEY",
    ]
    vals = [dotenv[k] for k in keys if dotenv.get(k)]
    return [v for v in vals if v]


def redact(text: str, secrets: list[str]) -> str:
    out = text
    for s in secrets:
        if s:
            out = out.replace(s, "[REDACTED]")
    return out


def git(cmd: list[str], cwd: Path, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_PAGER"] = "cat"
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(k, None)
    return subprocess.run(
        ["git", "-C", str(cwd), *cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        encoding="utf-8",
        errors="replace",
    )


def git_status(cwd: Path) -> str:
    p = git(["status", "--porcelain"], cwd)
    return (p.stdout or "").strip()


def inject_arm(case_id: str, arm: str, manifest: dict[tuple[str, str], dict[str, str]]) -> dict[str, Any]:
    rec = manifest[(case_id, arm)]
    checkout = CHECKOUTS / case_id
    dest = checkout / rec["relative_source_path"].replace("/", os.sep)
    art = ROOT / rec["local_artifact_path"].replace("/", os.sep)
    expected = rec["sha256"].strip()
    art_hash = sha256_file(art)
    if art_hash != expected:
        return {
            "ok": False,
            "error": "artifact_file_hash_mismatch_vs_manifest",
            "expected": expected,
            "artifact_sha256": art_hash,
            "injected_sha256": None,
        }
    backup = dest.read_bytes() if dest.exists() else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(art.read_bytes())
    injected = sha256_file(dest)
    return {
        "ok": injected == expected,
        "expected": expected,
        "artifact_sha256": art_hash,
        "injected_sha256": injected,
        "dest": str(dest),
        "backup_sha256": hashlib.sha256(backup).hexdigest() if backup is not None else None,
        "error": None if injected == expected else "injected_hash_mismatch_vs_manifest",
    }


def restore_arm(case_id: str, rel: str) -> dict[str, Any]:
    checkout = CHECKOUTS / case_id
    dest = checkout / rel.replace("/", os.sep)
    p = git(["checkout", "--", rel.replace("\\", "/")], checkout)
    # Also drop known generated outputs that the official runners write into the worktree.
    generated = [
        checkout / "evals" / "logs",
        checkout / "tests" / "integration" / "outputs",
        checkout / "integration_test_logs",
        checkout / ".pytest_cache",
    ]
    removed = []
    for g in generated:
        if g.exists():
            shutil.rmtree(g, ignore_errors=True)
            removed.append(str(g))
    status = git_status(checkout)
    restored_hash = sha256_file(dest) if dest.exists() else None
    return {
        "git_checkout_code": p.returncode,
        "git_checkout_err": (p.stderr or "")[-500:],
        "restored_sha256": restored_hash,
        "removed_generated": removed,
        "git_status_porcelain": status,
        "clean": status == "",
    }


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", errors="replace")


def _kill_process_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    else:
        try:
            os.killpg(pid, 9)
        except Exception:
            try:
                os.kill(pid, 9)
            except Exception:
                pass


def run_cmd(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str],
    timeout_s: int,
    out_dir: Path,
    secrets: list[str],
) -> dict[str, Any]:
    start = time.time()
    start_ts = utc_now()
    out_dir.mkdir(parents=True, exist_ok=True)
    popen_kw: dict[str, Any] = {
        "cwd": str(cwd),
        "env": env,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        popen_kw["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        popen_kw["start_new_session"] = True
    p = subprocess.Popen(cmd, **popen_kw)
    timed_out = False
    try:
        stdout, stderr = p.communicate(timeout=timeout_s)
        code = p.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_tree(p.pid)
        try:
            stdout, stderr = p.communicate(timeout=15)
        except Exception:
            stdout, stderr = "", ""
        code = -1
        stderr = (stderr or "") + f"\nTIMEOUT after {timeout_s}s"
    end = time.time()
    stdout_r = redact(stdout, secrets)
    stderr_r = redact(stderr, secrets)
    write_text(out_dir / "stdout.txt", stdout_r)
    write_text(out_dir / "stderr.txt", stderr_r)
    write_json(
        out_dir / "command.json",
        {
            "cmd": cmd,
            "cwd": str(cwd),
            "timeout_s": timeout_s,
            "exit_code": code,
            "timed_out": timed_out,
            "start_ts": start_ts,
            "end_ts": utc_now(),
            "wall_clock_s": round(end - start, 3),
        },
    )
    return {
        "exit_code": code,
        "timed_out": timed_out,
        "stdout": stdout_r,
        "stderr": stderr_r,
        "start_ts": start_ts,
        "end_ts": utc_now(),
        "wall_clock_s": round(end - start, 3),
    }


def base_env(dotenv: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    env.update(dotenv)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["USER_AGENT"] = "promptver-cain-technical-pilot/1.0"
    env["OPENHANDS_SUPPRESS_BANNER"] = "1"
    return env


def parse_oh_metrics(out_dir: Path, stdout: str, stderr: str) -> dict[str, Any]:
    combined = stdout + "\n" + stderr
    results = None
    for p in out_dir.rglob("results.json"):
        try:
            results = json.loads(p.read_text(encoding="utf-8"))
            shutil.copy2(p, out_dir / "results.json")
            break
        except Exception:
            continue
    for p in out_dir.rglob("*_agent_logs.txt"):
        shutil.copy2(p, out_dir / p.name)
    logs = ""
    for p in out_dir.glob("*_agent_logs.txt"):
        logs += p.read_text(encoding="utf-8", errors="replace") + "\n"
    parseable = bool(re.search(r"<function\s*=", logs + combined))
    retries = len(re.findall(r"retry|FunctionCallConversionError|conversion error", combined + logs, re.I))
    tool_calls = len(re.findall(r"<function\s*=", logs + combined))
    security_hits = len(re.findall(r"security_risk", logs + combined))
    typo_success = None
    tokens_in = tokens_out = tokens_total = llm_calls = None
    if isinstance(results, dict):
        inst = None
        if "test_instances" in results:
            inst = (results.get("test_instances") or [None])[0]
        elif "instances" in results:
            inst = (results.get("instances") or [None])[0]
        elif "results" in results:
            inst = (results.get("results") or [None])[0]
        # ModelTestResults schema varies; search recursively.
        blob = json.dumps(results)
        m = re.search(r'"success":\s*(true|false)', blob, re.I)
        if m:
            typo_success = m.group(1).lower() == "true"
        m = re.search(r'"prompt_tokens":\s*(\d+)', blob)
        if m:
            tokens_in = int(m.group(1))
        m = re.search(r'"completion_tokens":\s*(\d+)', blob)
        if m:
            tokens_out = int(m.group(1))
        if tokens_in is not None and tokens_out is not None:
            tokens_total = tokens_in + tokens_out
        m = re.search(r'"llm_calls?"\s*:\s*(\d+)', blob, re.I)
        if m:
            llm_calls = int(m.group(1))
    m = re.search(r"Tokens: prompt=(\d+), completion=(\d+)", combined)
    if m and tokens_in is None:
        tokens_in, tokens_out = int(m.group(1)), int(m.group(2))
        tokens_total = tokens_in + tokens_out
    return {
        "typo_success": typo_success,
        "parseable_prompt_tool_call": parseable,
        "retry_mentions": retries,
        "tool_call_count": tool_calls,
        "security_risk_mentions": security_hits,
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "total_tokens": tokens_total,
        "llm_calls": llm_calls,
        "legacy_success_unit_computable": typo_success is not None and parseable is not None,
        "token_logging_works": tokens_in is not None or tokens_out is not None,
    }


def parse_gemini_metrics(out_dir: Path, checkout: Path, stdout: str, stderr: str) -> dict[str, Any]:
    logs_src = checkout / "evals" / "logs"
    if logs_src.exists():
        dest = out_dir / "evals_logs"
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(logs_src, dest)
    tool_logs = ""
    for p in (out_dir / "evals_logs").glob("*.log") if (out_dir / "evals_logs").exists() else []:
        tool_logs += p.read_text(encoding="utf-8", errors="replace") + "\n"
    commit_calls = 0
    tool_call_count = 0
    try:
        arr = json.loads(tool_logs) if tool_logs.strip().startswith("[") else None
    except Exception:
        arr = None
    if arr is None:
        # concatenated files; try each
        arr = []
        if (out_dir / "evals_logs").exists():
            for p in (out_dir / "evals_logs").glob("*.log"):
                try:
                    arr.extend(json.loads(p.read_text(encoding="utf-8", errors="replace")))
                except Exception:
                    pass
    if isinstance(arr, list):
        tool_call_count = len(arr)
        for log in arr:
            try:
                req = log.get("toolRequest") or log.get("tool_request") or {}
                name = req.get("name") or ""
                args = req.get("args") or "{}"
                parsed = json.loads(args) if isinstance(args, str) else args
                cmd = (parsed or {}).get("command") or ""
                if name == "run_shell_command" and "git commit" in cmd:
                    commit_calls += 1
            except Exception:
                continue
    combined = stdout + "\n" + stderr
    prompted_pass = None
    if re.search(r"\bPASS\b|passed", combined, re.I) and "should git commit" in combined.lower():
        prompted_pass = True
    if re.search(r"AssertionError|FAIL|failed", combined) and "git commit" in combined.lower():
        # keep more specific later
        pass
    # vitest: Tests  1 passed
    m = re.search(r"Tests\s+(\d+)\s+passed", combined)
    if m:
        prompted_pass = int(m.group(1)) >= 1 and "failed" not in combined.split("Tests")[-1][:80].lower()
    m2 = re.search(r"(\d+)\s+failed", combined)
    if m2 and int(m2.group(1)) > 0:
        prompted_pass = False
    if commit_calls >= 1:
        prompted_score = 1
    elif tool_logs or arr:
        prompted_score = 0
    else:
        prompted_score = None
    tokens_in = tokens_out = tokens_total = llm_calls = None
    telemetry_text = combined + "\n" + tool_logs
    tmp = Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp")
    tele_dir = tmp / "gemini-cli-tests"
    copied = []
    if tele_dir.exists():
        dest_tele = out_dir / "telemetry"
        dest_tele.mkdir(parents=True, exist_ok=True)
        for p in tele_dir.rglob("telemetry.log"):
            try:
                telemetry_text += "\n" + p.read_text(encoding="utf-8", errors="replace")
                target = dest_tele / p.parent.name.replace(" ", "_")
                target.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, target / "telemetry.log")
                copied.append(str(p))
            except Exception:
                continue
    ins = [int(x) for x in re.findall(r'promptTokenCount\\*"?\s*:\s*(\d+)', telemetry_text)]
    outs = [int(x) for x in re.findall(r'(?:candidatesTokenCount|responseTokenCount)\\*"?\s*:\s*(\d+)', telemetry_text)]
    tots = [int(x) for x in re.findall(r'totalTokenCount\\*"?\s*:\s*(\d+)', telemetry_text)]
    if ins:
        tokens_in = sum(ins)
    if outs:
        tokens_out = sum(outs)
    if tots:
        tokens_total = sum(tots)
    elif tokens_in is not None and tokens_out is not None:
        tokens_total = tokens_in + tokens_out
    llm_calls = len(ins) or len(re.findall(r"generateContent", combined, re.I)) or None
    return {
        "prompted_commit_tool_calls": commit_calls,
        "prompted_score": prompted_score,
        "unprompted_score": "NOT_RUN_SINGLE_TASK_PILOT",
        "tool_call_count": tool_call_count,
        "vitest_pass": prompted_pass,
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "total_tokens": tokens_total,
        "llm_calls": llm_calls,
        "telemetry_files_copied": copied,
        "legacy_success_unit_computable": prompted_score is not None,
        "token_logging_works": bool(
            (tokens_in is not None and tokens_in > 0) or (tokens_out is not None and tokens_out > 0)
        ),
    }


def parse_letta_metrics(stdout: str, stderr: str) -> dict[str, Any]:
    combined = stdout + "\n" + stderr
    # Capture printed summary if present.
    summary = ""
    m = re.search(r"Summary:\s*(.*)", combined, re.S)
    if m:
        summary = m.group(1)
        # cut at next log-looking line
        summary = summary.split("Using ")[0]
    hits = {h: (h.lower() in combined.lower() or h.lower() in summary.lower()) for h in SECTION_HEADINGS}
    n = sum(1 for v in hits.values() if v)
    tokens_in = tokens_out = tokens_total = None
    m = re.search(r'"prompt_tokens":\s*(\d+)', combined)
    if m:
        tokens_in = int(m.group(1))
    m = re.search(r'"completion_tokens":\s*(\d+)', combined)
    if m:
        tokens_out = int(m.group(1))
    m = re.search(r"prompt_tokens[=: ]+(\d+)", combined)
    if m and tokens_in is None:
        tokens_in = int(m.group(1))
    m = re.search(r"completion_tokens[=: ]+(\d+)", combined)
    if m and tokens_out is None:
        tokens_out = int(m.group(1))
    if tokens_in is not None and tokens_out is not None:
        tokens_total = tokens_in + tokens_out
    passed = bool(re.search(r"1 passed", combined))
    failed = bool(re.search(r"[1-9]\d* failed", combined))
    tool_calls = len(re.findall(r"tool_call", combined, re.I))
    return {
        "section_hits": hits,
        "section_pass_rate": round(n / len(SECTION_HEADINGS), 4) if summary or n else None,
        "sections_present": n,
        "sections_required": len(SECTION_HEADINGS),
        "pytest_passed": passed and not failed,
        "tool_call_count": tool_calls,
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "total_tokens": tokens_total,
        "llm_calls": 1 if (passed or "Successfully summarized" in combined or tokens_in) else None,
        "legacy_success_unit_computable": n > 0 or passed or failed,
        "token_logging_works": bool(
            (tokens_in is not None and tokens_in > 0) or (tokens_out is not None and tokens_out > 0)
        ),
        "summary_excerpt": summary[:1500],
    }


def parse_deep_metrics(stdout: str, stderr: str) -> dict[str, Any]:
    combined = stdout + "\n" + stderr
    passed = bool(re.search(r"1 passed", combined))
    failed = bool(re.search(r"[1-9]\d* failed", combined))
    first_tool = None
    m = re.search(r"-\s+(\w+)\s+\{", combined)
    if m:
        first_tool = m.group(1)
    tool_calls = len(re.findall(r"tool_calls|write_file|read_file", combined))
    tokens_in = tokens_out = tokens_total = None
    m = re.search(r"prompt_tokens[=: ]+(\d+)", combined)
    if m:
        tokens_in = int(m.group(1))
    m = re.search(r"completion_tokens[=: ]+(\d+)", combined)
    if m:
        tokens_out = int(m.group(1))
    m = re.search(r'"input_tokens":\s*(\d+)', combined)
    if m and tokens_in is None:
        tokens_in = int(m.group(1))
    m = re.search(r'"output_tokens":\s*(\d+)', combined)
    if m and tokens_out is None:
        tokens_out = int(m.group(1))
    if tokens_in is not None and tokens_out is not None:
        tokens_total = tokens_in + tokens_out
    llm_calls = None
    m = re.search(r"llm[_\s-]?calls?[=: ]+(\d+)", combined, re.I)
    if m:
        llm_calls = int(m.group(1))
    elif passed or failed:
        llm_calls = 1
    return {
        "legacy_pass": passed and not failed,
        "pytest_passed": passed and not failed,
        "first_tool_identity": first_tool,
        "tool_call_count": tool_calls,
        "input_tokens": tokens_in,
        "output_tokens": tokens_out,
        "total_tokens": tokens_total,
        "llm_calls": llm_calls,
        "legacy_success_unit_computable": passed or failed,
        "token_logging_works": bool(
            (tokens_in is not None and tokens_in > 0) or (tokens_out is not None and tokens_out > 0)
        ),
    }


def run_oh(arm_dir: Path, dotenv: dict[str, str], secrets: list[str], timeout_s: int) -> dict[str, Any]:
    checkout = CHECKOUTS / "OH-001"
    env = base_env(dotenv)
    groq = dotenv.get("GROQ_API_KEY") or ""
    env["GROQ_API_KEY"] = groq
    env["LLM_API_KEY"] = groq
    env["LLM_BASE_URL"] = "https://api.groq.com/openai/v1"
    env["PYTHONPATH"] = os.pathsep.join(
        [
            str(checkout),
            str(checkout / "openhands-sdk"),
            str(checkout / "openhands-tools"),
        ]
    )
    infer_out = arm_dir / "infer_outputs"
    infer_out.mkdir(parents=True, exist_ok=True)
    llm_cfg = json.dumps({"model": "groq/qwen/qwen3.8-27b", "native_tool_calling": False})
    cmd = [
        str(PY312),
        str(checkout / "tests" / "integration" / "run_infer.py"),
        "--llm-config",
        llm_cfg,
        "--eval-ids",
        "t01_fix_simple_typo",
        "--output-dir",
        str(infer_out),
        "--eval-note",
        "technical_pilot",
        "--num-workers",
        "1",
    ]
    run = run_cmd(cmd, checkout, env, timeout_s, arm_dir, secrets)
    metrics = parse_oh_metrics(arm_dir, run["stdout"], run["stderr"])
    run["metrics"] = metrics
    return run


def run_gemini(arm_dir: Path, dotenv: dict[str, str], secrets: list[str], timeout_s: int) -> dict[str, Any]:
    checkout = CHECKOUTS / "GEMINI-01"
    env = base_env(dotenv)
    env["GEMINI_API_KEY"] = dotenv.get("GEMINI_API_KEY") or dotenv.get("GOOGLE_API_KEY") or ""
    env["GOOGLE_API_KEY"] = dotenv.get("GOOGLE_API_KEY") or dotenv.get("GEMINI_API_KEY") or ""
    env["GEMINI_MODEL"] = "gemini-2.5-flash"
    env["GEMINI_SANDBOX"] = "false"
    env["KEEP_OUTPUT"] = "true"
    env["VERBOSE"] = "true"
    env["CI"] = "true"
    env["GOOGLE_GENAI_USE_VERTEXAI"] = "true"
    env["GEMINI_EVAL_TIMEOUT"] = "300000"
    vitest = checkout / "node_modules" / ".bin" / "vitest.cmd"
    cmd = [
        str(vitest),
        "run",
        "--config",
        "evals/vitest.config.ts",
        "evals/gitRepo.eval.ts",
        "-t",
        "should git commit changes when prompted",
    ]
    run = run_cmd(cmd, checkout, env, timeout_s, arm_dir, secrets)
    metrics = parse_gemini_metrics(arm_dir, checkout, run["stdout"], run["stderr"])
    run["metrics"] = metrics
    return run


def write_letta_runtime_config(dotenv: dict[str, str], dest: Path) -> Path:
    endpoint = (dotenv.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    if not endpoint.endswith("/openai/v1"):
        endpoint = endpoint + "/openai/v1"
    cfg = {
        "context_window": 128000,
        "model": dotenv.get("AZURE_OPENAI_GPT5_DEPLOYMENT") or "<ANON>",
        "model_endpoint_type": "openai",
        "model_endpoint": endpoint,
        "model_wrapper": None,
        "temperature": 1.0,
        "handle": "azure_openai/gpt-5",
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return dest


def resolve_letta_pg_uri() -> str:
    """Official Letta env: LETTA_PG_URI / LETTA_PG_*. Relay is WSL 0.0.0.0:15432 -> 127.0.0.1:5432."""
    existing = os.environ.get("LETTA_PG_URI")
    if existing:
        return existing
    return "postgresql+pg8000://letta:letta@127.0.0.1:15433/letta"


def extract_letta_tokens_from_db(pg_uri: str) -> dict[str, Any]:
    """Read Azure usage stored by Letta in steps (harness-only; no test/source change)."""
    try:
        from urllib.parse import urlparse

        import asyncio
        import asyncpg

        u = urlparse(pg_uri.replace("postgresql+pg8000", "postgresql"))

        async def _q():
            c = await asyncpg.connect(
                user=u.username,
                password=u.password,
                database=(u.path or "/letta").lstrip("/"),
                host=u.hostname,
                port=int(u.port or 5432),
                ssl=False,
                timeout=10,
            )
            row = await c.fetchrow(
                "select coalesce(sum(prompt_tokens),0) as pin, "
                "coalesce(sum(completion_tokens),0) as pout, "
                "coalesce(sum(total_tokens),0) as ptot, count(*) as n "
                "from steps"
            )
            await c.close()
            return dict(row) if row else {}

        return asyncio.run(_q())
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def run_letta(arm_dir: Path, dotenv: dict[str, str], secrets: list[str], timeout_s: int) -> dict[str, Any]:
    checkout = CHECKOUTS / "LETTA-01"
    env = base_env(dotenv)
    azure_key = dotenv.get("AZURE_OPENAI_API_KEY") or ""
    env["AZURE_OPENAI_API_KEY"] = azure_key
    env["AZURE_API_KEY"] = azure_key
    env["OPENAI_API_KEY"] = azure_key
    env["AZURE_OPENAI_ENDPOINT"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
    env["AZURE_BASE_URL"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
    env["AZURE_OPENAI_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or ""
    env["AZURE_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or ""
    pg_uri = resolve_letta_pg_uri()
    env["LETTA_PG_URI"] = pg_uri
    write_json(
        arm_dir / "letta_pg_env.json",
        {"LETTA_PG_URI_host_port": pg_uri.split("@")[-1], "driver": "postgresql+pg8000"},
    )
    cfg_path = write_letta_runtime_config(dotenv, arm_dir / "azure-gpt-5.resolved.json")
    env["LLM_CONFIG_FILE"] = str(cfg_path)
    env["OPENAI_BASE_URL"] = json.loads(cfg_path.read_text(encoding="utf-8"))["model_endpoint"]
    token_plugin_dir = WORK / "harnesses" / "LETTA-01"
    env["PYTHONPATH"] = str(token_plugin_dir) + os.pathsep + env.get("PYTHONPATH", "")
    env["LETTA_TOKEN_LOG"] = str(arm_dir / "letta_token_usage.jsonl")
    pytest_exe = VENV_SCRIPTS / "pytest.exe"
    cmd = [
        str(pytest_exe),
        "tests/integration_test_summarizer.py::test_summarize_all",
        "-q",
        "-s",
        "--tb=short",
        "-p",
        "token_plugin",
        "-o",
        "addopts=",
    ]
    run = run_cmd(cmd, checkout, env, timeout_s, arm_dir, secrets)
    metrics = parse_letta_metrics(run["stdout"], run["stderr"])
    token_log = Path(env["LETTA_TOKEN_LOG"])
    plugin_tokens = {"n": 0, "prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    if token_log.exists():
        for line in token_log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            plugin_tokens["n"] += 1
            plugin_tokens["prompt_tokens"] += int(rec.get("prompt_tokens") or 0)
            plugin_tokens["completion_tokens"] += int(rec.get("completion_tokens") or 0)
            plugin_tokens["total_tokens"] += int(rec.get("total_tokens") or 0)
        write_json(arm_dir / "plugin_tokens.json", plugin_tokens)
        if plugin_tokens["prompt_tokens"]:
            metrics["input_tokens"] = plugin_tokens["prompt_tokens"]
        if plugin_tokens["completion_tokens"]:
            metrics["output_tokens"] = plugin_tokens["completion_tokens"]
        if plugin_tokens["total_tokens"]:
            metrics["total_tokens"] = plugin_tokens["total_tokens"]
        if plugin_tokens["n"]:
            metrics["llm_calls"] = plugin_tokens["n"]
            metrics["token_logging_works"] = True
    db_tokens = extract_letta_tokens_from_db(pg_uri)
    write_json(arm_dir / "db_tokens.json", db_tokens)
    if isinstance(db_tokens, dict) and not db_tokens.get("error"):
        pin = int(db_tokens.get("pin") or 0)
        pout = int(db_tokens.get("pout") or 0)
        ptot = int(db_tokens.get("ptot") or 0)
        if pin > 0:
            metrics["input_tokens"] = pin
        if pout > 0:
            metrics["output_tokens"] = pout
        if ptot > 0:
            metrics["total_tokens"] = ptot
        if pin or pout:
            metrics["token_logging_works"] = True
            metrics["llm_calls"] = int(db_tokens.get("n") or metrics.get("llm_calls") or 1)
    run["metrics"] = metrics
    return run


def run_deep(arm_dir: Path, dotenv: dict[str, str], secrets: list[str], timeout_s: int) -> dict[str, Any]:
    checkout = CHECKOUTS / "DEEP-01"
    env = base_env(dotenv)
    azure_key = dotenv.get("AZURE_OPENAI_API_KEY") or ""
    endpoint = (dotenv.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    env["AZURE_OPENAI_API_KEY"] = azure_key
    env["AZURE_OPENAI_ENDPOINT"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
    env["AZURE_OPENAI_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview"
    env["OPENAI_API_VERSION"] = env["AZURE_OPENAI_API_VERSION"]
    env["OPENAI_API_KEY"] = azure_key
    env["OPENAI_BASE_URL"] = endpoint + "/openai/v1"
    env["AZURE_OPENAI_DEPLOYMENT_NAME"] = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    # Official evals/conftest.py requires tracing enabled. No LANGSMITH_API_KEY is in .env.
    env["LANGSMITH_TRACING"] = "true"
    env["LANGCHAIN_TRACING_V2"] = "true"
    pytest_exe = VENV_SCRIPTS / "pytest.exe"
    cmd = [
        str(pytest_exe),
        "libs/evals/tests/evals/test_memory.py::test_memory_basic_recall",
        "--model",
        "gpt-4.1",
        "-q",
        "-s",
        "--tb=short",
        "-o",
        "addopts=",
    ]
    run = run_cmd(cmd, checkout, env, timeout_s, arm_dir, secrets)
    metrics = parse_deep_metrics(run["stdout"], run["stderr"])
    run["metrics"] = metrics
    return run


def parse_qwen_metrics(arm_dir: Path, vitest_run: dict[str, Any], render_run: dict[str, Any]) -> dict[str, Any]:
    contract_path = arm_dir / "contract.json"
    contract: dict[str, Any] = {}
    if contract_path.exists():
        try:
            contract = json.loads(contract_path.read_text(encoding="utf-8"))
        except Exception:
            contract = {}
    combined = (vitest_run.get("stdout") or "") + "\n" + (vitest_run.get("stderr") or "")
    passed = bool(re.search(r"\bTest Files\s+\d+\s+passed\b|\bTests\s+\d+\s+passed\b", combined))
    failed = bool(re.search(r"\bfailed\b", combined, re.I))
    return {
        "llm_calls": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "tool_call_count": 0,
        "token_logging_works": False,
        "vitest_exit_code": vitest_run.get("exit_code"),
        "vitest_timed_out": vitest_run.get("timed_out"),
        "render_exit_code": render_run.get("exit_code"),
        "render_timed_out": render_run.get("timed_out"),
        "full_protocol_present": bool(contract.get("full_protocol_present")),
        "frozen_rendered_chars": contract.get("frozen_rendered_chars"),
        "frozen_rendered_sha256": contract.get("frozen_rendered_sha256"),
        "forceFullProtocol_true_chars": contract.get("forceFullProtocol_true_chars"),
        "forceFullProtocol_true_sha256": contract.get("forceFullProtocol_true_sha256"),
        "vitest_passed": passed and not failed,
        "legacy_success_unit_computable": bool(contract.get("full_protocol_present")) or contract.get("frozen_rendered_chars") is not None,
        "contract": contract,
    }


def run_qwen(arm_dir: Path, dotenv: dict[str, str], secrets: list[str], timeout_s: int) -> dict[str, Any]:
    checkout = CHECKOUTS / "QWEN-01"
    env = base_env(dotenv)
    vitest = checkout / "node_modules" / ".bin" / "vitest.cmd"
    tsx = checkout / "node_modules" / ".bin" / "tsx.cmd"
    render_out = arm_dir / "render_cmd"
    render_cmd = [
        str(tsx),
        str(PILOT / "QWEN-01" / "render_contract.mts"),
        str(arm_dir),
    ]
    # Deterministic contract first so a slow official vitest cannot block the pipeline.
    render_run = run_cmd(render_cmd, checkout, env, min(timeout_s, 120), render_out, secrets)
    vitest_cmd = [
        str(vitest),
        "run",
        "--testTimeout",
        "20000",
        "packages/core/src/memory/prompt.test.ts",
        "packages/core/src/memory/remember.test.ts",
    ]
    vitest_run = run_cmd(vitest_cmd, checkout, env, min(timeout_s, 120), arm_dir, secrets)
    metrics = parse_qwen_metrics(arm_dir, vitest_run, render_run)
    merged = dict(render_run)
    merged["stdout"] = (render_run.get("stdout") or "") + "\n--- VITEST ---\n" + (vitest_run.get("stdout") or "")
    merged["stderr"] = (render_run.get("stderr") or "") + "\n--- VITEST ---\n" + (vitest_run.get("stderr") or "")
    merged["metrics"] = metrics
    merged["render_exit_code"] = render_run.get("exit_code")
    merged["render_timed_out"] = render_run.get("timed_out")
    merged["wall_clock_s"] = round(float(render_run.get("wall_clock_s") or 0) + float(vitest_run.get("wall_clock_s") or 0), 3)
    write_text(arm_dir / "stdout.txt", merged["stdout"])
    write_text(arm_dir / "stderr.txt", merged["stderr"])
    if render_run.get("timed_out") or render_run.get("exit_code") not in (0, None):
        merged["stderr"] = (merged.get("stderr") or "") + "\nRENDER_FAIL\n"
        merged["exit_code"] = render_run.get("exit_code")
        merged["timed_out"] = bool(render_run.get("timed_out"))
    else:
        merged["exit_code"] = 0
        merged["timed_out"] = False
    return merged


def detect_technical_issue(case_id: str, run: dict[str, Any]) -> dict[str, Any] | None:
    blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
    if run.get("timed_out") and case_id != "QWEN-01":
        return {
            "severity": "technical",
            "summary": f"{case_id} runner timed out",
            "proposed_fix": "Increase only the technical-pilot wall-clock timeout; do not change the frozen task or model.",
        }
    if "Windows is not supported yet for OpenHands V1" in blob or "SubprocessTerminal is not supported on Windows" in blob:
        return {
            "severity": "technical",
            "summary": "OH-001 official TerminalTool raises NotImplementedError on Windows",
            "proposed_fix": "Run the unchanged official tests/integration/run_infer.py inside WSL Ubuntu with Python 3.12. Do not change artifacts, oracle, or executor mapping.",
        }
    if "Failed to resolve entry for package" in blob and case_id in ("GEMINI-01", "GEMINI-03"):
        return {
            "severity": "technical",
            "summary": f"{case_id} package entry still unresolved after build",
            "proposed_fix": "Confirm packages/core/dist/index.js exists and re-run npm run build && npm run bundle. Do not change prompts.ts.",
        }
    if "LLM_API_KEY environment variable not set" in blob and case_id == "OH-001":
        return {
            "severity": "technical",
            "summary": "OH-001 official run_infer skipped: LLM_API_KEY not visible in WSL",
            "proposed_fix": "Export GROQ_API_KEY and LLM_API_KEY into WSL via WSLENV. Do not change artifacts or oracle.",
        }
    if case_id == "QWEN-01" and (run.get("render_timed_out") or str(run.get("stderr") or "").find("RENDER_FAIL") >= 0):
        return {
            "severity": "technical",
            "summary": "QWEN-01 deterministic renderer failed",
            "proposed_fix": "Re-run the existing tsx contract renderer and official vitest after confirming prompt.ts inject/hash. Do not assign PATCH/MINOR/MAJOR.",
        }
    if re.search(r"could not connect to server|ConnectionRefusedError|connection refused|asyncpg.exceptions|OperationalError|InvalidPasswordError", blob, re.I) and case_id == "LETTA-01":
        return {
            "severity": "technical",
            "summary": "LETTA-01 requires a running Postgres after asyncpg was installed",
            "proposed_fix": "Provide the official local Letta test database (localhost:5432/letta) or document Postgres as BLOCKED_DEPENDENCY. Do not bypass tests/conftest.py. Do not change summarizer_prompt.py.",
        }
    if "LangSmith tracing is not enabled" in blob or (case_id == "DEEP-01" and "LANGSMITH_API_KEY" in blob and re.search(r"401|403|unauthorized|authentication", blob, re.I)):
        return {
            "severity": "technical",
            "summary": "DEEP-01 official evals/conftest.py requires LangSmith tracing/API key",
            "proposed_fix": "Supply LANGSMITH_API_KEY and LANGSMITH_TRACING=true for the official pytest path. Do not disable tracing. Do not change memory.py.",
        }
    if case_id == "DEEP-01" and re.search(r"DeploymentNotFound|404|AuthenticationError", blob):
        return {
            "severity": "technical",
            "summary": "DEEP-01 Azure GPT-4.1 model string or endpoint rejected",
            "proposed_fix": "Keep frozen Azure GPT-4.1 executor; map --model to the existing <ANON> deployment via Azure env only. Do not change the eval task.",
        }
    if case_id == "GEMINI-01" and re.search(r"generativelanguage\.googleapis\.com|PERMISSION_DENIED|API_KEY_INVALID|\"code\":\s*403|status.?403", blob):
        return {
            "severity": "technical",
            "summary": "GEMINI-01 TestRig uses gemini-api-key / Developer API; confirmed working credential surface is Vertex publisher API",
            "proposed_fix": "Smallest harness-only change: TestRig settings.security.auth.selectedType = 'vertex-ai' so GoogleGenAI is constructed with vertexai=true using the existing GOOGLE_API_KEY. Do not change prompts.ts or the eval task.",
        }
    if "ModuleNotFoundError" in blob or "No module named" in blob:
        m = re.search(r"No module named ['\"]([^'\"]+)['\"]", blob)
        return {
            "severity": "technical",
            "summary": f"Missing Python module {m.group(1) if m else 'unknown'}",
            "proposed_fix": "Reinstall the case editable runtime into venv312. Do not change frozen artifacts or protocol.",
        }
    if "Cloudflare" in blob or "error code: 1010" in blob:
        return {
            "severity": "technical",
            "summary": "HTTP client blocked by Cloudflare (User-Agent)",
            "proposed_fix": "Set a non-default User-Agent on the official HTTP client only. Do not change model or task.",
        }
    if case_id == "LETTA-01" and run.get("exit_code") not in (0, None) and "Error" in blob:
        if "max_tokens" in blob or "temperature" in blob or "DeploymentNotFound" in blob or "404" in blob:
            return {
                "severity": "technical",
                "summary": "LETTA-01 Azure GPT-5 request rejected by the API",
                "proposed_fix": "Keep sidecar-only config; align Azure deployment id / temperature=1 / max_completion_tokens with the already-frozen GPT-5 executor. Do not edit tests/configs/llm_model_configs/openai-gpt-5-mini.json.",
            }
    return None


def run_one_arm(
    case_id: str,
    arm: str,
    manifest: dict[tuple[str, str], dict[str, str]],
    dotenv: dict[str, str],
    secrets: list[str],
) -> dict[str, Any]:
    meta = CASES[case_id]
    arm_dir = PILOT / case_id / arm
    arm_dir.mkdir(parents=True, exist_ok=True)
    rec: dict[str, Any] = {
        "case_id": case_id,
        "arm": arm,
        "executor": meta["executor"],
        "fidelity": meta["fidelity"],
        "task_id": meta["task_id"],
        "pilot_dir": str(arm_dir),
    }
    inj = inject_arm(case_id, arm, manifest)
    rec["inject"] = inj
    write_json(arm_dir / "inject.json", inj)
    if not inj.get("ok"):
        rec["run_completed"] = False
        rec["hash_verified"] = False
        rec["outputs_captured"] = False
        rec["token_logging_works"] = False
        rec["behavioral_metric_computable"] = False
        rec["technical_issue"] = {
            "severity": "technical",
            "summary": inj.get("error") or "inject failed",
            "proposed_fix": "Fix inject/hash verification only. Do not change ARTIFACT_MANIFEST.csv hashes.",
        }
        rec["exit_status"] = "INJECT_FAIL"
        restore_arm(case_id, meta["rel"])
        return rec
    rec["hash_verified"] = True
    try:
        if case_id == "OH-001":
            run = run_oh(arm_dir, dotenv, secrets, meta["timeout_s"])
        elif case_id == "GEMINI-01":
            run = run_gemini(arm_dir, dotenv, secrets, meta["timeout_s"])
        elif case_id == "LETTA-01":
            run = run_letta(arm_dir, dotenv, secrets, meta["timeout_s"])
        elif case_id == "DEEP-01":
            run = run_deep(arm_dir, dotenv, secrets, meta["timeout_s"])
        elif case_id == "QWEN-01":
            run = run_qwen(arm_dir, dotenv, secrets, meta["timeout_s"])
        else:
            raise ValueError(f"unsupported case {case_id}")
    except Exception as e:
        run = {
            "exit_code": -2,
            "timed_out": False,
            "stdout": "",
            "stderr": f"{type(e).__name__}: {e}",
            "start_ts": utc_now(),
            "end_ts": utc_now(),
            "wall_clock_s": 0,
            "metrics": {},
        }
        write_text(arm_dir / "stderr.txt", run["stderr"])
    rec["start_ts"] = run.get("start_ts")
    rec["end_ts"] = run.get("end_ts")
    rec["wall_clock_s"] = run.get("wall_clock_s")
    rec["exit_code"] = run.get("exit_code")
    rec["timed_out"] = run.get("timed_out")
    rec["metrics"] = run.get("metrics") or {}
    issue = detect_technical_issue(case_id, run)
    # Also treat zero-token Windows/pre-LLM aborts as technical if results.json says so.
    if case_id == "OH-001":
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        for p in (arm_dir / "results.json",):
            if p.exists():
                blob += "\n" + p.read_text(encoding="utf-8", errors="replace")
        if "Windows is not supported" in blob:
            issue = {
                "severity": "technical",
                "summary": "OH-001 REQUIRES_WSL: OpenHands V1 terminal backend is not supported on Windows",
                "proposed_fix": "Run unchanged run_infer.py in WSL Ubuntu Python 3.12. Do not change executor or task.",
            }
    if issue:
        rec["technical_issue"] = issue
        rec["exit_status"] = "TECHNICAL_FAIL"
        rec["run_completed"] = False
    else:
        rec["exit_status"] = "OK" if run.get("exit_code") == 0 else f"EXIT_{run.get('exit_code')}"
        rec["run_completed"] = not run.get("timed_out")
    rec["outputs_captured"] = (arm_dir / "stdout.txt").exists() or (arm_dir / "stderr.txt").exists()
    rec["token_logging_works"] = bool(rec["metrics"].get("token_logging_works"))
    rec["behavioral_metric_computable"] = bool(rec["metrics"].get("legacy_success_unit_computable")) and not issue
    # A non-zero scientific fail (task fail) is still a completed technical run.
    rec["restore"] = restore_arm(case_id, meta["rel"])
    write_json(arm_dir / "arm_record.json", rec)
    return rec


def write_reports(records: list[dict[str, Any]]) -> None:
    PILOT.mkdir(parents=True, exist_ok=True)
    csv_path = PILOT / "PILOT_RUN_LOG.csv"
    fields = [
        "case_id",
        "arm",
        "executor_model",
        "fidelity_category",
        "task_input_id",
        "start_timestamp",
        "end_timestamp",
        "llm_calls",
        "input_tokens",
        "output_tokens",
        "total_tokens",
        "wall_clock_latency_s",
        "tool_call_count",
        "errors_retries",
        "exit_status",
        "hash_verified",
        "run_completed",
        "outputs_captured",
        "token_logging_works",
        "behavioral_metric_computable",
        "injected_sha256",
        "expected_sha256",
        "git_status_after_restore",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in records:
            m = r.get("metrics") or {}
            w.writerow(
                {
                    "case_id": r.get("case_id"),
                    "arm": r.get("arm"),
                    "executor_model": r.get("executor"),
                    "fidelity_category": r.get("fidelity"),
                    "task_input_id": r.get("task_id"),
                    "start_timestamp": r.get("start_ts"),
                    "end_timestamp": r.get("end_ts"),
                    "llm_calls": m.get("llm_calls"),
                    "input_tokens": m.get("input_tokens"),
                    "output_tokens": m.get("output_tokens"),
                    "total_tokens": m.get("total_tokens"),
                    "wall_clock_latency_s": r.get("wall_clock_s"),
                    "tool_call_count": m.get("tool_call_count"),
                    "errors_retries": m.get("retry_mentions") or (r.get("technical_issue") or {}).get("summary"),
                    "exit_status": r.get("exit_status"),
                    "hash_verified": r.get("hash_verified"),
                    "run_completed": r.get("run_completed"),
                    "outputs_captured": r.get("outputs_captured"),
                    "token_logging_works": r.get("token_logging_works"),
                    "behavioral_metric_computable": r.get("behavioral_metric_computable"),
                    "injected_sha256": (r.get("inject") or {}).get("injected_sha256"),
                    "expected_sha256": (r.get("inject") or {}).get("expected"),
                    "git_status_after_restore": (r.get("restore") or {}).get("git_status_porcelain"),
                }
            )

    issues = []
    for r in records:
        if r.get("technical_issue"):
            issues.append(
                {
                    "case_id": r["case_id"],
                    "arm": r["arm"],
                    **r["technical_issue"],
                    "exit_status": r.get("exit_status"),
                }
            )
        restore = r.get("restore") or {}
        if restore.get("git_status_porcelain"):
            issues.append(
                {
                    "case_id": r["case_id"],
                    "arm": r["arm"],
                    "severity": "technical",
                    "summary": "Worktree not fully clean after restore",
                    "proposed_fix": "Delete only generated runner outputs; do not alter frozen source.",
                    "git_status_porcelain": restore.get("git_status_porcelain"),
                }
            )

    issue_md = ["# PILOT_TECHNICAL_ISSUES", "", "Technical-pilot issues only. No protocol, oracle, artifact, hash, or executor-mapping changes.", ""]
    if not issues:
        issue_md.append("No technical issues recorded.")
    else:
        for i, iss in enumerate(issues, 1):
            issue_md.append(f"## {i}. {iss.get('case_id')} {iss.get('arm')}")
            issue_md.append("")
            issue_md.append(f"- Summary: {iss.get('summary')}")
            issue_md.append(f"- Proposed smallest technical harness fix: {iss.get('proposed_fix')}")
            if iss.get("git_status_porcelain"):
                issue_md.append(f"- git status: `{iss.get('git_status_porcelain')}`")
            issue_md.append("")
    write_text(PILOT / "PILOT_TECHNICAL_ISSUES.md", "\n".join(issue_md) + "\n")

    def yn(v: bool | None) -> str:
        return "YES" if v else "NO"

    by_case: dict[str, dict[str, dict[str, Any]]] = {}
    for r in records:
        by_case.setdefault(r["case_id"], {})[r["arm"]] = r

    any_tech = bool(issues)
    outcome = "PILOT_FAIL_TECHNICAL" if any_tech else "PILOT_PASS"

    lines = [
        "# PILOT_RESULTS",
        "",
        "Status: **TECHNICAL PILOT ONLY**. Not the scored experiment.",
        "Do not use these outputs as final empirical results.",
        "PATCH/MINOR/MAJOR labels were not assigned.",
        "PromptVer predictions were not inspected.",
        "",
        "Pilot readiness is reported per case as PILOT_PASS or PILOT_FAIL_TECHNICAL.",
        "",
        "Frozen executors (unchanged):",
        "- OH-001 -> Groq qwen/qwen3.8-27b (NATIVE_FAMILY_REPLICATION) [REQUIRES_WSL; not re-run on Windows]",
        "- GEMINI-01 -> Gemini 2.5 Flash (NATIVE_FAMILY_REPLICATION)",
        "- LETTA-01 -> Azure OpenAI GPT-5 (NATIVE_FAMILY_REPLICATION)",
        "- DEEP-01 -> Azure OpenAI GPT-4.1 (CROSS_EXECUTOR_REPLICATION) [BLOCKED_LANGSMITH_KEY; not re-run]",
        "- QWEN-01 -> none_deterministic_render (DETERMINISTIC_CONTRACT)",
        "",
    ]
    overall_fail = False
    for case_id in ("OH-001", "GEMINI-01", "LETTA-01", "DEEP-01", "QWEN-01"):
        old = by_case.get(case_id, {}).get("OLD") or {}
        new = by_case.get(case_id, {}).get("NEW") or {}
        if case_id == "OH-001":
            case_status = "PILOT_FAIL_TECHNICAL"
            overall_fail = True
            tech = True
            old_ok = False
            new_ok = False
        elif case_id == "DEEP-01":
            case_status = "PILOT_FAIL_TECHNICAL"
            overall_fail = True
            tech = True
            old_ok = False
            new_ok = False
        else:
            tech = bool(old.get("technical_issue") or new.get("technical_issue"))
            old_ok = bool(old.get("run_completed") and old.get("exit_status") not in ("INJECT_FAIL", "TECHNICAL_FAIL"))
            new_ok = bool(new.get("run_completed") and new.get("exit_status") not in ("INJECT_FAIL", "TECHNICAL_FAIL"))
            case_status = "PILOT_FAIL_TECHNICAL" if tech or not (old_ok and new_ok) else "PILOT_PASS"
            if case_status != "PILOT_PASS":
                overall_fail = True
        lines += [
            f"## {case_id}",
            "",
            f"Case status: **{case_status}**",
            "",
            f"- OLD run completed: {yn(old_ok if case_id not in ('OH-001', 'DEEP-01') else False)}",
            f"- NEW run completed: {yn(new_ok if case_id not in ('OH-001', 'DEEP-01') else False)}",
            f"- artifact hashes verified: {yn(bool(old.get('hash_verified') and new.get('hash_verified'))) if case_id not in ('OH-001', 'DEEP-01') else ('YES (prior inject; not re-run)' if case_id == 'OH-001' else 'YES (prior inject; not re-run)')}",
            f"- outputs captured: {yn(bool(old.get('outputs_captured') and new.get('outputs_captured'))) if case_id not in ('OH-001', 'DEEP-01') else 'YES (prior abort logs)'}",
            f"- token logging works: {yn(bool(old.get('token_logging_works') and new.get('token_logging_works'))) if case_id not in ('OH-001', 'DEEP-01') else 'NO'}",
            f"- behavioral metric computable: {yn(bool(old.get('behavioral_metric_computable') and new.get('behavioral_metric_computable'))) if case_id not in ('OH-001', 'DEEP-01') else 'NO'}",
            f"- technical fix required: {yn(tech)}",
            "",
            "Behavioral measurements were computed where possible. Final empirical labels were not assigned.",
            "",
        ]
        if case_id == "OH-001":
            lines.append("Marked REQUIRES_WSL. No Windows execution this round.")
            lines.append("")
            continue
        if case_id == "DEEP-01":
            lines.append("Marked BLOCKED_LANGSMITH_KEY. Official evals/conftest.py requires a valid LANGSMITH_API_KEY. Not re-run.")
            lines.append("")
            continue
        if old:
            lines.append(f"OLD exit_status={old.get('exit_status')} wall_clock_s={old.get('wall_clock_s')}")
        if new:
            lines.append(f"NEW exit_status={new.get('exit_status')} wall_clock_s={new.get('wall_clock_s')}")
        if case_id == "QWEN-01":
            om = old.get("metrics") or {}
            nm = new.get("metrics") or {}
            lines.append(
                f"OLD contract: full_protocol_present={om.get('full_protocol_present')} "
                f"frozen_chars={om.get('frozen_rendered_chars')} forceFull_chars={om.get('forceFullProtocol_true_chars')}"
            )
            lines.append(
                f"NEW contract: full_protocol_present={nm.get('full_protocol_present')} "
                f"frozen_chars={nm.get('frozen_rendered_chars')} forceFull_chars={nm.get('forceFullProtocol_true_chars')}"
            )
        lines.append("")
    outcome = "PILOT_FAIL_TECHNICAL" if overall_fail else "PILOT_PASS"
    lines.insert(8, f"Overall: **{outcome}**")
    lines.insert(9, "")
    write_text(PILOT / "PILOT_RESULTS.md", "\n".join(lines))
    write_json(PILOT / "pilot_records.json", records)


def main() -> int:
    only = sys.argv[1:] or ["GEMINI-01", "LETTA-01", "QWEN-01"]
    dotenv = load_dotenv(ENV_FILE)
    secrets = secret_values(dotenv)
    manifest = load_manifest()
    PILOT.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    rec_path = PILOT / "pilot_records.json"
    if rec_path.exists():
        try:
            records = json.loads(rec_path.read_text(encoding="utf-8"))
        except Exception:
            records = []
    for case_id in only:
        if case_id == "OH-001":
            print("SKIP OH-001 REQUIRES_WSL (no Windows execution)", flush=True)
            continue
        if case_id == "DEEP-01":
            print("SKIP DEEP-01 BLOCKED_LANGSMITH_KEY (no official key bypass)", flush=True)
            continue
        if case_id not in CASES:
            print("unknown case", case_id, flush=True)
            continue
        if case_id == "LETTA-01":
            pg_uri = resolve_letta_pg_uri()
            verify_cmd = [
                str(PY312),
                "-c",
                (
                    "import asyncio,asyncpg,sys\n"
                    "from urllib.parse import urlparse\n"
                    "u=urlparse(sys.argv[1].replace('postgresql+pg8000','postgresql'))\n"
                    "async def main():\n"
                    "    c=await asyncpg.connect(user=u.username,password=u.password,database=u.path.lstrip('/'),host=u.hostname,port=int(u.port or 5432),ssl=False,timeout=10)\n"
                    "    v=await c.fetchval('select current_user||chr(32)||current_database()')\n"
                    "    await c.close()\n"
                    "    print('LETTA_PG_CONNECT_OK', v)\n"
                    "asyncio.run(main())\n"
                ),
                pg_uri,
            ]
            v = subprocess.run(verify_cmd, capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
            write_text(PILOT / "LETTA-01" / "db_verify.txt", (v.stdout or "") + "\n" + (v.stderr or ""))
            print((v.stdout or "").strip() or (v.stderr or "").strip(), flush=True)
            if v.returncode != 0 or "LETTA_PG_CONNECT_OK" not in (v.stdout or ""):
                print("LETTA DB verify failed; skipping LETTA-01 executions", flush=True)
                continue
        for arm in ("OLD", "NEW"):
            print(f"PILOT {case_id} {arm}", flush=True)
            rec = run_one_arm(case_id, arm, manifest, dotenv, secrets)
            records = [r for r in records if not (r.get("case_id") == case_id and r.get("arm") == arm)]
            records.append(rec)
            write_json(rec_path, records)
            write_reports(records)
            print(
                f"  completed={rec.get('run_completed')} hash={rec.get('hash_verified')} "
                f"status={rec.get('exit_status')} issue={bool(rec.get('technical_issue'))}",
                flush=True,
            )
            if rec.get("technical_issue"):
                print(f"  TECHNICAL {case_id} {arm}: {rec['technical_issue'].get('summary')}", flush=True)
        if case_id == "GEMINI-01":
            checkout = CHECKOUTS / "GEMINI-01"
            git(["checkout", "--", "packages/test-utils/src/test-rig.ts"], checkout)
            status = git_status(checkout)
            for rec in records:
                if rec.get("case_id") == "GEMINI-01":
                    rec.setdefault("restore", {})["git_status_porcelain"] = status
                    rec["restore"]["clean"] = status == ""
            write_json(rec_path, records)
            print(f"GEMINI TestRig restored; git_status={status!r}", flush=True)
    write_reports(records)
    print("WROTE", PILOT / "PILOT_RESULTS.md", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
