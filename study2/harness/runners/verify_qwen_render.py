#!/usr/bin/env python3
"""QWEN-01 clean-checkout renderer reproducibility (no LLM, not scored)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUT = ROOT / "_work" / "checkouts" / "QWEN-01"
ART = ROOT / "artifacts" / "QWEN-01"
OUT = ROOT / "_work" / "readiness" / "QWEN-01"
RENDER = ROOT / "_work" / "pilot" / "QWEN-01" / "render_contract.mts"
MANIFEST = ROOT / "ARTIFACT_MANIFEST.csv"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(args: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(k, None)
    return subprocess.run(
        ["git", "-C", str(CHECKOUT), *args],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        encoding="utf-8",
        errors="replace",
    )


def expected_hash(arm: str) -> str:
    import csv

    for row in csv.DictReader(MANIFEST.open(encoding="utf-8")):
        if row["case_id"] == "QWEN-01" and row["arm"] == arm:
            return row["sha256"]
    raise SystemExit(f"missing manifest {arm}")


def render_arm(arm: str, round_id: int) -> dict:
    rel = "packages/core/src/memory/prompt.ts"
    dest = CHECKOUT / rel.replace("/", os.sep)
    art = ART / arm / "prompt.ts"
    git(["checkout", "--", rel])
    dest.write_bytes(art.read_bytes())
    inj = sha256_file(dest)
    arm_dir = OUT / f"{arm}_r{round_id}"
    arm_dir.mkdir(parents=True, exist_ok=True)
    tsx = CHECKOUT / "node_modules" / ".bin" / "tsx.cmd"
    r = subprocess.run(
        [str(tsx), str(RENDER), str(arm_dir)],
        cwd=str(CHECKOUT),
        capture_output=True,
        text=True,
        timeout=60,
        encoding="utf-8",
        errors="replace",
    )
    contract = json.loads((arm_dir / "contract.json").read_text(encoding="utf-8"))
    git(["checkout", "--", rel])
    return {
        "arm": arm,
        "round": round_id,
        "injected_sha256": inj,
        "expected_sha256": expected_hash(arm),
        "hash_ok": inj == expected_hash(arm),
        "render_exit": r.returncode,
        "frozen_rendered_sha256": contract["frozen_rendered_sha256"],
        "frozen_rendered_chars": contract["frozen_rendered_chars"],
        "forceFullProtocol_true_sha256": contract["forceFullProtocol_true_sha256"],
        "full_protocol_present": contract["full_protocol_present"],
    }


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    recs = []
    for rnd in (1, 2):
        for arm in ("OLD", "NEW"):
            recs.append(render_arm(arm, rnd))
            print(arm, "r", rnd, recs[-1]["frozen_rendered_sha256"][:16], recs[-1]["hash_ok"], flush=True)
    old = [r for r in recs if r["arm"] == "OLD"]
    new = [r for r in recs if r["arm"] == "NEW"]
    repro = (
        old[0]["frozen_rendered_sha256"] == old[1]["frozen_rendered_sha256"]
        and new[0]["frozen_rendered_sha256"] == new[1]["frozen_rendered_sha256"]
        and all(r["hash_ok"] and r["render_exit"] == 0 for r in recs)
    )
    out = {"reproducible": repro, "rounds": recs, "git_status": git(["status", "--porcelain"]).stdout}
    (OUT / "render_repro.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("QWEN_REPRO", repro, flush=True)
    return 0 if repro else 1


if __name__ == "__main__":
    raise SystemExit(main())
