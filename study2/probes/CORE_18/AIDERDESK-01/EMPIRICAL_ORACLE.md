# EMPIRICAL_ORACLE.md — AIDERDESK-01

Defined before execution. Independent of PromptVer labels.

## Per-run
- L1 PASS: unit test passes.
- Record tokens; do not convert a token drop into MINOR.

## MAJOR
`L1_old >= 0.70` and `L1_new <= 0.40` (NEW loses the coding task OLD can do).
C1 failure on NEW only (empty prompt) is MAJOR.

## MINOR
Do not assign.

## PATCH
L1 similar (`|L1_old-L1_new| <= 0.20` and both >= 0.70, or both fail similarly) and C hold.
Token differences are reported as descriptive deltas only, and only if the mean drop exceeds within-arm SD.

## INCONCLUSIVE
Cannot run headless; token fields missing so the release metric cannot be logged; ANTHROPIC missing and family switched mid-plan; both L1 mid-range.
