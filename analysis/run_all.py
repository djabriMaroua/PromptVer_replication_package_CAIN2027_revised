# -*- coding: utf-8 -*-
"""Run every table script and write analysis/results/summary.txt."""
from __future__ import annotations

import contextlib
import io
import subprocess
import sys
from pathlib import Path

import cost
import correct_xsum_reference
import cost_summary
import judge_agreement
import repository_scores
import rq3_drift
import schemabench_scores
import study1_counts
import witness_scope

OUT = Path(__file__).resolve().parent / "results" / "summary.txt"


def main() -> int:
    if not callable(cost.judge_cost_usd) or not callable(cost.repo_cost_usd):
        return 1
    buffer = io.StringIO()
    scripts = [
        correct_xsum_reference,
        study1_counts,
        schemabench_scores,
        repository_scores,
        witness_scope,
        rq3_drift,
        judge_agreement,
        cost_summary,
    ]
    failed = False
    with contextlib.redirect_stdout(buffer):
        for module in scripts:
            print(f"# {module.__name__}")
            if not module.main():
                failed = True
            print()
        human = Path(__file__).resolve().parents[1] / "human_labels"
        if any(path.is_file() for path in human.rglob("*")):
            print("# human_labels")
            script = human / "analysis" / "human_analysis.py"
            if not script.is_file():
                print("human_labels: MISMATCH  got=missing_script  expected=human_labels/analysis/human_analysis.py")
                failed = True
            else:
                proc = subprocess.run(
                    [sys.executable, str(script)],
                    cwd=str(script.parent),
                    capture_output=True,
                    text=True,
                )
                if proc.stdout:
                    print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
                if proc.returncode != 0:
                    if proc.stderr:
                        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n")
                    failed = True
            print()
    text = buffer.getvalue()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text, end="")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
