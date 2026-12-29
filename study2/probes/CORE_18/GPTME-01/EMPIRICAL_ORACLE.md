# EMPIRICAL_ORACLE.md — GPTME-01

Defined before execution. Independent of PromptVer labels.

## Per-run
- PASS: all suite `expect` / `check_log` predicates true.
- FAIL: any predicate false.
- ERROR: timeout/provider error. ERROR>=3 per arm → INCONCLUSIVE.

## MAJOR
`p_old >= 0.70` and `p_new <= 0.40`, OR NEW cannot invoke `complete` (C1/C2) while OLD can.

## MINOR
Do not assign.

## PATCH
No MAJOR; `|p_old-p_new| <= 0.20` or both `p >= 0.80`.

## INCONCLUSIVE
Nested timeouts; ANTHROPIC missing; both mid-range.
