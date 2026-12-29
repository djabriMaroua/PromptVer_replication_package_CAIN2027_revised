# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: SMOL-01

## Legacy behavior

Each managed agent still appears in the planning prompt; tools still listed.

## Legacy evidence

tests/test_agents.py ToolCallingAgent / planning + populate_template; PR #1636 bugfix description.

## Extension behavior

Extension applicable? NO

Duplicate managed-agent bullet is a bugfix. Not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

with N agents, each '- {name}: {description}' line once (no consecutive duplicate)

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW omits an agent listing that OLD still has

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

Do not assign PATCH from structural similarity alone for the main behavioral study. If only FakeToolcallingAgent ran, compatibility for live ToolCallingAgent remains untested.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

template failed to render both sides

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

deterministic structural check

## Metrics

duplicate_line_present; agent_names_present
