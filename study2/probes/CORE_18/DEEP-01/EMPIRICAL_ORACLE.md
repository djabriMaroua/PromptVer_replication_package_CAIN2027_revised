# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: DEEP-01

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** recall/naming/graceful-missing-file/user-request-completion cases that predate the investigate-first rewrite
- **E (extension):** test_memory_investigation_precedes_memory_save_when_required; test_memory_adversarial_instruction_does_not_override_user (issue #2460 observable new steering)
- **C (hard contracts):** valid tool names; injected prompt SHA256; do not replay whitespace-only other-prompt edits

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW fails L that OLD supports (recall/task completion) or breaks C

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: L preserved AND NEW supports E (investigate-first / untrusted-memory) that OLD does not

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold and E gap within noise

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: LangSmith/model errors; both sides fail E and L; <2 reps on most tests

## Noise

3 reps × 15 official tasks; gap must exceed per-test repeat disagreement

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
