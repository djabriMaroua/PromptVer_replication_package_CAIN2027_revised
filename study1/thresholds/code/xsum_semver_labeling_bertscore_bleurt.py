#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
xsum_semver_labeling_bertscore_bleurt.py
========================================
Google Colab–ready empirical SemVer labeling for XSum prompt edits using
ROUGE-L, BERTScore, and (optionally) BLEURT vs gold_label.

Compares P′ to the full P0 variant distribution per sample (not only variant 0).
Primary label: combined normalized impact on stable samples (label_stable).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import warnings
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

# -----------------------------------------------------------------------------
# Optional: mount Google Drive (Colab only)
# -----------------------------------------------------------------------------
try:
    from google.colab import drive  # type: ignore

    _IN_COLAB = True
except ImportError:
    _IN_COLAB = False


def mount_colab_drive_mydrive() -> Path | None:
    """
    Mount Google Drive on Colab and return the path to the ``MyDrive`` folder.

    Tries ``/content/drive`` first, then ``/content/gdrive`` if the default
    mountpoint is already polluted (stale folders from a failed mount / mkdir
    before mount). The alternate path is usually empty and mounts cleanly.
    """
    if not _IN_COLAB:
        return None
    candidates = ["/content/drive", "/content/gdrive"]
    last_err: Exception | None = None
    for mp in candidates:
        try:
            drive.mount(mp, force_remount=False)
            mydrive = Path(mp) / "MyDrive"
            if mydrive.is_dir():
                print(f"Google Drive mounted at {mp} -> {mydrive}")
                return mydrive
            print(f"Mounted {mp} but MyDrive missing: {mydrive}", file=sys.stderr)
        except Exception as e:
            last_err = e
            print(f"Drive mount at {mp} failed: {e}", file=sys.stderr)
            err = str(e).lower()
            if mp == "/content/drive" and (
                "must not already contain" in err or "already contains" in err
            ):
                try:
                    drive.mount("/content/drive", force_remount=True)
                    mydrive = Path("/content/drive") / "MyDrive"
                    if mydrive.is_dir():
                        print(f"Google Drive remounted at /content/drive -> {mydrive}")
                        return mydrive
                except Exception as e2:
                    print(f"force_remount failed: {e2}", file=sys.stderr)
            continue
    print(
        "Could not mount Google Drive. Try: Runtime > Restart session, then re-run.\n"
        "Or in a code cell (Colab only): !rm -rf /content/drive /content/gdrive\n"
        "then run again (removes stale stubs only; reconnect Drive when prompted).",
        file=sys.stderr,
    )
    if last_err:
        print(f"Last error: {last_err}", file=sys.stderr)
    return None


# -----------------------------------------------------------------------------
# Dependency bootstrap
# -----------------------------------------------------------------------------
def ensure_packages() -> None:
    """Install missing packages (Colab-friendly). Safe to call multiple times."""
    pkgs = [
        "rouge-score",
        "bert-score",
        "tqdm",
        "evaluate",
    ]
    for p in pkgs:
        try:
            __import__(p.replace("-", "_").split("[")[0])
        except ImportError:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "-q", p],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    # TensorFlow / TF Hub — useful for some BLEURT wheels; optional
    try:
        import tensorflow  # noqa: F401
    except ImportError:
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "-q", "tensorflow"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except subprocess.CalledProcessError:
            pass


ensure_packages()

from rouge_score import rouge_scorer  # noqa: E402
from tqdm import tqdm  # noqa: E402

# -----------------------------------------------------------------------------
# Paths & constants
# -----------------------------------------------------------------------------
DEFAULT_DATA_ROOT = Path("/content/drive/MyDrive/xsum")
DEFAULT_OUT_REL = "outputs_semver"

MODELS_DEFAULT = [
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]

STABLE_MAX_STD_ROUGE = 0.05
STABLE_MAX_STD_BERT = 0.03
STABLE_MAX_STD_BLEURT = 0.05

