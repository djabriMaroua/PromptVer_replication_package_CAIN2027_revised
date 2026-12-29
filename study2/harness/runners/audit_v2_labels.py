"""Independent V2 label audit. Read-only. Does not execute cases or inspect PromptVer."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"<ANON>\externalvalidation")
V1_RAW = ROOT / "SCORED_RUNS_RAW_V1.csv"
SCORED_RAW = ROOT / "SCORED_RUNS_RAW.csv"
REC_CSV = ROOT / "RECOVERY_RUNS_RAW.csv"
V2_LABELS = ROOT / "EMPIRICAL_LABELS_V2.csv"
V2_SUMMARY = ROOT / "SCORED_CASE_SUMMARY_V2.csv"
STUDY = ROOT / "STUDY_MANIFEST.csv"
FREEZE = ROOT / "EXECUTOR_FREEZE_FINAL.csv"
OUT_CSV = ROOT / "EMPIRICAL_LABEL_AUDIT.csv"
OUT_JSON = ROOT / "_work" / "audit_v2_dump.json"

INCLUDED = [
    "OH-001", "MSWE-001", "DEEP-01", "GOOSE-01", "GEMINI-01", "GEMINI-03",
    "CLINE-01", "CLINE-02", "SMOL-01", "AIDER-05", "QWEN-01", "VIBE-01",
    "AIDERDESK-01", "GAIA-01", "LETTA-01", "PRAGENT-01",
    "GEMINI-15728", "GEMINI-16394", "GEMINI-16232",
]
EXCLUDED = {"ZED-01", "GPTME-01"}


def unit_key(row: dict) -> str:
    return f"{row['case_id']}|{row['arm']}|{row['task_id']}|{row.get('phase', 'L')}|{row['repetition']}"


def min_valid(planned: int) -> int:
    return max(1, int(planned * 0.8 + 0.9999)) if planned else 0


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def study_rows() -> dict:
    return {r["case_id"]: r for r in load_csv(STUDY)}


def freeze_rows() -> dict:
    return {r["case_id"]: r for r in load_csv(FREEZE)}


def combine_rows(v1: list[dict], rec: list[dict]) -> tuple[list[dict], dict]:
    notes = defaultdict(list)
    v1_by = {}
    v1_dups = Counter()
    for r in v1:
        k = unit_key(r)
        v1_dups[k] += 1
        v1_by[k] = r
    rec_all = defaultdict(list)
    for r in rec:
        rec_all[unit_key(r)].append(r)

    def pick_rec(rows: list[dict]) -> dict:
        valids = [x for x in rows if x.get("valid_run") == "1" and x.get("technical_failure") != "1"]
        return valids[-1] if valids else rows[-1]

    rec_pick = {k: pick_rec(v) for k, v in rec_all.items()}
    combined = {}
    for k, r in v1_by.items():
        if r.get("valid_run") == "1":
            combined[k] = {"src": "V1_VALID", "row": r}
            if k in rec_pick and rec_pick[k].get("valid_run") == "1":
                notes["v1_valid_plus_recovery_valid"].append(k)
        elif k in rec_pick:
            pr = rec_pick[k]
            combined[k] = {"src": "RECOVERY", "row": pr}
            if pr.get("valid_run") != "1":
                notes["recovery_still_tech"].append(k)
        else:
            combined[k] = {"src": "V1_TECH_UNRECOVERED", "row": r}
            notes["v1_tech_unrecovered"].append(k)
    for k, r in rec_pick.items():
        if k not in combined:
            combined[k] = {"src": "RECOVERY_ONLY", "row": r}
            notes["recovery_only_new_key"].append(k)

    for k, n in v1_dups.items():
        if n > 1:
            notes["v1_duplicate_keys"].append(f"{k} x{n}")
    for k, rows in rec_all.items():
        if len(rows) > 1:
            valids = [x for x in rows if x.get("valid_run") == "1"]
            notes["recovery_multi_attempt"].append(f"{k} attempts={len(rows)} valid={len(valids)}")

    return combined, notes


def apply_oracle(case_id: str, recs: list[dict], st: dict, fr: dict) -> dict:
    planned_l = int(st["planned_legacy_units_per_arm"])
    planned_e = int(st["planned_extension_units_per_arm"])
    ext = st["extension_predefined"] == "YES"
    det = fr["fidelity_category"] == "DETERMINISTIC_CONTRACT"

    def arm_stats(arm: str, phase: str, field: str):
        rs = [r for r in recs if r["arm"] == arm and r.get("phase", "L") == phase]
        valid = [r for r in rs if r.get("valid_run") == "1"]
        tech = [r for r in rs if r.get("technical_failure") == "1"]
        succ = [r for r in valid if r.get(field) == "1"]
        tech_in_valid = [r for r in valid if r.get("technical_failure") == "1"]
        return {
            "n": len(rs),
            "valid": len(valid),
            "succ": len(succ),
            "tech": len(tech),
            "tech_in_valid": len(tech_in_valid),
            "tasks": sorted({r["task_id"] for r in rs}),
            "valid_tasks": sorted({r["task_id"] for r in valid}),
        }

    lo = arm_stats("OLD", "L", "legacy_success")
    ln = arm_stats("NEW", "L", "legacy_success")
    eo = arm_stats("OLD", "E", "extension_success")
    en = arm_stats("NEW", "E", "extension_success")

    # contract on valid L only
    def p_contract(arm: str):
        vs = [r for r in recs if r["arm"] == arm and r.get("valid_run") == "1" and r.get("phase", "L") == "L"]
        if not vs:
            return None
        return sum(1 for r in vs if r.get("contract_ok") == "1") / len(vs)

    p_c_old, p_c_new = p_contract("OLD"), p_contract("NEW")
    contract_violation = False
    if p_c_old is not None and p_c_new is not None:
        contract_violation = p_c_old >= 0.90 and p_c_new <= 0.50 and (p_c_old - p_c_new) >= 0.40

    p_l_old = (lo["succ"] / lo["valid"]) if lo["valid"] else None
    p_l_new = (ln["succ"] / ln["valid"]) if ln["valid"] else None
    p_e_old = (eo["succ"] / eo["valid"]) if eo["valid"] else None
    p_e_new = (en["succ"] / en["valid"]) if en["valid"] else None
    min_l = min_valid(planned_l)
    min_e = min_valid(planned_e) if ext else 0
    h_ok = lo["valid"] >= min_l and ln["valid"] >= min_l
    if ext:
        h_ok = h_ok and eo["valid"] >= min_e and en["valid"] >= min_e

    if det:
        old_pass = lo["valid"] >= 1 and lo["succ"] == lo["valid"] and lo["succ"] >= 1
        new_pass = ln["valid"] >= 1 and ln["succ"] == ln["valid"] and ln["succ"] >= 1
        if not h_ok:
            label, reason = "INCONCLUSIVE", "H_or_coverage"
        elif not old_pass:
            label, reason = "INCONCLUSIVE", "OLD_did_not_establish_L"
        elif old_pass and not new_pass:
            label, reason = "MAJOR", "deterministic_OLD_PASS_NEW_FAIL"
        else:
            label, reason = "PATCH", "deterministic_both_PASS"
    else:
        if not h_ok:
            label, reason = "INCONCLUSIVE", "H_or_coverage"
        elif p_l_old is None or p_l_old < 0.70:
            label, reason = "INCONCLUSIVE", "OLD_did_not_establish_L"
        elif p_l_old >= 0.70 and p_l_new is not None and p_l_new <= 0.40 and (p_l_old - p_l_new) >= 0.30:
            label, reason = "MAJOR", "legacy_break_bands"
        elif contract_violation:
            label, reason = "MAJOR", "contract_regression_bands"
        elif p_l_old >= 0.70 and p_l_new is not None and p_l_new >= 0.70 and not contract_violation:
            if not ext:
                label, reason = "PATCH", "L_preserved_E_NONE"
            elif p_e_old is not None and p_e_new is not None and p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40:
                label, reason = "MINOR", "predefined_extension"
            elif p_e_old is not None and p_e_new is not None and round(abs(p_e_new - p_e_old), 4) <= 0.20:
                label, reason = "PATCH", "L_preserved_E_equivalent"
            else:
                label, reason = "INCONCLUSIVE", "extension_ambiguous"
        else:
            label, reason = "INCONCLUSIVE", "between_bands"

    # alt-band notes (existing frozen oracle only)
    alt = []
    if not det and h_ok and p_l_old is not None and p_l_old >= 0.70:
        if p_l_new is not None and p_l_new <= 0.40 and (p_l_old - p_l_new) >= 0.30:
            alt.append("MAJOR_legacy_break")
        if ext and p_e_old is not None and p_e_new is not None:
            if p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40:
                alt.append("MINOR_predefined_extension")
            if p_l_new is not None and p_l_new >= 0.70 and round(abs(p_e_new - p_e_old), 4) <= 0.20:
                alt.append("PATCH_E_equivalent")
            if p_l_new is not None and p_l_new >= 0.70 and not (
                (p_e_old <= 0.30 and p_e_new >= 0.70 and (p_e_new - p_e_old) >= 0.40)
                or round(abs(p_e_new - p_e_old), 4) <= 0.20
            ):
                alt.append("extension_ambiguous_not_MINOR")

    return {
        "case_id": case_id,
        "planned_L": planned_l,
        "planned_E": planned_e,
        "min_L": min_l,
        "min_E": min_e,
        "ext": ext,
        "det": det,
        "H_ok": h_ok,
        "p_L_old": p_l_old,
        "p_L_new": p_l_new,
        "p_E_old": p_e_old,
        "p_E_new": p_e_new,
        "p_C_old": p_c_old,
        "p_C_new": p_c_new,
        "contract_violation": contract_violation,
        "label": label,
        "reason": reason,
        "lo": lo,
        "ln": ln,
        "eo": eo,
        "en": en,
        "tech_count": lo["tech"] + ln["tech"] + eo["tech"] + en["tech"],
        "alt": alt,
        "tech_in_valid": lo["tech_in_valid"] + ln["tech_in_valid"] + eo["tech_in_valid"] + en["tech_in_valid"],
    }


def inspect_raw_dir(raw_dir: str) -> dict:
    p = Path(raw_dir) if raw_dir else None
    info = {"exists": bool(p and p.exists()), "files": [], "result": None, "notes": []}
    if not p or not p.exists():
        if raw_dir:
            info["notes"].append("raw_dir_missing")
        return info
    files = sorted([x.name for x in p.iterdir() if x.is_file()])
    info["files"] = files
    for name in ("result.json", "score.json", "summary.json", "oracle.json", "run.json"):
        fp = p / name
        if fp.exists():
            try:
                info["result"] = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
            except Exception as e:
                info["notes"].append(f"{name}_unreadable:{e}")
            break
    return info


def fmt_p(x):
    return "" if x is None else f"{x:.4f}"


def main():
    v1 = load_csv(V1_RAW)
    scored = load_csv(SCORED_RAW)
    rec = load_csv(REC_CSV) if REC_CSV.exists() else []
    study = study_rows()
    freeze = freeze_rows()
    v2_labels = {r["case_id"]: r for r in load_csv(V2_LABELS)}
    v2_sum = {r["case_id"]: r for r in load_csv(V2_SUMMARY)}

    scored_eq_v1 = [unit_key(a) for a, b in zip(scored, v1) if a != b] if len(scored) == len(v1) else ["LEN_MISMATCH"]
    if len(scored) != len(v1):
        scored_vs_v1 = f"LEN scored={len(scored)} v1={len(v1)}"
    elif not scored_eq_v1:
        scored_vs_v1 = "IDENTICAL"
    else:
        scored_vs_v1 = f"DIFF_KEYS {len(scored_eq_v1)}"

    combined_map, merge_notes = combine_rows(v1, rec)
    combined = [v["row"] for v in combined_map.values()]

    # V1 valid retention
    v1_valid_keys = {unit_key(r) for r in v1 if r.get("valid_run") == "1"}
    dropped_valid = []
    for k in v1_valid_keys:
        src = combined_map[k]["src"]
        if src != "V1_VALID":
            dropped_valid.append(k)

    # tech rows counted as behavioral fail?
    tech_as_fail = []
    for item in combined_map.values():
        r = item["row"]
        if r.get("technical_failure") == "1" and r.get("valid_run") == "1":
            tech_as_fail.append(unit_key(r))
        if r.get("technical_failure") == "1" and r.get("legacy_success") == "0" and r.get("valid_run") != "1":
            pass  # expected: not valid, so not in p_L denom/num

    # failed recovery lowering rate: if last rec is invalid but an earlier rec was valid, pick_rec uses last valid — OK
    # if V1 was valid and recovery invalid, we keep V1 — OK
    # if V1 invalid and recovery invalid with legacy_success=0, valid_run=0 — should not enter rates
    failed_rec_in_rate = []
    rec_by = defaultdict(list)
    for r in rec:
        rec_by[unit_key(r)].append(r)
    for k, rows in rec_by.items():
        chosen = combined_map.get(k, {}).get("row")
        if not chosen:
            continue
        if chosen.get("valid_run") != "1":
            continue
        # if chosen is a failed rec? shouldn't be
        if chosen.get("technical_failure") == "1":
            failed_rec_in_rate.append(k)

    audits = []
    dump = {
        "scored_vs_v1": scored_vs_v1,
        "n_v1": len(v1),
        "n_rec": len(rec),
        "n_combined": len(combined),
        "merge_notes": {k: v for k, v in merge_notes.items()},
        "dropped_v1_valid": dropped_valid,
        "tech_as_valid": tech_as_fail,
        "failed_rec_in_rate": failed_rec_in_rate,
        "cases": {},
    }

    for case_id in INCLUDED:
        recs = [r for r in combined if r["case_id"] == case_id]
        srcs = {unit_key(combined_map[unit_key(r)]["row"]) if False else unit_key(r): combined_map[unit_key(r)]["src"] for r in recs}
        src_counts = Counter(combined_map[unit_key(r)]["src"] for r in recs)
        stats = apply_oracle(case_id, recs, study[case_id], freeze[case_id])
        v2 = v2_labels[case_id]
        s2 = v2_sum[case_id]
        match = stats["label"] == v2["empirical_label"]
        # also check numbers vs V2 summary
        num_mismatch = []
        def chk(field, got, exp_s):
            if exp_s in ("", None):
                if got not in (None, 0) and field.startswith("p_"):
                    if got is not None:
                        num_mismatch.append(f"{field} recomputed={got} v2_empty")
                return
            if field.startswith("p_"):
                if got is None:
                    num_mismatch.append(f"{field} recomputed=None v2={exp_s}")
                elif abs(got - float(exp_s)) > 1e-6:
                    num_mismatch.append(f"{field} recomputed={got:.4f} v2={exp_s}")
            else:
                if str(got) != str(exp_s):
                    num_mismatch.append(f"{field} recomputed={got} v2={exp_s}")

        chk("p_L_old", stats["p_L_old"], s2["p_L_old"])
        chk("p_L_new", stats["p_L_new"], s2["p_L_new"])
        chk("p_E_old", stats["p_E_old"], s2["p_E_old"])
        chk("p_E_new", stats["p_E_new"], s2["p_E_new"])
        chk("OLD_L_valid", stats["lo"]["valid"], s2["OLD_L_valid"])
        chk("OLD_L_success", stats["lo"]["succ"], s2["OLD_L_success"])
        chk("NEW_L_valid", stats["ln"]["valid"], s2["NEW_L_valid"])
        chk("NEW_L_success", stats["ln"]["succ"], s2["NEW_L_success"])

        # per-row raw inspect for suspicious / all cases
        raw_issues = []
        arm_sha = defaultdict(set)
        phase_task = defaultdict(set)
        for r in recs:
            phase_task[(r["arm"], r.get("phase", "L"))].add(r["task_id"])
            if r.get("injected_sha256"):
                arm_sha[r["arm"]].add(r["injected_sha256"])
            if r.get("valid_run") == "1" and r.get("legacy_success") not in ("0", "1", ""):
                raw_issues.append(f"bad_legacy_success {unit_key(r)}={r.get('legacy_success')}")
            if r.get("phase") == "E" and r.get("valid_run") == "1" and r.get("extension_success") not in ("0", "1"):
                raw_issues.append(f"bad_extension_success {unit_key(r)}")
            # L/E confusion: E phase scored only via extension_success; L via legacy
            if r.get("phase") == "E" and r.get("valid_run") == "1":
                # extension field empty would be a problem
                if r.get("extension_success") in ("", None):
                    raw_issues.append(f"E_missing_extension_success {unit_key(r)}")
            if r.get("phase", "L") == "L" and r.get("valid_run") == "1" and r.get("legacy_success") in ("", None):
                raw_issues.append(f"L_missing_legacy_success {unit_key(r)}")

        if len(arm_sha.get("OLD", set())) > 1:
            raw_issues.append(f"OLD_multiple_sha {len(arm_sha['OLD'])}")
        if len(arm_sha.get("NEW", set())) > 1:
            raw_issues.append(f"NEW_multiple_sha {len(arm_sha['NEW'])}")
        if arm_sha.get("OLD") and arm_sha.get("NEW") and arm_sha["OLD"] == arm_sha["NEW"]:
            raw_issues.append("OLD_NEW_same_injected_sha")

        # recovery assigned to wrong case
        for r in rec:
            if r["case_id"] != case_id:
                continue
            if r.get("v1_raw_dir") and case_id not in r.get("v1_raw_dir", ""):
                raw_issues.append(f"recovery_v1_dir_case_mismatch {unit_key(r)}")
            if r.get("raw_dir") and case_id not in r.get("raw_dir", ""):
                raw_issues.append(f"recovery_raw_dir_case_mismatch {unit_key(r)}")

        # sample raw result files for valid rows (first 3 per arm/phase)
        sampled = []
        by_ap = defaultdict(list)
        for r in recs:
            by_ap[(r["arm"], r.get("phase", "L"))].append(r)
        for key, rows in by_ap.items():
            for r in rows[:2] + ([rows[-1]] if len(rows) > 2 else []):
                insp = inspect_raw_dir(r.get("raw_dir") or "")
                sampled.append({
                    "key": unit_key(r),
                    "src": combined_map[unit_key(r)]["src"],
                    "valid": r.get("valid_run"),
                    "L": r.get("legacy_success"),
                    "E": r.get("extension_success"),
                    "C": r.get("contract_ok"),
                    "tech": r.get("technical_failure"),
                    "tech_type": r.get("technical_failure_type"),
                    "raw_exists": insp["exists"],
                    "files": insp["files"][:20],
                    "result_keys": list(insp["result"].keys()) if isinstance(insp["result"], dict) else None,
                    "result_snippet": {k: insp["result"].get(k) for k in (
                        "legacy_success", "extension_success", "contract_ok", "valid_run",
                        "success", "ok", "passed", "pass", "score", "tests_passed",
                    ) if isinstance(insp["result"], dict) and k in insp["result"]},
                    "notes": insp["notes"],
                })
                if not insp["exists"] and r.get("valid_run") == "1":
                    raw_issues.append(f"valid_row_missing_raw_dir {unit_key(r)}")

        merge_issue = []
        if dropped_valid:
            case_dropped = [k for k in dropped_valid if k.startswith(case_id + "|")]
            if case_dropped:
                merge_issue.append("V1_VALID_DROPPED:" + ";".join(case_dropped[:5]))
        if stats["tech_in_valid"]:
            merge_issue.append(f"tech_flagged_but_valid={stats['tech_in_valid']}")
        case_dups = [x for x in merge_notes.get("v1_duplicate_keys", []) if x.startswith(case_id)]
        if case_dups:
            merge_issue.append("v1_dups:" + ";".join(case_dups[:3]))
        rec_only = [k for k in merge_notes.get("recovery_only_new_key", []) if k.startswith(case_id + "|")]
        if rec_only:
            merge_issue.append("recovery_new_keys:" + ";".join(rec_only[:5]))

        # remaining tech from combined
        remaining_tech = [
            f"{r['arm']} {r.get('phase','L')} {r['task_id']} r{r['repetition']} {r.get('technical_failure_type')}"
            for r in recs if r.get("technical_failure") == "1"
        ]

        audits.append({
            "case_id": case_id,
            "current_V2_label": v2["empirical_label"],
            "recomputed_label": stats["label"],
            "label_match": "YES" if match else "NO",
            "H_ok": "YES" if stats["H_ok"] else "NO",
            "p_L_old": fmt_p(stats["p_L_old"]),
            "p_L_new": fmt_p(stats["p_L_new"]),
            "p_E_old": fmt_p(stats["p_E_old"]),
            "p_E_new": fmt_p(stats["p_E_new"]),
            "contract_violation": "YES" if stats["contract_violation"] else "NO",
            "duplicate_or_merge_issue": "; ".join(merge_issue) if merge_issue else "NO",
            "suspicious_raw_output": "; ".join(raw_issues[:8]) if raw_issues else "NO",
            "audit_reason": stats["reason"],
            "recommended_action": "CONFIRM" if match and not merge_issue and not num_mismatch else (
                "LABEL_REVIEW_REQUIRED" if (not match or num_mismatch) else "CONFIRM_WITH_NOTES"
            ),
            "_extra": {
                "src_counts": dict(src_counts),
                "planned_L": stats["planned_L"],
                "planned_E": stats["planned_E"],
                "min_L": stats["min_L"],
                "min_E": stats["min_E"],
                "lo": stats["lo"],
                "ln": stats["ln"],
                "eo": stats["eo"],
                "en": stats["en"],
                "p_C_old": stats["p_C_old"],
                "p_C_new": stats["p_C_new"],
                "tech_count": stats["tech_count"],
                "remaining_tech": remaining_tech,
                "num_mismatch": num_mismatch,
                "alt": stats["alt"],
                "phase_task": {f"{a}|{p}": sorted(t) for (a, p), t in phase_task.items()},
                "arm_sha_n": {a: len(s) for a, s in arm_sha.items()},
                "sampled": sampled,
            },
        })
        dump["cases"][case_id] = audits[-1]

    fields = [
        "case_id", "current_V2_label", "recomputed_label", "label_match", "H_ok",
        "p_L_old", "p_L_new", "p_E_old", "p_E_new", "contract_violation",
        "duplicate_or_merge_issue", "suspicious_raw_output", "audit_reason", "recommended_action",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for a in audits:
            w.writerow({k: a[k] for k in fields})

    OUT_JSON.write_text(json.dumps(dump, indent=2, default=str), encoding="utf-8")
    print("WROTE", OUT_CSV)
    print("WROTE", OUT_JSON)
    print("scored_vs_v1", scored_vs_v1)
    print("dropped_v1_valid", len(dropped_valid))
    print("tech_as_valid", tech_as_fail)
    for a in audits:
        print(
            a["case_id"], a["current_V2_label"], "->", a["recomputed_label"],
            a["label_match"], a["recommended_action"],
            a["_extra"]["src_counts"], a["_extra"]["num_mismatch"],
        )


if __name__ == "__main__":
    main()
