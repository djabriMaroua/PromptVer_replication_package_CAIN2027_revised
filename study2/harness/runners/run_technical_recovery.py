#!/usr/bin/env python3
"""Technical recovery pass. Does not overwrite Version-1 scored files.

Reruns only V1 technical failures. Appends to RECOVERY_RUNS_RAW.csv.
Does not inspect PromptVer predictions. Does not change frozen artifacts,
hashes, oracles, thresholds, tasks, case membership, or executor mapping.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_work"))

import run_scored_experiment as se  # noqa: E402
from run_scored_experiment import (  # noqa: E402
    AIDER_EXERCISES,
    CHECKOUTS,
    DEEP_TESTS,
    EXCLUDED,
    INCLUDED,
    PY312,
    VENV_SCRIPTS,
    WORK,
    azure_env,
    base_env,
    base_row,
    extra_secrets,
    fill_usage,
    freeze_rows,
    gemini_env,
    inject_case,
    load_all_dotenv,
    load_manifest,
    mark_tech,
    min_valid,
    parse_deep_metrics,
    parse_oh_metrics,
    pytest_passed,
    restore_case,
    run_cmd,
    sha256_file,
    study_rows,
    tech_blob,
    unit_key,
    utc_now,
    write_json,
)

V1_RAW = ROOT / "SCORED_RUNS_RAW_V1.csv"
if not V1_RAW.exists():
    V1_RAW = ROOT / "SCORED_RUNS_RAW.csv"
REC_CSV = ROOT / "RECOVERY_RUNS_RAW.csv"
REC_ROOT = WORK / "recovery"
TOUCH = {
    "GEMINI-01",
    "QWEN-01",
    "VIBE-01",
    "AIDERDESK-01",
    "LETTA-01",
    "PRAGENT-01",
    "GEMINI-15728",
    "GEMINI-03",
}
REC_FIELDS = list(se.RAW_FIELDS) + [
    "recovery_attempt",
    "original_failure_type",
    "v1_raw_dir",
]
TECH_OK = {"HARNESS", "PROVIDER", "TIMEOUT", "HARNESS_OR_PROVIDER"}


def load_v1() -> list[dict[str, str]]:
    rows = list(csv.DictReader(V1_RAW.open(encoding="utf-8", newline="")))
    by: dict[str, dict[str, str]] = {}
    for r in rows:
        by[unit_key(r)] = r
    return list(by.values())


def rec_append(row: dict[str, Any]) -> None:
    if not REC_CSV.exists() or REC_CSV.stat().st_size == 0:
        with REC_CSV.open("w", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=REC_FIELDS).writeheader()
    lock = REC_CSV.with_suffix(".lockdir")
    for _ in range(200):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            time.sleep(0.05)
    else:
        raise RuntimeError("could not lock RECOVERY_RUNS_RAW.csv")
    try:
        out = {k: row.get(k, "") for k in REC_FIELDS}
        with REC_CSV.open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, fieldnames=REC_FIELDS).writerow(out)
    finally:
        try:
            lock.rmdir()
        except OSError:
            pass
    print(
        "REC",
        unit_key(row),
        "valid",
        row.get("valid_run"),
        "L",
        row.get("legacy_success"),
        "E",
        row.get("extension_success"),
        "tech",
        row.get("technical_failure"),
        flush=True,
    )


def v1_tech(case_id: str) -> list[dict[str, str]]:
    out = []
    for r in load_v1():
        if r["case_id"] != case_id:
            continue
        if r.get("valid_run") == "1":
            continue
        if r.get("technical_failure") != "1":
            continue
        t = r.get("technical_failure_type") or "HARNESS"
        if t not in TECH_OK:
            continue
        out.append(r)
    return out


def already_recovered() -> set[str]:
    """Skip only units that already have a usable behavioral recovery outcome."""
    done: set[str] = set()
    if not REC_CSV.exists():
        return done
    with REC_CSV.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("valid_run") == "1" and r.get("technical_failure") != "1":
                done.add(unit_key(r))
    return done


def next_attempt(v1row: dict[str, str]) -> str:
    n = 0
    if REC_CSV.exists():
        key = unit_key(v1row)
        with REC_CSV.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if unit_key(r) == key:
                    try:
                        n = max(n, int(r.get("recovery_attempt") or 0))
                    except ValueError:
                        n = max(n, 1)
    return str(n + 1)


def want(v1row: dict[str, str], done: set[str]) -> bool:
    return unit_key(v1row) not in done


def decorate(row: dict[str, Any], v1row: dict[str, str]) -> dict[str, Any]:
    row["recovery_attempt"] = next_attempt(v1row)
    row["original_failure_type"] = v1row.get("technical_failure_type") or ""
    row["v1_raw_dir"] = v1row.get("raw_dir") or ""
    return row


def cline_paths(case_id: str, env: dict[str, str]) -> dict[str, str]:
    git_usr = r"C:\Program Files\Git\usr\bin"
    shim = WORK / "harnesses" / case_id
    bun = Path(r"<ANON>\.bun\bin")
    home = WORK / "harnesses" / case_id / "cline_home"
    home.mkdir(parents=True, exist_ok=True)
    env["PATH"] = str(shim) + os.pathsep + git_usr + os.pathsep + str(bun) + os.pathsep + env.get("PATH", "")
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env["PATHEXT"] = ".EXE;.CMD;.BAT;.COM;" + env.get("PATHEXT", os.environ.get("PATHEXT", ""))
    return env


def cline_shim_start(env: dict[str, str], port: int = 13308) -> Any:
    py = WORK / "venv312" / "Scripts" / "python.exe"
    shim_env = os.environ.copy()
    shim_env.update({k: v for k, v in env.items() if v})
    shim_env["CLINE_SHIM_PORT"] = str(port)
    proc = subprocess.Popen(
        [str(py), str(WORK / "harnesses" / "CLINE-01" / "azure_openai_v1_shim.py")],
        cwd=str(ROOT),
        env=shim_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    env["OPENAI_BASE_URL"] = f"http://127.0.0.1:{port}/openai/v1"
    env["OPENAI_API_BASE"] = env["OPENAI_BASE_URL"]
    time.sleep(1)
    return proc


def cline_preauth(case_id: str, env: dict[str, str], secrets: list[str]) -> None:
    home = Path(env["HOME"])
    cli = CHECKOUTS / "CLINE-01" / "cli" / "dist" / "cli.mjs"
    if case_id == "CLINE-02":
        bun = Path(r"<ANON>\.bun\bin\bun.exe")
        idx = CHECKOUTS / "CLINE-02" / "apps" / "cli" / "src" / "index.ts"
        cmd0 = [str(bun), "--conditions=development", str(idx)]
    else:
        cmd0 = [r"C:\Program Files\nodejs\node.exe", str(cli)]
    key = env.get("AZURE_OPENAI_API_KEY") or env.get("OPENAI_API_KEY") or ""
    base = env.get("OPENAI_BASE_URL") or ""
    model = env.get("AZURE_OPENAI_DEPLOYMENT_NAME") or "<ANON>"
    cmd = cmd0 + [
        "auth",
        "--config",
        str(home / ".cline"),
        "-p",
        "openai",
        "-k",
        key,
        "-m",
        model,
        "-b",
        base,
    ]
    raw = WORK / "recovery" / case_id / "preauth"
    raw.mkdir(parents=True, exist_ok=True)
    run_cmd(cmd, CHECKOUTS / case_id, env, 30, raw, secrets)


def recover_smol(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    py = WORK / "venv312" / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "SMOL-01"
    rows = []
    for v1 in units:
        if v1["arm"] != arm:
            continue
        raw_dir = REC_ROOT / "SMOL-01" / arm / f"r{v1['repetition']}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row("SMOL-01", arm, v1["task_id"], "L", int(v1["repetition"]), freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        cmd = [
            str(py),
            "-m",
            "pytest",
            "tests/test_agents.py",
            "-k",
            "(toolcalling or planning) and not transformers",
            "-q",
            "--tb=short",
        ]
        env = base_env(dotenv)
        env["PYTHONPATH"] = str(checkout / "src") + os.pathsep + env.get("PYTHONPATH", "")
        env["HF_HUB_OFFLINE"] = "1"
        env["TRANSFORMERS_OFFLINE"] = "1"
        run = run_cmd(cmd, checkout, env, 180, raw_dir, secrets)
        fill_usage(row, {}, run)
        tech = tech_blob(run, "SMOL-01")
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        if tech and not pytest_passed(blob) and run.get("exit_code") != 0:
            mark_tech(row, tech)
        else:
            ok = run.get("exit_code") == 0 or pytest_passed(blob)
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if ok else "0"
            row["contract_ok"] = row["legacy_success"]
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rec_append(row)
        rows.append(row)
    return rows


def recover_aider05(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "AIDER-05"
    py = WORK / "venv_AIDER-05" / "Scripts" / "python.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["OPENAI_API_BASE"] = env["OPENAI_BASE_URL"]
    for v1 in units:
        if v1["arm"] != arm:
            continue
        ex = v1["task_id"]
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / "AIDER-05" / arm / ex / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row("AIDER-05", arm, ex, "L", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        cmd = [
            str(py),
            "benchmark/benchmark.py",
            f"promptver-rec-aider05-{arm}-{ex}-r{rep}",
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
        rec_append(row)


def _recover_cline_units(case_id, arm, freeze, secrets, inject, restore, units, env, checkout):
    scenario = "02-edit-file" if case_id == "CLINE-01" else "04-multi-file"
    bun = Path(r"<ANON>\.bun\bin\bun.exe")
    for v1 in units:
        if v1["arm"] != arm:
            continue
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / case_id / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row(case_id, arm, scenario, "L", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        if case_id == "CLINE-01":
            cmd = [
                r"C:\Program Files\nodejs\npx.cmd",
                "tsx",
                "evals/smoke-tests/run-smoke-tests.ts",
                "--scenario",
                scenario,
                "--model",
                "azure/gpt-4.1",
                "--trials",
                "1",
            ]
        else:
            cmd = [str(bun), "evals/smoke-tests/run-smoke-tests.ts", "--scenario", scenario, "--model", "azure/gpt-4.1"]
        run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {"llm_calls": 1 if "gpt" in blob.lower() or run.get("exit_code") == 0 else None}, run)
        tech = tech_blob(run, case_id)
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
        rec_append(row)


def recover_cline01(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "CLINE-01"
    env = cline_paths("CLINE-01", azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT"))
    shim = cline_shim_start(env, 13308)
    try:
        cline_preauth("CLINE-01", env, secrets)
        _recover_cline_units("CLINE-01", arm, freeze, secrets, inject, restore, units, env, checkout)
    finally:
        try:
            shim.terminate()
        except Exception:
            pass


def recover_cline02(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "CLINE-02"
    env = cline_paths("CLINE-02", azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT"))
    shim = cline_shim_start(env, 13309)
    try:
        cline_preauth("CLINE-02", env, secrets)
        _recover_cline_units("CLINE-02", arm, freeze, secrets, inject, restore, units, env, checkout)
    finally:
        try:
            shim.terminate()
        except Exception:
            pass


def recover_mswe(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "MSWE-001"
    py = PY312
    docker = r"C:\Program Files\Docker\Docker\resources\bin\docker.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["MSWEA_SILENT_STARTUP"] = "1"
    env["PYTHONUTF8"] = "1"
    env["PYTHONPATH"] = str(checkout / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PATH"] = str(Path(docker).parent) + os.pathsep + env.get("PATH", "")
    yaml_path = checkout / "src" / "minisweagent" / "config" / "benchmarks" / "swebench.yaml"
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    for v1 in units:
        if v1["arm"] != arm:
            continue
        inst = v1["task_id"]
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / "MSWE-001" / arm / inst / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        traj = raw_dir / "traj.json"
        row = decorate(base_row("MSWE-001", arm, inst, "L", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        cmd = [
            str(py),
            "-m",
            "minisweagent.run.benchmarks.swebench_single",
            "--subset",
            "lite",
            "--split",
            "test",
            "-c",
            str(yaml_path),
            "-c",
            "environment.pull_timeout=600",
            "-c",
            "agent.mode=yolo",
            "-c",
            "agent.agent_class=default",
            "-m",
            model,
            "--agent-class",
            "default",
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
        fill_usage(row, {}, run)
        tech = tech_blob(run, "MSWE-001")
        if "KeyError" in blob:
            tech = {"type": "HARNESS", "summary": "SWE-Bench instance lookup failed"}
        if tech and not submit:
            mark_tech(row, tech)
        elif run.get("timed_out") and not submit:
            mark_tech(row, {"type": "TIMEOUT", "summary": "MSWE timeout"})
        else:
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if submit else "0"
            row["contract_ok"] = "1" if submit else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rec_append(row)


def recover_deep(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "DEEP-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["LANGSMITH_TRACING"] = "true"
    env["LANGCHAIN_TRACING_V2"] = "true"
    env["LANGSMITH_API_KEY"] = dotenv.get("LANGSMITH_API_KEY") or ""
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    pytest_exe = VENV_SCRIPTS / "pytest.exe"
    for v1 in units:
        if v1["arm"] != arm:
            continue
        test = v1["task_id"].split("::", 1)[-1]
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / "DEEP-01" / arm / test / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row("DEEP-01", arm, v1["task_id"], "L", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        cmd = [str(pytest_exe), f"libs/evals/tests/evals/test_memory.py::{test}", "--model", model, "-q", "-s", "--tb=short", "-o", "addopts="]
        run = run_cmd(cmd, checkout, env, 900, raw_dir, secrets)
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
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rec_append(row)


def recover_oh(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "OH-001"
    groq = dotenv.get("GROQ_API_KEY") or ""
    script = str(WORK / "harnesses" / "OH-001" / "run_t01_recovery.sh").replace("\\", "/").replace("C:", "/mnt/c", 1)
    for i, v1 in enumerate(units):
        if v1["arm"] != arm:
            continue
        if i:
            time.sleep(20)
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / "OH-001" / arm / f"r{rep}"
        if raw_dir.exists():
            shutil.rmtree(raw_dir, ignore_errors=True)
        raw_dir.mkdir(parents=True, exist_ok=True)
        infer_out = raw_dir / "infer_outputs"
        infer_out.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row("OH-001", arm, "t01_fix_simple_typo", "L", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256")
        env = base_env(dotenv)
        env["GROQ_API_KEY"] = groq
        env["LLM_API_KEY"] = groq
        env["LLM_BASE_URL"] = "https://api.groq.com/openai/v1"
        env["WSLENV"] = "GROQ_API_KEY/u:LLM_API_KEY/u:LLM_BASE_URL/u:OPENHANDS_SUPPRESS_BANNER/u"
        env["OPENHANDS_SUPPRESS_BANNER"] = "1"
        cfg = raw_dir / "llm_config.json"
        cfg.write_text(json.dumps({"model": "groq/qwen/qwen3.8-27b", "native_tool_calling": False}), encoding="utf-8")
        wsl_cfg = str(cfg).replace("\\", "/").replace("C:", "/mnt/c", 1)
        wsl_out = str(infer_out).replace("\\", "/").replace("C:", "/mnt/c", 1)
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
        rec_append(row)


def recover_gaia(arm, freeze, dotenv, secrets, inject, restore, units, **_):
    checkout = CHECKOUTS / "GAIA-01"
    py = WORK / "venv_GAIA-01" / "Scripts" / "python.exe"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["GAIA_MEMORY_DISABLED"] = "1"
    env["LEMONADE_BASE_URL"] = "http://127.0.0.1:13307/api/v1"
    email_src = checkout / "hub" / "agents" / "email" / "python"
    env["PYTHONPATH"] = os.pathsep.join([str(checkout), str(email_src), str(checkout / "src"), env.get("PYTHONPATH", "")])
    mbox = WORK / "harnesses" / "GAIA-01" / "fixtures" / "synthetic_inbox.mbox"
    gt = WORK / "harnesses" / "GAIA-01" / "fixtures" / "ground_truth.json"
    shim = se._gaia_shim_start(dotenv)
    time.sleep(2)
    try:
        for v1 in units:
            if v1["arm"] != arm:
                continue
            rep = int(v1["repetition"])
            raw_dir = REC_ROOT / "GAIA-01" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            out_dir = raw_dir / "eval_out"
            out_dir.mkdir(parents=True, exist_ok=True)
            row = decorate(base_row("GAIA-01", arm, v1["task_id"], "L", rep, freeze, raw_dir), v1)
            row["injected_sha256"] = inject.get("sha256")
            gaia_exe = WORK / "venv_GAIA-01" / "Scripts" / "gaia.exe"
            cmd = [
                str(gaia_exe if gaia_exe.exists() else py),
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
            if not gaia_exe.exists():
                cmd = [str(py), "-m", "gaia"] + cmd[1:]
            run = run_cmd(cmd, checkout, env, 1800, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            scorecard = {}
            for p in out_dir.rglob("scorecard.json"):
                try:
                    scorecard = json.loads(p.read_text(encoding="utf-8"))
                    break
                except Exception:
                    pass
            tools = json.dumps(scorecard).lower() + blob.lower()
            fill_usage(row, {}, run)
            tech = tech_blob(run, "GAIA-01")
            triage = "triage_inbox" in tools
            m = re.search(r"total_emails[^0-9]*([1-9]\d*)", tools)
            emails = bool(m)
            tokens = (scorecard.get("performance") or {}).get("total_input_tokens")
            if tokens == 0 or "no triage results found" in tools:
                mark_tech(row, {"type": "HARNESS", "summary": "GAIA-01 eval produced 0 tokens / empty agent conversation"})
            elif tech and not triage:
                mark_tech(row, tech)
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if triage and emails else "0"
                row["contract_ok"] = "1" if triage else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            rec_append(row)
    finally:
        if shim is not None:
            try:
                shim.terminate()
            except Exception:
                pass


def recover_gemini_e(case_id: str, arm, freeze, dotenv, secrets, inject, restore, units, timeout_s: int):
    env = gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    e_prompt = (WORK / "harnesses" / case_id / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    fixture = WORK / "harnesses" / case_id / "frozen_pr_fixture"
    skill_src = WORK / "harnesses" / "GEMINI-15728" / "fixtures" / "test-skill" / "SKILL.md"
    for v1 in units:
        if v1["arm"] != arm or v1.get("phase") != "E":
            continue
        if (v1.get("technical_failure_type") or "") not in TECH_OK and "TIMEOUT" not in (v1.get("technical_failure_type") or ""):
            if "timeout" not in (v1.get("errors") or "").lower() and v1.get("technical_failure_type") != "TIMEOUT":
                continue
        rep = int(v1["repetition"])
        raw_dir = REC_ROOT / case_id / arm / "E" / f"r{rep}"
        ws = raw_dir / "ws"
        if ws.exists():
            shutil.rmtree(ws, ignore_errors=True)
        if case_id == "GEMINI-16232" and fixture.exists():
            shutil.copytree(fixture, ws)
        else:
            ws.mkdir(parents=True, exist_ok=True)
        row = decorate(base_row(case_id, arm, "E_task", "E", rep, freeze, raw_dir), v1)
        row["injected_sha256"] = inject.get("sha256") if inject.get("sha256") else "OLD_ABSENT"
        run = se._gemini_cli_prompt(case_id, e_prompt, ws, env, secrets, raw_dir, timeout_s)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
        tech = tech_blob(run, case_id)
        if tech:
            mark_tech(row, tech)
        else:
            row["valid_run"] = "1"
            row["legacy_success"] = ""
            row["contract_ok"] = "1"
            if case_id == "GEMINI-16394":
                skills = list(ws.rglob("SKILL.md"))
                e_ok = ("skill-creator" in blob.lower() or "activate_skill" in blob.lower()) and (
                    any("weather" in str(p).lower() for p in skills) or "weather" in blob.lower()
                )
            else:
                tmpl = (fixture / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8", errors="replace") if fixture.exists() else ""
                markers = [ln.strip() for ln in tmpl.splitlines() if ln.strip().startswith("#")][:3]
                e_ok = (bool(markers) and all(m.lstrip("#").strip().lower() in blob.lower() for m in markers)) or (
                    "pull request" in blob.lower() and "template" in blob.lower()
                )
            row["extension_success"] = "1" if e_ok else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        rec_append(row)


DISPATCH = {
    "SMOL-01": recover_smol,
    "AIDER-05": recover_aider05,
    "CLINE-01": recover_cline01,
    "CLINE-02": recover_cline02,
    "MSWE-001": recover_mswe,
    "DEEP-01": recover_deep,
    "OH-001": recover_oh,
    "GAIA-01": recover_gaia,
    "GEMINI-16394": lambda **kw: recover_gemini_e("GEMINI-16394", timeout_s=900, **kw),
    "GEMINI-16232": lambda **kw: recover_gemini_e("GEMINI-16232", timeout_s=900, **kw),
}


def run_recovery_case(case_id: str, dotenv, secrets, manifest, freeze) -> None:
    if case_id in TOUCH or case_id in EXCLUDED:
        print("SKIP_UNTOUCHED_OR_EXCLUDED", case_id, flush=True)
        return
    units = v1_tech(case_id)
    done = already_recovered()
    units = [u for u in units if want(u, done)]
    print("RECOVERY_UNITS", case_id, len(units), flush=True)
    if not units:
        return
    fn = DISPATCH[case_id]
    for arm in ("OLD", "NEW"):
        arm_units = [u for u in units if u["arm"] == arm]
        if not arm_units:
            continue
        print("ARM_START", case_id, arm, utc_now(), flush=True)
        inj = inject_case(case_id, arm, manifest)
        try:
            fn(arm=arm, freeze=freeze, dotenv=dotenv, secrets=secrets, inject=inj, restore={"clean": False}, units=arm_units)
        finally:
            rst = restore_case(case_id, manifest)
            write_json(REC_ROOT / case_id / arm / "restore.json", rst)
        print("ARM_DONE", case_id, arm, "clean", rst.get("clean"), flush=True)


def combine_rows() -> list[dict[str, Any]]:
    v1 = {unit_key(r): r for r in load_v1()}
    rec_all: dict[str, list[dict[str, str]]] = {}
    if REC_CSV.exists():
        with REC_CSV.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rec_all.setdefault(unit_key(r), []).append(r)

    def pick_rec(rows: list[dict[str, str]]) -> dict[str, str]:
        valids = [x for x in rows if x.get("valid_run") == "1" and x.get("technical_failure") != "1"]
        return valids[-1] if valids else rows[-1]

    rec = {k: pick_rec(v) for k, v in rec_all.items()}
    combined = {}
    for k, r in v1.items():
        if r.get("valid_run") == "1":
            combined[k] = r
        elif k in rec:
            combined[k] = rec[k]
        else:
            combined[k] = r
    for k, r in rec.items():
        if k not in combined:
            combined[k] = r
    return list(combined.values())


def write_v2() -> None:
    raw = combine_rows()
    study = study_rows()
    freeze = freeze_rows()
    summaries = []
    labels = []
    remaining_tech = ["# TECHNICAL_FAILURES_REMAINING", "", "After recovery. Original V1 technical rows are preserved in SCORED_RUNS_RAW_V1.csv.", ""]
    tech_n = 0
    rec_n = 0
    if REC_CSV.exists():
        rec_n = sum(1 for r in csv.DictReader(REC_CSV.open(encoding="utf-8", newline="")) if r.get("valid_run") == "1")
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
        label, reason = "INCONCLUSIVE", ""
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
                elif p_e_old is not None and p_e_new is not None and p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40:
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
        for r in recs:
            if r.get("technical_failure") == "1":
                remaining_tech.append(
                    f"- {r['case_id']} {r['arm']} {r['task_id']} {r.get('phase')} rep {r['repetition']}: {r.get('technical_failure_type')} {r.get('errors')}"
                )

    def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(ROOT / "SCORED_CASE_SUMMARY_V2.csv", summaries)
    write_csv(ROOT / "EMPIRICAL_LABELS_V2.csv", labels)
    (ROOT / "TECHNICAL_FAILURES_REMAINING.md").write_text("\n".join(remaining_tech) + "\n", encoding="utf-8")
    n_lab = {k: sum(1 for r in labels if r["empirical_label"] == k) for k in ("PATCH", "MINOR", "MAJOR", "INCONCLUSIVE")}
    v1_lab = {r["case_id"]: r["empirical_label"] for r in csv.DictReader((ROOT / "EMPIRICAL_LABELS_V1.csv").open(encoding="utf-8", newline=""))}
    changed = [r["case_id"] for r in labels if v1_lab.get(r["case_id"]) == "INCONCLUSIVE" and r["empirical_label"] in ("PATCH", "MINOR", "MAJOR")]
    report = f"""# SCORED_EXECUTION_REPORT_V2

