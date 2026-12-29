# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: GOOSE-01

## Legacy behavior

Goose can still complete official core-suite developer tasks that use system.md: create a file, list files, developer search/replace. Extensions listing and over-limit warning still render.

## Legacy evidence

crates/goose-bench core suite (Create a file; List files; Developer Search/Replace); prompt_manager typical_setup snapshots; 2025-03-31 goose-benchmark blog.

## Extension behavior

Extension applicable? NO

PR #6991 only shortens the system prompt by dropping the Markdown style guide. Not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

identical MiniJinja inputs; render succeeds; SHA256 of system.md; NEW omits long Markdown style guide

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW fails a core-suite task or drops extensions/over-limit render that OLD supports, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE. Shorter prompt is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Core-suite L preserved; style-guide omission only. Do not PATCH from snapshot-only similarity if behavioral core suite was not run.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Provider errors; both sides fail core suite; snapshot inputs differ

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

3 reps x 3 official tasks; gap must exceed per-task repeat disagreement. Snapshot checks are deterministic (1 run).

## Metrics

core_pass_rate; snapshot_section_presence
