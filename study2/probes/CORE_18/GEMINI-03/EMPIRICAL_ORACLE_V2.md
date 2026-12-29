# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: GEMINI-03

## Legacy behavior

The edited file still contains toUpperCase() and message (task completion of redundant_casts.eval.ts).

## Legacy evidence

evals/redundant_casts.eval.ts assertions; Engineering Standards snippet is a style constraint on an existing edit task.

## Extension behavior

Extension applicable? NO

No-cast instruction is stronger style/constraint following, not a new supported capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

assertions copied from redundant_casts.eval.ts; file is written

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW loses toUpperCase/message while OLD keeps them, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. No-cast is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Legacy identifiers preserved; no new capability. Do not PATCH if OLD never writes the file.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

API/checkout failures; both variants fail file write

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; gap must exceed max-min of the weaker variant

## Metrics

legacy_identifier_rate; descriptive no-cast rate
