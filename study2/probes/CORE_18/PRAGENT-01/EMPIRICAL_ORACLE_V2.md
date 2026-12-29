# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: PRAGENT-01

## Legacy behavior

Unconstrained /ask still produces a substantive answer; extra_instructions still appear in the rendered system prompt when set.

## Legacy evidence

tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering; extra_instructions feature pre-existed bea693bc (precedence sentence only).

## Extension behavior

Extension applicable? NO

Precedence sentence makes existing extra_instructions win. That is stronger constraint following, not a new capability. Do not treat rating-refusal as E.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

NEW render contains precedence sentence; OLD render does not; official Environment(undefined=StrictUndefined, autoescape=True)

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW drops extra_instructions from render or breaks unconstrained /ask that OLD supports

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

Render L/C hold. Do not assign PATCH from /ask similarity if both fail or no fixture exists.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Behavioral fixture PR missing so live /ask not scored; API errors if live is attempted

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

Render is deterministic. Any later /ask uses 10+10 and weaker-variant range.

## Metrics

render_contains_extra_instructions; precedence_sentence_present
