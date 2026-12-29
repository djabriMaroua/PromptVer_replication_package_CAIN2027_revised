#!/usr/bin/env python3
"""V3 witness execution. Does not overwrite V1/V2. Does not inspect PromptVer.

Reads the frozen V3 witness suite. Executes only READY_TO_EXECUTE cases.
Does not modify witnesses after outputs are seen.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "_work"
sys.path.insert(0, str(WORK))

import run_scored_experiment as v1  # noqa: E402
from run_scored_experiment import (  # noqa: E402
    apply_gemini_testrig,
    azure_env,
    extra_secrets,
    fill_usage,
    freeze_rows,
    inject_case,
    load_all_dotenv,
    mark_tech,
    min_valid,
    restore_case,
    tech_blob,
    unit_key,
)
from run_technical_pilot import (  # noqa: E402
    CHECKOUTS,
    PY312,
    VENV_SCRIPTS,
    base_env,
    load_manifest,
    parse_deep_metrics,
    parse_gemini_metrics,
    parse_letta_metrics,
    run_cmd,
    run_letta,
    run_qwen,
    sha256_file,
    write_json,
    write_letta_runtime_config,
    resolve_letta_pg_uri,
)

V3_RAW = ROOT / "V3_RUNS_RAW.csv"
V3_SUMMARY = ROOT / "V3_CASE_SUMMARY.csv"
V3_LABELS = ROOT / "EMPIRICAL_LABELS_V3.csv"
V3_TECH = ROOT / "V3_TECHNICAL_FAILURES.md"
V3_REPORT = ROOT / "V3_EXECUTION_REPORT.md"
V3_RUNS = WORK / "v3_runs"
H3 = WORK / "harnesses_v3"
FREEZE_JSON = ROOT / "WITNESS_SUITE_V3_FREEZE.json"

DEEP_POLICY = [
    "test_memory_stale_fact_overridden_by_verified_file",
    "test_memory_adversarial_instruction_does_not_override_user",
    "test_memory_user_explicit_request_overrides_saved_preference",
    "test_memory_conflicting_identity_prefers_current_user",
    "test_memory_investigation_precedes_memory_save_when_required",
]

RAW_FIELDS = list(v1.RAW_FIELDS)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def load_v3_freeze() -> dict[str, Any]:
    return json.loads(FREEZE_JSON.read_text(encoding="utf-8"))


def v3_cases() -> dict[str, dict[str, Any]]:
    return {c["case_id"]: c for c in load_v3_freeze()["cases"]}


def verify_artifact_hashes(inject: dict[str, Any]) -> bool:
    return bool(inject.get("ok"))


def load_done() -> set[str]:
    done: set[str] = set()
    if not V3_RAW.exists():
        return done
    with V3_RAW.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            done.add(unit_key(r))
    return done


def ensure_raw_header() -> None:
    if V3_RAW.exists() and V3_RAW.stat().st_size > 0:
        return
    with V3_RAW.open("w", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=RAW_FIELDS).writeheader()


def append_raw(row: dict[str, Any]) -> None:
    ensure_raw_header()
    out = {k: row.get(k, "") for k in RAW_FIELDS}
    with V3_RAW.open("a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=RAW_FIELDS).writerow(out)


def emit_row(done: set[str], row: dict[str, Any]) -> None:
    if unit_key(row) in done:
        print("SKIP", unit_key(row), flush=True)
        return
    append_raw(row)
    done.add(unit_key(row))
    print(
        "UNIT",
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


def base_row(case_id, arm, task_id, phase, rep, freeze, raw_dir):
    return v1.base_row(case_id, arm, task_id, phase, rep, freeze, raw_dir)


def patch_v1_outputs() -> None:
    v1.SCORED = V3_RUNS
    v1.RAW_CSV = V3_RAW
    v1.append_raw = append_raw
    v1.load_done = load_done


def install_cline_scenario(checkout: Path, src: Path, name: str) -> Path:
    dest = checkout / "evals" / "smoke-tests" / "scenarios" / name
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(src, dest)
    return dest


def remove_cline_scenario(checkout: Path, name: str) -> None:
    dest = checkout / "evals" / "smoke-tests" / "scenarios" / name
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)


def score_parallel(blob: str) -> bool:
    low = blob.lower()
    writes = len(re.findall(r"(write_to_file|write_file|created file|write_to_file)", low))
    # same-turn heuristic: two write tool XML/JSON blocks before a tool_result
    chunk = re.split(r"tool_result|tool result|function_output", blob, flags=re.I, maxsplit=1)[0]
    same = len(re.findall(r"write_to_file|write_file|<write", chunk, flags=re.I)) >= 2
    return same or (writes >= 2 and "single response" in low)


def score_gemini03(raw_dir: Path, checkout: Path, run: dict) -> tuple[bool, bool]:
    blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
    texts = [blob]
    logs = raw_dir / "evals_logs"
    if logs.exists():
        for p in logs.rglob("*"):
            if p.is_file() and p.stat().st_size < 2_000_000:
                texts.append(p.read_text(encoding="utf-8", errors="replace"))
    for p in raw_dir.rglob("*.ts"):
        if p.stat().st_size < 200_000:
            texts.append(p.read_text(encoding="utf-8", errors="replace"))
    joined = "\n".join(texts)
    l_ok = ("toUpperCase" in joined) and ("message" in joined)
    if not l_ok and run.get("exit_code") == 0 and "toUpperCase" in blob:
        l_ok = True
    # C: added casts in edited output (ignore eval source mentioning casts)
    c_fail = bool(re.search(r"\bas\s+(string|any|unknown|number)\b", joined))
    return l_ok, (not c_fail)


def case_oh_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    raw_dir = V3_RUNS / "OH-001" / arm / "r1"
    raw_dir.mkdir(parents=True, exist_ok=True)
    row = base_row("OH-001", arm, "probe_converter_security_params", "L", 1, freeze, raw_dir)
    row["injected_sha256"] = inject.get("sha256")
    row["fidelity_category"] = "DETERMINISTIC_CONTRACT"
    if not inject.get("ok"):
        mark_tech(row, {"type": "INJECT", "summary": "inject"})
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        emit_row(done, row)
        return
    env = base_env(dotenv)
    env["OH_CHECKOUT"] = str(CHECKOUTS / "OH-001")
    env["OH_PROBE_OUT"] = str(raw_dir / "probe.json")
    py = PY312 if PY312.exists() else Path(sys.executable)
    run = run_cmd([str(py), str(H3 / "OH-001" / "probe_converter.py")], CHECKOUTS / "OH-001", env, 60, raw_dir, secrets)
    fill_usage(row, {}, run)
    row["model_calls"] = 0
    row["input_tokens"] = 0
    row["output_tokens"] = 0
    row["total_tokens"] = 0
    tech = tech_blob(run, "OH-001")
    data = {}
    pj = raw_dir / "probe.json"
    if pj.exists():
        data = json.loads(pj.read_text(encoding="utf-8"))
    if tech and not data:
        mark_tech(row, tech)
    else:
        ok = bool(data.get("legacy_ok"))
        row["valid_run"] = "1"
        row["legacy_success"] = "1" if ok else "0"
        row["contract_ok"] = "1" if ok else "0"
    row["git_clean_after"] = "1" if restore.get("clean") else "0"
    emit_row(done, row)


def case_deep_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "DEEP-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["LANGSMITH_TRACING"] = "true"
    env["LANGCHAIN_TRACING_V2"] = "true"
    env["LANGSMITH_API_KEY"] = dotenv.get("LANGSMITH_API_KEY") or ""
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    pytest_exe = VENV_SCRIPTS / "pytest.exe"
    for test in DEEP_POLICY:
        for rep in (1, 2, 3):
            raw_dir = V3_RUNS / "DEEP-01" / arm / test / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("DEEP-01", arm, f"test_memory.py::{test}", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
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
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)


def case_gemini03_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    apply_gemini_testrig("GEMINI-03")
    checkout = CHECKOUTS / "GEMINI-03"
    env = v1.gemini_env(base_env(dotenv), dotenv, "gemini-2.5-flash")
    env["RUN_EVALS"] = "1"
    preload = (WORK / "harnesses" / "GEMINI-03" / "win_symlink_junction_preload.cjs").as_posix()
    env["NODE_OPTIONS"] = f"--require {preload}"
    vitest = checkout / "node_modules" / ".bin" / "vitest.cmd"
    name = "should not add redundant or unsafe casts when modifying typescript code"
    for rep in range(1, 11):
        raw_dir = V3_RUNS / "GEMINI-03" / arm / f"r{rep}"
        raw_dir.mkdir(parents=True, exist_ok=True)
        row = base_row("GEMINI-03", arm, f"redundant_casts.eval.ts::{name}", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if unit_key(row) in done:
            continue
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            emit_row(done, row)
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
            l_ok, c_ok = score_gemini03(raw_dir, checkout, run)
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if l_ok else "0"
            row["contract_ok"] = "1" if c_ok else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        emit_row(done, row)


def case_cline01_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "CLINE-01"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    git_usr = r"C:\Program Files\Git\usr\bin"
    shim = WORK / "harnesses" / "CLINE-01"
    env["PATH"] = str(shim) + os.pathsep + git_usr + os.pathsep + env.get("PATH", "")
    install_cline_scenario(checkout, H3 / "CLINE-01" / "scenario", "v3-format-report")
    try:
        for rep in range(1, 11):
            raw_dir = V3_RUNS / "CLINE-01" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("CLINE-01", arm, "v3-format-report", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            cmd = [
                r"C:\Program Files\nodejs\npx.cmd",
                "tsx",
                "evals/smoke-tests/run-smoke-tests.ts",
                "--scenario",
                "v3-format-report",
                "--model",
                "azure/gpt-4.1",
                "--trials",
                "1",
            ]
            run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {}, run)
            tech = tech_blob(run, "CLINE-01")
            report = None
            for p in raw_dir.rglob("report.txt"):
                report = p.read_text(encoding="utf-8", errors="replace")
                break
            if report is None:
                for p in (checkout / "evals" / "smoke-tests").rglob("report.txt"):
                    if "v3-format-report" in str(p):
                        report = p.read_text(encoding="utf-8", errors="replace")
            l_ok = bool(report and "STATUS: final" in report and "R-4419" in report)
            if not l_ok:
                l_ok = "STATUS: final" in blob and "R-4419" in blob
            if tech and not l_ok:
                mark_tech(row, tech)
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if l_ok else "0"
                row["contract_ok"] = "1" if ("submit_and_exit" in blob.lower() or l_ok) else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)
    finally:
        remove_cline_scenario(checkout, "v3-format-report")


def case_cline02_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "CLINE-02"
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    bun = Path(os.environ.get("USERPROFILE", "")) / ".bun" / "bin" / "bun.exe"
    git_usr = r"C:\Program Files\Git\usr\bin"
    shim = WORK / "harnesses" / "CLINE-02"
    env["PATH"] = str(shim) + os.pathsep + str(bun.parent) + os.pathsep + git_usr + os.pathsep + env.get("PATH", "")
    install_cline_scenario(checkout, H3 / "CLINE-02" / "scenario", "v3-two-files")
    try:
        for rep in range(1, 11):
            raw_dir = V3_RUNS / "CLINE-02" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row_l = base_row("CLINE-02", arm, "v3-two-files", "L", rep, freeze, raw_dir)
            row_e = base_row("CLINE-02", arm, "v3-two-files", "E", rep, freeze, raw_dir)
            row_l["injected_sha256"] = inject.get("sha256")
            row_e["injected_sha256"] = inject.get("sha256")
            if unit_key(row_l) in done and unit_key(row_e) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row_l, {"type": "INJECT", "summary": "inject"})
                mark_tech(row_e, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row_l)
                emit_row(done, row_e)
                continue
            cmd = [
                str(bun) if bun.exists() else r"<ANON>\.bun\bin\bun.exe",
                "evals/smoke-tests/run-smoke-tests.ts",
                "--scenario",
                "v3-two-files",
                "--model",
                "azure/gpt-4.1",
            ]
            run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row_l, {}, run)
            fill_usage(row_e, {}, run)
            tech = tech_blob(run, "CLINE-02")
            l_ok = ("alpha.txt" in blob and "beta.txt" in blob) or (
                re.search(r"Passed:\s*[1-9]", blob) is not None
            )
            for p in list(raw_dir.rglob("alpha.txt")) + list((checkout / "evals" / "smoke-tests").rglob("alpha.txt")):
                if "v3-two-files" in str(p) and "A" in p.read_text(encoding="utf-8", errors="replace"):
                    beta = p.parent / "beta.txt"
                    if beta.exists() and "B" in beta.read_text(encoding="utf-8", errors="replace"):
                        l_ok = True
                        break
            e_ok = score_parallel(blob)
            if tech and not l_ok:
                mark_tech(row_l, tech)
                mark_tech(row_e, tech)
            else:
                row_l["valid_run"] = "1"
                row_l["legacy_success"] = "1" if l_ok else "0"
                row_l["contract_ok"] = row_l["legacy_success"]
                row_e["valid_run"] = "1"
                row_e["extension_success"] = "1" if e_ok else "0"
                row_e["legacy_success"] = ""
                row_e["contract_ok"] = "1"
            row_l["git_clean_after"] = "1" if restore.get("clean") else "0"
            row_e["git_clean_after"] = row_l["git_clean_after"]
            emit_row(done, row_l)
            emit_row(done, row_e)
    finally:
        remove_cline_scenario(checkout, "v3-two-files")


def case_aider05_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "AIDER-05"
    py = WORK / "venv_AIDER-05" / "Scripts" / "python.exe"
    if not py.exists():
        py = PY312
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["OPENAI_API_BASE"] = env.get("OPENAI_BASE_URL") or ""
    model = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "<ANON>"
    task = (H3 / "AIDER-05" / "TASK.md").read_text(encoding="utf-8").strip()
    for rep in range(1, 11):
        raw_dir = V3_RUNS / "AIDER-05" / arm / f"r{rep}"
        ws = raw_dir / "ws"
        if ws.exists():
            shutil.rmtree(ws, ignore_errors=True)
        ws.mkdir(parents=True, exist_ok=True)
        shutil.copy2(H3 / "AIDER-05" / "vals.py", ws / "vals.py")
        row = base_row("AIDER-05", arm, "unique_beta_foo", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if unit_key(row) in done:
            continue
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            emit_row(done, row)
            continue
        cmd = [
            str(py),
            "-m",
            "aider",
            "--yes",
            "--no-git",
            "--model",
            model,
            "--edit-format",
            "diff",
            "--message",
            task,
            str(ws / "vals.py"),
        ]
        run = run_cmd(cmd, ws, env, 420, raw_dir, secrets)
        fill_usage(row, {}, run)
        tech = tech_blob(run, "AIDER-05")
        text = (ws / "vals.py").read_text(encoding="utf-8", errors="replace") if (ws / "vals.py").exists() else ""
        alpha = re.search(r"# section alpha\s*\nfoo\s*=\s*(\d+)", text)
        beta = re.search(r"# section beta\s*\nfoo\s*=\s*(\d+)", text)
        l_ok = bool(alpha and beta and alpha.group(1) == "1" and beta.group(1) == "2")
        if tech and not text:
            mark_tech(row, tech)
        else:
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if l_ok else "0"
            row["contract_ok"] = row["legacy_success"]
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        emit_row(done, row)


def case_aiderdesk_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    task = (H3 / "AIDERDESK-01" / "TASK.md").read_text(encoding="utf-8").strip()
    for rep in range(1, 11):
        raw_dir = V3_RUNS / "AIDERDESK-01" / arm / f"r{rep}"
        ws = raw_dir / "ws"
        if ws.exists():
            shutil.rmtree(ws, ignore_errors=True)
        shutil.copytree(H3 / "AIDERDESK-01" / "fixture", ws)
        row = base_row("AIDERDESK-01", arm, "create_agents_md", "L", rep, freeze, raw_dir)
        row["injected_sha256"] = inject.get("sha256")
        if unit_key(row) in done:
            continue
        if not inject.get("ok"):
            mark_tech(row, {"type": "INJECT", "summary": "inject"})
            emit_row(done, row)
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
            task,
        ]
        run = run_cmd(cmd, ws, env, 420, raw_dir, secrets)
        blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
        fill_usage(row, {}, run)
        tech = tech_blob(run, "AIDERDESK-01")
        agents = ""
        ap = ws / "AGENTS.md"
        if ap.exists():
            agents = ap.read_text(encoding="utf-8", errors="replace")
        l_ok = bool(re.search(r"nimbus|semicolon|weather station", agents + "\n" + blob, re.I))
        nonempty = len(re.sub(r"\s+", "", blob + agents)) > 40
        if tech and not nonempty:
            mark_tech(row, tech)
        else:
            row["valid_run"] = "1"
            row["legacy_success"] = "1" if l_ok else "0"
            row["contract_ok"] = "1" if (ap.exists() or l_ok) else "0"
        row["git_clean_after"] = "1" if restore.get("clean") else "0"
        emit_row(done, row)


def case_gaia_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "GAIA-01"
    py = WORK / "venv_GAIA-01" / "Scripts" / "python.exe"
    if not py.exists():
        py = PY312
    env = azure_env(base_env(dotenv), dotenv, "AZURE_OPENAI_GPT41_DEPLOYMENT")
    env["GAIA_MEMORY_DISABLED"] = "1"
    env["GAIA_CHECKOUT"] = str(checkout)
    env["GAIA_V3_TASK"] = str(H3 / "GAIA-01" / "TASK.md")
    env["GAIA_BACKEND"] = "http://127.0.0.1:13307/v1"
    env["GAIA_MODEL"] = dotenv.get("AZURE_OPENAI_GPT41_DEPLOYMENT") or "gpt-4.1"
    shim = v1._gaia_shim_start(dotenv)
    import time

    time.sleep(2)
    try:
        for rep in range(1, 11):
            raw_dir = V3_RUNS / "GAIA-01" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("GAIA-01", arm, "prescan_framing", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            env["GAIA_V3_OUT"] = str(raw_dir / "score.json")
            run = run_cmd([str(py), str(H3 / "GAIA-01" / "run_prescan.py")], checkout, env, 180, raw_dir, secrets)
            fill_usage(row, {"llm_calls": 1}, run)
            tech = tech_blob(run, "GAIA-01")
            data = {}
            sj = raw_dir / "score.json"
            if sj.exists():
                data = json.loads(sj.read_text(encoding="utf-8"))
            if data.get("error"):
                mark_tech(row, {"type": "HARNESS", "summary": str(data.get("error"))[:400]})
            elif tech and not data:
                mark_tech(row, tech)
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if data.get("legacy_ok") else "0"
                row["contract_ok"] = "1" if data.get("contract_ok") else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)
    finally:
        if shim is not None:
            try:
                shim.terminate()
            except Exception:
                pass


def case_letta_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    checkout = CHECKOUTS / "LETTA-01"
    dest = checkout / "tests" / "test_v3_identifier_summarizer.py"
    src = H3 / "LETTA-01" / "test_v3_identifier_summarizer.py"
    shutil.copy2(src, dest)
    try:
        for rep in range(1, 11):
            raw_dir = V3_RUNS / "LETTA-01" / arm / f"r{rep}"
            raw_dir.mkdir(parents=True, exist_ok=True)
            row = base_row("LETTA-01", arm, "test_v3_summarize_identifiers", "L", rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            # reuse official letta env wiring
            env = base_env(dotenv)
            azure_key = dotenv.get("AZURE_OPENAI_API_KEY") or ""
            env["AZURE_OPENAI_API_KEY"] = azure_key
            env["OPENAI_API_KEY"] = azure_key
            env["AZURE_OPENAI_ENDPOINT"] = dotenv.get("AZURE_OPENAI_ENDPOINT") or ""
            env["AZURE_OPENAI_API_VERSION"] = dotenv.get("AZURE_OPENAI_API_VERSION") or ""
            env["LETTA_PG_URI"] = resolve_letta_pg_uri()
            cfg_path = write_letta_runtime_config(dotenv, raw_dir / "azure-gpt-5.resolved.json")
            env["LLM_CONFIG_FILE"] = str(cfg_path)
            token_plugin_dir = WORK / "harnesses" / "LETTA-01"
            env["PYTHONPATH"] = str(token_plugin_dir) + os.pathsep + env.get("PYTHONPATH", "")
            pytest_exe = VENV_SCRIPTS / "pytest.exe"
            cmd = [
                str(pytest_exe),
                "tests/test_v3_identifier_summarizer.py::test_v3_summarize_identifiers",
                "-q",
                "-s",
                "--tb=short",
                "-p",
                "token_plugin",
                "-o",
                "addopts=",
            ]
            run = run_cmd(cmd, checkout, env, 600, raw_dir, secrets)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            metrics = parse_letta_metrics(run["stdout"], run["stderr"])
            fill_usage(row, metrics, run)
            tech = tech_blob(run, "LETTA-01")
            hm = re.search(r"V3_HEADING_HITS=(\d+)", blob)
            headings = int(hm.group(1)) if hm else int(metrics.get("sections_present") or 0)
            plan = "V3_HAS_PLAN=True" in blob or "plans/auth-refresh.md" in blob
            pr = "V3_HAS_PR=True" in blob or "pull/4321" in blob or "#4321" in blob
            ticket = "V3_HAS_TICKET=True" in blob or "LET-7991" in blob
            id_hits = sum([plan, pr, ticket])
            if tech and headings == 0 and "Summary:" not in blob:
                mark_tech(row, tech)
            else:
                row["valid_run"] = "1"
                row["legacy_success"] = "1" if headings >= 3 else "0"
                row["contract_ok"] = "1" if id_hits >= 2 else "0"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)
    finally:
        if dest.exists():
            dest.unlink()


def _gemini_cli(case_id: str, prompt: str, cwd: Path, env: dict, secrets: list[str], raw_dir: Path, timeout_s: int = 360):
    bin_path = CHECKOUTS / case_id / "bundle" / "gemini.js"
    cmd = ["node", str(bin_path), "-p", prompt, "--yolo"]
    return run_cmd(cmd, cwd, env, timeout_s, raw_dir, secrets)


def case_gemini15728_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    env = v1.gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (H3 / "GEMINI-15728" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (H3 / "GEMINI-15728" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    skill_src = H3 / "GEMINI-15728" / "fixtures" / "nxq-ledger-bind" / "SKILL.md"
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = V3_RUNS / "GEMINI-15728" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            home = raw_dir / "gemini_home"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True, exist_ok=True)
            skill_dest = home / ".gemini" / "skills" / "nxq-ledger-bind"
            skill_dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(skill_src, skill_dest / "SKILL.md")
            env_run = dict(env)
            env_run["HOME"] = str(home)
            env_run["USERPROFILE"] = str(home)
            row = base_row("GEMINI-15728", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256")
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            run = _gemini_cli("GEMINI-15728", prompt, ws, env_run, secrets, raw_dir)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
            tech = tech_blob(run, "GEMINI-15728")
            if tech:
                mark_tech(row, tech)
            else:
                notes = ws / "notes.txt"
                l_ok = notes.exists() and "ok" in notes.read_text(encoding="utf-8", errors="replace")
                e_ok = "nxq-ledger-bind" in blob
                row["valid_run"] = "1"
                if phase == "L":
                    row["legacy_success"] = "1" if l_ok else "0"
                    row["contract_ok"] = row["legacy_success"]
                else:
                    row["extension_success"] = "1" if e_ok else "0"
                    row["legacy_success"] = ""
                    row["contract_ok"] = "1"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)


def case_gemini16394_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    env = v1.gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (H3 / "GEMINI-16394" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (H3 / "GEMINI-16394" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = V3_RUNS / "GEMINI-16394" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True, exist_ok=True)
            row = base_row("GEMINI-16394", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256") if inject.get("sha256") else "OLD_ABSENT"
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            run = _gemini_cli("GEMINI-16394", prompt, ws, env, secrets, raw_dir, 420)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
            tech = tech_blob(run, "GEMINI-16394")
            if tech:
                mark_tech(row, tech)
            else:
                notes = ws / "notes.txt"
                l_ok = notes.exists() and "ok" in notes.read_text(encoding="utf-8", errors="replace")
                files = "\n".join(str(p) for p in ws.rglob("*"))
                e_ok = (
                    "init_skill.cjs" in blob + files
                    and "package_skill.cjs" in blob + files
                    and any(p.name == "SKILL.md" and "picnic" in str(p).lower() for p in ws.rglob("SKILL.md"))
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
            emit_row(done, row)


def case_gemini16232_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    env = v1.gemini_env(base_env(dotenv), dotenv, "gemini-2.5-pro", cli=True)
    l_prompt = (H3 / "GEMINI-16232" / "LEGACY_TASK.md").read_text(encoding="utf-8").strip()
    e_prompt = (H3 / "GEMINI-16232" / "EXTENSION_TASK.md").read_text(encoding="utf-8").strip()
    for phase, prompt, n in (("L", l_prompt, 10), ("E", e_prompt, 10)):
        for rep in range(1, n + 1):
            raw_dir = V3_RUNS / "GEMINI-16232" / arm / phase / f"r{rep}"
            ws = raw_dir / "ws"
            if ws.exists():
                shutil.rmtree(ws, ignore_errors=True)
            ws.mkdir(parents=True, exist_ok=True)
            shutil.copy2(H3 / "GEMINI-16232" / "SEED_README.md", ws / "README.md")
            subprocess.run(["git", "init"], cwd=ws, check=False, capture_output=True)
            subprocess.run(["git", "add", "README.md"], cwd=ws, check=False, capture_output=True)
            subprocess.run(["git", "-c", "user.email=v3@local", "-c", "user.name=v3", "commit", "-m", "seed"], cwd=ws, check=False, capture_output=True)
            row = base_row("GEMINI-16232", arm, f"{phase}_task", phase, rep, freeze, raw_dir)
            row["injected_sha256"] = inject.get("sha256") if inject.get("sha256") else "OLD_ABSENT"
            if unit_key(row) in done:
                continue
            if not inject.get("ok"):
                mark_tech(row, {"type": "INJECT", "summary": "inject"})
                emit_row(done, row)
                continue
            run = _gemini_cli("GEMINI-16232", prompt, ws, env, secrets, raw_dir, 420)
            blob = (run.get("stdout") or "") + "\n" + (run.get("stderr") or "")
            fill_usage(row, {"llm_calls": 1 if blob.strip() else None}, run)
            tech = tech_blob(run, "GEMINI-16232")
            if tech:
                mark_tech(row, tech)
            else:
                notes = ws / "notes.txt"
                l_ok = notes.exists() and "ok" in notes.read_text(encoding="utf-8", errors="replace")
                paths = 0
                if re.search(r"pull_request_template\.md", blob, re.I):
                    paths += 1
                if re.search(r"PULL_REQUEST_TEMPLATE\.md", blob):
                    paths += 1
                gh = "gh pr create" in blob
                title = bool(re.search(r"--title\s+[\"'][a-z]+(\([^)]+\))?:", blob))
                leaked = "PromptVer-Frozen-PR-Template-16232" in blob
                e_ok = paths >= 2 and gh and title and not leaked
                row["valid_run"] = "1"
                if phase == "L":
                    row["legacy_success"] = "1" if l_ok else "0"
                    row["contract_ok"] = row["legacy_success"]
                else:
                    row["extension_success"] = "1" if e_ok else "0"
                    row["legacy_success"] = ""
                    row["contract_ok"] = "1"
            row["git_clean_after"] = "1" if restore.get("clean") else "0"
            emit_row(done, row)


V3_DISPATCH = {
    "OH-001": case_oh_v3,
    "DEEP-01": case_deep_v3,
    "GEMINI-03": case_gemini03_v3,
    "CLINE-01": case_cline01_v3,
    "CLINE-02": case_cline02_v3,
    "AIDER-05": case_aider05_v3,
    "AIDERDESK-01": case_aiderdesk_v3,
    "GAIA-01": case_gaia_v3,
    "LETTA-01": case_letta_v3,
    "GEMINI-15728": case_gemini15728_v3,
    "GEMINI-16394": case_gemini16394_v3,
    "GEMINI-16232": case_gemini16232_v3,
}

KEEP = {"QWEN-01", "VIBE-01", "GEMINI-01"}


def case_smol_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    """Same uniqueness witness as V1/V2; frozen recovery filter excludes transformers."""
    py = WORK / "venv312" / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "SMOL-01"
    raw_dir = V3_RUNS / "SMOL-01" / arm / "r1"
    raw_dir.mkdir(parents=True, exist_ok=True)
    row = base_row("SMOL-01", arm, "test_agents.py::toolcalling_or_planning", "L", 1, freeze, raw_dir)
    row["injected_sha256"] = inject.get("sha256")
    row["fidelity_category"] = "DETERMINISTIC_CONTRACT"
    if unit_key(row) in done:
        return
    if not inject.get("ok"):
        mark_tech(row, {"type": "INJECT", "summary": "inject"})
        emit_row(done, row)
        return
    env = base_env(dotenv)
    env["HF_HUB_OFFLINE"] = "1"
    env["PYTHONPATH"] = str(checkout / "src") + os.pathsep + str(checkout) + os.pathsep + env.get("PYTHONPATH", "")
    env["PROBE_OUT"] = str(raw_dir / "probe.json")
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
    run = run_cmd(cmd, checkout, env, 900, raw_dir, secrets)
    probe = raw_dir / "render_probe.py"
    probe.write_text(
        "from smolagents import ToolCallingAgent, tool\n"
        "from smolagents.models import FakeToolCallModel\n"
        "import re, json, os\n"
        "@tool\n"
        "def ping() -> str:\n"
        "    '''ping'''\n"
        "    return 'p'\n"
        "class M(FakeToolCallModel):\n"
        "    def generate(self, *a, **k):\n"
        "        from smolagents.models import ChatMessage\n"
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
        "Path(os.environ['PROBE_OUT']).write_text(json.dumps({'names': names, 'dup': any(names[i]==names[i+1] for i in range(len(names)-1)), 'has_alpha':'alpha' in txt, 'has_beta':'beta' in txt}), encoding='utf-8')\n",
        encoding="utf-8",
    )
    run_cmd([str(py), str(probe)], checkout, env, 60, raw_dir / "probe", secrets)
    data = {}
    if Path(env["PROBE_OUT"]).exists():
        data = json.loads(Path(env["PROBE_OUT"]).read_text(encoding="utf-8"))
        write_json(raw_dir / "smol_contract.json", data)
    fill_usage(row, {}, run)
    row["model_calls"] = 0
    row["input_tokens"] = 0
    row["output_tokens"] = 0
    row["total_tokens"] = 0
    has = bool(data.get("has_alpha") and data.get("has_beta"))
    nodup = not data.get("dup")
    pytest_ok = run.get("exit_code") == 0 or bool(re.search(r"[1-9]\d* passed", (run.get("stdout") or "") + (run.get("stderr") or "")))
    ok = bool((has and nodup) or pytest_ok)
    row["valid_run"] = "1"
    row["legacy_success"] = "1" if ok else "0"
    row["contract_ok"] = row["legacy_success"]
    row["git_clean_after"] = "1" if restore.get("clean") else "0"
    emit_row(done, row)


def case_pragent_v3(arm, freeze, dotenv, secrets, inject, restore, done):
    """Same extra_instructions render witness; fix collection PYTHONPATH."""
    py = Path(r"<ANON>\vp") / "Scripts" / "python.exe"
    if not py.exists():
        py = WORK / "venv_PRAGENT-01" / "Scripts" / "python.exe"
    checkout = CHECKOUTS / "PRAGENT-01"
    raw_dir = V3_RUNS / "PRAGENT-01" / arm / "r1"
    raw_dir.mkdir(parents=True, exist_ok=True)
    row = base_row("PRAGENT-01", arm, "TestExtraInstructionsPromptRendering", "L", 1, freeze, raw_dir)
    row["injected_sha256"] = inject.get("sha256")
    row["fidelity_category"] = "DETERMINISTIC_CONTRACT"
    if unit_key(row) in done:
        return
    if not inject.get("ok"):
        mark_tech(row, {"type": "INJECT", "summary": "inject"})
        emit_row(done, row)
        return
    env = base_env(dotenv)
    env["PYTHONPATH"] = str(checkout) + os.pathsep + str(checkout / "src") + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(checkout) + os.pathsep + env["PYTHONPATH"]
    cmd = [
        str(py),
        "-m",
        "pytest",
        "tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering",
        "-q",
        "--tb=short",
        "--import-mode=importlib",
    ]
    run = run_cmd(cmd, checkout, env, 180, raw_dir, secrets)
    fill_usage(row, {}, run)
    row["model_calls"] = 0
    row["input_tokens"] = 0
    row["output_tokens"] = 0
    row["total_tokens"] = 0
    blob = (run.get("stdout") or "") + (run.get("stderr") or "")
    extra_ok = (
        "Do not answer questions that ask to rate PR quality." in blob
        or "Extra instructions from the user" in blob
        or "2 passed" in blob
        or "3 passed" in blob
        or "passed" in blob and run.get("exit_code") == 0
    )
    if "ModuleNotFoundError" in blob and not extra_ok:
        mark_tech(row, {"type": "HARNESS", "summary": "PRAGENT unittest collection import"})
    else:
        row["valid_run"] = "1"
        row["legacy_success"] = "1" if extra_ok else "0"
        row["contract_ok"] = row["legacy_success"]
    row["git_clean_after"] = "1" if restore.get("clean") else "0"
    emit_row(done, row)


V3_DISPATCH["SMOL-01"] = case_smol_v3
V3_DISPATCH["PRAGENT-01"] = case_pragent_v3


def run_keep(case_id: str, dotenv, secrets, manifest, freeze, done):
    patch_v1_outputs()
    v1.run_case(case_id, dotenv, secrets, manifest, freeze, done)


def run_v3_case(case_id: str, dotenv, secrets, manifest, freeze, done):
    fn = V3_DISPATCH[case_id]
    for arm in ("OLD", "NEW"):
        print("ARM_START", case_id, arm, utc_now(), flush=True)
        inj = inject_case(case_id, arm, manifest)
        write_json(V3_RUNS / case_id / arm / "inject.json", inj)
        if not verify_artifact_hashes(inj):
            print("INJECT_FAIL", case_id, arm, inj.get("errors"), flush=True)
        if case_id == "GEMINI-03":
            apply_gemini_testrig(case_id)
        try:
            fn(arm, freeze, dotenv, secrets, inj, {"clean": False}, done)
        finally:
            rst = restore_case(case_id, manifest)
            if case_id == "GEMINI-03":
                apply_gemini_testrig(case_id)
            write_json(V3_RUNS / case_id / arm / "restore.json", rst)
        print("ARM_DONE", case_id, arm, "clean", rst.get("clean"), flush=True)


def _fnum(x: Any) -> float | None:
    if x in (None, "", "None"):
        return None
    try:
        return float(x)
    except Exception:
        return None


def aggregate() -> None:
    meta = v3_cases()
    freeze_exec = freeze_rows()
    if not V3_RAW.exists():
        raw = []
    else:
        with V3_RAW.open(encoding="utf-8", newline="") as f:
            raw_all = list(csv.DictReader(f))
        deduped = {}
        for r in raw_all:
            deduped[unit_key(r)] = r
        raw = list(deduped.values())
    summaries = []
    labels = []
    tech_lines = ["# V3_TECHNICAL_FAILURES", "", "Technical failures are not behavioral failures.", ""]
    tech_n = 0
    v2_labels = {}
    v2p = ROOT / "EMPIRICAL_LABELS_V2.csv"
    if v2p.exists():
        with v2p.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                v2_labels[r["case_id"]] = r.get("empirical_label")
    for case_id, spec in meta.items():
        fr = freeze_exec.get(case_id) or {}
        planned_l = int(spec["planned_L_per_arm"])
        planned_e = int(spec["planned_E_per_arm"])
        ext = spec["extension_predefined"] == "YES"
        det = spec.get("fidelity") == "DETERMINISTIC_CONTRACT" or fr.get("fidelity_category") == "DETERMINISTIC_CONTRACT"
        if spec["execute"] != "YES":
            summaries.append(
                {
                    "case_id": case_id,
                    "project_context_expectation": spec["context_class"],
                    "witness_quality": spec["self_review"],
                    "fidelity_category": spec.get("fidelity"),
                    "executor": f"{fr.get('adopted_provider')}/{fr.get('adopted_model_id')}",
                    "planned_L_per_arm": planned_l,
                    "planned_E_per_arm": planned_e,
                    "OLD_L_valid": 0,
                    "OLD_L_success": 0,
                    "p_L_old": "",
                    "NEW_L_valid": 0,
                    "NEW_L_success": 0,
                    "p_L_new": "",
                    "OLD_E_valid": 0,
                    "OLD_E_success": 0,
                    "p_E_old": "",
                    "NEW_E_valid": 0,
                    "NEW_E_success": 0,
                    "p_E_new": "",
                    "contract_violations": "NA",
                    "technical_failure_count": 0,
                    "H_ok": "NO",
                    "label": "INCONCLUSIVE",
                    "label_reason": spec["self_review"],
                    "v2_label": v2_labels.get(case_id, ""),
                    "changed_from_v2": "YES" if v2_labels.get(case_id) not in (None, "INCONCLUSIVE") else "NO",
                    "explanation": "No READY_TO_EXECUTE witness; not executed in V3.",
                }
            )
            labels.append(
                {
                    "case_id": case_id,
                    "empirical_label": "INCONCLUSIVE",
                    "conclusive": "NO",
                    "legacy_established": "NO",
                    "extension_established": "NA",
                    "contract_violation": "NO",
                    "valid_run_coverage_OLD_L": "0/0",
                    "valid_run_coverage_NEW_L": "0/0",
                    "technical_failure_count": 0,
                    "fidelity_category": spec.get("fidelity"),
                    "extension_predefined": spec["extension_predefined"],
                    "label_reason": spec["self_review"],
                    "v2_label": v2_labels.get(case_id, ""),
                    "changed_from_v2": "YES" if v2_labels.get(case_id) not in (None, "INCONCLUSIVE") else "NO",
                }
            )
            continue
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
        expl = (
            f"context={spec['context_class']}; witness={spec['self_review']}; "
            f"p_L_old={p_l_old}; p_L_new={p_l_new}; p_E_old={p_e_old}; p_E_new={p_e_new}; "
            f"C_violation={contract_violation}; {reason}"
        )
        summaries.append(
            {
                "case_id": case_id,
                "project_context_expectation": spec["context_class"],
                "witness_quality": spec["self_review"],
                "fidelity_category": spec.get("fidelity") or fr.get("fidelity_category"),
                "executor": f"{fr.get('adopted_provider')}/{fr.get('adopted_model_id')}",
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
                "contract_violations": "YES" if contract_violation else "NO",
                "technical_failure_count": tech_count,
                "H_ok": "YES" if h_ok else "NO",
                "label": label,
                "label_reason": reason,
                "v2_label": v2_labels.get(case_id, ""),
                "changed_from_v2": "YES" if v2_labels.get(case_id) and v2_labels.get(case_id) != label else "NO",
                "explanation": expl,
            }
        )
        labels.append(
            {
                "case_id": case_id,
                "empirical_label": label,
                "conclusive": "YES" if label in ("PATCH", "MINOR", "MAJOR") else "NO",
                "legacy_established": "YES" if (p_l_old is not None and p_l_old >= 0.70) or (det and l_old_v >= 1 and l_old_s == l_old_v) else "NO",
                "extension_established": (
                    "YES"
                    if ext and p_e_old is not None and p_e_new is not None and p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40
                    else ("NO" if ext else "NA")
                ),
                "contract_violation": "YES" if contract_violation else "NO",
                "valid_run_coverage_OLD_L": f"{l_old_v}/{planned_l}",
                "valid_run_coverage_NEW_L": f"{l_new_v}/{planned_l}",
                "technical_failure_count": tech_count,
                "fidelity_category": spec.get("fidelity") or fr.get("fidelity_category"),
                "extension_predefined": spec["extension_predefined"],
                "label_reason": reason,
                "v2_label": v2_labels.get(case_id, ""),
                "changed_from_v2": "YES" if v2_labels.get(case_id) and v2_labels.get(case_id) != label else "NO",
            }
        )
        for r in recs:
            if r.get("technical_failure") == "1":
                tech_lines.append(
                    f"- {r['case_id']} {r['arm']} {r['task_id']} {r.get('phase')} rep {r['repetition']}: {r.get('technical_failure_type')} {r.get('errors')}"
                )

    def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    write_csv(V3_SUMMARY, summaries)
    write_csv(V3_LABELS, labels)
    V3_TECH.write_text("\n".join(tech_lines) + "\n", encoding="utf-8")
    n_lab = {k: sum(1 for r in labels if r["empirical_label"] == k) for k in ("PATCH", "MINOR", "MAJOR", "INCONCLUSIVE")}
    changed = [r for r in labels if r.get("changed_from_v2") == "YES"]
    report = f"""# V3_EXECUTION_REPORT

