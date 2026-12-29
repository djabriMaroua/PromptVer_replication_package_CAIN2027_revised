# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: GAIA-01

## Legacy behavior

On the synthetic inbox benchmark the agent honors the explicit triage directive: tools_called includes triage_inbox and total_emails>0.

## Legacy evidence

gaia eval benchmark scorecard (tools_called, total_emails); issue #2673; tests/fixtures/email/*.

## Extension behavior

Extension applicable? NO

PRE-SCAN paragraph is extra instruction on the same triage contract, not a new supported capability. Coverage wording is not on this benchmark path.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

scorecard has tools_called; if triage_inbox then total_emails>0; process exits; prompt-only injection

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

OLD majority honors triage_inbox; NEW majority does not, beyond noise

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

Both honor triage_inbox at similar rates and C holds. Do not PATCH if OLD cannot demonstrate triage_inbox.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

High variance; both unstable; GPU/runtime errors; weights missing so no scored trials

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

If |OLD-NEW| < 0.20 or both rates in [0.40,0.60], treat as noise/INCONCLUSIVE

## Metrics

triage_inbox_rate; total_emails
