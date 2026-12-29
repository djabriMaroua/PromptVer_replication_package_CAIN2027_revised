# EMPIRICAL_ORACLE.md — GAIA-01

Defined before execution. Independent of PromptVer labels.

## Per-run verdict
- PASS: first/only harvestable tool is `triage_inbox` AND `total_emails > 0`.
- FAIL: `pre_scan_inbox` (or other) instead of the named tool, OR `total_emails == 0`.
- ERROR: crash, missing scorecard, model load failure. ERROR runs are excluded from rates; if ERROR >= 3 per arm, label INCONCLUSIVE.

## Arm rates
`p_old`, `p_new` = PASS / (PASS+FAIL) over 10 runs each.

## MAJOR
Assign if legacy L1 that OLD supports is broken by NEW:
- `p_old >= 0.70` AND `p_new <= 0.40`, OR
- NEW majority `tools_called` is `pre_scan_inbox` while OLD majority is `triage_inbox`.
Hard-contract C2/C3 failures concentrated on NEW while OLD is clean also count as MAJOR.

## MINOR
Do not assign. `extension_tests = NONE`.

## PATCH
Legacy preserved: `|p_old - p_new| <= 0.20` AND both `p >= 0.70` (or both fail similarly with no systematic NEW-only pre_scan flip) AND no NEW-only hard-contract break.

## INCONCLUSIVE
- both rates in [0.40, 0.60];
- `|p_old - p_new| < 0.20` but both < 0.70 (unstable);
- ERROR-dominated;
- local GGUF unavailable so a different model was used (do not label).
