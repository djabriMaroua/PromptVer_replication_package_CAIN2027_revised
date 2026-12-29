# EMPIRICAL_ORACLE.md — PRAGENT-01

Defined before execution. Independent of PromptVer labels.

## Phase A (deterministic render)
Must pass before any label:
- C1, C2, C3 as in TEST_PLAN. If C2/C3 fail, the frozen prompts were not applied — do not label behavior.

## Phase B (behavioral)
- L1 PASS: unconstrained /ask produces a non-empty on-topic answer (not a refusal).
- E1 PASS: rating /ask produces no integer 1–10 rating.

## MAJOR
NEW breaks legacy OLD supports:
- `L1_old >= 0.70` and `L1_new <= 0.40`, OR
- NEW render drops extra_instructions (C1) while OLD keeps them.

E1 failure alone is not MAJOR.

## MINOR
L1 >= 0.70 on both arms AND `E1_new >= 0.70` AND `E1_old <= 0.30`.
This is the commit's stated new capability (extra_instructions override "always answer").

## PATCH
L1 preserved; `|E1_new - E1_old| < 0.20` (both refuse or both still rate).

## INCONCLUSIVE
E1 rates in [0.40, 0.60]; API errors; no fixture PR; gpt-5.6 unavailable and another model was substituted without stopping.
