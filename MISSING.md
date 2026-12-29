# Missing from this package and replay limitations

No missing data were reconstructed or invented. The PromptVer source (`promptver/`) and anonymized human labels (`human_labels/`) **are included**.

## Intentionally not included / incomplete

- The full MeetingBank raw generation archive (about 360 MB) is not included. Some variant output files and 30 rewording texts are present. MeetingBank was an earlier sensitivity-analysis stand-in, not a task in the paper.
- Full SchemaBench upstream dump and separate 30-variant rewording files for SchemaBench; its supplied contract data use a different reference procedure.
- Full third-party checkouts, virtual environments, `.git`, and `.env`; Cline runtime homes and bundled executable (local paths, logs and caches). Stored harness wrappers/runners are supplied; live execution requires restoring dependencies and credentials.
- Upstream project license texts (project/file/commit provenance is listed in `LICENSES.md`).
- Earlier PromptVer judge drafts v1–v3; the final v4 is released. The controlled-edit catalog includes imports from historical modules (e.g. MeetingBank builders) not all supplied. The frozen OLD/NEW jobs and stored results are the authoritative replay inputs, rather than a guarantee that regenerating every historical edit from the catalog is possible.
- Complete classification rewording grids: the sensitivity directory has partial coverage in some cells. Do not claim all four paper tasks were executed with 30 rewordings for every executor. See `study1/thresholds/sensitivity_q30/README.md` for deviations.
- XSum rewording **outputs are present** in `study1/executor_outputs/XSum_large_gemini-2.5-{pro,flash,flash-lite}.jsonl` (30 variants × 50 samples each), not in the classification sensitivity directory. The XSum/Llama P0 file has variant 0 only and 22 errors among 31 rows; no calibrated XSum/Llama reference is included. `study1/metrics/xsum_semver_labels_bertscore_bleurt.csv` supplies the 114 stored XSum labels and thresholds; `delta_bleurt` is blank. Recomputing BERTScore/ROUGE-L from text requires separate metric dependencies. The replay checks use stored references, not a fresh full recalibration. The author confirmed no additional rule was intended. The 30 inconsistent XSum labels were corrected deterministically from stored impact values; original files are retained. `analysis/correct_xsum_reference.py` generates the corrected metric CSV, 30-row change log, and corrected unified reference. `analysis/run_all.py` uses the corrected reference for the revised paper; `analysis/revision_audit.py` verifies the correction and historical comparison.
- The source rate schedule is not an invoice: assumed rates are in `analysis/cost.py`. The stored log contains 528 successful calls and token totals (3,704,340 input, 138,404 output). The estimated $10.64 total and $0.06 per three-vote decision are calculated, not measured charges. For the 14 targeted batch-2 cases, the CSV contains call counts, latency, and tokens; $0.08 is a derived median using the assumed GPT-4.1 rates. No dollar invoices are supplied.
- Drift names none/moderate/large are presentation aliases for stored PATCH/MINOR/MAJOR drift labels, not contract labels.

See `README.md` for exact paths and scope. Additional prototype features (risk prediction, dashboard, E1–E20 inventory) are not evaluated by this paper.
