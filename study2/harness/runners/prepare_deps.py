#!/usr/bin/env python3
"""Install case dependencies. No scored OLD/NEW repetitions."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUTS = ROOT / "_work" / "checkouts"
LOG = ROOT / "_work" / "dep_install_log.json"
VENV = ROOT / "_work" / "venv312"
PY = VENV / "Scripts" / "python.exe"
PY312 = Path(r"<ANON>\AppData\Local\Programs\Python\Python312\python.exe")


def run(cmd, cwd=None, timeout=3600, extra_env=None):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    if extra_env:
        env.update(extra_env)
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    return p.returncode, (p.stdout or "")[-4000:], (p.stderr or "")[-4000:]


def ensure_venv():
    if not PY.exists():
        creator = str(PY312 if PY312.exists() else sys.executable)
        code, out, err = run([creator, "-m", "venv", str(VENV)])
        if code != 0:
            return False, err or out
    code, out, err = run([str(PY), "-m", "pip", "install", "-U", "pip", "pytest", "pyyaml", "jinja2", "uv"])
    return code == 0, err or out


def pip_e(rel, extras=None):
    dest = CHECKOUTS / rel
    if not dest.exists():
        return {"ok": False, "error": "checkout missing"}
    target = str(dest / extras) if extras else str(dest)
    cmd = [str(PY), "-m", "pip", "install", "-e", target]
    code, out, err = run(cmd, cwd=str(dest), timeout=3600)
    return {"ok": code == 0, "code": code, "stderr_tail": err[-1500:], "stdout_tail": out[-800:]}


def npm_install(case):
    dest = CHECKOUTS / case
    if not dest.exists():
        return {"ok": False, "error": "checkout missing"}
    extra = {"npm_config_fund": "false", "npm_config_audit": "false"}
    code, out, err = run(["npm", "install"], cwd=str(dest), timeout=3600, extra_env=extra)
    return {"ok": code == 0, "code": code, "stderr_tail": err[-1500:], "stdout_tail": out[-800:]}


def cargo_check(case, args):
    dest = CHECKOUTS / case
    if not dest.exists():
        return {"ok": False, "error": "checkout missing"}
    code, out, err = run(["cargo", *args], cwd=str(dest), timeout=3600)
    return {"ok": code == 0, "code": code, "stderr_tail": err[-1500:], "stdout_tail": out[-800:]}


def main():
    only = sys.argv[1:]
    recs = {}
    ok, msg = ensure_venv()
    recs["_venv"] = {"ok": ok, "detail": msg[-1500:]}
    jobs = [
        ("SMOL-01", lambda: pip_e("SMOL-01")),
        ("VIBE-01", lambda: pip_e("VIBE-01")),
        ("PRAGENT-01", lambda: pip_e("PRAGENT-01")),
        ("DEEP-01", lambda: {"deepagents": pip_e("DEEP-01", "libs/deepagents"), "evals": pip_e("DEEP-01", "libs/evals")}),
        ("LETTA-01", lambda: pip_e("LETTA-01")),
        ("GPTME-01", lambda: pip_e("GPTME-01")),
        ("MSWE-001", lambda: pip_e("MSWE-001")),
        ("AIDER-05", lambda: pip_e("AIDER-05")),
        ("OH-001", lambda: pip_e("OH-001")),
        ("GAIA-01", lambda: pip_e("GAIA-01") if (CHECKOUTS / "GAIA-01" / "pyproject.toml").exists() or (CHECKOUTS / "GAIA-01" / "setup.py").exists() else {"ok": False, "error": "no python package metadata at pin"}),
        ("QWEN-01", lambda: npm_install("QWEN-01")),
        ("GEMINI-01", lambda: npm_install("GEMINI-01")),
        ("GEMINI-03", lambda: npm_install("GEMINI-03")),
        ("GEMINI-15728", lambda: npm_install("GEMINI-15728")),
        ("GEMINI-16394", lambda: npm_install("GEMINI-16394")),
        ("GEMINI-16232", lambda: npm_install("GEMINI-16232")),
        ("CLINE-01", lambda: npm_install("CLINE-01")),
        ("CLINE-02", lambda: npm_install("CLINE-02")),
        ("AIDERDESK-01", lambda: npm_install("AIDERDESK-01")),
        ("GOOSE-01", lambda: cargo_check("GOOSE-01", ["build", "-p", "goose", "--release"])),
        ("ZED-01", lambda: cargo_check("ZED-01", ["test", "-p", "assistant_tools", "--features", "eval", "--no-run"])),
    ]
    for name, fn in jobs:
        if only and name not in only:
            continue
        dest = CHECKOUTS / name
        if not dest.exists():
            recs[name] = {"ok": False, "error": "checkout missing; skipped"}
            print(f"SKIP {name} checkout missing", flush=True)
            continue
        print(f"DEPS {name}", flush=True)
        try:
            recs[name] = fn()
        except Exception as e:
            recs[name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        print(f"  {name} -> {recs[name].get('ok') if isinstance(recs[name], dict) else recs[name]}", flush=True)
        LOG.write_text(json.dumps(recs, indent=2), encoding="utf-8")
    print("WROTE", LOG)


if __name__ == "__main__":
    main()
