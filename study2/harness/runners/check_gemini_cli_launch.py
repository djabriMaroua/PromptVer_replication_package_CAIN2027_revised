#!/usr/bin/env python3
"""Non-interactive GEMINI CLI launch check. No scored OLD/NEW task."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_work" / "readiness" / "gemini_cli_launch.json"


def check(case: str) -> dict:
    checkout = ROOT / "_work" / "checkouts" / case
    bin_path = checkout / "bundle" / "gemini.js"
    rec = {"case_id": case, "bundle_exists": bin_path.exists()}
    if not bin_path.exists():
        rec["ok"] = False
        rec["error"] = "missing_bundle"
        return rec
    env = os.environ.copy()
    env["CI"] = "true"
    env["NO_COLOR"] = "1"
    env["TERM"] = "dumb"
    env["GEMINI_SANDBOX"] = "false"
    # Skip child-process relaunch; otherwise --help/--version hang in Ink on Windows.
    env["SANDBOX"] = "1"
    env["GEMINI_CLI_NO_RELAUNCH"] = "1"
    creation = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    p = subprocess.Popen(
        ["node", str(bin_path), "--version"],
        cwd=str(checkout),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,
        creationflags=creation,
    )
    try:
        stdout, stderr = p.communicate(timeout=45)
        rec["exit_code"] = p.returncode
        rec["timed_out"] = False
        rec["stdout_head"] = (stdout or "")[:800]
        rec["stderr_head"] = (stderr or "")[:800]
        rec["ok"] = p.returncode == 0 or "Usage" in (stdout or "") or "usage" in (stdout or "").lower()
    except subprocess.TimeoutExpired:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=15)
        except Exception:
            pass
        rec["timed_out"] = True
        rec["ok"] = False
        rec["error"] = "cli_version_timeout"
    return rec


def main() -> int:
    cases = sys.argv[1:] or ["GEMINI-15728", "GEMINI-16394", "GEMINI-16232", "GEMINI-03"]
    results = [check(c) for c in cases]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    for r in results:
        print(r["case_id"], "OK" if r.get("ok") else "FAIL", r.get("error") or r.get("exit_code"), flush=True)
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
