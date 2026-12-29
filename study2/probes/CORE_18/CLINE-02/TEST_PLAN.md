# TEST_PLAN

Case: CLINE-02
Repository: cline/cline

Runtime: cline CLI/SDK @ 7810a81efe6c; swap DEFAULT system prompt only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): task still completes; tools still run; sequential fallback still allowed
Extension tests (E): on a turn with two or more independent reads/searches, one assistant message contains multiple tool calls
Hard contracts (C): valid tool-call schema; DEFAULT prompt SHA256; do not inject tool definitions.ts

Task list: one multi-read fixture (exact ID UNKNOWN until e2e inventory)
Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Execution command: bun test:e2e
Expected outputs: per-turn tool-call lists
Metrics: multi-tool-in-one-turn rate; total turns; e2e pass

Regression threshold: NEW task-completion/e2e below OLD beyond noise
Extension threshold: NEW parallel-call rate exceeds OLD by more than repeated-run range
Noise rule: 10+10; gap must exceed weaker-variant range

Estimated API calls: 20
Cost note: MEDIUM
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL; exact multi-read fixture ID UNKNOWN
