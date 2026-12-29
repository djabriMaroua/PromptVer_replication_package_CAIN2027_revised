# CAIN ablation summary

STATUS: OBSERVED

Experiment `cain2027-repository-c0c3-v2`. Primary labels are the model's explicit PATCH, MINOR, or MAJOR tokens. Witness text was stored separately and was not used to change those labels. The denominator is the existing 31 conclusive cases. The 13 inconclusive cases were called and are excluded.

## Calls

528 of 528 calls succeeded, including the 12 smoke-test calls for `TGT2-VIBE-NOINSTR`, which were not repeated. Deployment `<ANON>`. Every response returned model `gpt-4o-2024-11-20`. Prompt tokens: 3,704,340. Completion tokens: 138,404. No failed calls, snapshot changes, or parse failures.

## Observed cell scores

| Cell | Correct | Accuracy | Macro-F1 | MAJOR precision | MAJOR recall | PATCH precision | PATCH recall |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C0 | 24/31 | 0.774 | 0.794 | 0.875 | 1.000 | 1.000 | 0.562 |
| C1 | 25/31 | 0.806 | 0.815 | 0.778 | 1.000 | 1.000 | 0.625 |
| C2 | 25/31 | 0.806 | 0.832 | 1.000 | 1.000 | 1.000 | 0.625 |
| C3 | 26/31 | 0.839 | 0.859 | 1.000 | 1.000 | 1.000 | 0.688 |

Every cell classified all 7 reference MAJOR cases as MAJOR and all 8 reference MINOR cases as MINOR. Every error is a reference PATCH case. C0 has one false MAJOR (`TGT-CLINE-NOACT`). C1 has two (`TGT-CLINE-NOACT`, `TGT-AIDER-NOLINE`). C2 and C3 have none.

## Observed paired differences

Differences are factor-on minus factor-off. Intervals are project-clustered, seed 42, 10,000 replicates. Exact McNemar tests are two-sided on accuracy-discordant cases.

| Contrast | What it isolates | Accuracy difference | Clustered 95% interval | Discordant accuracy | McNemar p | Label disagreements |
| --- | --- | --- | --- | --- | --- | --- |
| C2 − C0 | Witness instruction, no scope | +0.032 | 0.000 to 0.057 | 1–0 | 1.000 | TGT-CLINE-NOACT |
| C3 − C1 | Witness instruction, with scope | +0.032 | −0.091 to 0.227 | 3–2 | 1.000 | OH-001, LETTA-01, TGT-CLINE-NOACT, TGT-CLINE-NOCLEAN, TGT-AIDER-NOLINE |
| C1 − C0 | Scope, no witness instruction | +0.032 | −0.125 to 0.143 | 2–1 | 1.000 | OH-001, TGT-CLINE-NOCLEAN, TGT-AIDER-NOLINE |
| C3 − C2 | Scope, with witness instruction | +0.032 | 0.000 to 0.167 | 1–0 | 1.000 | LETTA-01 |

On this sample, adding the witness instruction raised MAJOR precision from 0.875 to 1.000 without scope, and from 0.778 to 1.000 with scope. MAJOR recall stayed 1.000 in both contrasts. The false-MAJOR rate fell from 0.042 to 0.000 without scope, and from 0.083 to 0.000 with scope. Those precision intervals include 0, and 1,144 of 10,000 precision replicates were undefined because the resample contained no predicted MAJOR.

Adding scope did not change MAJOR recall. Without the witness instruction it lowered MAJOR precision from 0.875 to 0.778. With the witness instruction MAJOR precision stayed 1.000. The only scope disagreement under the witness instruction is `LETTA-01` (C2 MINOR, C3 PATCH).

The McNemar p-values are 1.000 because the discordant counts are 1–0 or 3–2. Those counts sit at the center of the binomial distribution, so the two-sided exact test does not reject equal accuracy.

## C3 PATCH errors

C3 missed 5 reference PATCH cases, all as MINOR, all with empty witness fields: `OH-001`, `GEMINI-15728`, `GEMINI-16232` (scope `new_file_old_absent`), `TGT-CLINE-NOCLEAN` (2 MINOR, 1 PATCH), and `TGT-GEMINI-PLAN`. The stored explanations describe an added feature, tool, file, rule, or workflow. They do not contain a filled breaking witness. Whether any of those explanations invents a capability is left for the human review. No model filled the annotator columns.

## Secondary normalizers

`normalize_classifier_run_v4` and `normalize_b` were applied to every raw response after the run. On all 528 votes, and on all 176 majority labels, both normalizers returned the same label as the explicit parser. In this batch the model did not emit a MAJOR that the enforcing normalizer would reject.

## What this sample does not establish

The intervals describe resampling of these projects. They do not establish an effect for other repositories. The accuracy differences are one case wide, and no McNemar test rejects equal accuracy. A movement in MAJOR precision on 7 reference MAJOR cases is an observation about these cases. The paper was not edited, and the prompts were not changed after these results.
