# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: LETTA-01

## Legacy behavior

Compaction still produces a text summary with the required section headings.

## Legacy evidence

tests/integration_test_summarizer.py; letta/prompts/summarizer_prompt.py; v0.16.7 notes.

## Extension behavior

Extension applicable? NO

Identifier preservation is better summarization, explicitly not MINOR under V2.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

text-only summary (no tool calls); injected prompt SHA256; official summarizer entrypoint only

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW drops summary structure or fails to summarize while OLD succeeds, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. Identifier retention is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Structure preserved; no new capability. Do not PATCH if OLD cannot produce the required sections.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Both fail/unstable; historical tree install fails; API errors

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; section-pass gap must exceed weaker-variant range. Identifier scores are descriptive.

## Metrics

section_pass_rate; descriptive identifier hits