NULL_PATCH_P = 95.0
NULL_MAJOR_P = 99.0
EPS = 1e-9


@dataclass
class BleurtBackend:
    name: str
    score_fn: Callable[[list[str], list[str]], list[float]]


def _try_bleurt_evaluate() -> BleurtBackend | None:
    try:
        import evaluate  # type: ignore

        metric = evaluate.load("bleurt", module_type="metric")
    except Exception:
        return None

    def score_fn(refs: list[str], cands: list[str]) -> list[float]:
        out = metric.compute(predictions=cands, references=refs)
        if isinstance(out, dict):
            scores = out.get("scores")
            if scores is None:
                # some versions return a single float key
                for v in out.values():
                    if hasattr(v, "__iter__") and not isinstance(v, (str, bytes)):
                        scores = v
                        break
        else:
            scores = out
        if scores is None:
            raise RuntimeError("BLEURT metric returned no scores")
        if isinstance(scores, np.ndarray):
            scores = scores.tolist()
        return [float(s) for s in scores]

    return BleurtBackend(name="evaluate_bleurt", score_fn=score_fn)


def load_bleurt() -> BleurtBackend | None:
    """Prefer HuggingFace `evaluate` BLEURT (Colab-friendly). TF-Hub paths omitted (fragile)."""
    return _try_bleurt_evaluate()


# -----------------------------------------------------------------------------
# JSONL I/O
# -----------------------------------------------------------------------------


def load_p0_by_sample(path: Path) -> tuple[dict[int, dict[int, str]], dict[int, str], int]:
    """sample_id -> variant_id -> output text; sample_id -> gold_label."""
    by_sv: dict[tuple[int, int], str] = {}
    gold: dict[int, str] = {}
    bad = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            try:
                sid = int(r["sample_id"])
                vid = int(r["variant_id"])
            except (KeyError, TypeError, ValueError):
                bad += 1
                continue
            txt = (r.get("model_output_raw") or "").strip()
            by_sv[(sid, vid)] = txt
            if "gold_label" in r and r["gold_label"]:
                gold[sid] = str(r["gold_label"])
    out: dict[int, dict[int, str]] = defaultdict(dict)
    for (sid, vid), txt in by_sv.items():
        out[sid][vid] = txt
    return dict(out), gold, bad


def load_edits_rows(path: Path) -> tuple[list[dict], int]:
    rows: list[dict] = []
    bad = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                bad += 1
    return rows, bad


def pick_edit_output(rows: list[dict], edit_id: str, model_name: str) -> dict[int, str]:
    """sample_id -> chosen output text (version 2 preferred)."""
    by_sid: dict[int, list[tuple[int, dict]]] = defaultdict(list)
    for r in rows:
        if r.get("edit_id") != edit_id or r.get("model_name") != model_name:
            continue
        try:
            sid = int(r["sample_id"])
        except (KeyError, TypeError, ValueError):
            continue
        ver = int(r.get("version", 0))
        by_sid[sid].append((ver, r))
    chosen: dict[int, str] = {}
    for sid, lst in by_sid.items():
        lst.sort(key=lambda x: x[0])
        row = next((t[1] for t in lst if t[0] == 2), None)
        if row is None and lst:
            row = lst[-1][1]
        if row is None:
            continue
        chosen[sid] = (row.get("model_output_raw") or "").strip()
    return chosen


def edit_operator_for(rows: list[dict], edit_id: str) -> str:
    for r in rows:
        if r.get("edit_id") == edit_id:
            return str(r.get("edit_operator") or "")
    return ""


