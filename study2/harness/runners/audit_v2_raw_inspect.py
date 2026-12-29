"""Read-only raw-output and V1-duplicate inspection for label audit."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"<ANON>\externalvalidation")
V1_RAW = ROOT / "SCORED_RUNS_RAW_V1.csv"
REC_CSV = ROOT / "RECOVERY_RUNS_RAW.csv"


def unit_key(r):
    return f"{r['case_id']}|{r['arm']}|{r['task_id']}|{r.get('phase','L')}|{r['repetition']}"


def load(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    v1 = load(V1_RAW)
    rec = load(REC_CSV)
    by = defaultdict(list)
    for r in v1:
        by[unit_key(r)].append(r)

    print("=== V1 DUPLICATE KEY ANALYSIS ===")
    label_sensitive = []
    for k, rows in sorted(by.items()):
        if len(rows) < 2:
            continue
        flags = [(r.get("valid_run"), r.get("legacy_success"), r.get("extension_success"),
                  r.get("technical_failure"), r.get("technical_failure_type"), r.get("raw_dir")) for r in rows]
        lasts = flags[-1]
        firsts = flags[0]
        any_valid = [f for f in flags if f[0] == "1"]
        last_valid = lasts[0] == "1"
        first_valid_exists = bool(any_valid)
        # last-wins used by V1 load
        if first_valid_exists and not last_valid:
            label_sensitive.append((k, flags))
        # last-wins valid but earlier different success
        if last_valid and any_valid:
            succ = {f[1] for f in any_valid}
            if len(succ) > 1:
                label_sensitive.append((k, flags))

    print("keys_with_dups", sum(1 for k, v in by.items() if len(v) > 1))
    print("keys_where_last_invalid_but_earlier_valid", len(label_sensitive))
    for k, flags in label_sensitive:
        print("LAST_INVALID_EARLIER_VALID", k)
        for i, f in enumerate(flags, 1):
            print(" ", i, "valid", f[0], "L", f[1], "E", f[2], "tech", f[3], f[4], "dir", f[5])

    # compare first-valid vs last-wins for DEEP and GEMINI-01 rates
    print("\n=== FIRST-VALID vs LAST-WINS (DEEP-01, GEMINI-01) ===")
    for case in ("DEEP-01", "GEMINI-01"):
        case_keys = [k for k in by if k.startswith(case + "|")]
        last_wins = {}
        first_valid = {}
        for k in case_keys:
            rows = by[k]
            last_wins[k] = rows[-1]
            valids = [r for r in rows if r.get("valid_run") == "1"]
            first_valid[k] = valids[0] if valids else rows[-1]
        for name, picked in (("last_wins", last_wins), ("first_valid", first_valid)):
            for arm in ("OLD", "NEW"):
                rs = [r for r in picked.values() if r["arm"] == arm and r.get("phase", "L") == "L"]
                v = [r for r in rs if r.get("valid_run") == "1"]
                s = [r for r in v if r.get("legacy_success") == "1"]
                t = [r for r in rs if r.get("technical_failure") == "1"]
                print(f"{case} {name} {arm} valid={len(v)} succ={len(s)} tech={len(t)}")

    # recovery vs last-wins for those earlier-valid keys
    rec_by = defaultdict(list)
    for r in rec:
        rec_by[unit_key(r)].append(r)
    print("\n=== RECOVERY FOR LAST-INVALID-EARLIER-VALID KEYS ===")
    for k, flags in label_sensitive:
        recs = rec_by.get(k, [])
        print(k, "n_rec", len(recs))
        for r in recs:
            print("  att", r.get("recovery_attempt"), "valid", r.get("valid_run"),
                  "L", r.get("legacy_success"), "tech", r.get("technical_failure"),
                  r.get("technical_failure_type"), r.get("raw_dir"))

    # per-case task/phase/arm inversion checks
    print("\n=== TASK/PHASE/ARM MAP ===")
    combined_cases = defaultdict(list)
    # last-wins v1
    v1_last = {}
    for r in v1:
        v1_last[unit_key(r)] = r
    rec_pick = {}
    for r in rec:
        rec_pick.setdefault(unit_key(r), []).append(r)

    def pick_rec(rows):
        valids = [x for x in rows if x.get("valid_run") == "1" and x.get("technical_failure") != "1"]
        return valids[-1] if valids else rows[-1]

    for k, r in v1_last.items():
        if r.get("valid_run") == "1":
            combined_cases[r["case_id"]].append(("V1", r))
        elif k in rec_pick:
            combined_cases[r["case_id"]].append(("REC", pick_rec(rec_pick[k])))
        else:
            combined_cases[r["case_id"]].append(("V1T", r))

    for case in [
        "OH-001", "MSWE-001", "DEEP-01", "GOOSE-01", "GEMINI-01", "GEMINI-03",
        "CLINE-01", "CLINE-02", "SMOL-01", "AIDER-05", "QWEN-01", "VIBE-01",
        "AIDERDESK-01", "GAIA-01", "LETTA-01", "PRAGENT-01",
        "GEMINI-15728", "GEMINI-16394", "GEMINI-16232",
    ]:
        rows = [r for _, r in combined_cases[case]]
        print(f"\n{case} n={len(rows)}")
        for arm in ("OLD", "NEW"):
            for phase in ("L", "E"):
                rs = [r for r in rows if r["arm"] == arm and r.get("phase", "L") == phase]
                if not rs:
                    continue
                tasks = sorted({r["task_id"] for r in rs})
                v = sum(1 for r in rs if r.get("valid_run") == "1")
                sl = sum(1 for r in rs if r.get("valid_run") == "1" and r.get("legacy_success") == "1")
                se = sum(1 for r in rs if r.get("valid_run") == "1" and r.get("extension_success") == "1")
                sc = sum(1 for r in rs if r.get("valid_run") == "1" and r.get("contract_ok") == "1")
                print(f"  {arm} {phase} n={len(rs)} valid={v} Lsucc={sl} Esucc={se} Cok={sc} tasks={tasks}")

    # inspect result.json for listed cases
    print("\n=== RAW RESULT.JSON SPOT CHECK ===")
    inspect_cases = [
        "GEMINI-15728", "GEMINI-16232", "GEMINI-16394", "OH-001", "GEMINI-03",
        "GOOSE-01", "DEEP-01", "CLINE-01", "CLINE-02", "AIDER-05", "GAIA-01",
        "MSWE-001", "SMOL-01", "GEMINI-01", "LETTA-01", "AIDERDESK-01",
        "QWEN-01", "VIBE-01", "PRAGENT-01",
    ]
    for case in inspect_cases:
        rows = [r for _, r in combined_cases[case]]
        # pick: one OLD L success, one NEW L success, one fail if any, one E each if any
        picks = []
        for pred in (
            lambda r: r["arm"] == "OLD" and r.get("phase", "L") == "L" and r.get("valid_run") == "1" and r.get("legacy_success") == "1",
            lambda r: r["arm"] == "NEW" and r.get("phase", "L") == "L" and r.get("valid_run") == "1" and r.get("legacy_success") == "1",
            lambda r: r.get("valid_run") == "1" and r.get("legacy_success") == "0",
            lambda r: r.get("phase") == "E" and r["arm"] == "OLD" and r.get("valid_run") == "1",
            lambda r: r.get("phase") == "E" and r["arm"] == "NEW" and r.get("valid_run") == "1",
            lambda r: r.get("technical_failure") == "1",
        ):
            for r in rows:
                if pred(r) and r not in picks:
                    picks.append(r)
                    break
        print(f"\n## {case}")
        for r in picks:
            rd = Path(r.get("raw_dir") or "")
            print(f"  {unit_key(r)} src_dir_exists={rd.exists()} valid={r.get('valid_run')} L={r.get('legacy_success')} E={r.get('extension_success')} C={r.get('contract_ok')} tech={r.get('technical_failure')}/{r.get('technical_failure_type')}")
            if not rd.exists():
                print("    MISSING_RAW")
                continue
            files = sorted(p.name for p in rd.iterdir() if p.is_file())
            print("    files", files)
            for name in ("result.json", "score.json", "summary.json", "stdout.txt", "stderr.txt"):
                fp = rd / name
                if not fp.exists():
                    continue
                text = fp.read_text(encoding="utf-8", errors="replace")
                if name.endswith(".json"):
                    try:
                        obj = json.loads(text)
                    except Exception as e:
                        print("   ", name, "JSON_ERR", e)
                        continue
                    keep = {}
                    if isinstance(obj, dict):
                        for key in (
                            "legacy_success", "extension_success", "contract_ok", "valid_run",
                            "success", "ok", "passed", "pass", "score", "exit_status",
                            "technical_failure", "technical_failure_type", "errors",
                            "tests_passed", "n_pass", "n_fail", "reason", "task_id",
                            "phase", "arm", "oracle", "stdout_tail",
                        ):
                            if key in obj:
                                val = obj[key]
                                if isinstance(val, str) and len(val) > 240:
                                    val = val[:240] + "..."
                                keep[key] = val
                        # nested common
                        for nest in ("oracle", "score", "metrics"):
                            if nest in obj and isinstance(obj[nest], dict):
                                keep[nest] = {kk: obj[nest][kk] for kk in list(obj[nest])[:12]}
                    print("   ", name, keep or {"_keys": list(obj)[:20] if isinstance(obj, dict) else type(obj).__name__})
                else:
                    tail = text[-400:].replace("\n", " | ")
                    print("   ", name, "len", len(text), "tail:", tail[:300])


if __name__ == "__main__":
    main()
