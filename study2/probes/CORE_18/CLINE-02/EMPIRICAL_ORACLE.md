# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: CLINE-02

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** task still completes; tools still run; sequential fallback still allowed
- **E (extension):** on a turn with two or more independent reads/searches, one assistant message contains multiple tool calls
- **C (hard contracts):** valid tool-call schema; DEFAULT prompt SHA256; do not inject tool definitions.ts

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW breaks L/C OLD supports

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: L preserved AND NEW shows predefined parallel-call E that OLD does not, beyond noise

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold and parallel-call gap within noise

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: fixture never frozen; provider errors; both unstable

## Noise

10+10; gap must exceed weaker-variant range

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