def debug_list_data_root(data_root: Path) -> None:
    """Print what exists under data_root / parents to debug missing JSONL."""
    print("--- debug: paths under /content/drive (if any) ---", file=sys.stderr)
    base = Path("/content/drive")
    if base.is_dir():
        try:
            for p in sorted(base.iterdir())[:30]:
                print(f"  {p}", file=sys.stderr)
        except OSError as e:
            print(f"  (cannot list {base}: {e})", file=sys.stderr)
    else:
        print(f"  {base} missing (Drive not mounted?)", file=sys.stderr)
    print(f"--- data_root exists: {data_root.is_dir()} -> {data_root} ---", file=sys.stderr)
    if data_root.is_dir():
        try:
            names = sorted(data_root.iterdir())
            print(f"  ({len(names)} entries) sample: {[x.name for x in names[:15]]}", file=sys.stderr)
        except OSError as e:
            print(f"  (cannot list: {e})", file=sys.stderr)


def discover_models_from_drive(data_root: Path) -> list[str]:
    """
    Infer model slugs from files on disk: XSum_edits_large_{slug}.jsonl +
    matching XSum_large_{slug}.jsonl. Avoids Colab/Jupyter argv bugs that can
    truncate --models (e.g. gemini-2.5- instead of gemini-2.5-pro).
    """
    ed_prefix, p0_prefix = "XSum_edits_large_", "XSum_large_"
    slugs: list[str] = []
    for p in sorted(data_root.glob(f"{ed_prefix}*.jsonl")):
        slug = p.name[len(ed_prefix) : -len(".jsonl")]
        if not slug:
            continue
        p0 = data_root / f"{p0_prefix}{slug}.jsonl"
        if p0.is_file():
            slugs.append(slug)
    return slugs


def edit_id_intersection(data_root: Path, models: list[str]) -> list[str]:
    inter: set[str] | None = None
    for m in models:
        p = data_root / f"XSum_edits_large_{m}.jsonl"
        if not p.is_file():
            raise FileNotFoundError(f"Missing edits file: {p}")
        eids: set[str] = set()
        rows, _ = load_edits_rows(p)
        for r in rows:
            if "edit_id" in r:
                eids.add(str(r["edit_id"]))
        inter = eids if inter is None else (inter & eids)
    assert inter is not None
    return sorted(inter)


# -----------------------------------------------------------------------------
# Metrics
# -----------------------------------------------------------------------------
def rouge_l_f1(scorer: rouge_scorer.RougeScorer, ref: str, cand: str) -> float:
    ref = (ref or "").strip()
    cand = (cand or "").strip()
    if not ref and not cand:
        return 1.0
    return float(scorer.score(ref, cand)["rougeL"].fmeasure)


def batch_bertscore_f1(refs: list[str], cands: list[str]) -> list[float]:
    from bert_score import score as bert_score_fn

    if not refs:
        return []
    _, _, f1 = bert_score_fn(cands, refs, lang="en", verbose=False)
    arr = f1.detach().cpu().numpy() if hasattr(f1, "detach") else np.asarray(f1, dtype=np.float64)
    return [float(x) for x in arr]


def compute_metric_vectors_for_sample(
    texts: list[str],
    gold: str,
    scorer_r: rouge_scorer.RougeScorer,
    bleurt: BleurtBackend | None,
    rouge_vals: list[float],
    bert_vals: list[float],
    bleurt_vals: list[float | None],
) -> None:
    """Fills rouge_vals, bert_vals, bleurt_vals (same length as `texts`)."""
    refs = [gold] * len(texts)
    rouge_vals.clear()
    bert_vals.clear()
    bleurt_vals.clear()
    for t in texts:
        rouge_vals.append(rouge_l_f1(scorer_r, gold, t))
    bert_vals.extend(batch_bertscore_f1(refs, texts))
    if bleurt is not None:
        try:
            bleurt_vals.extend(bleurt.score_fn(refs, texts))
        except Exception:
            bleurt_vals.extend([None] * len(texts))
    else:
        bleurt_vals.extend([None] * len(texts))


def pairwise_abs_diffs(vals: list[float]) -> list[float]:
    out: list[float] = []
    n = len(vals)
    for i in range(n):
        for j in range(i + 1, n):
            out.append(abs(vals[i] - vals[j]))
    return out


