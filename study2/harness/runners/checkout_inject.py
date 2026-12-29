#!/usr/bin/env python3
"""Checkout frozen runtime pins into worktrees and dry-run artifact injection.

Does not run scored experiments, does not call LLMs, does not modify artifacts/.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOS = ROOT / "_work" / "repos"
CHECKOUTS = ROOT / "_work" / "checkouts"
LOG = ROOT / "_work" / "checkout_inject_log.json"

CASES = [
    ("OH-001", "software-agent-sdk", "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2"),
    ("MSWE-001", "mini-swe-agent", "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77"),
    ("DEEP-01", "deepagents", "d53c8f4f481288a3aa04a5e62362beba6ed7e57a"),
    ("GOOSE-01", "goose", "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9"),
    ("GEMINI-01", "gemini-cli", "e03042657bc73b04901cf71a5b19ad125da93a54"),
    ("GEMINI-03", "gemini-cli", "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a"),
    ("CLINE-01", "cline", "6d93c8af2da94b27e53cfc10982cd258fcdba8fc"),
    ("CLINE-02", "cline", "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d"),
    ("SMOL-01", "smolagents", "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0"),
    ("AIDER-05", "aider", "7be08c782c91b5ba5491f40eafde131689edf9a7"),
    ("QWEN-01", "qwen-code", "230f4af276a9a27de5f846f1f67859e048e31e3a"),
    ("VIBE-01", "mistral-vibe", "54b9a1745730f395cdfdd8685b43266d1bb72311"),
    ("AIDERDESK-01", "aider-desk", "cd49ed0f3180862ca209b7c0ae3613c73465f227"),
    ("GAIA-01", "gaia", "733822e282bc80d1b3567b2bc25d4928eba74461"),
    ("GPTME-01", "gptme", "5bfb8440c36edbef1d4bfff08bc15d83caab599f"),
    ("LETTA-01", "letta", "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703"),
    ("PRAGENT-01", "pr-agent", "bea693bc8448eb3ce58509e4166ba080cdc9744e"),
    ("ZED-01", "zed", "ab017129d8646b09c29f1fa9ef3d07b318f68005"),
    ("GEMINI-15728", "gemini-cli", "764b195977f453bd8b625a3223a64b5d4f2e50f2"),
    ("GEMINI-16394", "gemini-cli", "16b35910e2b919b249199fdefc4adff629b12705"),
    ("GEMINI-16232", "gemini-cli", "8bc3cfe29a6339c81eb5d777ec489def6a2e695c"),
]


def run(cmd, cwd=None, timeout=1800):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_PAGER"] = "cat"
    p = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_artifacts():
    rows = []
    import csv

    with (ROOT / "ARTIFACT_MANIFEST.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    return rows


def checkout_one(case_id, repo, sha):
    rec = {
        "case_id": case_id,
        "repo": repo,
        "pin": sha,
        "checkout_ok": False,
        "head": None,
        "path": None,
        "error": None,
    }
    src = REPOS / repo
    dest = CHECKOUTS / case_id
    rec["path"] = str(dest)
    if not src.exists():
        rec["error"] = f"missing clone {src}"
        return rec
    if dest.exists():
        code, out, err = run(["git", "-C", str(dest), "rev-parse", "HEAD"])
        if code == 0 and out.startswith(sha):
            rec["checkout_ok"] = True
            rec["head"] = out
            rec["error"] = "already_present"
            return rec
        # leftover incomplete dir
        shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    code, out, err = run(
        ["git", "-C", str(src), "worktree", "add", "--detach", str(dest), sha],
        timeout=3600,
    )
    if code != 0:
        rec["error"] = (err or out)[-2000:]
        return rec
    code, out, err = run(["git", "-C", str(dest), "rev-parse", "HEAD"])
    rec["head"] = out
    rec["checkout_ok"] = code == 0 and out.startswith(sha)
    if not rec["checkout_ok"]:
        rec["error"] = err or out or "head mismatch"
    return rec


def inject_case(case_id, dest: Path, art_rows):
    results = []
    for row in art_rows:
        if row["case_id"] != case_id:
            continue
        rel = row["relative_source_path"].replace("/", os.sep)
        dest_file = dest / rel
        status = row["extraction_status"]
        arm = row["arm"]
        local = row.get("local_artifact_path") or ""
        expected = (row.get("sha256") or "").strip()
        item = {
            "arm": arm,
            "status": status,
            "rel": row["relative_source_path"],
            "dest_exists_at_pin": dest_file.exists(),
        }
        if status == "OLD_ABSENT":
            # Runtime is the NEW/merge pin, so the added file is present. OLD inject = remove it.
            if not dest_file.exists():
                item["ok"] = False
                item["inject"] = "OLD_ABSENT_but_NEW_pin_missing_file"
            else:
                dest_file.unlink()
                gone = not dest_file.exists()
                code, _, err = run(
                    ["git", "-C", str(dest), "restore", "--source=HEAD", "--", row["relative_source_path"].replace("\\", "/")]
                )
                restored = dest_file.exists()
                item["ok"] = gone and restored and code == 0
                item["inject"] = "OLD_ABSENT_delete_restore_ok" if item["ok"] else f"OLD_ABSENT_delete_restore_failed:{err[-300:]}"
            results.append(item)
            continue
        art_path = ROOT / local.replace("/", os.sep)
        if not art_path.exists():
            item["ok"] = False
            item["inject"] = "artifact_file_missing"
            results.append(item)
            continue
        art_hash = sha256_file(art_path)
        item["artifact_sha256_match_manifest"] = art_hash == expected
        if arm == "NEW":
            if not dest_file.exists():
                item["ok"] = False
                item["inject"] = "dest_missing_at_pin"
            else:
                pin_hash = sha256_file(dest_file)
                item["pin_matches_new_artifact"] = pin_hash == art_hash
                item["ok"] = pin_hash == art_hash
                item["inject"] = "NEW_already_at_pin" if item["ok"] else "NEW_hash_mismatch_at_pin"
        elif arm == "OLD":
            if not dest_file.exists():
                item["ok"] = False
                item["inject"] = "dest_missing_cannot_overwrite"
            else:
                backup = dest_file.read_bytes()
                dest_file.write_bytes(art_path.read_bytes())
                new_hash = sha256_file(dest_file)
                dest_file.write_bytes(backup)
                item["overwrite_sha256_match"] = new_hash == art_hash
                item["restored"] = sha256_file(dest_file) == hashlib.sha256(backup).hexdigest()
                item["ok"] = bool(item["overwrite_sha256_match"] and item["restored"])
                item["inject"] = "OLD_overwrite_ok" if item["ok"] else "OLD_overwrite_failed"
        results.append(item)
    return results


def main():
    only = sys.argv[1:]
    arts = load_artifacts()
    CHECKOUTS.mkdir(parents=True, exist_ok=True)
    all_recs = []
    for case_id, repo, sha in CASES:
        if only and case_id not in only:
            continue
        print(f"CHECKOUT {case_id} {repo} {sha[:12]}", flush=True)
        rec = checkout_one(case_id, repo, sha)
        if rec["checkout_ok"]:
            rec["inject"] = inject_case(case_id, Path(rec["path"]), arts)
            rec["inject_ok"] = all(x.get("ok", False) for x in rec["inject"]) if rec["inject"] else False
        else:
            rec["inject"] = []
            rec["inject_ok"] = False
        print(
            f"  ok={rec['checkout_ok']} inject_ok={rec.get('inject_ok')} err={str(rec.get('error'))[:180]}",
            flush=True,
        )
        all_recs.append(rec)
        LOG.write_text(json.dumps(all_recs, indent=2), encoding="utf-8")
    print("WROTE", LOG)


if __name__ == "__main__":
    main()
