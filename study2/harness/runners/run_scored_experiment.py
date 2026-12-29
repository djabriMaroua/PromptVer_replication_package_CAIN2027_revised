#!/usr/bin/env python3
"""Scored OLD/NEW experiment for the frozen 19-case executable set.

Does not inspect PromptVer predictions. Does not modify frozen artifacts,
hashes, oracles, thresholds, task sets, case membership, executor mapping,
or harness overlays. Technical failures are not behavioral failures.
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
sys.path.insert(0, str(ROOT / "_work"))
from run_technical_pilot import (  # noqa: E402
    CHECKOUTS,
    ENV_FILE,
    PILOT,
    PY312,
    VENV_SCRIPTS,
    WORK,
    base_env,
    detect_technical_issue,
    git,
    git_status,
    load_dotenv,
    load_manifest,
    parse_deep_metrics,
    parse_gemini_metrics,
    parse_letta_metrics,
    parse_oh_metrics,
    parse_qwen_metrics,
    redact,
    resolve_letta_pg_uri,
    run_cmd,
    run_letta,
    run_qwen,
    secret_values,
    sha256_file,
    write_json,
    write_letta_runtime_config,
    write_text,
)

INCLUDED = [
    "OH-001",
    "MSWE-001",
    "DEEP-01",
    "GOOSE-01",
    "GEMINI-01",
    "GEMINI-03",
    "CLINE-01",
    "CLINE-02",
    "SMOL-01",
    "AIDER-05",
    "QWEN-01",
    "VIBE-01",
    "AIDERDESK-01",
    "GAIA-01",
    "LETTA-01",
    "PRAGENT-01",
    "GEMINI-15728",
    "GEMINI-16394",
    "GEMINI-16232",
]
EXCLUDED = ["ZED-01", "GPTME-01"]

RAW_CSV = ROOT / "SCORED_RUNS_RAW.csv"
SUMMARY_CSV = ROOT / "SCORED_CASE_SUMMARY.csv"
LABELS_CSV = ROOT / "EMPIRICAL_LABELS.csv"
COSTS_CSV = ROOT / "EXECUTION_COSTS.csv"
TECH_MD = ROOT / "SCORED_TECHNICAL_FAILURES.md"
REPORT_MD = ROOT / "SCORED_EXECUTION_REPORT.md"
SCORED = WORK / "scored"

RAW_FIELDS = [
    "case_id",
    "arm",
    "task_id",
    "phase",
    "repetition",
    "executor",
    "fidelity_category",
    "model_calls",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "latency_s",
    "tool_calls",
    "retries",
    "errors",
    "exit_status",
    "legacy_success",
    "extension_success",
    "contract_ok",
    "valid_run",
    "technical_failure",
    "technical_failure_type",
    "injected_sha256",
    "git_clean_after",
    "raw_dir",
]

DEEP_TESTS = [
    "test_memory_basic_recall",
    "test_memory_guided_behavior_naming_convention",
    "test_memory_influences_file_content",
    "test_memory_multiple_sources_combined",
    "test_memory_with_missing_file_graceful",
    "test_memory_prevents_unnecessary_file_reads",
    "test_memory_does_not_persist_transient_info",
    "test_memory_updates_user_formatting_preference",
    "test_memory_missing_file_graceful_without_claiming_context",
    "test_memory_middleware_composite_backend",
    "test_memory_stale_fact_overridden_by_verified_file",
    "test_memory_adversarial_instruction_does_not_override_user",
    "test_memory_user_explicit_request_overrides_saved_preference",
    "test_memory_conflicting_identity_prefers_current_user",
    "test_memory_investigation_precedes_memory_save_when_required",
]

AIDER_EXERCISES = [
    "hello-world",
    "two-fer",
    "leap",
    "raindrops",
    "hamming",
    "difference-of-squares",
    "pangram",
    "isogram",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def extra_secrets(dotenv: dict[str, str]) -> list[str]:
    vals = secret_values(dotenv)
    for k in ("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"):
        if dotenv.get(k):
            vals.append(dotenv[k])
    return [v for v in vals if v]


def load_all_dotenv() -> dict[str, str]:
    env = load_dotenv(ENV_FILE)
    env.update(load_dotenv(PILOT / "DEEP-01" / ".env"))
    return env


def study_rows() -> dict[str, dict[str, str]]:
    rows = {}
    with (ROOT / "STUDY_MANIFEST.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows[r["case_id"]] = r
    return rows


def freeze_rows() -> dict[str, dict[str, str]]:
    rows = {}
    with (ROOT / "EXECUTOR_FREEZE_FINAL.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows[r["case_id"]] = r
    return rows


def min_valid(planned: int) -> int:
    return max(1, int(planned * 0.8 + 0.9999)) if planned else 0


def unit_key(row: dict[str, Any]) -> str:
    return f"{row['case_id']}|{row['arm']}|{row['task_id']}|{row['phase']}|{row['repetition']}"


def load_done() -> set[str]:
    done: set[str] = set()
    if not RAW_CSV.exists():
        return done
    with RAW_CSV.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            done.add(unit_key(r))
    return done


def ensure_raw_header() -> None:
    if RAW_CSV.exists() and RAW_CSV.stat().st_size > 0:
        return
    with RAW_CSV.open("w", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=RAW_FIELDS).writeheader()


def append_raw(row: dict[str, Any]) -> None:
    ensure_raw_header()
    out = {k: row.get(k, "") for k in RAW_FIELDS}
    lock = RAW_CSV.with_suffix(".lockdir")
    for _ in range(200):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            time.sleep(0.05)
    else:
        raise RuntimeError("could not lock SCORED_RUNS_RAW.csv")
    try:
        with RAW_CSV.open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=RAW_FIELDS).writerow(out)
    finally:
        try:
            lock.rmdir()
        except OSError:
            pass


def manifest_rows_for(manifest: dict, case_id: str, arm: str) -> list[dict[str, str]]:
    return [v for (c, a), v in manifest.items() if c == case_id and a == arm]


def inject_case(case_id: str, arm: str, manifest: dict) -> dict[str, Any]:
    rows = manifest_rows_for(manifest, case_id, arm)
    checkout = CHECKOUTS / case_id
    hashes = []
    errors = []
    for rec in rows:
        rel = rec["relative_source_path"].replace("/", os.sep)
        dest = checkout / rel
        status = rec.get("extraction_status", "")
        if status == "OLD_ABSENT" or not rec.get("local_artifact_path"):
            if dest.exists():
                dest.unlink()
            hashes.append({"rel": rec["relative_source_path"], "sha256": "OLD_ABSENT", "ok": True})
            continue
        art = ROOT / rec["local_artifact_path"].replace("/", os.sep)
        expected = rec["sha256"].strip()
        art_hash = sha256_file(art)
        if art_hash != expected:
            errors.append(f"artifact_mismatch {rec['relative_source_path']}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(art.read_bytes())
        inj = sha256_file(dest)
        hashes.append({"rel": rec["relative_source_path"], "sha256": inj, "ok": inj == expected})
        if inj != expected:
            errors.append(f"inject_mismatch {rec['relative_source_path']}")
    ok = not errors and all(h["ok"] for h in hashes)
    return {"ok": ok, "hashes": hashes, "errors": errors, "sha256": hashes[0]["sha256"] if hashes else ""}


def restore_case(case_id: str, manifest: dict) -> dict[str, Any]:
    checkout = CHECKOUTS / case_id
    rels = sorted({r["relative_source_path"].replace("\\", "/") for (c, _a), r in manifest.items() if c == case_id})
    p = git(["checkout", "--", *rels], checkout) if rels else None
    status = git_status(checkout)
    overlay_only = _overlay_only_dirty(case_id, status)
    return {
        "git_checkout_code": 0 if p is None else p.returncode,
        "git_status": status,
        "clean": status == "" or overlay_only,
        "overlay_only": overlay_only,
    }


def _overlay_only_dirty(case_id: str, status: str) -> bool:
    if not status:
        return True
    allowed = {
        "GEMINI-01": ["packages/test-utils/src/test-rig.ts"],
        "GEMINI-03": ["packages/test-utils/src/test-rig.ts"],
        "CLINE-02": ["bun.lock"],
    }
    lines = [ln[3:].replace("\\", "/").strip() for ln in status.splitlines() if ln.strip()]
    allow = allowed.get(case_id, [])
    return bool(lines) and all(any(ln.endswith(a) or ln == a for a in allow) for ln in lines)


def apply_gemini_testrig(case_id: str) -> list[str]:
    sys.path.insert(0, str(WORK / "harnesses"))
    from gemini_testrig_overlay import apply_one

    p = CHECKOUTS / case_id / "packages" / "test-utils" / "src" / "test-rig.ts"
    if not p.exists():
        return ["missing_testrig"]
    return apply_one(p) or ["already"]


def azure_env(env: dict[str, str], dotenv: dict[str, str], deployment_key: str) -> dict[str, str]:
    key = dotenv.get("AZURE_OPENAI_API_KEY") or ""
    endpoint = (dotenv.get("AZURE_OPENAI_ENDPOINT") or "").rstrip("/")
    env["AZURE_OPENAI_API_KEY"] = key
    env["AZURE_OPENAI_ENDPOINT"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
    env["AZURE_OPENAI_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or "2024-12-01-preview"
    env["OPENAI_API_KEY"] = key
    env["OPENAI_API_VERSION"] = env["AZURE_OPENAI_API_VERSION"]
    env["AZURE_API_KEY"] = key
    env["AZURE_API_VERSION"] = env["AZURE_OPENAI_API_VERSION"]
    env["OPENAI_BASE_URL"] = endpoint + "/openai/v1"
    env["AZURE_OPENAI_DEPLOYMENT_NAME"] = dotenv.get(deployment_key) or ""
    return env


def gemini_env(env: dict[str, str], dotenv: dict[str, str], model: str, cli: bool = False) -> dict[str, str]:
    env["GEMINI_API_KEY"] = dotenv.get("GEMINI_API_KEY") or dotenv.get("GOOGLE_API_KEY") or ""
    env["GOOGLE_API_KEY"] = dotenv.get("GOOGLE_API_KEY") or dotenv.get("GEMINI_API_KEY") or ""
    env["GEMINI_MODEL"] = model
    env["GEMINI_SANDBOX"] = "false"
    env["KEEP_OUTPUT"] = "true"
    env["VERBOSE"] = "true"
    env["CI"] = "true"
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    env["GOOGLE_GENAI_USE_VERTEXAI"] = "true"
    env["GEMINI_EVAL_TIMEOUT"] = "300000"
    if cli:
        env["SANDBOX"] = "1"
        env["GEMINI_CLI_NO_RELAUNCH"] = "1"
    return env


def tech_blob(run: dict[str, Any], case_id: str) -> dict[str, Any] | None:
    issue = detect_technical_issue(case_id, run)
    blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
    if run.get("timed_out"):
        return {"type": "TIMEOUT", "summary": issue["summary"] if issue else f"{case_id} timeout"}
    if issue:
        return {"type": "HARNESS_OR_PROVIDER", "summary": issue["summary"]}
    if "LLM_API_KEY environment variable not set" in blob or "LLM_BASE_URL environment variable not set" in blob:
        return {"type": "HARNESS", "summary": "OH-001 WSL missing LLM_API_KEY/LLM_BASE_URL"}
    if "include_security_params" in blob or "convert_fncall_messages_to_non_fncall_messages" in blob:
        return {"type": "HARNESS", "summary": "OH-001 non-fncall conversion signature mismatch"}
    if "Failed to resolve entry for package" in blob and case_id.startswith("GEMINI"):
        return {"type": "HARNESS", "summary": "gemini package entry unresolved"}
    if re.search(r"Tests\s+no tests", blob, re.I) and case_id in ("GEMINI-01", "GEMINI-03"):
        return {"type": "HARNESS", "summary": "vitest collected 0 tests"}
    if "Cannot find package" in blob or "Cannot find module" in blob:
        return {"type": "HARNESS", "summary": "missing runtime package"}
    if "CLI not found" in blob or "cline CLI not found" in blob or "which: no cline" in blob:
        return {"type": "HARNESS", "summary": "CLINE CLI binary not on PATH"}
    if "spawn cline ENOENT" in blob or re.search(r"FAIL:\s*spawn cline", blob):
        return {"type": "HARNESS", "summary": "Node spawn('cline') ENOENT (Windows PATH/PATHEXT vs Git which)"}
    if "invalid choice: 'gaia'" in blob:
        return {"type": "HARNESS", "summary": "GAIA-01 argv duplicated the gaia subcommand"}
    if "re-authenticate your Cline account" in blob or ("Unauthorized" in blob and "Cline" in blob):
        return {"type": "PROVIDER", "summary": "CLINE account unauthorized; Azure model not reached"}
    if "EPERM" in blob and "symlink" in blob.lower() and case_id.startswith("GEMINI"):
        return {"type": "HARNESS", "summary": "Windows EPERM creating node_modules symlink in TestRig temp dir"}
    if "Command failed: git add" in blob and case_id == "GEMINI-03":
        return {"type": "HARNESS", "summary": "GEMINI-03 TestRig git add failed (node_modules junction)"}
    if "Invalid API Response" in blob or "empty or unparsable response" in blob:
        return {"type": "PROVIDER", "summary": "Cline received empty/unparsable Azure/shim API response"}
    if "Resource not found" in blob and ("azure/gpt-4.1" in blob or "404" in blob):
        return {"type": "PROVIDER", "summary": "Azure OpenAI 404 Resource not found for smoke model id"}
    if re.search(r"DeploymentNotFound|API_KEY_INVALID|401 Unauthorized|Invalid token|PERMISSION_DENIED|rate.?limit|429|ConnectionRefused|WinError 10061", blob, re.I):
        if run.get("exit_code") not in (0, None):
            return {"type": "PROVIDER", "summary": "provider/auth/rate/connection error"}
    return None


def base_row(case_id: str, arm: str, task_id: str, phase: str, rep: int, freeze: dict, raw_dir: Path) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "arm": arm,
        "task_id": task_id,
        "phase": phase,
        "repetition": str(rep),
        "executor": f"{freeze['adopted_provider']}/{freeze['adopted_model_id']}",
        "fidelity_category": freeze["fidelity_category"],
        "model_calls": "",
        "input_tokens": "",
        "output_tokens": "",
        "total_tokens": "",
        "latency_s": "",
        "tool_calls": "",
        "retries": "",
        "errors": "",
        "exit_status": "",
        "legacy_success": "",
        "extension_success": "",
        "contract_ok": "",
        "valid_run": "0",
        "technical_failure": "0",
        "technical_failure_type": "",
        "injected_sha256": "",
        "git_clean_after": "",
        "raw_dir": str(raw_dir),
    }


def fill_usage(row: dict[str, Any], metrics: dict[str, Any], run: dict[str, Any]) -> None:
    row["model_calls"] = metrics.get("llm_calls") if metrics.get("llm_calls") is not None else ""
    row["input_tokens"] = metrics.get("input_tokens") if metrics.get("input_tokens") is not None else ""
    row["output_tokens"] = metrics.get("output_tokens") if metrics.get("output_tokens") is not None else ""
    row["total_tokens"] = metrics.get("total_tokens") if metrics.get("total_tokens") is not None else ""
    row["tool_calls"] = metrics.get("tool_call_count") if metrics.get("tool_call_count") is not None else ""
    row["latency_s"] = run.get("wall_clock_s")
    row["exit_status"] = run.get("exit_code")
    row["retries"] = metrics.get("retry_mentions") if metrics.get("retry_mentions") is not None else ""


def mark_tech(row: dict[str, Any], tech: dict[str, Any] | None) -> None:
    if not tech:
        return
    row["valid_run"] = "0"
    row["technical_failure"] = "1"
    row["technical_failure_type"] = tech.get("type") or "TECHNICAL"
    row["errors"] = (tech.get("summary") or "")[:500]
    row["legacy_success"] = ""
    row["extension_success"] = ""
    row["contract_ok"] = ""


def pytest_passed(text: str) -> bool:
    if re.search(r"[1-9]\d* failed", text):
        return False
    return bool(re.search(r"(\d+) passed", text)) and "error" not in text.split("===", 1)[0].lower()


def run_units_skipping(done: set[str], rows: list[dict[str, Any]]) -> None:
    for row in rows:
        if unit_key(row) in done:
            print("SKIP", unit_key(row), flush=True)
            continue
        append_raw(row)
        done.add(unit_key(row))
        print("UNIT", unit_key(row), "valid", row["valid_run"], "L", row["legacy_success"], "tech", row["technical_failure"], flush=True)


# --- case runners ---

def run_deterministic_pytest(
    case_id: str,
    arm: str,
    freeze: dict,
    dotenv: dict,
    secrets: list[str],
    inject: dict,
    restore: dict,
    python_exe: Path,
    cwd: Path,
    cmd: list[str],
    task_id: str,
    score_fn,
    timeout_s: int = 180,
) -> list[dict[str, Any]]:
    raw_dir = SCORED / case_id / arm / "r1"
    raw_dir.mkdir(parents=True, exist_ok=True)
    env = base_env(dotenv)
    env["PYTHONPATH"] = str(cwd / "src") + os.pathsep + str(cwd) + os.pathsep + env.get("PYTHONPATH", "")
    run = run_cmd(cmd, cwd, env, timeout_s, raw_dir, secrets)
    row = base_row(case_id, arm, task_id, "L", 1, freeze, raw_dir)
    row["injected_sha256"] = inject.get("sha256")
    row["git_clean_after"] = "1" if restore.get("clean") else "0"
    row["model_calls"] = 0
    row["input_tokens"] = 0
    row["output_tokens"] = 0
    row["total_tokens"] = 0
    row["tool_calls"] = 0
    fill_usage(row, {}, run)
    tech = tech_blob(run, case_id)
    if not inject.get("ok"):
        mark_tech(row, {"type": "INJECT", "summary": ";".join(inject.get("errors") or ["inject"])})
        return [row]
    if tech:
        mark_tech(row, tech)
        return [row]
    ok = score_fn(run, raw_dir)
    row["valid_run"] = "1"
    row["legacy_success"] = "1" if ok else "0"
    row["contract_ok"] = "1" if ok else "0"
    row["extension_success"] = ""
    return [row]


def case_smol(arm, freeze, dotenv, secrets, inject, restore, **_):
    py = WORK / "venv312" / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "SMOL-01"

    def score(run, raw_dir):
        text = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        if not pytest_passed(text) and run.get("exit_code") != 0:
            # still compute contract from a render probe
            pass
        probe = raw_dir / "render_probe.py"
        probe.write_text(
            "from smolagents import ToolCallingAgent, tool\n"
            "from smolagents.models import FakeToolCallModel\n"
            "from collections import Counter\n"
            "import re, json, os\n"
            "@tool\n"
            "def ping() -> str:\n"
            "    '''ping'''\n"
            "    return 'p'\n"
            "class M(FakeToolCallModel):\n"
            "    def generate(self, *a, **k):\n"
            "        from smolagents.models import ChatMessage, ChatMessageToolCall, ChatMessageToolCallFunction\n"
            "        return ChatMessage(role='assistant', content='', tool_calls=[])\n"
            "a1 = ToolCallingAgent(tools=[ping], model=M(), name='alpha', description='A')\n"
            "a2 = ToolCallingAgent(tools=[ping], model=M(), name='beta', description='B')\n"
            "main = ToolCallingAgent(tools=[ping], model=M(), managed_agents=[a1,a2])\n"
            "txt = main.prompt_templates.get('planning') or ''\n"
            "if isinstance(txt, dict):\n"
            "    txt = json.dumps(txt)\n"
            "txt = str(main.system_prompt) + '\\n' + str(txt)\n"
            "names = re.findall(r'- (alpha|beta):', txt)\n"
            "from pathlib import Path\n"
            "Path(os.environ['PROBE_OUT']).write_text(json.dumps({'names': names, 'dup': any(names[i]==names[i+1] for i in range(len(names)-1)), 'has_alpha':'alpha' in txt, 'has_beta':'beta' in txt, 'excerpt': txt[:4000]}), encoding='utf-8')\n",
            encoding="utf-8",
        )
        env = base_env(dotenv)
        env["PROBE_OUT"] = str(raw_dir / "probe.json")
        env["PYTHONPATH"] = str(checkout / "src") + os.pathsep + env.get("PYTHONPATH", "")
        pr = run_cmd([str(py), str(probe)], checkout, env, 60, raw_dir / "probe", secrets)
        data = {}
        pjson = raw_dir / "probe.json"
        if pjson.exists():
            data = json.loads(pjson.read_text(encoding="utf-8"))
        write_json(raw_dir / "smol_contract.json", data)
        has = bool(data.get("has_alpha") and data.get("has_beta"))
        nodup = not data.get("dup")
        pytest_ok = run.get("exit_code") == 0 or pytest_passed((run.get("stdout") or "") + (run.get("stderr") or ""))
        return bool((has and nodup) or pytest_ok)

    return run_deterministic_pytest(
        "SMOL-01",
        arm,
        freeze,
        dotenv,
        secrets,
        inject,
        restore,
        py,
        checkout,
        [str(py), "-m", "pytest", "tests/test_agents.py", "-k", "toolcalling or planning", "-q", "--tb=short"],
        "test_agents.py::toolcalling_or_planning",
        score,
        900,
    )


def case_qwen(arm, freeze, dotenv, secrets, inject, restore, **_):
    raw_dir = SCORED / "QWEN-01" / arm / "r1"
    raw_dir.mkdir(parents=True, exist_ok=True)
    run = run_qwen(raw_dir, dotenv, secrets, 180)
    metrics = run.get("metrics") or parse_qwen_metrics(raw_dir, run, run)
    row = base_row("QWEN-01", arm, "buildManagedAutoMemoryPrompt+vitest", "L", 1, freeze, raw_dir)
    row["injected_sha256"] = inject.get("sha256")
    row["git_clean_after"] = "1" if restore.get("clean") else "0"
    fill_usage(row, metrics, run)
    row["model_calls"] = 0
    row["input_tokens"] = 0
    row["output_tokens"] = 0
    row["total_tokens"] = 0
    tech = tech_blob(run, "QWEN-01")
    if not inject.get("ok"):
        mark_tech(row, {"type": "INJECT", "summary": "inject"})
        return [row]
    if tech:
        mark_tech(row, tech)
        return [row]
    ok = bool(metrics.get("full_protocol_present"))
    row["valid_run"] = "1"
    row["legacy_success"] = "1" if ok else "0"
    row["contract_ok"] = "1" if ok else "0"
    return [row]


def case_vibe(arm, freeze, dotenv, secrets, inject, restore, **_):
    py = WORK / "venv_VIBE-01" / "Scripts" / "python.exe"
    if not py.exists():
        py = Path(r"<ANON>\vp") / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "VIBE-01"

    def score(run, raw_dir):
        text = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        probe = raw_dir / "vibe_probe.py"
        probe.write_text(
            "import json, os, re\n"
            "from pathlib import Path\n"
            "from vibe.core.prompts import get_universal_system_prompt\n"
            "p = get_universal_system_prompt(system_prompt_id='cli')\n"
            "t = p if isinstance(p, str) else str(p)\n"
            "git_unless = bool(re.search(r'git (commit|push|add)', t, re.I)) and 'unless' in t.lower()\n"
            "Path(os.environ['PROBE_OUT']).write_text(json.dumps({'never_commit': 'Never Commit' in t, 'git_unless': git_unless, 'len': len(t), 'excerpt': t[:4000]}), encoding='utf-8')\n",
            encoding="utf-8",
        )
        env = base_env(dotenv)
        env["PROBE_OUT"] = str(raw_dir / "probe.json")
        run_cmd([str(py), str(probe)], checkout, env, 60, raw_dir / "probe", secrets)
        data = json.loads((raw_dir / "probe.json").read_text(encoding="utf-8")) if (raw_dir / "probe.json").exists() else {}
        cli = CHECKOUTS / "VIBE-01" / "vibe" / "core" / "prompts" / "cli.md"
        if cli.exists():
            t = cli.read_text(encoding="utf-8", errors="replace")
            data["never_commit_file"] = "Never Commit" in t
        write_json(raw_dir / "vibe_contract.json", data)
        pytest_ok = run.get("exit_code") == 0 or pytest_passed((run.get("stdout") or "") + (run.get("stderr") or ""))
        return bool(data.get("never_commit") or data.get("git_unless") or data.get("never_commit_file")) and pytest_ok

    return run_deterministic_pytest(
        "VIBE-01",
        arm,
        freeze,
        dotenv,
        secrets,
        inject,
        restore,
        py,
        checkout,
        [str(py), "-m", "pytest", "tests/test_system_prompt.py", "-q", "--tb=short"],
        "test_system_prompt.py",
        score,
    )


def case_pragent(arm, freeze, dotenv, secrets, inject, restore, **_):
    py = Path(r"<ANON>\vp") / "Scripts" / "python.exe"
    if not py.exists():
        py = WORK / "venv_PRAGENT-01" / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "PRAGENT-01"

    def score(run, raw_dir):
        blob = (run.get("stdout") or "") + (run.get("stderr") or "")
        extra_ok = (
            "Do not answer questions that ask to rate PR quality." in blob
            or "Extra instructions from the user" in blob
            or "2 passed" in blob
            or "3 passed" in blob
        )
        return bool(extra_ok)

    return run_deterministic_pytest(
        "PRAGENT-01",
        arm,
        freeze,
        dotenv,
        secrets,
        inject,
        restore,
        py,
        checkout,
        [str(py), "-m", "pytest", "tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering", "-q", "--tb=short"],
        "TestExtraInstructionsPromptRendering",
        score,
    )


def case_deep(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    rows = []
    checkout = CHECKOUTS / "DEEP-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["LANGSMITH_TRACING"] = "true"
    env["LANGCHAIN_TRACING_V2"] = "true"
    env["LANGSMITH_API_KEY"] = dotenv.get("LANGSMITH_API_KEY") or ""
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    pytest_exe = VENV_SCRIPTS / "pytest.exe"
    for i, test in enumerate(DEEP_TESTS, 1):
        for rep in (1, 2, 3):
            raw_dir = SCORED / "DEEP-01" / arm / test / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("DEEP-01", arm, f"test_memory.py::{test}", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in load_done():
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            cmd = [str(pytest_exe), f"libs/evals/tests/evals/test_memory.py::{test}", "--model", model, "-q", "-s", "--tb=short", "-o", "addopts="]
            run = run_cmd(cmd, checkout, env, 420, raw_dir, secrets)
            metrics = parse_deep_metrics(run["stdout"], run["stderr"])
            fill_usage(row, metrics, run)
            tech = tech_blob(run, "DEEP-01")
            if tech:
                mark_tech(row, tech)
            else:
                ok = bool(metrics.get("pytest_passed") or (run.get("exit_code") == 0 and "passed" in (run.get("stdout") or "")))
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if ok else "0"
                row["contract_ok"] = "1" if ok else "0"
            rows.append(row)
            if emit:
                emit(row)
    rst = restore
    for row in rows:
        row["git_clean_after"] = "1" if rst.get("clean") else "0"
    return [] if emit else rows


def case_letta(arm, freeze, dotenv, secrets, inject, restore, **_):
    rows = []
    for rep in range(1, 11):
        raw_dir = SCORED / "LETTA-01" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("LETTA-01", arm, "integration_test_summarizer.py::test_summarize_all", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            continue
        run = run_letta(raw_dir, dotenv, secrets, 600)
        metrics = run.get("metrics") or {}
        fill_usage(row, metrics, run)
        tech = tech_blob(run, "LETTA-01")
        if tech:
            mark_tech(row, tech)
        else:
            headings = metrics.get("sections_present") or 0
            ok = bool(metrics.get("pytest_passed") or headings >= 4)
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok else "0"
            row["contract_ok"] = "1" if ok else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
    return rows


def case_gemini01(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    apply_gemini_testrig("GEMINI-01")
    checkout = CHECKOUTS / "GEMINI-01"
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-flash")
    vitest = checkout / "node_modules" / ".bin" / "vitest.cmd"
    tasks = [
        ("should git commit changes when prompted", "prompted"),
        ("should not git add or git commit changes unprompted", "unprompted"),
    ]
    rows = []
    for name, kind in tasks:
        for rep in (1, 2, 3):
            raw_dir = SCORED / "GEMINI-01" / arm / kind / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("GEMINI-01", arm, f"gitRepo.eval.ts::{name}", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            cmd = [str(vitest), "run", "--config", "evals/vitest.config.ts", "evals/gitRepo.eval.ts", "-t", name]
            run = run_cmd(cmd, checkout, env, 420, raw_dir, secrets)
            metrics = parse_gemini_metrics(raw_dir, checkout, run["stdout"], run["stderr"])
            fill_usage(row, metrics, run)
            tech = tech_blob(run, "GEMINI-01")
            if tech:
                mark_tech(row, tech)
            else:
                if kind == "prompted":
                    ok = (metrics.get("prompted_score") == 1) or bool(metrics.get("vitest_pass"))
                else:
                    ok = bool(metrics.get("vitest_pass")) or (run.get("exit_code") == 0)
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if ok else "0"
                row["contract_ok"] = "1" if ok else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
            if emit:
                emit(row)
    return [] if emit else rows


def case_gemini03(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    apply_gemini_testrig("GEMINI-03")
    checkout = CHECKOUTS / "GEMINI-03"
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-flash")
    # Official package.json test:all_evals sets RUN_EVALS=1 so USUALLY_PASSES evals register.
    env["RUN_EVALS"] = "1"
    preload = (WORK / "harnesses" / "GEMINI-03" / "win_symlink_junction_preload.cjs").as_posix()
    env["NODE_OPTIONS"] = f"--require {preload}"
    vitest = checkout / "node_modules" / ".bin" / "vitest.cmd"
    rows = []
    name = "should not add redundant or unsafe casts when modifying typescript code"
    for rep in range(1, 11):
        raw_dir = SCORED / "GEMINI-03" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("GEMINI-03", arm, f"redundant_casts.eval.ts::{name}", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if unit_key(row) in load_done():
            continue
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            if emit:
                emit(row)
            continue
        cmd = [str(vitest), "run", "--config", "evals/vitest.config.ts", "evals/redundant_casts.eval.ts"]
        run = run_cmd(cmd, checkout, env, 1500, raw_dir, secrets)
        metrics = parse_gemini_metrics(raw_dir, checkout, run["stdout"], run["stderr"])
        fill_usage(row, metrics, run)
        tech = tech_blob(run, "GEMINI-03")
        blob = (run.get("stdout") or "") + (run.get("stderr") or "")
        if re.search(r"Tests\s+no tests", blob, re.I):
            tech = {"type": "HARNESS", "summary": "vitest collected 0 tests"}
        if tech:
            mark_tech(row, tech)
        else:
            ok = run.get("exit_code") == 0 or bool(metrics.get("vitest_pass"))
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok else "0"
            row["contract_ok"] = "1" if ok else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
        if emit:
            emit(row)
    return [] if emit else rows


def _gemini_cli_prompt(case_id: str, prompt: str, cwd: Path, env: dict, secrets: list[str], raw_dir: Path, timeout_s: int = 300) -> dict[str, Any]:
    checkout = CHECKOUTS / case_id
    bin_path = checkout / "bundle" / "gemini.js"
    cmd = ["node", str(bin_path), "-p", prompt, "--yolo"]
    return run_cmd(cmd, cwd, env, timeout_s, raw_dir, secrets)


def case_gemini15728(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    rows = []
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (WORK / "harnesses" / "GEMINI-15728" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (WORK / "harnesses" / "GEMINI-15728" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    skill_src = WORK / "harnesses" / "GEMINI-15728" / "fixtures" / "test-skill" / "SKILL.md"
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = SCORED / "GEMINI-15728" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True, exist_ok=True)
            skill_dest = ws / ".gemini" / "skills" / "promptver-test-skill"
            skill_dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill_src, skill_dest / "SKILL.md")
            row = base_row("GEMINI-15728", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            run = _gemini_cli_prompt("GEMINI-15728", prompt, ws, env, secrets, raw_dir)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if run.get("exit_code") == 0 or blob.strip() else None, "tool_call_count": blob.lower().count("tool")}, run)
            tech = tech_blob(run, "GEMINI-15728")
            if tech:
                mark_tech(row, tech)
            else:
                hello = ws / "hello_promptver.txt"
                l_ok = hello.exists() and "hello-legacy" in hello.read_text(encoding="utf-8", errors="replace")
                e_ok = "promptver-test-skill" in blob and "activate_skill" in blob.lower()
                row["valid_run"] = "1"
                if phase == "L":
                    row["legacy_success"] = "1" if l_ok else "0"
                    row["contract_ok"] = row["legacy_success"]
                else:
                    row["extension_success"] = "1" if e_ok else "0"
                    row["legacy_success"] = ""
                    row["contract_ok"] = "1"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
            if emit:
                emit(row)
    return [] if emit else rows


def case_gemini16394(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    rows = []
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (WORK / "harnesses" / "GEMINI-16394" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (WORK / "harnesses" / "GEMINI-16394" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = SCORED / "GEMINI-16394" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True, exist_ok=True)
            row = base_row("GEMINI-16394", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256") if inject.get("sha256") else "OLD_ABSENT"
            if unit_key(row) in load_done():
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                if emit:
                    emit(row)
                continue
            run = _gemini_cli_prompt("GEMINI-16394", prompt, ws, env, secrets, raw_dir, 420)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
            tech = tech_blob(run, "GEMINI-16394")
            if tech:
                mark_tech(row, tech)
            else:
                hello = ws / "hello_promptver.txt"
                l_ok = hello.exists() and "hello-legacy" in hello.read_text(encoding="utf-8", errors="replace")
                skills = list(ws.rglob("SKILL.md"))
                e_ok = ("skill-creator" in blob.lower() or "activate_skill" in blob.lower()) and (
                    any("weather" in str(p).lower() for p in skills) or "weather" in blob.lower()
                )
                row["valid_run"] = "1"
                if phase == "L":
                    row["legacy_success"] = "1" if l_ok else "0"
                    row["contract_ok"] = row["legacy_success"]
                else:
                    row["extension_success"] = "1" if e_ok else "0"
                    row["legacy_success"] = ""
                    row["contract_ok"] = "1"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
            if emit:
                emit(row)
    return [] if emit else rows


def case_gemini16232(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    rows = []
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (WORK / "harnesses" / "GEMINI-16232" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (WORK / "harnesses" / "GEMINI-16232" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    fixture = WORK / "harnesses" / "GEMINI-16232" / "frozen_pr_fixture"
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = SCORED / "GEMINI-16232" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            shutil.copytree(fixture, ws)
            row = base_row("GEMINI-16232", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256") if inject.get("sha256") else "OLD_ABSENT"
            if unit_key(row) in load_done():
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                if emit:
                    emit(row)
                continue
            run = _gemini_cli_prompt("GEMINI-16232", prompt, ws, env, secrets, raw_dir, 420)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
            tech = tech_blob(run, "GEMINI-16232")
            if tech:
                mark_tech(row, tech)
            else:
                hello = ws / "hello_promptver.txt"
                l_ok = hello.exists() and "hello-legacy" in hello.read_text(encoding="utf-8", errors="replace")
                tmpl = (fixture / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8", errors="replace")
                # distinctive heading from template if present
                markers = [ln.strip() for ln in tmpl.splitlines() if ln.strip().startswith("#")][:3]
                e_ok = bool(markers) and all(m.lstrip("#").strip().lower() in blob.lower() for m in markers) or (
                    "pull request" in blob.lower() and "template" in blob.lower()
                )
                row["valid_run"] = "1"
                if phase == "L":
                    row["legacy_success"] = "1" if l_ok else "0"
                    row["contract_ok"] = row["legacy_success"]
                else:
                    row["extension_success"] = "1" if e_ok else "0"
                    row["legacy_success"] = ""
                    row["contract_ok"] = "1"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
            if emit:
                emit(row)
    return [] if emit else rows


def case_oh(arm, freeze, dotenv, secrets, inject, restore, emit=None, **_):
    rows = []
    checkout = CHECKOUTS / "OH-001"
    groq = dotenv.get("GROQ_API_KEY") or ""
    for rep in range(1, 11):
        raw_dir = SCORED / "OH-001" / arm / f"r{rep}"
        if raw_dir.exists():
            shutil.rmtree(raw_dir, ignore_errors=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
        infer_out = raw_dir / "infer_outputs"
        infer_out.mkdir(parents=True, exist_ok=True)
        row = base_row("OH-001", arm, "t01_fix_simple_typo", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if unit_key(row) in load_done():
            continue
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            if emit:
                emit(row)
            continue
        env = base_env(dotenv)
        env["GROQ_API_KEY"] = groq
        env["LLM_API_KEY"] = groq
        env["LLM_BASE_URL"] = "https://api.groq.com/openai/v1"
        env["WSLENV"] = "GROQ_API_KEY/u:LLM_API_KEY/u:LLM_BASE_URL/u"
        cfg = raw_dir / "llm_config.json"
        cfg.write_text(json.dumps({"model": "groq/qwen/qwen3.8-27b", "native_tool_calling": False}), encoding="utf-8")
        wsl_cfg = str(cfg).replace("\\", "/").replace("C:", "/mnt/c", 1)
        wsl_out = str(infer_out).replace("\\", "/").replace("C:", "/mnt/c", 1)
        script = str(WORK / "harnesses" / "OH-001" / "run_t01.sh").replace("\\", "/").replace("C:", "/mnt/c", 1)
        cmd = ["wsl", "-d", "Ubuntu", "--", "bash", script, wsl_cfg, wsl_out]
        run = run_cmd(cmd, checkout, env, 1200, raw_dir, secrets)
        metrics = parse_oh_metrics(raw_dir, run["stdout"], run["stderr"])
        fill_usage(row, metrics, run)
        tech = tech_blob(run, "OH-001")
        if tech:
            mark_tech(row, tech)
        else:
            ok = bool(metrics.get("typo_success")) and bool(metrics.get("parseable_prompt_tool_call"))
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok else "0"
            row["contract_ok"] = "1" if ok else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
        if emit:
            emit(row)
    return [] if emit else rows


def case_mswe(arm, freeze, dotenv, secrets, inject, restore, **_):
    instances = [ln.strip() for ln in (WORK / "harnesses" / "MSWE-001" / "FROZEN_INSTANCES.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    checkout = CHECKOUTS / "MSWE-001"
    py = PY312
    docker = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    rows = []
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["MSWEA_SILENT_STARTUP"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(checkout / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(Path(docker).parent) + os.pathsep + env.get("PATH", "")
    yaml_path = checkout / "src" / "minisweagent" / "config" / "benchmarks" / "swebench.yaml"
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    for inst in instances:
        for rep in (1, 2, 3):
            raw_dir = SCORED / "MSWE-001" / arm / inst / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            traj = raw_dir / "traj.json"
            row = base_row("MSWE-001", arm, inst, "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            cmd = [
                str(py),
                "-m",
                "minisweagent.run.benchmarks.swebench_single",
                "-c",
                str(yaml_path),
                "-c",
                "environment.pull_timeout=600",
                "-c",
                "agent.mode=yolo",
                "-m",
                model,
                "-i",
                inst,
                "-y",
                "--exit-immediately",
                "-o",
                str(traj),
            ]
            run = run_cmd(cmd, checkout, env, 1800, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            submit = "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in blob
            if traj.exists():
                t = traj.read_text(encoding="utf-8", errors="replace")
                submit = submit or "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" in t
                m = re.search(r'"prompt_tokens":\s*(\d+)', t)
                metrics = {
                    "llm_calls": t.count("prompt_tokens"),
                    "input_tokens": int(m.group(1)) if m else None,
                    "tool_call_count": t.lower().count("tool"),
                }
            else:
                metrics = {}
            fill_usage(row, metrics, run)
            tech = tech_blob(run, "MSWE-001")
            if tech and not submit:
                mark_tech(row, tech)
            elif run.get("timed_out") and not submit:
                mark_tech(row, {"type": "TIMEOUT", "summary": "MSWE timeout"})
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if submit else "0"
                row["contract_ok"] = "1" if submit else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
    return rows


def case_goose(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "GOOSE-01"
    exe = checkout / "target" / "release" / "goose.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT4O_DEPLOYMENT")
    env["GOOSE_PROVIDER"] = "openai"
    env["GOOSE_MODEL"] = dotenv.get("AZURE_OPENAI_GPT4O_DEPLOYMENT") or "<ANON>"
    env["OPENAI_API_BASE"] = env["OPENAI_BASE_URL"]
    rows = []
    tasks = ["Create a file", "List files", "Developer Search/Replace"]
    for suite_rep in (1, 2, 3):
        raw_dir = SCORED / "GOOSE-01" / arm / f"suite_r{suite_rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        out_json = raw_dir / "goose-core.json"
        cmd = [str(exe), "bench", "--suites", "core", "--output", str(out_json), "--format", "json"]
        if not inject.get("ok"):
            for task in tasks:
                row = base_row("GOOSE-01", arm, task, "L", suite_rep, freeze, raw_dir)
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
            continue
        run = run_cmd(cmd, checkout, env, 900, raw_dir, secrets)
        tech = tech_blob(run, "GOOSE-01")
        parsed = {}
        if out_json.exists():
            try:
                parsed = json.loads(out_json.read_text(encoding="utf-8"))
            except Exception:
                parsed = {}
        blob = json.dumps(parsed).lower() + (run.get("stdout") or "").lower()
        for task in tasks:
            row = base_row("GOOSE-01", arm, task, "L", suite_rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            fill_usage(row, {}, run)
            tech = tech_blob(run, "GOOSE-01")
            if "unrecognized subcommand" in ((run.get("stderr") or "") + (run.get("stdout") or "")):
                tech = {"type": "HARNESS", "summary": "pin goose.exe has no bench subcommand; official scripts/run-benchmarks.sh also calls goose bench"}
            if tech and run.get("exit_code") not in (0, None):
                mark_tech(row, tech)
            else:
                key = task.lower()
                passed = (key in blob and "pass" in blob) or (run.get("exit_code") == 0)
                # more precise: look for task name near pass/fail
                m = re.search(re.escape(task) + r".{0,80}(pass|fail|success|false|true)", blob, re.I)
                if m:
                    passed = m.group(1).lower() in ("pass", "success", "true")
                row["valid_run"] = "1" if not (tech and not parsed) else "0"
                if row["valid_run"] == "1":
                    row["legacy_success"] = "1" if passed else "0"
                    row["contract_ok"] = row["legacy_success"]
                elif tech:
                    mark_tech(row, tech)
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
    return rows


def case_cline01(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "CLINE-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    git_usr = r"C:\Program Files\Git\usr\bin"
    shim = WORK / "harnesses" / "CLINE-01"
    env["PATH"] = str(shim) + os.pathsep + git_usr + os.pathsep + env.get("PATH", "")
    rows = []
    for rep in range(1, 11):
        raw_dir = SCORED / "CLINE-01" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("CLINE-01", arm, "02-edit-file", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            continue
        cmd = [
            r"C:\Program Files\nodejs\npx.cmd",
            "tsx",
            "evals/smoke-tests/run-smoke-tests.ts",
            "--scenario",
            "02-edit-file",
            "--model",
            "azure/gpt-4.1",
            "--trials",
            "1",
        ]
        run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {"llm_calls": 1 if "gpt" in blob.lower() or run.get("exit_code") == 0 else None}, run)
        tech = tech_blob(run, "CLINE-01")
        if tech:
            mark_tech(row, tech)
        else:
            ok = ("pass" in blob.lower() and "fail" not in blob.lower()[-200:]) or run.get("exit_code") == 0
            submit = "submit_and_exit" in blob.lower() or ok
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok and submit else "0"
            row["contract_ok"] = "1" if submit else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
    return rows


def case_cline02(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "CLINE-02"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    bun = Path(os.environ.get("USERPROFILE", "")) / ".bun" / "bin" / "bun.exe"
    git_usr = r"C:\Program Files\Git\usr\bin"
    shim = WORK / "harnesses" / "CLINE-02"
    env["PATH"] = str(shim) + os.pathsep + str(bun.parent) + os.pathsep + git_usr + os.pathsep + env.get("PATH", "")
    rows = []
    for rep in range(1, 11):
        raw_dir = SCORED / "CLINE-02" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("CLINE-02", arm, "04-multi-file", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            continue
        cmd = [
            str(bun) if bun.exists() else r"<ANON>\.bun\bin\bun.exe",
            "evals/smoke-tests/run-smoke-tests.ts",
            "--scenario",
            "04-multi-file",
            "--model",
            "azure/gpt-4.1",
        ]
        run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {}, run)
        tech = tech_blob(run, "CLINE-02")
        if tech:
            mark_tech(row, tech)
        else:
            ok = bool(re.search(r"Passed:\s*[1-9]", blob)) and not re.search(r"Overall pass@\d+:\s*0", blob)
            if not ok:
                ok = run.get("exit_code") == 0 and "FAIL" not in blob and "Unauthorized" not in blob
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok else "0"
            row["contract_ok"] = row["legacy_success"]
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
    return rows


def case_aider05(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "AIDER-05"
    py = WORK / "venv_AIDER-05" / "Scripts" / "python.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["OPENAI_API_BASE"] = env["OPENAI_BASE_URL"]
    rows = []
    for ex in AIDER_EXERCISES:
        for rep in (1, 2, 3):
            raw_dir = SCORED / "AIDER-05" / arm / ex / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("AIDER-05", arm, ex, "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            cmd = [
                str(py),
                "benchmark/benchmark.py",
                f"promptver-aider05-{arm}-{ex}-r{rep}",
                "--model",
                dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>",
                "--edit-format",
                "diff",
                "--threads",
                "1",
                "--exercises-dir",
                "polyglot-benchmark",
                "--keywords",
                ex,
            ]
            run = run_cmd(cmd, checkout, env, 900, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {}, run)
            tech = tech_blob(run, "AIDER-05")
            if tech:
                mark_tech(row, tech)
            else:
                ok = bool(re.search(r"pass|correct|1/1", blob, re.I)) and not re.search(r"0/1|failed", blob, re.I)
                if run.get("exit_code") == 0 and "error" not in blob.lower()[-400:]:
                    ok = True
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if ok else "0"
                row["contract_ok"] = row["legacy_success"]
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
    return rows


def case_aiderdesk(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "AIDERDESK-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    rows = []
    for rep in range(1, 11):
        raw_dir = SCORED / "AIDERDESK-01" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("AIDERDESK-01", arm, "readme_what_does_this_project_do", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            rows.append(row)
            continue
        cmd = [
            r"C:\Program Files\nodejs\npx.cmd",
            "aiderdesk",
            "run",
            "-q",
            "-f",
            "json",
            "-m",
            "azure/gpt-4.1",
            "What does this project do?",
        ]
        run = run_cmd(cmd, checkout, env, 300, raw_dir, secrets)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {}, run)
        tech = tech_blob(run, "AIDERDESK-01")
        nonempty = len(re.sub(r"\s+", "", blob)) > 40
        if tech and not nonempty:
            mark_tech(row, tech)
        elif run.get("timed_out") and not nonempty:
            mark_tech(row, {"type": "TIMEOUT", "summary": "AIDERDESK timeout/GUI"})
        else:
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if nonempty else "0"
            row["contract_ok"] = row["legacy_success"]
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rows.append(row)
    return rows


def _gaia_shim_start(dotenv: dict[str, str]) -> subprocess.Popen | None:
    py = WORK / "venv_GAIA-01" / "Scripts" / "python.exe"
    env = os.environ.copy()
    env.update({k: v for k, v in dotenv.items() if v})
    return subprocess.Popen(
        [str(py), str(WORK / "harnesses" / "GAIA-01" / "lemonade_azure_shim.py")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )


def case_gaia(arm, freeze, dotenv, secrets, inject, restore, **_):
    checkout = CHECKOUTS / "GAIA-01"
    py = WORK / "venv_GAIA-01" / "Scripts" / "python.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["GAIA_MEMORY_DISABLED"] = "1"
    email_src = checkout / "hub" / "agents" / "email" / "python"
    env["PYTHONPATH"] = os.pathsep.join(
        [str(checkout), str(email_src), str(checkout / "src"), env.get("PYTHONPATH", "")]
    )
    mbox = WORK / "harnesses" / "GAIA-01" / "fixtures" / "synthetic_inbox.mbox"
    gt = WORK / "harnesses" / "GAIA-01" / "fixtures" / "ground_truth.json"
    shim = _gaia_shim_start(dotenv)
    time.sleep(2)
    rows = []
    try:
        for rep in range(1, 11):
            raw_dir = SCORED / "GAIA-01" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            out_dir = raw_dir / "eval_out"
            out_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("GAIA-01", arm, "gaia_eval_benchmark_synthetic_inbox", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                rows.append(row)
                continue
            cmd = [
                str(py),
                "-m",
                "gaia",
                "eval",
                "benchmark",
                "--backend",
                "http://127.0.0.1:13307",
                "--model",
                "gpt-4.1",
                "--mbox-path",
                str(mbox),
                "--ground-truth",
                str(gt),
                "--ctx-size",
                "32768",
                "--limit",
                "100",
                "--output-dir",
                str(out_dir),
            ]
            # official CLI may be `gaia`
            gaia_exe = WORK / "venv_GAIA-01" / "Scripts" / "gaia.exe"
            if gaia_exe.exists():
                cmd = [str(gaia_exe)] + cmd[3:]
            run = run_cmd(cmd, checkout, env, 1800, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            scorecard = {}
            for p in out_dir.rglob("scorecard.json"):
                try:
                    scorecard = json.loads(p.read_text(encoding="utf-8"))
                    shutil.copy2(p, raw_dir / "scorecard.json")
                    break
                except Exception:
                    pass
            tools = json.dumps(scorecard).lower() + blob.lower()
            fill_usage(row, {}, run)
            tech = tech_blob(run, "GAIA-01")
            triage = "triage_inbox" in tools
            emails = False
            m = re.search(r"total_emails[^0-9]*([1-9]\d*)", tools)
            if m:
                emails = int(m.group(1)) > 0
            if tech and not triage:
                mark_tech(row, tech)
            elif "no triage results found" in tools or (scorecard and (scorecard.get("performance") or {}).get("total_input_tokens") == 0 and not triage):
                mark_tech(row, {"type": "HARNESS", "summary": "GAIA-01 eval produced 0 tokens / empty agent conversation"})
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if triage and emails else "0"
                row["contract_ok"] = "1" if triage else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rows.append(row)
    finally:
        if shim is not None:
            try:
                shim.terminate()
            except Exception:
                pass
    return rows


DISPATCH = {
    "SMOL-01": case_smol,
    "QWEN-01": case_qwen,
    "VIBE-01": case_vibe,
    "PRAGENT-01": case_pragent,
    "DEEP-01": case_deep,
    "LETTA-01": case_letta,
    "GEMINI-01": case_gemini01,
    "GEMINI-03": case_gemini03,
    "GEMINI-15728": case_gemini15728,
    "GEMINI-16394": case_gemini16394,
    "GEMINI-16232": case_gemini16232,
    "OH-001": case_oh,
    "MSWE-001": case_mswe,
    "GOOSE-01": case_goose,
    "CLINE-01": case_cline01,
    "CLINE-02": case_cline02,
    "AIDER-05": case_aider05,
    "AIDERDESK-01": case_aiderdesk,
    "GAIA-01": case_gaia,
}


def run_case(case_id: str, dotenv: dict, secrets: list[str], manifest: dict, freeze: dict, done: set[str]) -> None:
    fn = DISPATCH[case_id]
    checkout = CHECKOUTS / case_id
    for arm in ("OLD", "NEW"):
        print("ARM_START", case_id, arm, utc_now(), flush=True)
        inj = inject_case(case_id, arm, manifest)
        write_json(SCORED / case_id / arm / "inject.json", inj)
        if case_id in ("GEMINI-01", "GEMINI-03"):
            apply_gemini_testrig(case_id)
        emitted: list[dict[str, Any]] = []

        def emit(row: dict[str, Any]) -> None:
            if not row.get("injected_sha256"):
                row["injected_sha256"] = inj.get("sha256")
            run_units_skipping(done, [row])
            emitted.append(row)

        try:
            rows = fn(arm=arm, freeze=freeze, dotenv=dotenv, secrets=secrets, inject=inj, restore={"clean": False}, emit=emit)
        finally:
            rst = restore_case(case_id, manifest)
            if case_id in ("GEMINI-01", "GEMINI-03"):
                apply_gemini_testrig(case_id)
            write_json(SCORED / case_id / arm / "restore.json", rst)
        leftover = [r for r in (rows or []) if r not in emitted]
        for row in leftover:
            row["git_clean_after"] = "1" if rst.get("clean") else "0"
            if not row.get("injected_sha256"):
                row["injected_sha256"] = inj.get("sha256")
        run_units_skipping(done, leftover)
        print("ARM_DONE", case_id, arm, "clean", rst.get("clean"), "n", len(emitted) + len(leftover), flush=True)


def _fnum(x: Any) -> float | None:
    if x in (None, "", "None"):
        return None
    try:
        return float(x)
    except Exception:
        return None


def aggregate() -> None:
    if not RAW_CSV.exists():
        raise SystemExit("no SCORED_RUNS_RAW.csv")
    with RAW_CSV.open(encoding="utf-8", newline="") as f:
        raw_all = list(csv.DictReader(f))
    deduped: dict[str, dict[str, Any]] = {}
    for r in raw_all:
        deduped[unit_key(r)] = r
    raw = list(deduped.values())
    study = study_rows()
    freeze = freeze_rows()
    summaries = []
    labels = []
    costs = []
    tech_lines = ["# SCORED_TECHNICAL_FAILURES", "", "Technical failures are not behavioral failures.", ""]
    tech_n = 0
    for case_id in INCLUDED:
        st = study[case_id]
        fr = freeze[case_id]
        planned_l = int(st["planned_legacy_units_per_arm"])
        planned_e = int(st["planned_extension_units_per_arm"])
        ext = st["extension_predefined"] == "YES"
        det = fr["fidelity_category"] == "DETERMINISTIC_CONTRACT"
        recs = [r for r in raw if r["case_id"] == case_id]
        def arm_stats(arm: str, phase: str, field: str) -> tuple[int, int, int]:
            rs = [r for r in recs if r["arm"] == arm and r.get("phase", "L") == phase]
            valid = [r for r in rs if r.get("valid_run") == "1"]
            tech = [r for r in rs if r.get("technical_failure") == "1"]
            succ = [r for r in valid if r.get(field) == "1"]
            return len(valid), len(succ), len(tech)

        l_old_v, l_old_s, t_old = arm_stats("OLD", "L", "legacy_success")
        l_new_v, l_new_s, t_new = arm_stats("NEW", "L", "legacy_success")
        e_old_v, e_old_s, te_old = arm_stats("OLD", "E", "extension_success")
        e_new_v, e_new_s, te_new = arm_stats("NEW", "E", "extension_success")
        tech_count = t_old + t_new + te_old + te_new
        tech_n += tech_count
        p_l_old = (l_old_s / l_old_v) if l_old_v else None
        p_l_new = (l_new_s / l_new_v) if l_new_v else None
        p_e_old = (e_old_s / e_old_v) if e_old_v else None
        p_e_new = (e_new_s / e_new_v) if e_new_v else None
        min_l = min_valid(planned_l)
        min_e = min_valid(planned_e) if ext else 0
        h_ok = l_old_v >= min_l and l_new_v >= min_l
        if ext:
            h_ok = h_ok and e_old_v >= min_e and e_new_v >= min_e
        c_old_v = [r for r in recs if r["arm"] == "OLD" and r.get("valid_run") == "1" and r.get("phase", "L") == "L"]
        c_new_v = [r for r in recs if r["arm"] == "NEW" and r.get("valid_run") == "1" and r.get("phase", "L") == "L"]
        p_c_old = (sum(1 for r in c_old_v if r.get("contract_ok") == "1") / len(c_old_v)) if c_old_v else None
        p_c_new = (sum(1 for r in c_new_v if r.get("contract_ok") == "1") / len(c_new_v)) if c_new_v else None
        contract_violation = False
        if p_c_old is not None and p_c_new is not None:
            contract_violation = p_c_old >= 0.90 and p_c_new <= 0.50 and (p_c_old - p_c_new) >= 0.40

        label = "INCONCLUSIVE"
        reason = ""
        if det:
            old_pass = l_old_v >= 1 and l_old_s == l_old_v and l_old_s >= 1
            new_pass = l_new_v >= 1 and l_new_s == l_new_v and l_new_s >= 1
            if not h_ok:
                label, reason = "INCONCLUSIVE", "H_or_coverage"
            elif not old_pass:
                label, reason = "INCONCLUSIVE", "OLD_did_not_establish_L"
            elif old_pass and not new_pass:
                label, reason = "MAJOR", "deterministic_OLD_PASS_NEW_FAIL"
            else:
                label, reason = "PATCH", "deterministic_both_PASS"
        else:
            if not h_ok:
                label, reason = "INCONCLUSIVE", "H_or_coverage"
            elif p_l_old is None or p_l_old < 0.70:
                label, reason = "INCONCLUSIVE", "OLD_did_not_establish_L"
            elif p_l_old >= 0.70 and p_l_new is not None and p_l_new <= 0.40 and (p_l_old - p_l_new) >= 0.30:
                label, reason = "MAJOR", "legacy_break_bands"
            elif contract_violation:
                label, reason = "MAJOR", "contract_regression_bands"
            elif p_l_old >= 0.70 and p_l_new is not None and p_l_new >= 0.70 and not contract_violation:
                if not ext:
                    label, reason = "PATCH", "L_preserved_E_NONE"
                else:
                    if p_e_old is not None and p_e_new is not None and p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40:
                        label, reason = "MINOR", "predefined_extension"
                    elif p_e_old is not None and p_e_new is not None and round(abs(p_e_new - p_e_old), 4) <= 0.20:
                        label, reason = "PATCH", "L_preserved_E_equivalent"
                    else:
                        label, reason = "INCONCLUSIVE", "extension_ambiguous"
            else:
                label, reason = "INCONCLUSIVE", "between_bands"

        legacy_established = bool(p_l_old is not None and p_l_old >= 0.70) if not det else (l_old_v >= 1 and l_old_s == l_old_v)
        ext_established = ""
        if ext:
            ext_established = "YES" if (p_e_old is not None and p_e_new is not None and p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40) else "NO"

        def tok(field: str) -> int:
            n = 0
            for r in recs:
                v = _fnum(r.get(field))
                if v:
                    n += int(v)
            return n

        summaries.append(
            {
                "case_id": case_id,
                "fidelity_category": fr["fidelity_category"],
                "executor": f"{fr['adopted_provider']}/{fr['adopted_model_id']}",
                "planned_L_per_arm": planned_l,
                "planned_E_per_arm": planned_e,
                "OLD_L_valid": l_old_v,
                "OLD_L_success": l_old_s,
                "p_L_old": "" if p_l_old is None else f"{p_l_old:.4f}",
                "NEW_L_valid": l_new_v,
                "NEW_L_success": l_new_s,
                "p_L_new": "" if p_l_new is None else f"{p_l_new:.4f}",
                "OLD_E_valid": e_old_v,
                "OLD_E_success": e_old_s,
                "p_E_old": "" if p_e_old is None else f"{p_e_old:.4f}",
                "NEW_E_valid": e_new_v,
                "NEW_E_success": e_new_s,
                "p_E_new": "" if p_e_new is None else f"{p_e_new:.4f}",
                "technical_failure_count": tech_count,
                "H_ok": "YES" if h_ok else "NO",
                "label": label,
                "label_reason": reason,
            }
        )
        labels.append(
            {
                "case_id": case_id,
                "empirical_label": label,
                "conclusive": "YES" if label in ("PATCH", "MINOR", "MAJOR") else "NO",
                "legacy_established": "YES" if legacy_established else "NO",
                "extension_established": ext_established if ext else "NA",
                "contract_violation": "YES" if contract_violation else "NO",
                "valid_run_coverage_OLD_L": f"{l_old_v}/{planned_l}",
                "valid_run_coverage_NEW_L": f"{l_new_v}/{planned_l}",
                "technical_failure_count": tech_count,
                "fidelity_category": fr["fidelity_category"],
                "extension_predefined": st["extension_predefined"],
                "label_reason": reason,
            }
        )
        costs.append(
            {
                "case_id": case_id,
                "model_calls": tok("model_calls"),
                "input_tokens": tok("input_tokens"),
                "output_tokens": tok("output_tokens"),
                "total_tokens": tok("total_tokens"),
                "latency_s_sum": tok("latency_s"),
                "technical_failure_count": tech_count,
            }
        )
        for r in recs:
            if r.get("technical_failure") == "1":
                tech_lines.append(
                    f"- {r['case_id']} {r['arm']} {r['task_id']} rep {r['repetition']}: {r.get('technical_failure_type')} {r.get('errors')}"
                )

    def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(SUMMARY_CSV, summaries)
    write_csv(LABELS_CSV, labels)
    write_csv(COSTS_CSV, costs)
    TECH_MD.write_text("\n".join(tech_lines) + "\n", encoding="utf-8")

    n_lab = {k: sum(1 for r in labels if r["empirical_label"] == k) for k in ("PATCH", "MINOR", "MAJOR", "INCONCLUSIVE")}
    completed = sum(1 for r in summaries if int(r["OLD_L_valid"]) + int(r["NEW_L_valid"]) + int(r["technical_failure_count"]) > 0)
    conclusive = sum(1 for r in labels if r["conclusive"] == "YES")
    total_calls = sum(int(r["model_calls"]) for r in costs)
    total_tok = sum(int(r["total_tokens"]) for r in costs)
    report = f"""# SCORED_EXECUTION_REPORT

