# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: GPTME-01

## Legacy behavior

subagent-complete-roundtrip still uses complete, writes the SUM marker, and exits cleanly.

## Legacy evidence

gptme eval suite subagent-complete-roundtrip (gptme/eval/suites/subagent.py); PR #674 does not add a new tool.

## Extension behavior

Extension applicable? NO

Wording now says make sure you are completely finished. Same complete capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

complete tool still callable; session can end via complete; no required sys.exit(0)

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW fails the complete-roundtrip eval OLD passes, beyond noise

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

Both pass at similar rates; same complete capability. Do not PATCH if OLD cannot pass the suite.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Anthropic missing; nested-agent timeouts; both fail

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; |p_old-p_new|<0.20 is noise

## Metrics

suite_pass_rate
