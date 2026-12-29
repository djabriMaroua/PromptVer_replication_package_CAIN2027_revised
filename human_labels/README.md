# Human contract labels (Sections IV-C and V-A of the paper)

Two software engineers outside this work (A1, A2) labeled the declared contract change
of the 31 conclusive repository cases as PATCH, MINOR, or MAJOR. They saw only the OLD and
NEW text, a diff, and the same scope information as the judge: no commit ids, no judge
outputs, no test results. Both agreed to share their anonymized labels.

## Contents
| Path | What |
|---|---|
| `round1_pilot/guideline_v1.pdf` | Guideline of the pilot round |
| `round1_pilot/A1_round1.csv`, `A2_round1.csv` | Pilot answers (low agreement; led to guideline v2) |
| `round2/guideline_v2.md` | Guideline used for the reported labels (restates Table II) |
| `round2/tools/Annotate.html` | Offline annotation tool used by both annotators (same case order) |
| `round2/tools/SecondLook_A1.html`, `SecondLook_A2.html` | Written second look on the six disagreements |
| `round2/answers/A*_labels.csv` | Round-2 labels, evidence, justification, time per case |
| `round2/answers/A*_second_look.csv` | Final labels after the second look |
| `id_map.csv` | Tool id -> anonymous case id -> case name, project, execution label |
| `promptver_labels_from_paper.csv` | Historical cross-check transcribed from the paper; not the default source for the replay. |
| `promptver_labels_from_judge_outputs.csv` | Historical extracted comparison file; the script now derives labels directly from `judge_outputs/study2/promptver/PROMPTVER_V4_PREDICTIONS.jsonl`. |
| `analysis/human_analysis.py` | Reproduces every human-label number (standard library only) |
| `results/` | `human_report.md`, `final_human_labels.csv` |

## Reproduce
```
python analysis/human_analysis.py
```
Expected: all checks print `OK` (pilot 7 of 20 paired cases, κ=0.015; round-2 kappa 0.71; breaks-only 0.74; 5 of 6 disagreements
converged; 30 final labels; PromptVer 28/30, tests 25/30, always-PATCH 10/30;
PromptVer - always-PATCH +0.60, project-clustered 95% CI [0.20, 0.76], seed 2027).

## Notes
- Both annotators used the same tool file, so they saw the cases in the same order.
- The unresolved case (TGT-GEMINI-PLAN) is excluded from the human reference.
- The witness-validation task of the pilot was dropped and is not reported.

Participant qualifications (author-confirmed during revision): two software engineers recruited from former classmates of one author; both had worked with AI models, one with LLM-based systems. Neither had prior knowledge of PromptVer or its operation. No names or years of experience are disclosed.
