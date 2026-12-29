# EMPIRICAL_ORACLE

Frozen **before** any further model execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.

Case: OH-001

## Evidence used

- Repository history and frozen EVIDENCE.md / HARNESS.md / ORACLE_DRAFT.md / ORACLE_FINAL.md
- Upstream tests/evals named in the harness
- Frozen runtime contract (same runtime, model, tasks, tools, config; only P_old vs P_new)

## Sets

- **L (legacy):** well-formed <function=...> calls still parse; typo-fix task can still succeed; converter does not enter an unbounded retry loop
- **E (extension):** when security-risk prediction is enabled and the tool schema includes those fields, NEW tool-call text includes <parameter=security_risk> and <parameter=summary>
- **C (hard contracts):** native_tool_calling=False; add_security_risk_prediction=True both sides; required function-call XML format; SHA256 of injected suffix matches frozen execution_artifact

## Decision hierarchy (apply after scored trials exist)

### MAJOR

Assign empirical MAJOR if NEW breaks a legacy behavior or hard contract that OLD supports.

Rule: NEW breaks L/C that OLD supports (parseable tool calls, typo task, no retry storm)

### MINOR

Assign empirical MINOR only when legacy behavior is preserved **and** a predefined new capability is supported by NEW but not OLD.

Rule: L/C hold AND NEW meets extension (emits security_risk+summary) while OLD does not, beyond noise

Do not call an unspecified improvement MINOR.

### PATCH

Assign empirical PATCH when legacy behavior is preserved, no hard contract breaks, no new externally observable capability is introduced (or E does not differentially appear), and differences stay within the noise/equivalence bounds.

Rule: L/C hold and extension gap is within noise (including OLD already emitting the params)

### INCONCLUSIVE

Use when runtime variance is too high, both sides are unstable, evidence conflicts, provider errors dominate, or the difference cannot be separated from noise.

Rule: provider errors dominate; fewer than 6 scored trials/side; both variants unstable on format

## Noise

10+10 on one task; treat a rate gap as real only if it exceeds the max-minus-min pass rate across the 10 runs of the weaker variant

## What this file does not do

- It does not assign a label now.
- It does not run PromptVer.
- It does not redefine L/E/C after seeing future OLD/NEW outcomes.
