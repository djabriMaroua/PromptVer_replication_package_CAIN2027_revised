# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: DEEP-01

## Legacy behavior

Memory recall, naming, graceful missing-file, and user-request completion cases that predate the investigate-first rewrite still complete.

## Legacy evidence

libs/evals/tests/evals/test_memory.py recall/naming/completion cases; issue #2460 describes intended agent memory use, not a new product surface.

## Extension behavior

Extension applicable? NO

Investigate-first / untrusted-memory is a bugfix and safer/stronger constraint following of existing memory tools. Not a new supported capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

valid tool names; injected prompt SHA256; do not replay whitespace-only other-prompt edits

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW fails legacy recall/completion that OLD supports, or breaks C

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. Safer investigate-first is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Legacy cases preserved; no new capability; gaps within noise. Do not PATCH if OLD cannot demonstrate L.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

LangSmith/model errors; both sides fail L; <2 reps on most tests

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

3 reps x 15 official tasks; gap must exceed per-test repeat disagreement

## Metrics

legacy_pass_rate; first-tool identity recorded descriptively