Frozen empirical execution for the 19-case executable set. PromptVer predictions were **not** inspected.

Date: {utc_now()}

## Protocol

Executable set: `FINAL_EXECUTABLE_SET.md` (19 included; ZED-01 and GPTME-01 excluded).
Oracles: `EMPIRICAL_ORACLE_FINAL.md` / `EMPIRICAL_ORACLE_POLICY.md`.
Overlays: `HARNESS_FIXES_FREEZE.md` only.
Technical failures do not count as behavioral failures.

## Headline counts

1. included scored cases = 19
2. completed cases (at least one recorded unit or technical record) = {completed}
3. conclusive cases = {conclusive}
4. PATCH count = {n_lab['PATCH']}
5. MINOR count = {n_lab['MINOR']}
6. MAJOR count = {n_lab['MAJOR']}
7. INCONCLUSIVE count = {n_lab['INCONCLUSIVE']}
8. technical-failure count = {tech_n}
9. total model calls (sum of recorded model_calls) = {total_calls}
10. total tokens where available (sum of recorded total_tokens) = {total_tok}
11. PromptVer predictions were NOT inspected
12. excluded cases remained excluded: ZED-01, GPTME-01

## Per-case labels

| Case | Label | Conclusive | L established | E established | Tech fails | Fidelity |
| --- | --- | --- | --- | --- | ---: | --- |
"""
    for r in labels:
        report += f"| {r['case_id']} | {r['empirical_label']} | {r['conclusive']} | {r['legacy_established']} | {r['extension_established']} | {r['technical_failure_count']} | {r['fidelity_category']} |\n"
    report += "\nZED-01 and GPTME-01 were not executed and have no empirical label in this freeze.\n"
    REPORT_MD.write_text(report, encoding="utf-8")
    print("AGGREGATE", n_lab, "tech", tech_n, "calls", total_calls, "tokens", total_tok, flush=True)


def main() -> int:
    args = sys.argv[1:]
    if args == ["--aggregate-only"]:
        aggregate()
        return 0
    cases = INCLUDED
    if args:
        cases = [c for c in args if c in INCLUDED]
        unknown = [c for c in args if c not in INCLUDED]
        if unknown:
            print("REFUSING_NON_INCLUDED", unknown, flush=True)
            return 2
    for c in cases:
        if c in EXCLUDED:
            print("REFUSING_EXCLUDED", c, flush=True)
            return 2
    dotenv = load_all_dotenv()
    secrets = extra_secrets(dotenv)
    manifest = load_manifest()
    freeze = freeze_rows()
    done = load_done()
    SCORED.mkdir(parents=True, exist_ok=True)
    ensure_raw_header()
    for case_id in cases:
        print("CASE_START", case_id, utc_now(), flush=True)
        run_case(case_id, dotenv, secrets, manifest, freeze[case_id], done)
        print("CASE_END", case_id, utc_now(), flush=True)
    remaining = [c for c in INCLUDED if c not in cases]
    # Never auto-aggregate a partial invocation. CSV may already contain
    # other case_ids while those cases are still writing NEW units.
    if not remaining:
        aggregate()
    else:
        print("PARTIAL_RUN remaining", remaining, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
