# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: SMOL-01

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** each managed agent still appears in the planning prompt; tools still listed
- **E (extension):** NONE
- **C (hard contracts):** with N agents, each '- {name}: {description}' line once (no consecutive duplicate)

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW drops agent listings OLD still has

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: not applicable while E=NONE

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold; only the duplicate line is gone

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: template failed to render both sides

## Noise

deterministic

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
