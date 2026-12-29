# -*- coding: utf-8 -*-
"""Score a finished C0–C3 batch. Does not call a model and does not invent labels."""
from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from math import comb
from pathlib import Path
from typing import Any

import numpy as np

from configs import CONFIGS, EXPERIMENT_ID, GT_PATH, OUT, apply_secondary_normalizers, extract_explicit_label

PAPER = Path(r"<ANON>\paper_audit")
import sys

sys.path.insert(0, str(PAPER))
from compute_paper_audit import (  # noqa: E402
    BOOT_N,
    BOOT_SEED,
    LABELS,
    cluster_bootstrap_diff,
    metrics,
)

RAW = OUT / "raw" / "CALLS.jsonl"
CONTRASTS = (
    ("C2_minus_C0", "witness_without_scope", "C2", "C0"),
    ("C3_minus_C1", "witness_with_scope", "C3", "C1"),
    ("C1_minus_C0", "scope_without_witness", "C1", "C0"),
    ("C3_minus_C2", "scope_with_witness", "C3", "C2"),
)
PRESPECIFIED_PATCH = (
    "OH-001",
    "GEMINI-15728",
    "GEMINI-16232",
    "LETTA-01",
    "TGT-GEMINI-PLAN",
    "TGT-CLINE-NOCLEAN",
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    if path.is_file():
        existing = read_csv(path)
        if existing:
            raise SystemExit(f"refusing to overwrite results that already have rows: {path.name}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def write_lf(path: Path, text: str) -> None:
    if path.is_file() and "STATUS: NOT_EXECUTED" not in path.read_text(encoding="utf-8"):
        raise SystemExit(f"refusing to overwrite a completed report: {path.name}")
    path.write_text(text, encoding="utf-8", newline="\n")


def binom_two_sided(successes: int, trials: int) -> float | None:
    if trials == 0:
        return None
    target = comb(trials, successes) / (2**trials)
    total = 0.0
    for i in range(trials + 1):
        probability = comb(trials, i) / (2**trials)
        if probability <= target + 1e-15:
            total += probability
    return min(1.0, total)


def false_major_rate(gold: np.ndarray, pred: np.ndarray) -> float:
    mask = gold != "MAJOR"
    if not np.any(mask):
        return float("nan")
    return float(np.mean(pred[mask] == "MAJOR"))


def major_miss_rate(gold: np.ndarray, pred: np.ndarray) -> float:
    mask = gold == "MAJOR"
    if not np.any(mask):
        return float("nan")
    return float(np.mean(pred[mask] != "MAJOR"))


def fmt(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "undefined"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def parsed_call(call: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    from run_b2_baseline import parse_model_json

    raw = call.get("raw_response") or ""
    parsed = parse_model_json(raw) if raw and not raw.startswith("<API error:") else None
    if not isinstance(parsed, dict):
        parsed = None
    text = raw if raw else "<API error: sanitized>"
    return extract_explicit_label(parsed, text), apply_secondary_normalizers(parsed, text)


def majority_rows(calls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from run_b2_baseline import majority_from_runs

    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for call in calls:
        if call.get("status") != "SUCCESS":
            continue
        grouped[(call["case_id"], call["configuration"])].append(call)
    rows = []
    for (case_id, config), votes in sorted(grouped.items()):
        votes = sorted(votes, key=lambda item: int(item["vote_index"]))
        if len(votes) != 3:
            raise SystemExit(f"expected 3 votes for {case_id} {config}")
        decoded = [parsed_call(vote) for vote in votes]
        runs = [{"label": primary["label"]} for primary, _secondary in decoded]
        label, _counts = majority_from_runs(runs)
        rows.append(
            {
                "case_id": case_id,
                "repository": votes[0]["repository"],
                "configuration": config,
                "predicted_label": label,
                "votes": [primary["label"] for primary, _secondary in decoded],
                "primary": [primary for primary, _secondary in decoded],
                "secondary_votes": [secondary for _primary, secondary in decoded],
                "prompt_tokens": sum(int(vote.get("prompt_tokens") or 0) for vote in votes),
                "completion_tokens": sum(int(vote.get("completion_tokens") or 0) for vote in votes),
                "user_sha256": votes[0]["user_sha256"],
                "system_sha256": votes[0]["system_sha256"],
                "calls": votes,
            }
        )
    return rows


def clustered_false_major(rows: list[dict[str, Any]], pred_a: str, pred_b: str) -> dict[str, Any]:
    clusters: dict[str, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        clusters[str(row["repository"])].append(i)
    ids = list(clusters.keys())
    y = np.array([row["gold"] for row in rows])
    a = np.array([row[pred_a] for row in rows])
    b = np.array([row[pred_b] for row in rows])
    rng = np.random.default_rng(BOOT_SEED)
    stats = np.empty(BOOT_N)
    for t in range(BOOT_N):
        chosen = rng.choice(len(ids), size=len(ids), replace=True)
        idx = []
        for c in chosen:
            idx.extend(clusters[ids[c]])
        idx_a = np.asarray(idx, dtype=int)
        stats[t] = false_major_rate(y[idx_a], a[idx_a]) - false_major_rate(y[idx_a], b[idx_a])
    point = false_major_rate(y, a) - false_major_rate(y, b)
    finite = stats[np.isfinite(stats)]
    return {
        "point": None if math.isnan(point) else float(point),
        "ci95_low": float(np.percentile(finite, 2.5)) if finite.size else None,
        "ci95_high": float(np.percentile(finite, 97.5)) if finite.size else None,
        "n_undefined": int(stats.size - finite.size),
    }


def fill_witnesses(by_key: dict[tuple[str, str], dict[str, Any]]) -> None:
    package_path = OUT / "HUMAN_VALIDATION_PACKAGE.csv"
    rows = read_csv(package_path)
    if any(
        (row.get("annotator_1_notes") or row.get("annotator_2_notes") or row.get("annotator_1_contract_witness_supported"))
        for row in rows
    ):
        raise SystemExit("annotator fields are already filled; witnesses were not written back")
    fields = list(rows[0].keys())

    def pack(call_row: dict[str, Any]) -> str:
        parts = []
        for primary in call_row["primary"]:
            evidence = primary["witness_evidence"]
            parts.append(
                {
                    "explicit_label": primary["label"],
                    "reasoning": primary["reasoning"],
                    "old_supported_use": evidence["old_supported_use"],
                    "new_rejection": evidence["new_rejection"],
                    "old_available_capability": evidence["old_available_capability"],
                    "new_availability_loss": evidence["new_availability_loss"],
                }
            )
        return json.dumps(parts, ensure_ascii=False)

    for row in rows:
        c2 = by_key[(row["case_id"], "C2")]
        c3 = by_key[(row["case_id"], "C3")]
        row["witness_source"] = EXPERIMENT_ID
        row["c2_reasoning"] = pack(c2)
        row["c3_reasoning"] = pack(c3)
        for prefix, item in (("c2", c2), ("c3", c3)):
            # Show the first vote's model fields in the dedicated columns, and all votes in the reasoning JSON.
            first = item["primary"][0]["witness_evidence"]
            row[f"{prefix}_old_supported_use"] = first.get("old_supported_use") or ""
            row[f"{prefix}_new_rejection"] = first.get("new_rejection") or ""
            row[f"{prefix}_old_available_capability"] = first.get("old_available_capability") or ""
            row[f"{prefix}_new_availability_loss"] = first.get("new_availability_loss") or ""
    with package_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    if not RAW.is_file():
        raise SystemExit("no call log; results were not computed")
    calls = [row for row in load_jsonl(RAW) if row.get("experiment_id") == EXPERIMENT_ID and row.get("status") == "SUCCESS"]
    if len(calls) != 528:
        raise SystemExit(f"expected 528 successful calls, found {len(calls)}")
    aggregated = majority_rows(calls)
    by_key = {(row["case_id"], row["configuration"]): row for row in aggregated}
    gt_rows = read_csv(GT_PATH)
    gt = {row["case_id"]: row for row in gt_rows}
    result_rows = []
    for row in aggregated:
        gold_row = gt[row["case_id"]]
        conclusive = str(gold_row["conclusive"]).upper() == "YES" and gold_row["empirical_label"] in LABELS
        result_rows.append(
            {
                "case_id": row["case_id"],
                "repository": gold_row["repository"],
                "configuration": row["configuration"],
                "conclusive": gold_row["conclusive"],
                "reference_label": gold_row["empirical_label"] if conclusive else "INCONCLUSIVE",
                "predicted_label": row["predicted_label"],
                "vote_1": row["votes"][0],
                "vote_2": row["votes"][1],
                "vote_3": row["votes"][2],
                "n_success_votes": 3,
                "prompt_tokens": row["prompt_tokens"],
                "completion_tokens": row["completion_tokens"],
                "user_sha256": row["user_sha256"],
                "system_sha256": row["system_sha256"],
                "status": "SUCCESS",
            }
        )
    write_csv(OUT / "ABLATION_RESULTS.csv", result_rows, list(result_rows[0].keys()))

    confusion_rows = []
    metric_by_config = {}
    for config in CONFIGS:
        yt, yp = [], []
        for row in result_rows:
            if row["configuration"] != config or row["reference_label"] not in LABELS:
                continue
            yt.append(row["reference_label"])
            yp.append(row["predicted_label"])
        metric_by_config[config] = metrics(yt, yp)
        matrix = metric_by_config[config]["confusion_matrix"]
        for i, reference in enumerate(LABELS):
            for j, predicted in enumerate(LABELS):
                confusion_rows.append(
                    {
                        "configuration": config,
                        "reference_label": reference,
                        "predicted_label": predicted,
                        "count": matrix[i][j],
                    }
                )
    write_csv(
        OUT / "CONFUSION_MATRICES.csv",
        confusion_rows,
        ["configuration", "reference_label", "predicted_label", "count"],
    )

    conclusive_cases = [row["case_id"] for row in gt_rows if str(row["conclusive"]).upper() == "YES"]
    paired_source = []
    for case_id in conclusive_cases:
        item = {"case_id": case_id, "repository": gt[case_id]["repository"], "gold": gt[case_id]["empirical_label"]}
        for config in CONFIGS:
            item[config] = by_key[(case_id, config)]["predicted_label"]
        paired_source.append(item)

    pair_rows = []
    contrast_stats = []
    for name, factor, on_name, off_name in CONTRASTS:
        boot = cluster_bootstrap_diff(
            paired_source, cluster_key="repository", pred_a=on_name, pred_b=off_name
        )
        false_major = clustered_false_major(paired_source, on_name, off_name)
        a_only = boot["a_only_correct"]
        b_only = boot["b_only_correct"]
        discordant = a_only + b_only
        contrast_stats.append(
            {
                "name": name,
                "factor": factor,
                "on": on_name,
                "off": off_name,
                "boot": boot,
                "false_major": false_major,
                "mcnemar_p": binom_two_sided(a_only, discordant),
                "discordant": discordant,
            }
        )
        for item in paired_source:
            on_ok = item[on_name] == item["gold"]
            off_ok = item[off_name] == item["gold"]
            pair_rows.append(
                {
                    "contrast": name,
                    "factor": factor,
                    "case_id": item["case_id"],
                    "repository": item["repository"],
                    "reference_label": item["gold"],
                    "label_factor_on": item[on_name],
                    "label_factor_off": item[off_name],
                    "correct_factor_on": int(on_ok),
                    "correct_factor_off": int(off_ok),
                    "discordant_label": int(item[on_name] != item[off_name]),
                    "discordant_correctness": int(on_ok != off_ok),
                }
            )
    write_csv(OUT / "PAIRED_COMPARISONS.csv", pair_rows, list(pair_rows[0].keys()))

    def rate_line(config: str) -> str:
        met = metric_by_config[config]
        gold = np.array([row["gold"] for row in paired_source])
        pred = np.array([row[config] for row in paired_source])
        return (
            f"- {config}: accuracy {fmt(met['accuracy'])}, macro-F1 {fmt(met['macro_f1'])}, "
            f"MAJOR precision {fmt(met['MAJOR_precision'])}, MAJOR recall {fmt(met['MAJOR_recall'])}, "
            f"MAJOR miss rate {fmt(major_miss_rate(gold, pred))}, false MAJOR rate {fmt(false_major_rate(gold, pred))} "
            f"(n={met['n']})."
        )

    stat_lines = ["# Statistical analysis", "", "STATUS: OBSERVED", "", "Denominator: 31 conclusive cases. Thirteen inconclusive cases were called and excluded.", ""]
    stat_lines.append("## Cell scores")
    stat_lines.append("")
    for config in CONFIGS:
        stat_lines.append(rate_line(config))
        per = metric_by_config[config]["per_class"]
        for label in LABELS:
            stat_lines.append(
                f"  - {label}: precision {fmt(per[label]['precision'])}, recall {fmt(per[label]['recall'])}, "
                f"F1 {fmt(per[label]['f1'])}, support {per[label]['support']}."
            )
    stat_lines.extend(["", "## Paired contrasts", ""])
    stat_lines.append("Differences are factor-on minus factor-off. Intervals are project-clustered, seed 42, 10,000 replicates.")
    stat_lines.append("")
    for item in contrast_stats:
        point = item["boot"]["point"]
        boot = item["boot"]["bootstrap"]
        stat_lines.append(
            f"- {item['name']} ({item['on']} minus {item['off']}): "
            f"accuracy difference {fmt(point['acc_diff'])} "
            f"(clustered 95% interval {fmt(boot['acc_diff']['ci95_low'])} to {fmt(boot['acc_diff']['ci95_high'])}). "
            f"MAJOR precision difference {fmt(point['major_p_diff'])} "
            f"({fmt(boot['major_p_diff']['ci95_low'])} to {fmt(boot['major_p_diff']['ci95_high'])}, "
            f"{boot['major_p_diff']['n_undefined']} undefined replicates). "
            f"MAJOR recall difference {fmt(point['major_r_diff'])} "
            f"({fmt(boot['major_r_diff']['ci95_low'])} to {fmt(boot['major_r_diff']['ci95_high'])}). "
            f"False MAJOR rate difference {fmt(item['false_major']['point'])} "
            f"({fmt(item['false_major']['ci95_low'])} to {fmt(item['false_major']['ci95_high'])}). "
            f"Accuracy-discordant cases: {item['boot']['a_only_correct']} only {item['on']} correct, "
            f"{item['boot']['b_only_correct']} only {item['off']} correct. "
            f"Exact McNemar two-sided p = {fmt(item['mcnemar_p'])}."
        )
        moved = [
            row["case_id"]
            for row in pair_rows
            if row["contrast"] == item["name"] and int(row["discordant_label"]) == 1
        ]
        stat_lines.append(f"  Label disagreements ({len(moved)}): {', '.join(moved) if moved else 'none'}.")
    stat_lines.extend(
        [
            "",
            "Primary labels are the model's explicit PATCH, MINOR, or MAJOR tokens. Witness text was not used to change them.",
            "",
            "These are observations on this 31-case, project-clustered sample. The intervals do not establish an effect for repositories outside this set.",
            "",
            "Secondary normalizer labels are in `SECONDARY_NORMALIZER_COMPARISON.csv`. They are not the primary contrast.",
            "",
        ]
    )
    from run_b2_baseline import majority_from_runs

    witness_rows = []
    secondary_rows = []
    for row in aggregated:
        for index, primary in enumerate(row["primary"]):
            evidence = primary["witness_evidence"]
            witness_rows.append(
                {
                    "case_id": row["case_id"],
                    "configuration": row["configuration"],
                    "vote_index": index,
                    "explicit_label": primary["label"],
                    "old_supported_use": evidence["old_supported_use"],
                    "new_rejection": evidence["new_rejection"],
                    "old_available_capability": evidence["old_available_capability"],
                    "old_scope": evidence["old_scope"],
                    "new_availability_loss": evidence["new_availability_loss"],
                    "contract_witness_complete": primary["contract_witness_complete"],
                    "availability_witness_complete": primary["availability_witness_complete"],
                }
            )
        enforced, _counts = majority_from_runs(
            [{"label": vote["witness_enforcing_label"]} for vote in row["secondary_votes"]]
        )
        optional, _counts = majority_from_runs(
            [{"label": vote["witness_optional_label"]} for vote in row["secondary_votes"]]
        )
        secondary_rows.append(
            {
                "case_id": row["case_id"],
                "configuration": row["configuration"],
                "explicit_label": row["predicted_label"],
                "witness_enforcing_label": enforced,
                "witness_optional_label": optional,
            }
        )
    conclusive_ids = {item["case_id"] for item in paired_source}
    stat_lines.append("## Raw label versus secondary normalizers")
    stat_lines.append("")
    stat_lines.append("Counts are majority labels on the 31 conclusive cases. A move means the normalizer changed the explicit label.")
    stat_lines.append("")
    for config in CONFIGS:
        subset = [row for row in secondary_rows if row["configuration"] == config and row["case_id"] in conclusive_ids]
        enforcing_moves = sum(row["explicit_label"] != row["witness_enforcing_label"] for row in subset)
        optional_moves = sum(row["explicit_label"] != row["witness_optional_label"] for row in subset)
        stat_lines.append(
            f"- {config}: witness-enforcing normalizer changes {enforcing_moves} of {len(subset)}; "
            f"witness-optional normalizer changes {optional_moves} of {len(subset)}."
        )
    stat_lines.append("")
    write_lf(OUT / "STATISTICAL_ANALYSIS.md", "\n".join(stat_lines) + "\n")

    c3_errors = []
    scope_by_case = {
        row["case_id"]: row["artifact_scope"]
        for row in json.loads((OUT / "INPUT_FREEZE.json").read_text(encoding="utf-8"))["inputs"]
        if row["configuration"] == "C3"
    }
    for item in paired_source:
        if item["gold"] == "PATCH" and item["C3"] != "PATCH":
            c3_errors.append(item)
    error_lines = [
        "# Error analysis",
        "",
        "STATUS: OBSERVED",
        "",
        f"C3 misclassified {len(c3_errors)} conclusive PATCH cases. Invention and unsupported-use judgments are not assigned here; the stored text is quoted for human review.",
        "",
    ]
    for item in c3_errors:
        votes = by_key[(item["case_id"], "C3")]
        error_lines.append(f"## {item['case_id']}")
        error_lines.append("")
        error_lines.append(f"- Reference label: {item['gold']}")
        error_lines.append(f"- C3 predicted label: {item['C3']}")
        error_lines.append(f"- Scope shown to C3: {scope_by_case[item['case_id']]}")
        for index, primary in enumerate(votes["primary"]):
            evidence = primary["witness_evidence"]
            error_lines.append(f"- Vote {index}: explicit label {primary['label']}.")
            error_lines.append(f"  - Explanation: {primary['reasoning']}")
            error_lines.append(
                "  - Witness evidence, recorded separately: "
                f"old_supported_use={evidence['old_supported_use']}; "
                f"new_rejection={evidence['new_rejection']}; "
                f"old_available_capability={evidence['old_available_capability']}; "
                f"new_availability_loss={evidence['new_availability_loss']}."
            )
        error_lines.append("")
    error_lines.append("## Witness rule and MAJOR precision")
    error_lines.append("")
    for name, _factor, on_name, off_name in CONTRASTS[:2]:
        on = metric_by_config[on_name]
        off = metric_by_config[off_name]
        precision_up = (on["MAJOR_precision"] or 0) > (off["MAJOR_precision"] or 0)
        recall_not_down = (on["MAJOR_recall"] or 0) >= (off["MAJOR_recall"] or 0)
        error_lines.append(
            f"- {name}: MAJOR precision {fmt(off['MAJOR_precision'])} to {fmt(on['MAJOR_precision'])}; "
            f"MAJOR recall {fmt(off['MAJOR_recall'])} to {fmt(on['MAJOR_recall'])}. "
            f"On this sample, precision is higher and recall is not lower: {precision_up and recall_not_down}."
        )
    error_lines.extend(
        [
            "",
            "A change on 7 MAJOR cases can move precision or recall by a large fraction. That movement is an observation about these cases. It does not establish the same movement in other repositories.",
            "",
            "Pre-specified October slice, reported only as case ids to inspect, not as this batch's labels: "
            + ", ".join(PRESPECIFIED_PATCH)
            + ".",
            "",
            "## All conclusive misclassifications",
            "",
        ]
    )
    for config in CONFIGS:
        misses = [item for item in paired_source if item[config] != item["gold"]]
        error_lines.append(f"### {config}: {len(misses)} of {len(paired_source)}")
        error_lines.append("")
        for item in misses:
            error_lines.append(
                f"- {item['case_id']} ({item['repository']}): reference {item['gold']}, predicted {item[config]}."
            )
        if not misses:
            error_lines.append("- None.")
        error_lines.append("")
    write_lf(OUT / "ERROR_ANALYSIS.md", "\n".join(error_lines) + "\n")
    write_csv(OUT / "WITNESS_EVIDENCE.csv", witness_rows, list(witness_rows[0].keys()))
    write_csv(
        OUT / "SECONDARY_NORMALIZER_COMPARISON.csv",
        secondary_rows,
        list(secondary_rows[0].keys()),
    )
    fill_witnesses(by_key)
    print(json.dumps({"scored_calls": len(calls), "c3_patch_errors": len(c3_errors)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