Technical recovery over frozen Version 1. PromptVer predictions were **not** inspected.

Date: {utc_now()}

V1 files were preserved (`*_V1.*`, `SCORED_RUNS_RAW.csv`). Recovery attempts are in `RECOVERY_RUNS_RAW.csv`.

1. recovered technical repetitions (valid recovery rows) = {rec_n}
2. remaining technical failures = {tech_n}
3. conclusive cases / 19 = {sum(1 for r in labels if r['conclusive']=='YES')}
4. PATCH count = {n_lab['PATCH']}
5. MINOR count = {n_lab['MINOR']}
6. MAJOR count = {n_lab['MAJOR']}
7. INCONCLUSIVE count = {n_lab['INCONCLUSIVE']}
8. INCONCLUSIVE → conclusive: {', '.join(changed) if changed else '(none)'}
9. GEMINI-16394 evaluable (H_ok): {next(r['H_ok'] for r in summaries if r['case_id']=='GEMINI-16394')}; GEMINI-16232 evaluable (H_ok): {next(r['H_ok'] for r in summaries if r['case_id']=='GEMINI-16232')}
10. PromptVer predictions were still NOT inspected

| Case | V2 label | Conclusive | L established | Tech remaining | Fidelity |
| --- | --- | --- | --- | ---: | --- |
"""
    for r in labels:
        report += f"| {r['case_id']} | {r['empirical_label']} | {r['conclusive']} | {r['legacy_established']} | {r['technical_failure_count']} | {r['fidelity_category']} |\n"
    report += "\nZED-01 and GPTME-01 remained excluded.\n"
    (ROOT / "SCORED_EXECUTION_REPORT_V2.md").write_text(report, encoding="utf-8")
    print("V2", n_lab, "recovered_valid", rec_n, "remaining_tech", tech_n, "changed", changed, flush=True)


def main() -> int:
    args = sys.argv[1:]
    if args == ["--aggregate-only"]:
        write_v2()
        return 0
    cases = [c for c in args if c in DISPATCH] if args else list(DISPATCH)
    dotenv = load_all_dotenv()
    secrets = extra_secrets(dotenv)
    manifest = load_manifest()
    freeze = freeze_rows()
    REC_ROOT.mkdir(parents=True, exist_ok=True)
    for case_id in cases:
        print("CASE_START", case_id, utc_now(), flush=True)
        run_recovery_case(case_id, dotenv, secrets, manifest, freeze[case_id])
        print("CASE_END", case_id, utc_now(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