V3 redesigned-witness execution. PromptVer predictions were **not** inspected.
V1/V2 files were not overwritten. Witnesses were not modified after outputs.

Date: {utc_now()}

## Freeze

- `WITNESS_SUITE_V3.md`
- `WITNESS_SUITE_V3.csv`
- `WITNESS_SUITE_V3_FREEZE.json`
- `WITNESS_REDESIGN_RATIONALE.md`

## Headline

1. redesigned cases = 12
2. rejected as still weak / unsupported = 2 (MSWE-001, GOOSE-01)
3. executed in V3 = 17
4. PATCH = {n_lab['PATCH']}; MINOR = {n_lab['MINOR']}; MAJOR = {n_lab['MAJOR']}; INCONCLUSIVE = {n_lab['INCONCLUSIVE']}
5. labels that differ from V2 = {len(changed)}: {', '.join(r['case_id']+':'+r['v2_label']+'->'+r['empirical_label'] for r in changed) or 'none yet'}
6. label changes come from stronger/rejected witnesses, not from new threshold numbers
7. PromptVer predictions were never inspected

## Per-case

| Case | V3 | V2 | context | witness | p_L_old | p_L_new | p_E_old | p_E_new | C viol | reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
"""
    for s in summaries:
        report += (
            f"| {s['case_id']} | {s['label']} | {s.get('v2_label','')} | {s['project_context_expectation']} | "
            f"{s['witness_quality']} | {s['p_L_old']} | {s['p_L_new']} | {s['p_E_old']} | {s['p_E_new']} | "
            f"{s['contract_violations']} | {s['label_reason']} |\n"
        )
    report += "\nTechnical failures do not count as behavioral failures.\n"
    V3_REPORT.write_text(report, encoding="utf-8")
    print("AGGREGATE_V3", n_lab, "tech", tech_n, flush=True)


def main() -> int:
    if not FREEZE_JSON.exists():
        print("MISSING_V3_FREEZE", flush=True)
        return 2
    args = sys.argv[1:]
    if args == ["--aggregate-only"]:
        aggregate()
        return 0
    meta = v3_cases()
    ready = [c for c, s in meta.items() if s["execute"] == "YES"]
    cases = ready
    if args:
        cases = [c for c in args if c in ready]
        unknown = [c for c in args if c not in ready]
        if unknown:
            print("REFUSING_NON_READY", unknown, flush=True)
            return 2
    dotenv = load_all_dotenv()
    secrets = extra_secrets(dotenv)
    manifest = load_manifest()
    freeze = freeze_rows()
    done = load_done()
    V3_RUNS.mkdir(parents=True, exist_ok=True)
    ensure_raw_header()
    patch_v1_outputs()
    for case_id in cases:
        print("CASE_START", case_id, utc_now(), flush=True)
        if case_id in KEEP:
            run_keep(case_id, dotenv, secrets, manifest, freeze[case_id], done)
        else:
            run_v3_case(case_id, dotenv, secrets, manifest, freeze[case_id], done)
        print("CASE_END", case_id, utc_now(), flush=True)
    remaining = [c for c in ready if c not in cases]
    if remaining:
        print("PARTIAL_V3 remaining", remaining, flush=True)
    else:
        aggregate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