def percentile_thresholds(null_deltas: list[float]) -> tuple[float, float]:
    if len(null_deltas) < 1:
        return float("nan"), float("nan")
    arr = np.asarray(null_deltas, dtype=np.float64)
    patch = float(np.percentile(arr, NULL_PATCH_P))
    major = float(np.percentile(arr, NULL_MAJOR_P))
    if major <= patch + EPS:
        major = 2.0 * patch
    return patch, major


def label_from_delta(delta: float, patch_t: float, major_t: float) -> str:
    if not (np.isfinite(delta) and np.isfinite(patch_t) and np.isfinite(major_t)):
        return ""
    if delta <= patch_t:
        return "PATCH"
    if delta <= major_t:
        return "MINOR"
    return "MAJOR"


def label_from_impact(impact: float) -> str:
    if not np.isfinite(impact):
        return ""
    if impact <= 0.5:
        return "PATCH"
    if impact <= 1.0:
        return "MINOR"
    return "MAJOR"


def conservative_label(labels: list[str]) -> str:
    labs = [x for x in labels if x]
    if not labs:
        return ""
    if all(x == "PATCH" for x in labs):
        return "PATCH"
    if sum(1 for x in labs if x == "MAJOR") >= 2:
        return "MAJOR"
    return "MINOR"


def disagreement_metrics_flag(labels: list[str]) -> bool:
    labs = [x for x in labels if x]
    return len(set(labs)) > 1


