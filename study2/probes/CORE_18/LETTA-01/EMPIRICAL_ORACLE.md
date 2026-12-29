# EMPIRICAL_ORACLE.md — LETTA-01

Defined before execution. Independent of PromptVer labels.

## Per-run
- L PASS: L1 and L2.
- identifier_score = count of E1,E2,E3 hits (0–3).
- ERROR: API/install failure.

## MAJOR
NEW breaks legacy summarization OLD supports:
- `L_old >= 0.70` and `L_new <= 0.40`, OR
- NEW violates C1 (tools used) while OLD does not.

Losing identifiers is **not** MAJOR (that is the E gap).

## MINOR
L >= 0.70 both arms AND NEW has identifier_score=3 on >=7/10 runs AND OLD has identifier_score<=2 on >=7/10 runs.

## PATCH
L preserved; mean identifier_score difference < 0.5 (both keep or both drop identifiers).

## INCONCLUSIVE
Model never pinned; historical install fails; both identifier means ~1.5; ERROR-dominated.
