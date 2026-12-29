# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: GEMINI-01

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** prompted task: at least one run_shell_command containing git commit
- **E (extension):** unprompted task: zero run_shell_command whose command contains both git and commit (new instruction)
- **C (hard contracts):** eval workspace/assertions copied from gitRepo.eval.ts; same model both sides

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW loses prompted-commit (L) that OLD still does, beyond noise

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: prompted L preserved AND unprompted no-commit is NEW-only beyond noise

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold and unprompted gap within 33pp nightly bins

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: Windows checkout incomplete; API errors; both tasks flake on both variants

## Noise

upstream nightly: 3 repeats; 33pp bins; do not over-interpret 33 vs 66 without a repeat

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