# -----------------------------------------------------------------------------
# Main pipeline
# -----------------------------------------------------------------------------
def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="XSum SemVer empirical labels (ROUGE + BERTScore + BLEURT)")
    parser.add_argument(
        "--data-root",
        type=Path,
        default=None,
        help=f"Folder with XSum jsonl (default: <MyDrive>/xsum after mount, or XSUM_DATA_ROOT, or {DEFAULT_DATA_ROOT})",
    )
    parser.add_argument("--out-subdir", type=str, default=DEFAULT_OUT_REL)
    parser.add_argument(
        "--models",
        type=str,
        default=",".join(MODELS_DEFAULT),
        help="Comma-separated model_name suffixes (filenames XSum_*_{model}.jsonl)",
    )
    parser.add_argument("--skip-drive-mount", action="store_true")
    parser.add_argument(
        "--no-discover-models",
        action="store_true",
        help="Do not scan data-root for XSum_* jsonl; use --models string only.",
    )
    # Colab/Jupyter kernels pass extra argv (e.g. -f connection.json); ignore them.
    args, _unknown = parser.parse_known_args()

    # CRITICAL (Colab): mount Drive BEFORE mkdir under /content/drive (or /content/gdrive).
    colab_mydrive: Path | None = None
    if not args.skip_drive_mount:
        colab_mydrive = mount_colab_drive_mydrive()

    env_data = os.environ.get("XSUM_DATA_ROOT")
    if env_data:
        data_root = Path(env_data)
    elif args.data_root is not None:
        data_root = args.data_root
    elif colab_mydrive is not None:
        data_root = colab_mydrive / "xsum"
    else:
        data_root = DEFAULT_DATA_ROOT

    out_dir = data_root / args.out_subdir
    out_dir.mkdir(parents=True, exist_ok=True)

    explicit = [m.strip() for m in args.models.split(",") if m.strip()]
    discovered: list[str] = []
    if not args.no_discover_models and data_root.is_dir():
        discovered = discover_models_from_drive(data_root)
        if discovered:
            models = discovered
            print(f"Models (from Drive filenames under {data_root}): {models}")
        else:
            debug_list_data_root(data_root)
            raise SystemExit(
                f"No paired XSum JSONL in {data_root}.\n"
                "  • If using Colab: mount Drive in a cell *before* this script runs, and do not "
                "create folders under /content/drive until after mount.\n"
                "  • Expected files like: XSum_edits_large_gemini-2.5-pro.jsonl and "
                "XSum_large_gemini-2.5-pro.jsonl\n"
                "  • Or set --data-root / correct path, or --no-discover-models if files use a custom layout."
            )
    elif args.no_discover_models:
        models = explicit or list(MODELS_DEFAULT)
        print(f"Models (--no-discover-models): {models}")
    else:
        debug_list_data_root(data_root)
        raise SystemExit(
            f"data_root is not a directory: {data_root}\n"
            "Mount Google Drive first or pass --data-root to your xsum folder."
        )

    print(f"Data root: {data_root}")
    print(f"Output dir: {out_dir}")

    bleurt = load_bleurt()
    bleurt_ok = bleurt is not None
    if bleurt_ok:
        print(f"BLEURT backend: {bleurt.name}")
    else:
        warnings.warn(
            "BLEURT could not be loaded (evaluate/tfhub). Continuing with ROUGE-L + BERTScore only.",
            stacklevel=1,
        )

    scorer_r = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=True)

    edit_ids = edit_id_intersection(data_root, models)
    print(f"Edit intersection count: {len(edit_ids)}")

    # Per-model caches: sample_id -> dict with arrays
    stability_rows: list[dict[str, Any]] = []
    threshold_rows: list[dict[str, Any]] = []
    label_rows: list[dict[str, Any]] = []

    for model in tqdm(models, desc="models"):
        p0_path = data_root / f"XSum_large_{model}.jsonl"
        ed_path = data_root / f"XSum_edits_large_{model}.jsonl"
        if not p0_path.is_file():
            raise FileNotFoundError(p0_path)

        p0_by_sample, p0_gold, bad_p0 = load_p0_by_sample(p0_path)
        edit_rows, bad_ed = load_edits_rows(ed_path)
        if bad_p0 or bad_ed:
            print(f"  [{model}] skipped bad JSON rows: P0={bad_p0}, edits={bad_ed}")

        # Precompute all P0 metric scores per (sample_id, variant)
        sample_metrics: dict[int, dict[str, Any]] = {}
        all_sids = sorted(p0_by_sample.keys())

        for sid in tqdm(all_sids, desc=f"P0 metrics {model}", leave=False):
            vmap = p0_by_sample[sid]
            if sid not in p0_gold:
                continue
            gold = p0_gold[sid]
            vids = sorted(vmap.keys())
            texts = [vmap[vid] for vid in vids]
            if len(texts) < 2:
                continue
            rouge_l: list[float] = []
            bert_l: list[float] = []
            bleurt_l: list[float | None] = []
            compute_metric_vectors_for_sample(
                texts, gold, scorer_r, bleurt, rouge_l, bert_l, bleurt_l
            )
            bleurt_f = [float(x) for x in bleurt_l if x is not None]
            sample_metrics[sid] = {
                "variant_ids": vids,
                "rouge": rouge_l,
                "bertscore": bert_l,
                "bleurt": bleurt_l,
                "mean_rouge": float(np.mean(rouge_l)),
                "std_rouge": float(np.std(rouge_l, ddof=1)) if len(rouge_l) > 1 else 0.0,
                "mean_bert": float(np.mean(bert_l)),
                "std_bert": float(np.std(bert_l, ddof=1)) if len(bert_l) > 1 else 0.0,
                "mean_bleurt": float(np.mean(bleurt_f)) if bleurt_f else float("nan"),
                "std_bleurt": float(np.std(bleurt_f, ddof=1))
                if len(bleurt_f) > 1
                else (0.0 if bleurt_f else float("nan")),
            }

        # Stability
        stable_sids: list[int] = []
        noisy_sids: list[int] = []
        for sid, sm in sample_metrics.items():
            sr = sm["std_rouge"]
            sb = sm["std_bert"]
            stb = sm["std_bleurt"]
            stable = sr < STABLE_MAX_STD_ROUGE and sb < STABLE_MAX_STD_BERT
            if bleurt_ok:
                has_any_bleurt = any(x is not None for x in sm["bleurt"])
                if has_any_bleurt and np.isfinite(stb):
                    stable = stable and (stb < STABLE_MAX_STD_BLEURT)
            if stable:
                stable_sids.append(sid)
            else:
                noisy_sids.append(sid)

            stability_rows.append(
                {
                    "model_name": model,
                    "sample_id": sid,
                    "mean_rougeL": sm["mean_rouge"],
                    "std_rougeL": sr,
                    "mean_bertscore": sm["mean_bert"],
                    "std_bertscore": sb,
                    "mean_bleurt": sm["mean_bleurt"],
                    "std_bleurt": stb if bleurt_ok else float("nan"),
                    "is_stable": stable,
                }
            )

        # Null distributions (pairwise abs diffs on stable samples)
        null_rouge: list[float] = []
        null_bert: list[float] = []
        null_bleurt: list[float] = []
        for sid in stable_sids:
            sm = sample_metrics.get(sid)
            if not sm:
                continue
            null_rouge.extend(pairwise_abs_diffs(sm["rouge"]))
            null_bert.extend(pairwise_abs_diffs(sm["bertscore"]))
            bl = [float(x) for x in sm["bleurt"] if x is not None]
            if len(bl) >= 2:
                null_bleurt.extend(pairwise_abs_diffs(bl))

        pr, mr = percentile_thresholds(null_rouge)
        pb, mb = percentile_thresholds(null_bert)
        pbl, mbl = percentile_thresholds(null_bleurt) if (bleurt_ok and null_bleurt) else (float("nan"), float("nan"))

        for metric, patch_t, major_t, null_list in (
            ("rougeL", pr, mr, null_rouge),
            ("bertscore", pb, mb, null_bert),
            ("bleurt", pbl, mbl, null_bleurt),
        ):
            if metric == "bleurt" and not bleurt_ok:
                continue
            if metric == "bleurt" and not null_list:
                continue
            threshold_rows.append(
                {
                    "model_name": model,
                    "metric": metric,
                    "patch_threshold": patch_t,
                    "major_threshold": major_t,
                    "n_null_pairs": len(null_list),
                }
            )

        major_r_eff = mr if np.isfinite(mr) and mr > EPS else EPS
        major_b_eff = mb if np.isfinite(mb) and mb > EPS else EPS
        major_bl_eff = mbl if (bleurt_ok and np.isfinite(mbl) and mbl > EPS) else float("nan")

        for eid in tqdm(edit_ids, desc=f"edits {model}", leave=False):
            op = edit_operator_for(edit_rows, eid)
            pprime = pick_edit_output(edit_rows, eid, model)

            d_rouge: list[float] = []
            d_bert: list[float] = []
            d_bleurt: list[float] = []

            for sid in stable_sids:
                sm = sample_metrics.get(sid)
                if not sm or sid not in p0_gold:
                    continue
                gold = p0_gold[sid]
                out = pprime.get(sid)
                if out is None:
                    continue
                mr_ = float(np.mean(sm["rouge"]))
                mb_ = float(np.mean(sm["bertscore"]))
                r_p = rouge_l_f1(scorer_r, gold, out)
                b_p = batch_bertscore_f1([gold], [out])[0]
                d_rouge.append(abs(r_p - mr_))
                d_bert.append(abs(b_p - mb_))
                if bleurt_ok and np.isfinite(major_bl_eff):
                    bl_mean = sm["mean_bleurt"]
                    if np.isfinite(bl_mean):
                        try:
                            assert bleurt is not None
                            blp = bleurt.score_fn([gold], [out])[0]
                            d_bleurt.append(abs(float(blp) - float(bl_mean)))
                        except Exception:
                            pass

            delta_r = float(np.mean(d_rouge)) if d_rouge else float("nan")
            delta_b = float(np.mean(d_bert)) if d_bert else float("nan")
            delta_bl = float(np.mean(d_bleurt)) if d_bleurt else float("nan")

            norm_r = delta_r / major_r_eff if np.isfinite(delta_r) else float("nan")
            norm_b = delta_b / major_b_eff if np.isfinite(delta_b) else float("nan")
            norm_bl = delta_bl / major_bl_eff if (np.isfinite(delta_bl) and np.isfinite(major_bl_eff)) else float("nan")

            norms = [norm_r, norm_b]
            if bleurt_ok and np.isfinite(norm_bl):
                norms.append(norm_bl)
            impact = float(np.mean([x for x in norms if np.isfinite(x)])) if any(
                np.isfinite(x) for x in norms
            ) else float("nan")

            lr = label_from_delta(delta_r, pr, mr)
            lb = label_from_delta(delta_b, pb, mb)
            lbl = label_from_delta(delta_bl, pbl, mbl) if (bleurt_ok and d_bleurt) else ""

            label_stable = label_from_impact(impact)
            cons_parts = [lr, lb]
            if lbl:
                cons_parts.append(lbl)
            label_cons = conservative_label(cons_parts)
            disc = disagreement_metrics_flag(cons_parts)

            row: dict[str, Any] = {
                "edit_id": eid,
                "model_name": model,
                "edit_operator": op,
                "n_stable_samples": len(stable_sids),
                "n_noisy_samples": len(noisy_sids),
                "delta_rougeL": delta_r,
                "delta_bertscore": delta_b,
                "delta_bleurt": delta_bl if bleurt_ok else float("nan"),
                "rouge_patch_threshold": pr,
                "rouge_major_threshold": mr,
                "bertscore_patch_threshold": pb,
                "bertscore_major_threshold": mb,
                "bleurt_patch_threshold": pbl if bleurt_ok else float("nan"),
                "bleurt_major_threshold": mbl if bleurt_ok else float("nan"),
                "norm_delta_rougeL": norm_r,
                "norm_delta_bertscore": norm_b,
                "norm_delta_bleurt": norm_bl if bleurt_ok else float("nan"),
                "impact_combined": impact,
                "label_rougeL": lr,
                "label_bertscore": lb,
                "label_bleurt": lbl if bleurt_ok else "",
                "label_stable": label_stable,
                "label_conservative": label_cons,
                "disagreement_metrics_flag": disc,
            }
            label_rows.append(row)

    # --- Write outputs ---
    df_labels = pd.DataFrame(label_rows)
    df_stab = pd.DataFrame(stability_rows)
    df_thr = pd.DataFrame(threshold_rows)

    df_labels.to_csv(out_dir / "xsum_semver_labels_bertscore_bleurt.csv", index=False)
    df_stab.to_csv(out_dir / "xsum_sample_stability.csv", index=False)
    df_thr.to_csv(out_dir / "xsum_thresholds.csv", index=False)

    # Label distribution (wide: one row per model + __overall__)
    dist_path = out_dir / "xsum_label_distribution.csv"
    dist_rows: list[dict[str, Any]] = []
    if not df_labels.empty and "label_stable" in df_labels.columns:
        for m in models:
            sub = df_labels[df_labels["model_name"] == m]
            vc = sub["label_stable"].value_counts()
            dist_rows.append(
                {
                    "model_name": m,
                    "count_PATCH": int(vc.get("PATCH", 0)),
                    "count_MINOR": int(vc.get("MINOR", 0)),
                    "count_MAJOR": int(vc.get("MAJOR", 0)),
                    "count_total": len(sub),
                }
            )
        vc_all = df_labels["label_stable"].value_counts()
        dist_rows.append(
            {
                "model_name": "__overall__",
                "count_PATCH": int(vc_all.get("PATCH", 0)),
                "count_MINOR": int(vc_all.get("MINOR", 0)),
                "count_MAJOR": int(vc_all.get("MAJOR", 0)),
                "count_total": len(df_labels),
            }
        )
    if not dist_rows:
        pd.DataFrame(
            columns=[
                "model_name",
                "count_PATCH",
                "count_MINOR",
                "count_MAJOR",
                "count_total",
            ]
        ).to_csv(dist_path, index=False)
    else:
        pd.DataFrame(dist_rows).to_csv(dist_path, index=False)

    # validity_report.md
    minor_count = int((df_labels["label_stable"] == "MINOR").sum()) if not df_labels.empty else 0
    minor_warn = minor_count < max(3, len(df_labels) // 50) if len(df_labels) else False

    lines = [
        "# XSum SemVer empirical labeling — validity report",
        "",
        "## Run summary",
        f"- **Models**: {len(models)} ({', '.join(models)})",
        f"- **edit_id count (intersection)**: {len(edit_ids)}",
        f"- **BLEURT available**: {'yes' if bleurt_ok else 'no'}",
        "",
        "## Stability (per model)",
        "",
    ]
    for m in models:
        sub = df_stab[df_stab["model_name"] == m]
        ns = int(sub["is_stable"].sum()) if len(sub) else 0
        nn = int((~sub["is_stable"]).sum()) if len(sub) else 0
        lines.append(f"- **{m}**: stable samples = {ns}, noisy = {nn}")

    lines.extend(
        [
            "",
            "## Label distribution (label_stable — combined impact)",
            "",
        ]
    )
    if not df_labels.empty:
        vc = df_labels["label_stable"].value_counts()
        for k, v in vc.items():
            lines.append(f"- {k}: {v}")
    lines.extend(
        [
            "",
            "## Methodology (short)",
            "",
            "1. For each sample, score every P0 variant against `gold_label` with ROUGE-L, BERTScore F1, and (if loaded) BLEURT.",
            "2. **Stable** samples: `std_rougeL < 0.05`, `std_bertscore < 0.03`, and when BLEURT is used `std_bleurt < 0.05`.",
            "3. **Null / calibration** on stable samples only: all pairwise `|score_i - score_j|` within P0 variants, per metric.",
            f"4. **Thresholds**: patch = {NULL_PATCH_P}th percentile; major = {NULL_MAJOR_P}th percentile; if major ≤ patch then major = 2×patch.",
            "5. **Edit delta** (per metric): on stable samples, mean of `|score(P′, gold) - mean(P0 scores)|`.",
            "6. **Normalized deltas**: `delta / major_threshold` per metric; **impact** = mean of available normalized deltas.",
            "7. **label_stable** (primary): PATCH if impact ≤ 0.5; MINOR if 0.5 < impact ≤ 1.0; MAJOR if impact > 1.0.",
            "8. **Per-metric labels** use raw delta vs patch/major thresholds; **label_conservative** uses majority-style rule on metric labels.",
            "",
        ]
    )
    if minor_warn:
        lines.append(
            "> **Warning**: MINOR count is very low relative to grid size — review thresholds, null sample size, or normalization."
        )
        lines.append("")
    if not bleurt_ok:
        lines.append(
            "> **Warning**: BLEURT was not available; metrics are ROUGE-L + BERTScore only. See install logs / try `pip install evaluate` and compatible TF."
        )
        lines.append("")

    (out_dir / "validity_report.md").write_text("\n".join(lines), encoding="utf-8")

    print("\nDone.")
    print(f"  Labels: {out_dir / 'xsum_semver_labels_bertscore_bleurt.csv'}")
    print(f"  Stability: {out_dir / 'xsum_sample_stability.csv'}")
    print(f"  Thresholds: {out_dir / 'xsum_thresholds.csv'}")
    print(f"  Distribution: {dist_path}")
    print(f"  Report: {out_dir / 'validity_report.md'}")


if __name__ == "__main__":
    main()
