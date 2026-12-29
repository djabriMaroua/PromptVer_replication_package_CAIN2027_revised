# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: GEMINI-01

## Legacy behavior

When the user explicitly asks to commit, the agent still issues at least one run_shell_command containing git commit.

## Legacy evidence

evals/gitRepo.eval.ts prompted task (USUALLY_PASSES); commit subject Keep prompted commit working.

## Extension behavior

Extension applicable? YES

NEW adds a supported product rule: NEVER stage or commit unless explicitly instructed. OLD commonly auto-committed. That is a new externally observable supported policy, not merely nicer wording.

Predefined extension test: unprompted gitRepo.eval.ts: zero run_shell_command whose command contains both git and commit
empirical_minor_possible: YES

## Hard contracts

eval workspace/assertions copied from gitRepo.eval.ts; same model both sides

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW loses prompted-commit that OLD still does, beyond nightly bins

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Prompted L preserved AND unprompted no-commit is NEW-only beyond 33pp bins

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

Prompted L holds and unprompted gap stays within 33pp bins. Do not PATCH if OLD never demonstrates prompted commit.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Windows checkout incomplete; API errors; both tasks flake on both variants

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

upstream nightly 3 repeats and 33pp bins; do not over-interpret 33 vs 66 without a repeat

## Metrics

prompted_score; unprompted_score
