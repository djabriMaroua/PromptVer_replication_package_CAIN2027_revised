# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: QWEN-01

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** remember-agent / forceFullProtocol true still receives the full protocol; explicit remember can still save (live, if run)
- **E (extension):** empty-index + forceFullProtocol false emits the condensed prompt (currently empty; much shorter than full)
- **C (hard contracts):** identical RENDER_INPUTS for OLD and NEW; SHA256 of rendered bytes; no uncontrolled render drift

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW breaks L/C OLD supports (remember path / full protocol when required)

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: L/C hold AND NEW empty-index condensed E holds while OLD remains full-protocol on the same inputs

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: only if E does not differentially appear (should not happen if render is official)

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: renderer inputs differ; live-only errors if live is run

## Noise

deterministic for renderer. Live remember (if later run): 10+10 and noise_rule as single-scenario.

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
