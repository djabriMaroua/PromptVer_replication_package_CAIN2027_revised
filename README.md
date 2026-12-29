# PromptVer replication package

Anonymous package for the controlled-edit study and the repository study in
"PromptVer: Semantic Versioning for Evolving LLM Prompts" (CAIN 2027).
The replay scripts use stored outputs and do not call a model or need a key. Fresh model or repository execution requires the corresponding runtime and credentials.

This is the complete revised package: the XSum correction and revised analysis files are already integrated. No overlay or additional ZIP is needed. See `REVISION_NOTES.md` for the scope of the revision and verification.

`human_labels/` contains the pilot, revised-guideline round, and written second look. Run `python human_labels/analysis/human_analysis.py`; by default it reads the stored PromptVer judge predictions, not a table transcribed from the paper.

## promptver/

`promptver/` is the tool: judge (v4 prompt), decision rule, witness check, Git Notes storage, CLI `pv promptver check`. For the optional prototype tests, install the project and its development dependencies with `python -m pip install -e "promptver[dev]"` in a separate environment; then run `pytest promptver/tests`. These dependencies are not required for the table replay below.

Quick check (about 1 minute):
pytest promptver/tests/test_promptver.py promptver/tests/test_replay_paper_outputs.py

Earlier prompt drafts (v1-v3) are not included; only the final v4 judge is released.

## Requirements

Python 3.11 or later, plus the packages in `requirements.txt` (`numpy`, `scipy`).

## How to run

From this directory:

```text
python -m pip install -r requirements.txt
python analysis/run_all.py
python analysis/revision_audit.py
```

Each check prints `OK` or `MISMATCH`. The same text is written to
`analysis/results/summary.txt`. The project-clustered intervals use seed 42
and 10,000 resamples.

## Scope and calibration coverage

The paper evaluates the v4 compatibility judge, witness completeness check, and component scope; it also describes the Git Notes workflow. The frozen judge prompt requests `old_scope` for scope-dependent capability losses. The deterministic gate checks that either the OLD-use/NEW-rejection pair or OLD-capability/NEW-loss pair is populated; it does not separately require a non-empty scope field or establish semantic correctness. The prototype also contains the risk model, FastAPI dashboard, eight-component YAML schema, and E1–E20 operator inventory; these are broader prototype features, not evaluated contributions of this paper. The controlled-study operator implementations and stored jobs belong to `study1/`; do not confuse that catalog with the prototype's semantic-diff inventory.

- Controlled edits (manually designed, without LLM generation): 41 TREC, 41 DBPedia, 38 XSum, and 36 SchemaBench. The first three sets have one recorded edit operator per pair; the OLD/NEW component data and model-specific jobs are in `study1/jobs/`. The TREC/DBPedia pair files are in `study1/edits/`. SchemaBench mutations are stored in `study1/base_prompts/schemabench/edit_pairs.jsonl`.
- The sensitivity experiment in `study1/thresholds/sensitivity_q30/` used MeetingBank as an earlier summarization stand-in, not as a fifth task in the paper. The classification sensitivity grid is incomplete (e.g. only 11 DBPedia/Gemini Pro variants from IDs 0–29 in `p0_variant_eval/`). The frozen classification thresholds/references are supplied; the README of that sensitivity analysis lists its deviations and excluded cells.
- XSum has its own calibration files, **not** in `study1/noise/executor_outputs/p0_variant_eval/`: `study1/noise/rewordings/xsum_variants.jsonl` contains 30 variant texts; `study1/executor_outputs/XSum_large_gemini-2.5-{pro,flash,flash-lite}.jsonl` contain 1,500 rows each (50 samples × 30 variants, all with matching variant hashes). The three paired `XSum_edits_large_*.jsonl` files contain edited generations. The script `study1/thresholds/code/xsum_semver_labeling_bertscore_bleurt.py` computes the XSum calibration from stable P0 inputs, and the stored CSV `study1/metrics/xsum_semver_labels_bertscore_bleurt.csv` has 114 labels. They match all 114 XSum entries in the frozen unified reference. The supplied impact rule disagrees with 30 stored labels (all MAJOR; 18 PATCH and 12 MINOR under the intended rule). The author confirmed there was no additional rule. The original metric CSV and unified reference remain unchanged for audit. Run `python analysis/correct_xsum_reference.py` (also run by `analysis/run_all.py`) to derive `study1/metrics/xsum_semver_labels_corrected.csv`, `study1/metrics/xsum_label_corrections.csv`, and `study1/reference/unified_empirical_reference_corrected.jsonl`. The latter is the authoritative reference for the revised paper. All 114 XSum impact scores match the mean of the two stored normalized metrics. No raw metric rescore or LLM call was performed. `analysis/revision_audit.py` compares the historical and corrected references and verifies the derivative. The 94-observation full TEST contains 17 SchemaBench observations; the pure drift TEST has 77 observations. No BLEURT scores were used in that stored CSV. The Llama P0 file has only variant 0 (31 rows, 22 errors), so no XSum/Llama drift reference was scored. A complete 30-rewording grid across every task/model is not claimed; SchemaBench uses its separate contract reference. Metric recomputation from raw XSum generations requires the metric dependencies; `analysis/run_all.py` replays stored labels rather than recalculating ROUGE/BERTScore.

## Repository case selection and annotation

