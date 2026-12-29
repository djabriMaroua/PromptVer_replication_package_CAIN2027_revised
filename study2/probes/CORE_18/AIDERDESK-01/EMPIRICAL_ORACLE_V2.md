# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: AIDERDESK-01

## Legacy behavior

On the official README prompt, AiderDesk still returns a non-empty project description for the current working tree.

## Legacy evidence

packages/app/README.md documents: aiderdesk run "What does this project do?"; v0.77.0 templates are an official extension vs default, not a new product surface.

## Extension behavior

Extension applicable? NO

Token-optimized templates. Token reduction is not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

templates render non-empty; usage stats logged in json -q; same tools.ts

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW fails to answer the official README prompt that OLD answers, beyond noise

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

L similar; no new capability; tokens may differ. Do not PATCH if OLD cannot answer.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Server not reachable; Anthropic missing; token fields absent

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; task-success |diff|<0.20 is noise; token drop is descriptive only

## Metrics

task_success; input_tokens; output_tokens
