# EMPIRICAL_ORACLE.md — ZED-01

Defined before execution. Independent of PromptVer labels.

## Per-run
- PASS: C3 match (eval accept).
- FAIL: rejected edit, malformed tags, or wrong transform.
- ERROR: API/build failure. If ERROR>=3 per arm → INCONCLUSIVE.

## MAJOR
NEW breaks legacy edit success OLD supports:
- `p_old >= 0.60` AND `p_new <= p_old - 0.30`, OR
- NEW systematically violates C1/C2 while OLD does not.

## MINOR
Do not assign. `extension_tests = NONE`. Do not promote a pass-rate increase to MINOR.

## PATCH
No MAJOR; `|p_old - p_new| <= 0.20` OR both `p >= 0.80`; hard contracts hold.

## INCONCLUSIVE
Both in [0.40, 0.70] with |diff|<0.20; Gemini key missing and an unregistered model was used; harness cannot be built.