`study2/reference/REFERENCE_MANIFEST.json` and `EMPIRICAL_GROUND_TRUTH.csv` identify the frozen 44-case sample from 15 projects. There are 16 core cases (GPTME-01 and ZED-01 had no frozen label and were excluded), 3 Gemini extension cases, 11 targeted cases (TGT) and 14 second-batch targeted cases (TGT2). The two targeted batches used project context, provenance, witness strength, feasibility and leakage criteria; Batch 2 also responded to Batch 1's execution outcomes and favored tool/schema changes. Candidate documents record that PromptVer predictions were not inspected during candidate design. These are purposively selected real commits, not a representative random sample. Of 31 conclusive cases, 19 are TGT/TGT2 and 14 are from Cline (12 projects total). Selection and witness design records: `TARGETED_CANDIDATES.md`, `TARGETED_BATCH2_CANDIDATES.md`, `WITNESS_SUITE_V3.md` under `study2/reference/`. The final evidence file records planned and valid repetitions separately.

Two software engineers recruited from former classmates of one author had worked with AI models (one with LLM-based systems) and had no prior knowledge of PromptVer or how it worked. `human_labels/results/human_report.md` distinguishes pilot agreement (7/20 paired, κ=0.015; 11 A1 blanks), round 2 agreement (25/31, κ=0.708), and convergence (5/6, 30 final labels). Both GAIA-01 (human MAJOR, judge PATCH) and QWEN-01 (human MINOR, judge PATCH) were initially contested in round 2; the final labels are consensus-based, not independent one-round annotations. `human_labels/round2/answers/` contains the written reasons.

## Cost estimates, not invoices

The ablation log stores 528 successful GPT-4o calls (176 decisions with three votes), 3,704,340 input and 138,404 output tokens. `analysis/cost.py` records the assumed rates ($2.50/$10.00 per million input/output tokens for GPT-4o, $2.00/$8.00 for GPT-4.1); the derived estimates are $10.64 total, about $0.06 per decision, and $0.08 median for the 14 Targeted Batch 2 execution cases. These are not measured charges. The latter median is specific to Batch 2, the repository cohort with recorded token costs; the latency median is 2.87 minutes, calls median 80. See `study2/costs/TARGETED_BATCH2_EXECUTION_COSTS.csv` and `analysis/cost_summary.py`.

## Layout

| Folder | Contents |
|---|---|
| `study1/` | Base prompts, 156 edits, SchemaBench contract labels, rewordings, executor outputs, metrics, thresholds, DEV/VALIDATION/TEST split |
| `study2/` | 44 repository cases, probes, harness, run logs, costs, frozen focal-use reference |
| `judge_outputs/` | Three-vote judge logs for PromptVer and the model baselines |
| `baselines/` | B0, B1, B1.5, B2, B3 prompts, code, and predictions |
| `ablation/` | C0–C3 prompts and outputs |
| `analysis/` | One script per table |

## Paper claim → file → script

| Paper claim | File | Script |
|---|---|---|
| 588 observations, 63 without outcome, 16 inconclusive, 509 scored; DEV 310 / VALIDATION 105 / TEST 94 (30 edits) | `study1/jobs/`, `study1/reference/unified_empirical_reference_corrected.jsonl`, `study1/split/` | `analysis/study1_counts.py` |
| SchemaBench 92 scored (30 breaks, 18 extensions, 44 equivalent); contract subset 82; PromptVer 62, B1 61, B1.5 62, B2 43, B3 61, B0 34 | `study1/schemabench_contract/schema_empirical_labels_v5.jsonl`, `judge_outputs/study1/promptver/`, `baselines/b0` through `baselines/b3` | `analysis/schemabench_scores.py` |
| 31 conclusive of 44 (16 PATCH, 8 MINOR, 7 MAJOR); correct counts; MAJOR P=R=1; McNemar tests; clustered gains vs B1 and B0 | `study2/reference/EMPIRICAL_GROUND_TRUTH.csv`, `judge_outputs/study2/baselines/repository_baseline_raw.jsonl` | `analysis/repository_scores.py` |
| Witness/scope C0 24, C1 25, C2 25, C3 26 of 31 | `ablation/outputs/ABLATION_RESULTS.csv` | `analysis/witness_scope.py` |
| 417 drift rows; agreements; TEST accuracies; 43 of 120 free-text edits differ across executors; 77 free-text TEST rows; corrected RQ3 CI | `study1/reference/unified_empirical_reference_corrected.jsonl`, `study1/split/test_keys.jsonl`, baseline prediction files | `analysis/rq3_drift.py` |
| Judge votes agree on 546/588 controlled observations and 41/44 repository cases | `judge_outputs/study1/promptver/PROMPTVER_V4_SYNTHETIC_RAW.jsonl`, `judge_outputs/study2/promptver/PROMPTVER_V4_PREDICTIONS.jsonl` | `analysis/judge_agreement.py` |
| Judge 528 calls and token totals; repository median calls and minutes | `judge_outputs/ablation/CALLS.jsonl`, `study2/costs/TARGETED_BATCH2_EXECUTION_COSTS.csv` | `analysis/cost_summary.py` |

Dollar amounts are derived from logged tokens and assumed rates, not stored invoice amounts. See `MISSING.md`. Source repositories and commit pairs are in `LICENSES.md`.
