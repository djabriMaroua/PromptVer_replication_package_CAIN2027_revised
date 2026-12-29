# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: CLINE-02

## Legacy behavior

A multi-file task still completes; tools still run; sequential tool calls remain an allowed fallback.

## Legacy evidence

evals/smoke-tests/scenarios/04-multi-file (create index.html + style.css); DEFAULT system prompt still requires task completion.

## Extension behavior

Extension applicable? YES

feat(sdk): encourage parallel tool calls. NEW supports multiple independent tool calls in one assistant turn. That is a new externally observable supported capability.

Predefined extension test: On 04-multi-file, one assistant message contains multiple tool calls when two independent writes are needed
empirical_minor_possible: YES

## Hard contracts

valid tool-call schema; DEFAULT prompt SHA256; do not inject tool definitions.ts

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW breaks task-completion L that OLD supports, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

L preserved AND NEW parallel-call rate exceeds OLD beyond noise

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

L holds and parallel-call gap within noise. Do not PATCH if OLD never completes the two files.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

provider errors; both unstable; traces lack per-turn tool lists

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; gap must exceed weaker-variant range

## Metrics

task_pass_rate; parallel_turn_rate
