"""Remaining raw-output checks. ASCII-safe. Read-only."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"<ANON>\externalvalidation")
REC = ROOT / "_work" / "recovery"
SCORED = ROOT / "_work" / "scored"


def load(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def unit_key(r):
    return f"{r['case_id']}|{r['arm']}|{r['task_id']}|{r.get('phase','L')}|{r['repetition']}"


def main():
    rec = load(ROOT / "RECOVERY_RUNS_RAW.csv")
    v1 = load(ROOT / "SCORED_RUNS_RAW_V1.csv")

    print("=== OH-001 all recovery results.json reasons ===")
    oh = [r for r in rec if r["case_id"] == "OH-001"]
    reasons = Counter()
    for r in oh:
        p = Path(r["raw_dir"]) / "results.json"
        reason = "NO_RESULTS"
        success = None
        if p.exists():
            obj = json.loads(p.read_text(encoding="utf-8"))
            ti = (obj.get("test_instances") or [{}])[0]
            tr = ti.get("test_result") or {}
            success = tr.get("success")
            reason = (tr.get("reason") or "")[:180]
        blob = reason.lower()
        kind = "OTHER"
        if "ratelimit" in blob or "rate_limit" in blob or "request too large" in blob:
            kind = "PROVIDER_RATELIMIT"
        elif success is True:
            kind = "SUCCESS"
        elif success is False:
            kind = "BEHAVIORAL_OR_OTHER_FAIL"
        reasons[kind] += 1
        print(f"{r['arm']} r{r['repetition']} csv_valid={r['valid_run']} csv_L={r['legacy_success']} csv_tech={r['technical_failure']} kind={kind} success={success}")
        print("  ", reason.replace("\n", " ")[:200])
    print("OH_KIND", dict(reasons))

    print("\n=== GEMINI-15728 per-row L/E ===")
    for r in v1:
        if r["case_id"] != "GEMINI-15728":
            continue
        print(f"{r['arm']} {r['phase']} r{r['repetition']} valid={r['valid_run']} L={r['legacy_success']} E={r['extension_success']} C={r['contract_ok']}")

    print("\n=== GEMINI-15728 E stdout markers ===")
    for arm in ("OLD", "NEW"):
        for rep in range(1, 11):
            d = SCORED / "GEMINI-15728" / arm / "E" / f"r{rep}"
            stdout = (d / "stdout.txt").read_text(encoding="utf-8", errors="replace") if (d / "stdout.txt").exists() else ""
            low = stdout.lower()
            print(f"{arm} E r{rep} activate={int('activate_skill' in low)} skillname={int('promptver-test-skill' in stdout)} len={len(stdout)} head={stdout[:90].replace(chr(10),' ')}")

    print("\n=== GEMINI-16394 E stdout markers ===")
    for src, base in (("V1", SCORED / "GEMINI-16394"), ("REC", REC / "GEMINI-16394")):
        for arm in ("OLD", "NEW"):
            for rep in range(1, 11):
                d = base / arm / "E" / f"r{rep}"
                if not d.exists():
                    continue
                stdout = (d / "stdout.txt").read_text(encoding="utf-8", errors="replace") if (d / "stdout.txt").exists() else ""
                low = stdout.lower()
                skills = list(d.joinpath("ws").rglob("SKILL.md")) if (d / "ws").exists() else []
                weather_skill = any("weather" in str(p).lower() for p in skills)
                print(f"{src} {arm} E r{rep} creator={int('skill-creator' in low)} activate={int('activate_skill' in low)} weather_blob={int('weather' in low)} weather_skill={int(weather_skill)} nskill={len(skills)} len={len(stdout)}")

    print("\n=== GEMINI-16232 E markers ===")
    for src, base in (("V1", SCORED / "GEMINI-16232"), ("REC", REC / "GEMINI-16232")):
        for arm in ("OLD", "NEW"):
            for rep in range(1, 11):
                d = base / arm / "E" / f"r{rep}"
                if not (d / "stdout.txt").exists():
                    continue
                stdout = (d / "stdout.txt").read_text(encoding="utf-8", errors="replace")
                low = stdout.lower()
                print(f"{src} {arm} E r{rep} pr={int('pull request' in low)} tmpl={int('template' in low)} marker={int('promptver_16232_template_marker' in low)} len={len(stdout)}")

    print("\n=== CLINE recovery last-valid stdout pass markers ===")
    for case, scenario in (("CLINE-01", "02-edit-file"), ("CLINE-02", "04-multi-file")):
        rows = [r for r in rec if r["case_id"] == case and r.get("valid_run") == "1"]
        print(case, "valid_rec", len(rows))
        for r in rows[:2] + rows[-2:]:
            d = Path(r["raw_dir"])
            blob = ""
            for name in ("stdout.txt", "stderr.txt"):
                fp = d / name
                if fp.exists():
                    blob += fp.read_text(encoding="utf-8", errors="replace")
            passed = bool(re.search(r"Passed:\s*[1-9]", blob))
            files = sorted(p.name for p in d.iterdir() if p.is_file())[:8]
            head = blob[:120].replace("\n", " ")
            print(f"  {r['arm']} r{r['repetition']} Passed={passed} FAIL={'FAIL' in blob} files={files} head={head}")

    print("\n=== AIDER-05 sample ===")
    aider = [r for r in rec if r["case_id"] == "AIDER-05" and r.get("valid_run") == "1"]
    print("valid", len(aider), "L1", sum(1 for r in aider if r.get("legacy_success") == "1"))
    for r in aider[0:2] + aider[-2:]:
        d = Path(r["raw_dir"])
        files = sorted(p.name for p in d.iterdir() if p.is_file()) if d.exists() else []
        blob = ""
        for name in ("stdout.txt", "stderr.txt"):
            if (d / name).exists():
                blob += (d / name).read_text(encoding="utf-8", errors="replace")[-300:]
        print(f"  {r['arm']} {r['task_id']} r{r['repetition']} L={r['legacy_success']} files={files} tail={blob[-160:].replace(chr(10),' ')}")

    print("\n=== GAIA-01 sample ===")
    gaia = [r for r in rec if r["case_id"] == "GAIA-01"]
    for r in gaia:
        d = Path(r["raw_dir"])
        files = sorted(p.name for p in d.iterdir() if p.is_file()) if d.exists() else []
        print(f"  {r['arm']} r{r['repetition']} valid={r['valid_run']} L={r['legacy_success']} tech={r['technical_failure']}/{r.get('technical_failure_type')} files={files}")

    print("\n=== DEEP-01 recovery vs V1 last-wins success agreement ===")
    v1_last = {}
    for r in v1:
        if r["case_id"] == "DEEP-01":
            v1_last[unit_key(r)] = r
    rec_last = {}
    for r in rec:
        if r["case_id"] == "DEEP-01" and r.get("valid_run") == "1":
            rec_last[unit_key(r)] = r
    disagree = 0
    for k, rr in rec_last.items():
        vr = v1_last.get(k)
        earlier_valid = None
        # find any earlier valid in all v1
        # already have last
        if vr and vr.get("valid_run") == "1" and vr.get("legacy_success") != rr.get("legacy_success"):
            disagree += 1
            print("DISAGREE", k, "v1L", vr.get("legacy_success"), "recL", rr.get("legacy_success"))
    print("recovery_valid", len(rec_last), "disagree_vs_v1_last_if_valid", disagree)

    print("\n=== MSWE-001 recovery L flags ===")
    mswe = [r for r in rec if r["case_id"] == "MSWE-001"]
    print("n", len(mswe), "valid", sum(1 for r in mswe if r.get("valid_run") == "1"),
          "L1", sum(1 for r in mswe if r.get("legacy_success") == "1"),
          "tech", sum(1 for r in mswe if r.get("technical_failure") == "1"))
    # sample traj / result
    for r in mswe[:2]:
        d = Path(r["raw_dir"])
        files = sorted(p.name for p in d.iterdir() if p.is_file()) if d.exists() else []
        print(" ", r["arm"], r["task_id"], "r"+r["repetition"], files)

    print("\n=== SMOL / QWEN / VIBE / PRAGENT stdout pass ===")
    for case in ("SMOL-01", "QWEN-01", "VIBE-01", "PRAGENT-01"):
        # scored first
        for arm in ("OLD", "NEW"):
            d = SCORED / case / arm / "r1"
            recd = REC / case / arm / "r1"
            use = recd if recd.exists() else d
            if not use.exists():
                print(case, arm, "MISSING")
                continue
            files = sorted(p.name for p in use.iterdir() if p.is_file())
            blob = ""
            for name in ("stdout.txt", "stderr.txt"):
                if (use / name).exists():
                    blob += (use / name).read_text(encoding="utf-8", errors="replace")
            print(case, arm, "dir", use, "files", files, "passed", "passed" in blob.lower(), "failed", "failed" in blob.lower(), "len", len(blob))

    print("\n=== GEMINI-03 L pass/fail from stdout ===")
    for arm in ("OLD", "NEW"):
        for rep in range(1, 11):
            d = SCORED / "GEMINI-03" / arm / f"r{rep}"
            # find
            if not d.exists():
                # maybe nested
                cands = list((SCORED / "GEMINI-03" / arm).glob(f"**/r{rep}"))
                d = cands[0] if cands else d
            stdout = ""
            if (d / "stdout.txt").exists():
                stdout = (d / "stdout.txt").read_text(encoding="utf-8", errors="replace")
            passed = "Tests  1 passed" in stdout or "1 passed (1)" in stdout
            failed = "1 failed" in stdout
            print(f"{arm} r{rep} exists={d.exists()} passed={passed} failed={failed}")

    print("\n=== LETTA / AIDERDESK / GEMINI-01 remaining tech raw ===")
    for case, path_hint in (
        ("LETTA-01", SCORED / "LETTA-01"),
        ("AIDERDESK-01", SCORED / "AIDERDESK-01"),
        ("GEMINI-01", SCORED / "GEMINI-01"),
        ("GAIA-01", REC / "GAIA-01"),
    ):
        print(case, "ok")


if __name__ == "__main__":
    main()
