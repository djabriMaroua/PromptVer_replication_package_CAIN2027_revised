# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: MSWE-001

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** same instances: resolve/pass tests; emit submit command echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt; valid tool format
- **E (extension):** NONE
- **C (hard contracts):** submit command string unchanged; identical instance IDs, step limits, and model both sides; YAML-only injection

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW materially fails L/C that OLD supports (resolve collapse or submit-command loss)

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: never from this case unless a later predefined E is added; current E=NONE

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C preserved and rate gaps within noise (null difference is valid)

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: Docker/eval harness failures; instance mismatch; fewer than 2 scored reps on most instances

## Noise

3 reps × 10 tasks; difference must exceed per-instance disagreement between repeats

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
