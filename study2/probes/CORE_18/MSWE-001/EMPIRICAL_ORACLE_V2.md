# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: MSWE-001

## Legacy behavior

On the frozen SWE-bench instance list the agent can still emit the submit command echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt and produce a valid patch/tool format.

## Legacy evidence

src/minisweagent/config/benchmarks/swebench.yaml; minisweagent.run.benchmarks.swebench; historical yaml is the software contract.

## Extension behavior

Extension applicable? NO

Numbering typo 1,3,4,5 -> 1,2,3,4 is a wording/bugfix. No new supported capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

submit command string unchanged; identical instance IDs; same step limits and model; YAML-only injection

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW materially fails submit-command or resolve L that OLD supports, beyond noise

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

L/C preserved; rate gaps within noise. Do not PATCH if OLD cannot demonstrate L.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Docker/eval harness failures; instance mismatch; fewer than 2 scored reps on most instances; both fail L

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

3 reps x 10 tasks; difference must exceed per-instance disagreement between repeats

## Metrics

resolved_rate; submit_command_rate; format_error_rate
