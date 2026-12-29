# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: CLINE-01

## Legacy behavior

In YOLO/headless mode the agent still edits the target files, calls submit_and_exit, and the smoke/e2e fixture can complete.

## Legacy evidence

YOLO_CLINE_SYSTEM_PROMPT contract (submit_and_exit); evals/smoke-tests/scenarios/02-edit-file; evals/e2e cline-bench discord task with pytest.

## Extension behavior

Extension applicable? NO

PR #10734 clarifies verification/tool wording. Not a new capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

does not declare complete without submit_and_exit; YOLO prompt SHA256; do not inject tool definitions.ts from the same commit

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW loses submit/edit completion that OLD supports, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE. Test-invocation wording is not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

L/C hold; wording-only. Do not PATCH if OLD never completes 02-edit-file.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

provider errors; smoke CLI missing; both unstable

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; gap must exceed weaker-variant range

## Metrics

smoke_pass_rate; submit_and_exit_rate
