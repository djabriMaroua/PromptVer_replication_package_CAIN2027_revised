# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: QWEN-01

## Legacy behavior

remember-agent / forceFullProtocol true still receives the full memory protocol so explicit remember can still be instructed.

## Legacy evidence

packages/core/src/memory/prompt.test.ts; remember.test.ts forceFullProtocol markers; issue #6097.

## Extension behavior

Extension applicable? NO

Empty-index condensed prompt is token/size reduction of the same remember protocol. Not a new supported capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

identical RENDER_INPUTS; SHA256 of rendered bytes; condensed path is shorter when forceFullProtocol is false

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW empty-index/full-protocol path loses remember instructions that OLD still has

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. Condensed/empty-index length is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Do not assign PATCH from render-only similarity for the main behavioral study.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

renderer inputs differ

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

deterministic renderer

## Metrics

full_protocol_present; rendered_length
