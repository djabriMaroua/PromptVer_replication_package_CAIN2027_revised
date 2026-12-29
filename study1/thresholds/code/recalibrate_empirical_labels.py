"""Recalibrate PATCH/MINOR/MAJOR using binomial normal-approximation thresholds (α=0.05, power=0.80).

The third axis is *output schema / eval-parser breakage* on the **edited** runs: the same
`normalize_classification_output` used for P0 fails to extract a class from the new output
(see `parse_failure_rate_edit` in the input CSV). This matches “old parser does not parse
the new output” — it is *not* a separate “schema validator” (JSON, keys, etc.).

`format_breakage_rate` (if present) is a stricter diagnostic: P0 parseable and edit
unparseable (regression only). Tiering here uses `parse_failure_rate_edit`, not that column.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import norm

_ROOT = Path(__file__).resolve().parent

# Binomial null for “edit output unparseable by eval parser” (no ambient rate); see module doc.
R0_OUTPUT_SCHEMA_UNPARSEABLE = 0.0

# Table 2 noise floors r0 (flip and |ΔF1|) per (dataset, model)
R0_TABLE: dict[tuple[str, str], tuple[float, float]] = {
    ("DBPedia", "gemini-2.5-pro"): (0.000, 0.067),
    ("DBPedia", "gemini-2.5-flash"): (0.000, 0.019),
    ("DBPedia", "gemini-2.5-flash-lite"): (0.003, 0.027),
    ("TREC", "gemini-2.5-pro"): (0.003, 0.024),
    ("TREC", "gemini-2.5-flash"): (0.003, 0.033),
    ("TREC", "gemini-2.5-flash-lite"): (0.011, 0.068),
    # From outputs_sensitivity_q30/noise_floor.csv (noise_flip_rate_all, noise_delta_F1_max).
    ("DBPedia", "llama-3.1-8b-instant"): (0.1416256157635468, 0.20714285714285718),
    ("TREC", "llama-3.1-8b-instant"): (0.33448275862068966, 0.5193602693602692),
}

Z_ALPHA = 1.645  # norm.ppf(0.95) — one-sided
Z_BETA = 0.842  # norm.ppf(0.80)


def compute_thresholds(
    r0: float,
    n: int,
    alpha: float = 0.05,
    power: float = 0.80,
) -> tuple[float, float, float]:
    """
    Return (r0_eff, patch_threshold, major_threshold) using normal approximation
    to binomial sampling variability around r0 (α=0.05 one-sided, power=0.80).
    """
    if n <= 0:
        return (float("nan"), float("nan"), float("nan"))
    r0 = float(r0)
    r0_eff = max(r0, 1.0 / n)
    r0_c = min(max(r0_eff, 1e-12), 1.0 - 1e-12)
    sigma = float(np.sqrt(r0_c * (1.0 - r0_c) / n))
    z_a = Z_ALPHA
    z_b = Z_BETA
    if abs(alpha - 0.05) < 1e-12 and abs(power - 0.80) < 1e-12:
        pass
    else:
        z_a = float(norm.ppf(1.0 - alpha))
        z_b = float(norm.ppf(power))
    patch_threshold = r0_eff + z_a * sigma
    major_threshold = r0_eff + (z_a + z_b) * sigma
    return (r0_eff, patch_threshold, major_threshold)


def _tier_from_value(x: float, patch_t: float, major_t: float) -> int:
    """0=PATCH, 1=MINOR, 2=MAJOR using strict < for PATCH/MINOR bands."""
    if not np.isfinite(x) or not np.isfinite(patch_t) or not np.isfinite(major_t):
        return 0
    if x < patch_t:
        return 0
    if x < major_t:
        return 1
    return 2


def recalc_label(
    flip_rate: float,
    abs_d_f1: float,
    p_flip: float,
    m_flip: float,
    p_df1: float,
    m_df1: float,
    parse_failure_rate_edit: float,
    p_sch: float,
    m_sch: float,
    use_output_schema: bool,
) -> str:
    if not (np.isfinite(flip_rate) and np.isfinite(abs_d_f1)):
        return "NA"
    sch_t = 0
    if use_output_schema and np.isfinite(parse_failure_rate_edit) and np.isfinite(p_sch) and np.isfinite(m_sch):
        sch_t = _tier_from_value(
            float(parse_failure_rate_edit), float(p_sch), float(m_sch)
        )
    if flip_rate == 0.0 and abs_d_f1 == 0.0:
        if use_output_schema and np.isfinite(p_sch) and np.isfinite(m_sch):
            return ("PATCH", "MINOR", "MAJOR")[sch_t]
        return "PATCH"
    f_t = _tier_from_value(flip_rate, p_flip, m_flip)
    d_t = _tier_from_value(abs_d_f1, p_df1, m_df1)
    return ("PATCH", "MINOR", "MAJOR")[max(f_t, d_t, sch_t)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--input",
        type=Path,
        default=_ROOT / "outputs_step2" / "edit_measurements_with_partition.csv",
    )
    ap.add_argument(
        "--out-csv",
        type=Path,
        default=_ROOT / "outputs_step2" / "edit_measurements_recalibrated.csv",
    )
    ap.add_argument(
        "--out-thresholds",
        type=Path,
        default=_ROOT / "outputs_step2" / "per_cell_thresholds.csv",
    )
    args = ap.parse_args()

    inp = args.input if args.input.is_absolute() else _ROOT / args.input
    df = pd.read_csv(inp)

    # Build per-row thresholds
    n_rows = len(df)
    reff_flip: list[float] = []
    ptf: list[float] = []
    mtf: list[float] = []
    reff_df1: list[float] = []
    ptd: list[float] = []
    mtd: list[float] = []
    reff_sch: list[float] = []
    ptsch: list[float] = []
    mtsch: list[float] = []
    new_labels: list[str] = []
    use_output_schema = "parse_failure_rate_edit" in df.columns

    for _, row in df.iterrows():
        ds = str(row["dataset"])
        mo = str(row["model"])
        n_s = int(row["n_samples"]) if pd.notna(row["n_samples"]) else 0
        key = (ds, mo)
        if key not in R0_TABLE or n_s <= 0:
            reff_flip.append(float("nan"))
            ptf.append(float("nan"))
            mtf.append(float("nan"))
            reff_df1.append(float("nan"))
            ptd.append(float("nan"))
            mtd.append(float("nan"))
            reff_sch.append(float("nan"))
            ptsch.append(float("nan"))
            mtsch.append(float("nan"))
            new_labels.append("NA")
            continue

        flip_r0, df1_r0 = R0_TABLE[key]
        rfe, patch_f, major_f = compute_thresholds(flip_r0, n_s)
        rde, patch_d, major_d = compute_thresholds(df1_r0, n_s)
        rsc, patch_sch, major_sch = compute_thresholds(R0_OUTPUT_SCHEMA_UNPARSEABLE, n_s)

        reff_flip.append(rfe)
        ptf.append(patch_f)
        mtf.append(major_f)
        reff_df1.append(rde)
        ptd.append(patch_d)
        mtd.append(major_d)
        reff_sch.append(rsc)
        ptsch.append(patch_sch)
        mtsch.append(major_sch)
        fr = float(row["flip_rate"]) if pd.notna(row["flip_rate"]) else float("nan")
        ad = float(row["abs_delta_F1"]) if pd.notna(row["abs_delta_F1"]) else float("nan")
        pfail_e = (
            float(row["parse_failure_rate_edit"])
            if (use_output_schema and pd.notna(row.get("parse_failure_rate_edit")))
            else float("nan")
        )
        new_labels.append(
            recalc_label(
                fr,
                ad,
                patch_f,
                major_f,
                patch_d,
                major_d,
                pfail_e,
                patch_sch,
                major_sch,
                use_output_schema,
            )
        )

    out = df.copy()
    out["empirical_label_original"] = out["empirical_label"]
    out["flip_r0_table"] = [
        R0_TABLE.get((str(r["dataset"]), str(r["model"])), (float("nan"), float("nan")))[0]
        for _, r in df.iterrows()
    ]
    out["dF1_r0_table"] = [
        R0_TABLE.get((str(r["dataset"]), str(r["model"])), (float("nan"), float("nan")))[1]
        for _, r in df.iterrows()
    ]
    out["r0_flip_eff"] = reff_flip
    out["r0_dF1_eff"] = reff_df1
    if use_output_schema and len(reff_sch) == len(out):
        out["r0_output_schema_unparseable_eff"] = reff_sch
        out["patch_threshold_output_schema"] = ptsch
        out["major_threshold_output_schema"] = mtsch
    out["patch_threshold_flip"] = ptf
    out["major_threshold_flip"] = mtf
    out["patch_threshold_dF1"] = ptd
    out["major_threshold_dF1"] = mtd
    out["empirical_label"] = new_labels

    out_path = args.out_csv if args.out_csv.is_absolute() else _ROOT / args.out_csv
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(out_path, index=False)

    # per_cell_thresholds: one row per (dataset, model) using n from partition "all"
    pcell: list[dict[str, Any]] = []
    for (ds, mo), (fr0, dr0) in R0_TABLE.items():
        sub = df[(df["dataset"] == ds) & (df["model"] == mo) & (df["partition"] == "all")]
        if sub.empty:
            n_all = 0
        else:
            n_all = int(sub.iloc[0]["n_samples"])
        if n_all <= 0:
            rfe, pff, mff = (float("nan"), float("nan"), float("nan"))
            rde, pdd, mdd = (float("nan"), float("nan"), float("nan"))
            peff, meff = float("nan"), float("nan")
        else:
            rfe, pff, mff = compute_thresholds(fr0, n_all)
            rde, pdd, mdd = compute_thresholds(dr0, n_all)
            peff = pff / rfe if np.isfinite(rfe) and rfe > 0 else float("nan")
            meff = mff / rfe if np.isfinite(rfe) and rfe > 0 else float("nan")
        pcell.append(
            {
                "dataset": ds,
                "model": mo,
                "n_samples": n_all,
                "flip_r0": fr0,
                "dF1_r0": dr0,
                "patch_thresh_flip": pff,
                "major_thresh_flip": mff,
                "patch_thresh_dF1": pdd,
                "major_thresh_dF1": mdd,
                "patch_multiplier_flip": peff,
                "major_multiplier_flip": meff,
            }
        )
    pcdf = pd.DataFrame(pcell)
    pth = args.out_thresholds if args.out_thresholds.is_absolute() else _ROOT / args.out_thresholds
    pth.parent.mkdir(parents=True, exist_ok=True)
    pcdf.to_csv(pth, index=False)

    # --- comparison stats ---
    old = out["empirical_label_original"].fillna("").astype(str)
    new = out["empirical_label"].fillna("").astype(str)
    has_n = out["n_samples"] > 0
    ch = has_n & (old != new)

    def dist(series: pd.Series) -> dict[str, int]:
        c = series.replace("", np.nan).dropna()
        c = c[c != ""]
        u = c.value_counts()
        return {k: int(u.get(k, 0)) for k in ("PATCH", "MINOR", "MAJOR")}

    def dist_all(series: pd.Series) -> dict[str, int]:
        c = series.fillna("").replace("", "EMPTY")
        return c.value_counts().to_dict()

    print("=== Label recalibration (binomial power thresholds) ===\n")
    print("Old label distribution (all rows):")
    print(out["empirical_label_original"].fillna("NA").value_counts().to_string())
    print()
    print("New label distribution (all rows):")
    print(out["empirical_label"].fillna("NA").value_counts().to_string())
    print()
    print("Old label distribution (n_samples > 0 only):")
    osub = out.loc[has_n, "empirical_label_original"]
    print(osub.value_counts().to_string())
    print()
    print("New label distribution (n_samples > 0 only):")
    nsub = out.loc[has_n, "empirical_label"]
    print(nsub.value_counts().to_string())
    print()
    print("Per-cell (dataset, model), n_samples>0 rows — before / after (PATCH, MINOR, MAJOR):")
    for (ds, mo) in R0_TABLE:
        m = (out["dataset"] == ds) & (out["model"] == mo) & has_n
        if not m.any():
            print(f"  {ds} / {mo}: (no rows)")
            continue
        b = out.loc[m, "empirical_label_original"].value_counts()
        a = out.loc[m, "empirical_label"].value_counts()
        def fmt(c):
            return f"P={int(c.get('PATCH',0))} M={int(c.get('MINOR',0))} Ma={int(c.get('MAJOR',0))} NA={int(c.get('NA',0))}"
        print(f"  {ds} / {mo}:  before {fmt(b)}  |  after {fmt(a)}")

    n_changed = int(ch.sum())
    n_minor_new = int((out.loc[has_n, "empirical_label"] == "MINOR").sum())
    n_minor_old = int((out.loc[has_n, "empirical_label_original"] == "MINOR").sum())
    print()
    print(f"Rows with n_samples>0: {int(has_n.sum())}")
    print(f"Rows whose label changed: {n_changed}")
    print(f"MINOR before (n>0): {n_minor_old}")
    print(f"MINOR after (n>0):  {n_minor_new}  (the new MINOR band)")

    print()
    print("Wrote:", out_path.resolve())
    print("Wrote:", pth.resolve())


if __name__ == "__main__":
    main()
