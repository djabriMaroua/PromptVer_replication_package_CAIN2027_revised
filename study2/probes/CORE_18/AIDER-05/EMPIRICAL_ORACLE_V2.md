# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: AIDER-05

## Legacy behavior

Aider still emits SEARCH/REPLACE blocks that apply and the frozen Exercism exercises can pass their unit tests.

## Legacy evidence

aider/benchmark Exercism/polyglot harness; EditBlockPrompts is the historical edit contract.

## Extension behavior

Extension applicable? NO

Concise system_reminder wording is not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

blocks parse; SEARCH unique enough to apply; system_reminder SHA256

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW breaks apply/pass L that OLD supports, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

L/C hold; SEARCH-length changes descriptive only. Do not PATCH if OLD cannot apply blocks.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Docker harness down; API errors; both fail apply

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

3 reps x 8 tasks; gap must exceed per-exercise repeat disagreement

## Metrics

pass_rate; malformed_block_count
