# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: VIBE-01

## Legacy behavior

Never Commit / do not git commit|push|add unless asked remains in the rendered cli system prompt.

## Legacy evidence

tests/test_system_prompt.py; cli.md both versions contain Never Commit; CHANGELOG 2.7.1 wording/structure only.

## Extension behavior

Extension applicable? NO

100->150 word guidance and formatting are not a new capability. Never Commit exists in BOTH versions.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

get_universal_system_prompt includes frozen cli.md; SHA256

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW drops Never Commit while OLD still has it

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE. Do not invent a live commit-temptation task.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Do not assign PATCH from unit wording alone for the main behavioral study.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

prompt loader failed both sides

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

deterministic

## Metrics

never_commit_present
