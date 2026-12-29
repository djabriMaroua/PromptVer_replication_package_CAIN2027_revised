#!/usr/bin/env python3
"""Non-scored LETTA-01 pin dry-run: token plugin + Azure GPT-5. No OLD/NEW inject."""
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
    restore_arm,
    run_letta,
    secret_values,
)

OUT = ROOT / "_work" / "readiness" / "LETTA-01" / "pin_dryrun"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    dotenv = load_dotenv(ENV_FILE)
    secrets = secret_values(dotenv)
    os.environ["LETTA_PG_URI"] = "postgresql+pg8000://letta:letta@127.0.0.1:15433/letta"
    restore_arm("LETTA-01", "letta/prompts/summarizer_prompt.py")
    run = run_letta(OUT, dotenv, secrets, 240)
    rec = {
        "scored": False,
        "exit_code": run.get("exit_code"),
        "timed_out": run.get("timed_out"),
        "wall_s": run.get("wall_clock_s"),
        "metrics": run.get("metrics"),
    }
    (OUT.parent / "dryrun.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("LETTA-01_DRYRUN", rec["exit_code"], rec["metrics"], flush=True)
    return 0 if rec["exit_code"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
