# P0 Q=30 sensitivity, witness partition, and noise floor

## Model tier classification

- **gemini-2.5-pro** → **large** tier.
- **gemini-2.5-flash** → **mid** tier.
- **gemini-2.5-flash-lite** → **mid** tier.
- **llama-3.1-8b-instant** → **mid** tier (instruction-tuned 8B; original protocol referenced Llama-3.2-1B/3B for small tier).

## Deviations from original protocol (explicit)

- **MeetingBank** in place of XSum (generation / summarization cell).
- **bert_score** uses `rescale_with_baseline=False` (required; rescale can degenerate S).
- **Q=30** paraphrase variants; analysis uses v ∈ {0,…,29} only (extra files ignored).
- **Llama-3.1-8B-instant** tier: classified as **mid** as above.

## Exclusion rules (section 4.6)

Classification: **drop_chance** if P0 (variant 0) accuracy ≤ chance; **drop_parse** if parse-failure rate > 50%; **drop_noisy** if fraction of samples with S > 0.30 exceeds 80%.
If multiple, verdict priority is **parse > chance > noisy** (single code per cell; see notes for detail).
MeetingBank: P0 chance rule skipped; **drop_parse** if empty output rate > 50%; **drop_noisy** as above.

## Exclusion verdicts (per cell)

- **DBPedia** / **gemini-2.5-flash**: `pass` — notes: —.
- **DBPedia** / **gemini-2.5-flash-lite**: `pass` — notes: —.
- **DBPedia** / **gemini-2.5-pro**: `pass` — notes: missing 19 variant file(s).
- **DBPedia** / **llama-3.1-8b-instant**: `pass` — notes: —.
- **MeetingBank** / **gemini-2.5-flash**: `drop_noisy` — notes: frac S>0.3 97.00% > 80%; missing 28 variant file(s).
- **MeetingBank** / **gemini-2.5-flash-lite**: `drop_noisy` — notes: frac S>0.3 100.00% > 80%; missing 29 variant file(s).
- **MeetingBank** / **gemini-2.5-pro**: `drop_noisy` — notes: frac S>0.3 100.00% > 80%; missing 29 variant file(s).
- **MeetingBank** / **llama-3.1-8b-instant**: `drop_parse` — notes: parse_failure_rate 84.50% > 50% (empty output); frac S>0.3 100.00% > 80%; missing 18 variant file(s).
- **TREC** / **gemini-2.5-flash**: `pass` — notes: —.
- **TREC** / **gemini-2.5-flash-lite**: `pass` — notes: —.
- **TREC** / **gemini-2.5-pro**: `pass` — notes: —.
- **TREC** / **llama-3.1-8b-instant**: `pass` — notes: —.

## Stable witness fractions (S below thresholds)

| dataset | model | S<0.05 | S<0.10 | S<0.15 | S<0.20 |
|---|---|---:|---:|---:|---:|
| DBPedia | gemini-2.5-flash | 96.43% | 96.43% | 96.43% | 96.43% |
| DBPedia | gemini-2.5-flash-lite | 89.29% | 92.86% | 92.86% | 92.86% |
| DBPedia | gemini-2.5-pro | 100.00% | 100.00% | 100.00% | 100.00% |
| DBPedia | llama-3.1-8b-instant | 53.57% | 67.86% | 71.43% | 75.00% |
| MeetingBank | gemini-2.5-flash | 0.00% | 3.00% | 3.00% | 3.00% |
| MeetingBank | gemini-2.5-flash-lite | 0.00% | 0.00% | 0.00% | 0.00% |
| MeetingBank | gemini-2.5-pro | 0.00% | 0.00% | 0.00% | 0.00% |
| MeetingBank | llama-3.1-8b-instant | 0.00% | 0.00% | 0.00% | 0.00% |
| TREC | gemini-2.5-flash | 63.33% | 70.00% | 76.67% | 83.33% |
| TREC | gemini-2.5-flash-lite | 30.00% | 43.33% | 50.00% | 56.67% |
| TREC | gemini-2.5-pro | 80.00% | 86.67% | 90.00% | 96.67% |
| TREC | llama-3.1-8b-instant | 0.00% | 6.67% | 10.00% | 13.33% |

## Noise floor (for empirical SemVer threshold calibration)

Interpretation: **PATCH** should align with the natural noise on stable witnesses (e.g. flip rate on S<0.10, or BERTScore drift for MeetingBank). **MAJOR** should exceed **2×** that base noise so real edits are distinguishable from rephrase noise.

