#!/usr/bin/env python3
"""Non-scored GEMINI-01 dry-run: TestRig overlay + one eval + telemetry tokens.

Does not inject OLD/NEW. Does not assign labels.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_work"))
from run_technical_pilot import (  # noqa: E402
    CHECKOUTS,
    ENV_FILE,
    load_dotenv,
    parse_gemini_metrics,
    run_cmd,
    secret_values,
)

OUT = ROOT / "_work" / "readiness" / "GEMINI-01"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    sys.path.insert(0, str(ROOT / "_work" / "harnesses"))
    from gemini_testrig_overlay import apply_one

    checkout = CHECKOUTS / "GEMINI-01"
    testrig = checkout / "packages" / "test-utils" / "src" / "test-rig.ts"
    notes = apply_one(testrig)
    dotenv = load_dotenv(ENV_FILE)
    secrets = secret_values(dotenv)
    (OUT / "pin_dryrun").mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({k: v for k, v in dotenv.items() if v})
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
    run = run_cmd(cmd, checkout, env, 420, OUT / "pin_dryrun", secrets)
    metrics = parse_gemini_metrics(OUT / "pin_dryrun", checkout, run["stdout"], run["stderr"])
    rec = {
        "case_id": "GEMINI-01",
        "scored": False,
        "overlay_notes": notes,
        "exit_code": run.get("exit_code"),
        "timed_out": run.get("timed_out"),
        "wall_s": run.get("wall_clock_s"),
        "metrics": metrics,
        "stdout_tail": (run.get("stdout") or "")[-4000:],
        "stderr_tail": (run.get("stderr") or "")[-4000:],
    }
    (OUT / "dryrun.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print(
        "GEMINI-01_DRYRUN",
        "exit", rec["exit_code"],
        "timeout", rec["timed_out"],
        "tokens_in", metrics.get("tokens_in"),
        "tokens_out", metrics.get("tokens_out"),
        "tokens_total", metrics.get("tokens_total"),
        "overlay", notes,
        flush=True,
    )
    return 0 if rec["exit_code"] == 0 and not rec["timed_out"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
