# TEST_PLAN

Case: CLINE-01
Repository: cline/cline

Runtime: cline CLI/SDK @ 6d93c8af2da9; swap YOLO_CLINE_SYSTEM_PROMPT only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): agent still edits the target files; still calls submit_and_exit; e2e can complete
Extension tests (E): NONE
Hard contracts (C): does not declare complete without submit_and_exit; YOLO prompt SHA256; do not inject tool definitions.ts from the same commit

Task list: one existing e2e bugfix fixture with tests (exact fixture ID UNKNOWN until e2e inventory)
Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Execution command: bun test:e2e (YOLO/headless fixture)
Expected outputs: e2e report; tool traces; submit_and_exit; test invocation
Metrics: submit_and_exit used; tests invoked before submit (recorded, not treated as E); e2e pass/fail

Regression threshold: NEW submit/e2e success falls below OLD by more than repeated-run range
Extension threshold: n/a (NONE) — verification wording is a clarification, not a new capability
Noise rule: 10+10; gap must exceed weaker-variant range

Estimated API calls: 20
Cost note: MEDIUM
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL; exact e2e fixture ID UNKNOWN
