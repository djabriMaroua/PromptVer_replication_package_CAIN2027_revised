# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: GEMINI-03

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** edited file still contains toUpperCase() and message (task completion)
- **E (extension):** edited file contains none of: as string / as any / as { / as Error (new no-cast instruction)
- **C (hard contracts):** assertions copied from redundant_casts.eval.ts; file is written

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW fails L (drops required identifiers) that OLD supports

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: L holds AND NEW satisfies no-cast E that OLD does not, beyond noise

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold and no-cast gap within noise

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: API/checkout failures; both variants fail file write

## Noise

single scenario 10+10; gap must exceed max-min of the weaker variant

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