| dataset | model | noise_flip_rate_all | noise_flip_rate_stable | noise_delta_F1_max | noise_delta_F1_std | noise_bertscore_drift_all | noise_bertscore_drift_stable | n_samples | n_stable_samples | patch_threshold_flip | major_threshold_flip | patch_threshold_dF1 | major_threshold_dF1 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DBPedia | gemini-2.5-flash | 0.022167487684729065 | 0.0 | 0.03809523809523807 | 0.018981823966569125 | nan | nan | 28 | 27 | 0.0 | 0.0 | 0.018981823966569125 | 0.03796364793313825 |
| DBPedia | gemini-2.5-flash-lite | 0.03694581280788178 | 0.002652519893899204 | 0.10952380952380958 | 0.026540306807238838 | nan | nan | 28 | 26 | 0.002652519893899204 | 0.005305039787798408 | 0.026540306807238838 | 0.053080613614477676 |
| DBPedia | gemini-2.5-pro | 0.0 | 0.0 | 0.2238095238095239 | 0.06748111045311855 | nan | nan | 28 | 28 | 0.0 | 0.0 | 0.06748111045311855 | 0.1349622209062371 |
| DBPedia | llama-3.1-8b-instant | 0.1416256157635468 | 0.009074410163339383 | 0.20714285714285718 | 0.06034516919167246 | nan | nan | 28 | 19 | 0.009074410163339383 | 0.018148820326678767 | 0.06034516919167246 | 0.12069033838334492 |
| MeetingBank | gemini-2.5-flash | nan | nan | nan | nan | 0.07155927022298181 | 0.07155927022298181 | 100 | 3 | nan | nan | 0.07155927022298181 | 0.14311854044596362 |
| MeetingBank | gemini-2.5-flash-lite | nan | nan | nan | nan | nan | nan | 92 | 0 | nan | nan | nan | nan |
| MeetingBank | gemini-2.5-pro | nan | nan | nan | nan | nan | nan | 97 | 0 | nan | nan | nan | nan |
| MeetingBank | llama-3.1-8b-instant | nan | nan | nan | nan | 0.9250279028068769 | nan | 100 | 0 | nan | nan | nan | nan |
| TREC | gemini-2.5-flash | 0.08160919540229884 | 0.003284072249589491 | 0.1544612794612794 | 0.03281159612090467 | nan | nan | 30 | 21 | 0.003284072249589491 | 0.006568144499178982 | 0.03281159612090467 | 0.06562319224180933 |
| TREC | gemini-2.5-flash-lite | 0.26091954022988506 | 0.010610079575596816 | 0.2909265452743713 | 0.06796702128977872 | nan | nan | 30 | 13 | 0.010610079575596816 | 0.021220159151193633 | 0.06796702128977872 | 0.13593404257955743 |
| TREC | gemini-2.5-pro | 0.029885057471264367 | 0.002652519893899204 | 0.11557239057239066 | 0.02428054231070111 | nan | nan | 30 | 26 | 0.002652519893899204 | 0.005305039787798408 | 0.02428054231070111 | 0.04856108462140222 |
| TREC | llama-3.1-8b-instant | 0.33448275862068966 | 0.034482758620689655 | 0.5193602693602692 | 0.14394124981877898 | nan | nan | 30 | 2 | 0.034482758620689655 | 0.06896551724137931 | 0.14394124981877898 | 0.28788249963755796 |

**dF1 calibration (classification):** `patch_threshold_dF1` = `noise_delta_F1_std`. `major_threshold_dF1` = 2× `noise_delta_F1_std`. If the spread is dominated by a single outlier, also consult `noise_delta_F1_max` in the table. **Flip** PATCH/MAJOR = `noise_flip_rate_stable` / 2×. **MeetingBank:** use `noise_bertscore_drift_*` and the PATCH/MAJOR dF1 columns (mirrors drift stable ×2).

## Run notes (schema, missing variants)

```
=== DBPedia / gemini-2.5-flash ===


=== DBPedia / gemini-2.5-flash-lite ===


=== DBPedia / gemini-2.5-pro ===
missing_variant_files: [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]
samples_with_fewer_than_30_variants: 28 (see n_variants_used)

=== DBPedia / llama-3.1-8b-instant ===


=== MeetingBank / gemini-2.5-flash ===
missing_variant_files: [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21]...
samples_with_fewer_than_30_variant_slots: 100 (see n_variants_used)

=== MeetingBank / gemini-2.5-flash-lite ===
missing_variant_files: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]...
samples_with_fewer_than_30_variant_slots: 92 (see n_variants_used)

=== MeetingBank / gemini-2.5-pro ===
missing_variant_files: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]...
samples_with_fewer_than_30_variant_slots: 97 (see n_variants_used)

=== MeetingBank / llama-3.1-8b-instant ===
missing_variant_files: [12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29]
samples_with_fewer_than_30_variant_slots: 100 (see n_variants_used)

=== TREC / gemini-2.5-flash ===


=== TREC / gemini-2.5-flash-lite ===


=== TREC / gemini-2.5-pro ===


=== TREC / llama-3.1-8b-instant ===

```

## Library versions (runtime)

- Python: 3.11.9
- pandas: 2.3.3
- numpy: 1.26.4
- scikit-learn: 1.8.0
- matplotlib: 3.10.8
- bert_score (bert-score): 0.3.12
