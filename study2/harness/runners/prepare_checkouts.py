#!/usr/bin/env python3
"""Checkout frozen runtime pins and verify OLD/NEW artifact injection.

Does not run scored experiments, does not call LLMs, does not modify artifacts/.
Leaves each worktree at the runtime pin with no leftover injection.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUTS = ROOT / "_work" / "checkouts"
LOG = ROOT / "_work" / "checkout_inject_log.json"

KIT1 = Path(r"<ANON>\Downloads\promptver_freeze_kit_v1\promptver_freeze_kit_v1\research_execution\repos")
KIT2 = Path(r"<ANON>\Downloads\promptver_new_candidates_v6 (2)\promptver_new_candidates_v6\research_execution\repos")

CASES = [
    ("OH-001", "software-agent-sdk", KIT1, "1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2"),
    ("MSWE-001", "mini-swe-agent", KIT1, "dfe32190c73ffa8efa5dcc1346bbb5d52ad0fa77"),
    ("DEEP-01", "deepagents", KIT1, "d53c8f4f481288a3aa04a5e62362beba6ed7e57a"),
    ("GOOSE-01", "goose", KIT1, "12a346fec1bc1d31268b95440b7a1f38e5f3b4a9"),
    ("GEMINI-01", "gemini-cli", KIT1, "e03042657bc73b04901cf71a5b19ad125da93a54"),
    ("GEMINI-03", "gemini-cli", KIT1, "6b7dc4d822329ca70b3e67fac0f79ddd32ed176a"),
    ("CLINE-01", "cline", KIT1, "6d93c8af2da94b27e53cfc10982cd258fcdba8fc"),
    ("CLINE-02", "cline", KIT1, "7810a81efe6c6ddbbf39d40ae01a6120bc61c75d"),
    ("SMOL-01", "smolagents", KIT1, "48a566404fa6f1ee3e129403e0ebd9fc5ed8e5e0"),
    ("AIDER-05", "aider", KIT1, "7be08c782c91b5ba5491f40eafde131689edf9a7"),
    ("QWEN-01", "qwen-code", KIT1, "230f4af276a9a27de5f846f1f67859e048e31e3a"),
    ("VIBE-01", "mistral-vibe", KIT1, "54b9a1745730f395cdfdd8685b43266d1bb72311"),
    ("AIDERDESK-01", "aider-desk", KIT2, "cd49ed0f3180862ca209b7c0ae3613c73465f227"),
    ("GAIA-01", "gaia", KIT2, "733822e282bc80d1b3567b2bc25d4928eba74461"),
    ("GPTME-01", "gptme", KIT2, "5bfb8440c36edbef1d4bfff08bc15d83caab599f"),
    ("LETTA-01", "letta", KIT2, "f0364bc08bce3cb2ad7bf1508654d8e0dfb59703"),
    ("PRAGENT-01", "pr-agent", KIT2, "bea693bc8448eb3ce58509e4166ba080cdc9744e"),
    ("ZED-01", "zed", KIT2, "ab017129d8646b09c29f1fa9ef3d07b318f68005"),
    ("GEMINI-15728", "gemini-cli", KIT1, "764b195977f453bd8b625a3223a64b5d4f2e50f2"),
    ("GEMINI-16394", "gemini-cli", KIT1, "16b35910e2b919b249199fdefc4adff629b12705"),
    ("GEMINI-16232", "gemini-cli", KIT1, "8bc3cfe29a6339c81eb5d777ec489def6a2e695c"),
]


def run(cmd, cwd=None, timeout=3600):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_PAGER"] = "cat"
    for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(k, None)
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_artifacts():
    rows = []
    with (ROOT / "ARTIFACT_MANIFEST.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(row)
    return rows


def ensure_local_git_settings(repo: Path):
    run(["git", "-C", str(repo), "config", "core.autocrlf", "false"])
    run(["git", "-C", str(repo), "config", "core.longpaths", "true"])
    run(["git", "-C", str(repo), "config", "core.symlinks", "false"])


def have_commit(repo: Path, sha: str) -> bool:
    code, out, _ = run(["git", "-C", str(repo), "cat-file", "-t", sha])
    return code == 0 and out.strip() == "commit"


def fetch_commit(repo: Path, sha: str) -> tuple[bool, str]:
    # Try exact SHA fetch first (works on GitHub), then unshallow/full fetch.
    for cmd in (
        ["git", "-C", str(repo), "-c", "core.longpaths=true", "fetch", "--no-tags", "origin", sha],
        ["git", "-C", str(repo), "-c", "core.longpaths=true", "fetch", "--no-tags", "origin", f"{sha}:{sha}"],
    ):
        code, out, err = run(cmd, timeout=3600)
        if have_commit(repo, sha):
            return True, "fetched"
        last = (err or out)[-800:]
    return False, last if "last" in dir() else "fetch_failed"


def checkout_one(case_id, repo, kit: Path, sha):
    rec = {
        "case_id": case_id,
        "repo": repo,
        "pin": sha,
        "src": None,
        "checkout_ok": False,
        "head": None,
        "path": None,
        "error": None,
        "mods": [],
    }
    src = kit / repo
    rec["src"] = str(src)
    dest = CHECKOUTS / case_id
    rec["path"] = str(dest)
    if not src.exists():
        rec["error"] = f"missing clone {src}"
        return rec
    ensure_local_git_settings(src)
    if not have_commit(src, sha):
        rec["mods"].append("git fetch origin <pin> because pin object was absent from local clone")
        ok, msg = fetch_commit(src, sha)
        if not ok:
            rec["error"] = f"pin missing after fetch: {msg}"
            return rec
    if dest.exists():
        code, out, err = run(["git", "-C", str(dest), "rev-parse", "HEAD"])
        if code == 0 and out.startswith(sha):
            rec["checkout_ok"] = True
            rec["head"] = out
            rec["error"] = "already_present"
            ensure_local_git_settings(dest)
            return rec
        # leftover
        code, out, err = run(["git", "-C", str(src), "worktree", "remove", "--force", str(dest)])
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    rec["mods"].append("git worktree add --detach at runtime pin; core.autocrlf=false; core.longpaths=true")
    code, out, err = run(
        [
            "git",
            "-C",
            str(src),
            "-c",
            "core.longpaths=true",
            "-c",
            "core.autocrlf=false",
            "worktree",
            "add",
            "--detach",
            str(dest),
            sha,
        ],
        timeout=3600,
    )
    if code != 0:
        rec["error"] = (err or out)[-2000:]
        return rec
    ensure_local_git_settings(dest)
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
            if arm != "OLD":
                item["ok"] = False
                item["inject"] = "OLD_ABSENT_on_non_OLD_row"
                results.append(item)
                continue
            if not dest_file.exists():
                item["ok"] = True
                item["inject"] = "OLD_ABSENT_already_missing_unexpected_on_NEW_pin"
            else:
                backup = dest_file.read_bytes()
                dest_file.unlink()
                gone = not dest_file.exists()
                dest_file.parent.mkdir(parents=True, exist_ok=True)
                dest_file.write_bytes(backup)
                restored = dest_file.exists() and sha256_file(dest_file) == hashlib.sha256(backup).hexdigest()
                item["ok"] = gone and restored
                item["inject"] = "OLD_ABSENT_delete_restore_ok" if item["ok"] else "OLD_ABSENT_delete_restore_failed"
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
        if not dest_file.exists():
            # Can still inject by writing the file, then delete it again.
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            dest_file.write_bytes(art_path.read_bytes())
            wrote = sha256_file(dest_file) == art_hash
            dest_file.unlink()
            item["ok"] = wrote and not dest_file.exists()
            item["inject"] = "wrote_missing_then_deleted_ok" if item["ok"] else "write_missing_failed"
            item["dest_exists_at_pin"] = False
            results.append(item)
            continue
        pin_hash = sha256_file(dest_file)
        item["pin_sha256"] = pin_hash
        item["pin_matches_artifact"] = pin_hash == art_hash
        backup = dest_file.read_bytes()
        dest_file.write_bytes(art_path.read_bytes())
        new_hash = sha256_file(dest_file)
        dest_file.write_bytes(backup)
        item["overwrite_sha256_match"] = new_hash == art_hash
        item["restored"] = sha256_file(dest_file) == hashlib.sha256(backup).hexdigest()
        item["ok"] = bool(item["overwrite_sha256_match"] and item["restored"] and item["artifact_sha256_match_manifest"])
        if item["ok"]:
            item["inject"] = "already_at_pin" if item["pin_matches_artifact"] else "overwrite_restore_ok"
        else:
            item["inject"] = "overwrite_restore_failed"
        results.append(item)
    return results


def main():
    only = sys.argv[1:]
    arts = load_artifacts()
    CHECKOUTS.mkdir(parents=True, exist_ok=True)
    all_recs = []
    for case_id, repo, kit, sha in CASES:
        if only and case_id not in only:
            continue
        print(f"CHECKOUT {case_id} {repo} {sha[:12]}", flush=True)
        rec = checkout_one(case_id, repo, kit, sha)
        if rec["checkout_ok"]:
            rec["inject"] = inject_case(case_id, Path(rec["path"]), arts)
            rec["inject_ok"] = all(x.get("ok", False) for x in rec["inject"]) if rec["inject"] else False
        else:
            rec["inject"] = []
            rec["inject_ok"] = False
        print(
            f"  ok={rec['checkout_ok']} inject_ok={rec.get('inject_ok')} err={str(rec.get('error'))[:220]}",
            flush=True,
        )
        all_recs = [r for r in all_recs if r.get("case_id") != case_id]
        all_recs.append(rec)
        LOG.write_text(json.dumps(all_recs, indent=2), encoding="utf-8")
    print("WROTE", LOG)


if __name__ == "__main__":
    main()
