#!/usr/bin/env python3
"""Verify OLD/NEW inject+hash+restore for every case. No LLM. No scored runs."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUTS = ROOT / "_work" / "checkouts"
MANIFEST = ROOT / "ARTIFACT_MANIFEST.csv"
OUT = ROOT / "_work" / "inject_restore_verify.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(k, None)
    return subprocess.run(
        ["git", "-C", str(cwd), *cmd],
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
        encoding="utf-8",
        errors="replace",
    )


def main() -> int:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    by_case: dict[str, dict[str, dict[str, str]]] = {}
    for r in rows:
        by_case.setdefault(r["case_id"], {})[r["arm"]] = r
    results = []
    for case_id, arms in by_case.items():
        checkout = CHECKOUTS / case_id
        rec = {"case_id": case_id, "checkout_exists": checkout.is_dir()}
        if not checkout.is_dir():
            rec["ok"] = False
            rec["error"] = "missing_checkout"
            results.append(rec)
            continue
        pin = git(["rev-parse", "HEAD"], checkout)
        rec["head"] = (pin.stdout or "").strip()
        rec["runtime_commit"] = (arms.get("NEW") or arms.get("OLD") or {}).get("runtime_commit")
        rec["pin_match"] = rec["head"].startswith((rec["runtime_commit"] or "")[:12]) if rec.get("runtime_commit") else None
        rec["arms"] = {}
        ok = True
        rels = set()
        for arm, row in arms.items():
            rel = row["relative_source_path"].replace("/", os.sep)
            rels.add(row["relative_source_path"])
            dest = checkout / rel
            status = (row.get("extraction_status") or "").strip().upper()
            art_rel = (row.get("local_artifact_path") or "").strip()
            expected = (row.get("sha256") or "").strip()
            if status == "OLD_ABSENT" or not art_rel:
                existed = dest.exists()
                if existed:
                    dest.unlink()
                rec["arms"][arm] = {
                    "ok": True,
                    "old_absent": True,
                    "deleted_then_will_restore": existed,
                    "relative": row["relative_source_path"],
                }
                continue
            art = ROOT / art_rel.replace("/", os.sep)
            if not art.exists():
                rec["arms"][arm] = {"ok": False, "error": "missing_artifact"}
                ok = False
                continue
            art_hash = sha256_file(art)
            existed = dest.exists()
            backup = dest.read_bytes() if existed else None
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(art.read_bytes())
            inj = sha256_file(dest)
            if existed and backup is not None:
                dest.write_bytes(backup)
            else:
                git(["checkout", "--", row["relative_source_path"]], checkout)
                if dest.exists() and sha256_file(dest) == inj:
                    dest.unlink()
            rec["arms"][arm] = {
                "ok": art_hash == expected == inj,
                "expected": expected,
                "artifact_sha256": art_hash,
                "injected_sha256": inj,
                "relative": row["relative_source_path"],
            }
            ok = ok and rec["arms"][arm]["ok"]
        for rel in rels:
            git(["checkout", "--", rel], checkout)
        porcelain = git(["status", "--porcelain"], checkout)
        rec["git_status_after"] = (porcelain.stdout or "").strip()
        rec["ok"] = ok
        results.append(rec)
        print(case_id, "OK" if ok else "FAIL", rec.get("head", "")[:12], flush=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("WROTE", OUT)
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
