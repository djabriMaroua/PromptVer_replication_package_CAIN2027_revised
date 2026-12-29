#!/usr/bin/env python3
"""Correlate recomposed pipeline labels with empirical partition CSV.

Join on (edit_id, dataset, model); drop rows absent from either side.
Bootstrap BCa 95% CI for Kendall τ_b with **edit_id** as cluster resampling unit.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

try:
    from scipy.stats import kendalltau, norm, spearmanr
except ImportError as e:
    raise SystemExit("scipy is required (install scikit-learn stack or pip install scipy).") from e

def _seed_offset(s: str) -> int:
    return int(hashlib.md5(s.encode()).hexdigest()[:6], 16) % 10000


COMPOSITION_KEYS = (
    ("max", "label_max"),
    ("xi_priority", "label_xi_priority"),
    ("majority_vote", "label_majority_vote"),
    ("xi_then_delta", "label_xi_then_delta"),
)

_LABEL_TO_ORD = {"patch": 0, "minor": 1, "major": 2}


def _norm_model(m: str) -> str:
    return str(m).strip().lower().replace("_", "-")


def _norm_label(s: Any) -> int:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return -1
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        i = int(s)
        if 0 <= i <= 2:
            return i
    k = str(s).strip().lower()
    return _LABEL_TO_ORD.get(k, -1)


def _load_recomposed(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


def _load_csv_lower_keys(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        fields = r.fieldnames or []
        out = []
        for row in r:
            out.append({(k or "").strip().lower(): (v or "").strip() for k, v in row.items()})
    return out, [h.strip().lower() for h in fields]


def _get_col(row: dict[str, str], *names: str) -> str:
    for n in names:
        if n in row and row[n] != "":
            return row[n]
    return ""


def _merge_frames(
    recomposed: list[dict[str, Any]],
    emp_rows: list[dict[str, str]],
) -> list[dict[str, Any]]:
    emp_index: dict[tuple[str, str, str], dict[str, str]] = {}
    for er in emp_rows:
        eid = _get_col(er, "edit_id", "id", "edit")
        ds = _get_col(er, "dataset")
        m = _norm_model(_get_col(er, "model", "model_id", "deployment"))
        if not eid or not ds or not m:
            continue
        emp_index[(eid, ds, m)] = er

    merged: list[dict[str, Any]] = []
    for pr in recomposed:
        em = pr.get("edit_meta")
        if not isinstance(em, dict):
            continue
        eid = str(em.get("id") or "").strip()
        ds = str(pr.get("dataset") or "").strip()
        m = _norm_model(str(pr.get("model_id") or ""))
        if not eid or not ds or not m:
            continue
        key = (eid, ds, m)
        if key not in emp_index:
            continue
        er = emp_index[key]
        row: dict[str, Any] = {
            "edit_id": eid,
            "dataset": ds,
            "model": m,
            "empirical": er,
            "pred_row": pr,
        }
        merged.append(row)
    return merged


def _tau_b(x: np.ndarray, y: np.ndarray) -> float:
    mask = ~(np.isnan(x) | np.isnan(y))
    if np.sum(mask) < 2:
        return float("nan")
    try:
        res = kendalltau(x[mask], y[mask], variant="b")
    except TypeError:
        res = kendalltau(x[mask], y[mask])
    return float(res.correlation)


def _spearman(x: np.ndarray, y: np.ndarray) -> float:
    mask = ~(np.isnan(x) | np.isnan(y))
    if np.sum(mask) < 2:
        return float("nan")
    r = spearmanr(x[mask], y[mask])
    return float(r.correlation)


def _exact_acc(pred: np.ndarray, gold: np.ndarray) -> float:
    mask = ~(np.isnan(pred) | np.isnan(gold))
    if not np.any(mask):
        return float("nan")
    return float(np.mean(pred[mask] == gold[mask]))


def _confusion(pred: np.ndarray, gold: np.ndarray) -> dict[str, int]:
    mat = defaultdict(int)
    labels = [("p", 0), ("m", 1), ("j", 2)]
    for g_ord in range(3):
        for p_ord in range(3):
            c = np.sum((gold == g_ord) & (pred == p_ord))
            mat[f"{labels[g_ord][0]}{labels[p_ord][0]}"] = int(c)
    return dict(mat)


def _cluster_bootstrap_tau_b(
    pred: np.ndarray,
    gold: np.ndarray,
    edit_ids: np.ndarray,
    n_boot: int,
    seed: int,
) -> tuple[float, float, float]:
    """Return (tau_point, ci_lo, ci_hi) with BCa on cluster bootstrap."""
    u_edits = np.unique(edit_ids)
    n_e = len(u_edits)
    if n_e < 2 or len(pred) < 2:
        return float("nan"), float("nan"), float("nan")

    t0 = _tau_b(pred, gold)
    rng = np.random.default_rng(seed)
    boots: list[float] = []
    for _ in range(n_boot):
        samp = rng.choice(u_edits, size=n_e, replace=True)
        mask = np.isin(edit_ids, samp)
        if np.sum(mask) < 2:
            continue
        tb = _tau_b(pred[mask], gold[mask])
        if not math.isnan(tb):
            boots.append(tb)
    if len(boots) < 50:
        return t0, float("nan"), float("nan")
    boots_arr = np.array(boots)

    # Jackknife over clusters (leave-one-edit-out)
    jack: list[float] = []
    for e in u_edits:
        mask = edit_ids != e
        if np.sum(mask) < 2:
            jack.append(float("nan"))
            continue
        jack.append(_tau_b(pred[mask], gold[mask]))
    jack_arr = np.array([j for j in jack if not math.isnan(j)])
    if len(jack_arr) < 2:
        lo, hi = np.percentile(boots_arr, [2.5, 97.5])
        return t0, float(lo), float(hi)

    jack_mean = np.mean(jack_arr)
    dif = jack_mean - jack_arr
    num = np.sum(dif**3)
    den = 6 * (np.sum(dif**2) ** 1.5)
    a = float(num / den) if den > 1e-15 else 0.0

    B = len(boots_arr)
    z0 = float(norm.ppf((np.sum(boots_arr < t0) + 1) / (B + 1)))

    def _bca_p(z_alpha: float) -> float:
        return float(norm.cdf(z0 + (z0 + z_alpha) / (1 - a * (z0 + z_alpha))))

    p_lo = _bca_p(norm.ppf(0.025))
    p_hi = _bca_p(norm.ppf(0.975))
    lo = float(np.quantile(boots_arr, p_lo))
    hi = float(np.quantile(boots_arr, p_hi))
    return t0, lo, hi


def _gold_column(emp: dict[str, str], target: str) -> int:
    key = {
        "label_all": ("label_all", "gold_all", "y_all"),
        "label_stable": ("label_stable", "gold_stable", "y_stable"),
        "label_noisy": ("label_noisy", "gold_noisy", "y_noisy"),
    }[target]
    for k in key:
        if k in emp and emp[k] != "":
            return _norm_label(emp[k])
    return -1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--recomposed",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "prompt_edit_pairs_pipeline_recomposed.jsonl",
    )
    ap.add_argument(
        "--empirical",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "partition_comparison_recalibrated.csv",
    )
    ap.add_argument(
        "--breakage",
        type=Path,
        default=REPO_ROOT / "EVALUATION" / "breakage_per_cell.csv",
    )
    ap.add_argument("--out-summary", type=Path, default=REPO_ROOT / "analysis" / "results_summary.csv")
    ap.add_argument("--out-confusion", type=Path, default=REPO_ROOT / "analysis" / "results_confusion.csv")
    ap.add_argument("--n-bootstrap", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument(
        "--composition",
        choices=("max", "xi_priority", "majority_vote", "xi_then_delta"),
        default="max",
        help="Default rule for backward-compatible tooling; all rules are always evaluated.",
    )
    args = ap.parse_args()

    if not args.recomposed.is_file():
        raise SystemExit(f"Missing recomposed JSONL: {args.recomposed}")
    if not args.empirical.is_file():
        raise SystemExit(
            f"Missing empirical CSV: {args.empirical}\n"
            "Place partition_comparison_recalibrated.csv next to the evaluation protocol (immutable)."
        )

    rec_rows = _load_recomposed(args.recomposed)
    emp_rows, _ = _load_csv_lower_keys(args.empirical)
    merged = _merge_frames(rec_rows, emp_rows)
    if not merged:
        raise SystemExit("Inner join produced 0 rows — check edit_id, dataset, model column names.")

    breakage_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    if args.breakage.is_file():
        br, _ = _load_csv_lower_keys(args.breakage)
        for r in br:
            eid = _get_col(r, "edit_id", "id")
            ds = _get_col(r, "dataset")
            m = _norm_model(_get_col(r, "model", "model_id"))
            if eid and ds and m:
                breakage_by_key[(eid, ds, m)] = r

    summary_rows: list[dict[str, Any]] = []
    confusion_rows: list[dict[str, Any]] = []

    targets: list[str] = ["label_all", "label_stable", "label_noisy"]

    for comp_key, pred_field in COMPOSITION_KEYS:
        for target in targets:
            preds: list[int] = []
            golds: list[int] = []
            edits: list[str] = []
            for mrow in merged:
                pr = mrow["pred_row"]
                emp = mrow["empirical"]
                g = _gold_column(emp, target)
                pv = pr.get(pred_field)
                p = _norm_label(pv)
                if g < 0 or p < 0:
                    continue
                preds.append(p)
                golds.append(g)
                edits.append(str(mrow["edit_id"]))
            if len(preds) < 2:
                continue
            p_arr = np.array(preds, dtype=float)
            g_arr = np.array(golds, dtype=float)
            e_arr = np.array(edits)
            tau0, lo, hi = _cluster_bootstrap_tau_b(
                p_arr, g_arr, e_arr, n_boot=args.n_bootstrap, seed=args.seed + _seed_offset(comp_key)
            )
            rho = _spearman(p_arr, g_arr)
            acc = _exact_acc(p_arr, g_arr)
            summary_rows.append(
                {
                    "composition_rule": comp_key,
                    "empirical_target": target,
                    "n": len(preds),
                    "tau_b": tau0,
                    "tau_b_ci_lo": lo,
                    "tau_b_ci_hi": hi,
                    "spearman_rho": rho,
                    "exact_match_acc": acc,
                }
            )
            cm = _confusion(p_arr, g_arr)
            confusion_rows.append(
                {
                    "composition_rule": comp_key,
                    "empirical_target": target,
                    **cm,
                }
            )

        # breakage_rate continuous
        preds_b: list[float] = []
        golds_b: list[float] = []
        edits_b: list[str] = []
        for mrow in merged:
            k = (mrow["edit_id"], mrow["dataset"], mrow["model"])
            br = breakage_by_key.get(k)
            if not br:
                continue
            if _get_col(br, "applicable").lower() not in ("true", "1", "yes"):
                continue
            rate_s = _get_col(br, "breakage_rate")
            try:
                brate = float(rate_s)
            except ValueError:
                continue
            if math.isnan(brate):
                continue
            pr = mrow["pred_row"]
            pv = pr.get(pred_field)
            p = float(_norm_label(pv))
            preds_b.append(p)
            golds_b.append(brate)
            edits_b.append(str(mrow["edit_id"]))
        if len(preds_b) >= 2:
            p_arr = np.array(preds_b, dtype=float)
            g_arr = np.array(golds_b, dtype=float)
            e_arr = np.array(edits_b)
            tau0, lo, hi = _cluster_bootstrap_tau_b(
                p_arr, g_arr, e_arr, n_boot=args.n_bootstrap, seed=args.seed + 7 + _seed_offset(comp_key)
            )
            rho = _spearman(p_arr, g_arr)
            acc = float("nan")
            summary_rows.append(
                {
                    "composition_rule": comp_key,
                    "empirical_target": "breakage_rate",
                    "n": len(preds_b),
                    "tau_b": tau0,
                    "tau_b_ci_lo": lo,
                    "tau_b_ci_hi": hi,
                    "spearman_rho": rho,
                    "exact_match_acc": acc,
                }
            )

    args.out_summary.parent.mkdir(parents=True, exist_ok=True)
    with args.out_summary.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "composition_rule",
                "empirical_target",
                "n",
                "tau_b",
                "tau_b_ci_lo",
                "tau_b_ci_hi",
                "spearman_rho",
                "exact_match_acc",
            ],
        )
        w.writeheader()
        for row in summary_rows:
            out_line: dict[str, Any] = {}
            for k in w.fieldnames or []:
                v = row.get(k, "")
                if isinstance(v, float) and math.isnan(v):
                    out_line[k] = ""
                else:
                    out_line[k] = v
            w.writerow(out_line)

    with args.out_confusion.open("w", encoding="utf-8", newline="") as f:
        if confusion_rows:
            keys = sorted(confusion_rows[0].keys())
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            w.writerows(confusion_rows)

    # --- Primary printout (label_stable) ---
    by_rule: dict[str, dict[str, Any]] = {}
    for row in summary_rows:
        if row["empirical_target"] != "label_stable":
            continue
        by_rule[str(row["composition_rule"])] = row

    print("=== τ_b vs label_stable (primary) ===")
    order = ["max", "xi_priority", "majority_vote", "xi_then_delta"]
    for rule in order:
        r = by_rule.get(rule, {})
        tau = r.get("tau_b", float("nan"))
        lo = r.get("tau_b_ci_lo", float("nan"))
        hi = r.get("tau_b_ci_hi", float("nan"))
        acc = r.get("exact_match_acc", float("nan"))
        tau_s = f"{tau:+.3f}" if not math.isnan(tau) else "nan"
        lo_s = f"{lo:.3f}" if isinstance(lo, (int, float)) and not math.isnan(lo) else "___"
        hi_s = f"{hi:.3f}" if isinstance(hi, (int, float)) and not math.isnan(hi) else "___"
        acc_s = f"{acc * 100:.1f}%" if isinstance(acc, (int, float)) and not math.isnan(acc) else "?"
        print(f"{rule:14s}: τ_b = {tau_s}  [CI: {lo_s}, {hi_s}]   acc = {acc_s}")

    if not args.breakage.is_file():
        print("\n(note) breakage_per_cell.csv not found — skipped breakage_rate block.")


if __name__ == "__main__":
    main()
