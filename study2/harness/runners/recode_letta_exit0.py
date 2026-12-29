"""Recode LETTA-01 rows: pytest exit 0 is behavioral, not provider-tech from groq sync noise."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, r"<ANON>\externalvalidation\_work")
from run_technical_pilot import parse_letta_metrics

RAW_CSV = Path(r"<ANON>\externalvalidation\SCORED_RUNS_RAW.csv")
rows = list(csv.DictReader(RAW_CSV.open(encoding="utf-8", newline="")))
fields = list(rows[0].keys())
n = 0
for row in rows:
    if row["case_id"] != "LETTA-01":
        continue
    raw = Path(row["raw_dir"])
    cmdp = raw / "command.json"
    if not cmdp.exists():
        continue
    cmd = json.loads(cmdp.read_text(encoding="utf-8"))
    stdout = (raw / "stdout.txt").read_text(encoding="utf-8", errors="replace") if (raw / "stdout.txt").exists() else ""
    stderr = (raw / "stderr.txt").read_text(encoding="utf-8", errors="replace") if (raw / "stderr.txt").exists() else ""
    metrics = parse_letta_metrics(stdout, stderr)
    if cmd.get("timed_out"):
        continue
    if cmd.get("exit_code") not in (0,):
        continue
    ok = bool(metrics.get("pytest_passed") or (metrics.get("sections_present") or 0) >= 4 or "1 passed" in stdout)
    row["valid_run"] = "1"
    row["technical_failure"] = "0"
    row["technical_failure_type"] = ""
    row["errors"] = ""
    row["legacy_success"] = "1" if ok else "0"
    row["contract_ok"] = "1" if ok else "0"
    row["exit_status"] = str(cmd.get("exit_code"))
    if metrics.get("llm_calls") is not None:
        row["model_calls"] = str(metrics["llm_calls"])
    n += 1

with RAW_CSV.open("w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print("recode_letta", n)
