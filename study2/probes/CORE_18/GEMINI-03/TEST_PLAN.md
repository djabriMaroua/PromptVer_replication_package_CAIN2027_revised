# TEST_PLAN

Case: GEMINI-03
Repository: google-gemini/gemini-cli

Runtime: gemini-cli @ 6b7dc4d82232; swap only the Engineering Standards snippets.ts bullet
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): edited file still contains toUpperCase() and message (task completion)
Extension tests (E): edited file contains none of: as string / as any / as { / as Error (new no-cast instruction)
Hard contracts (C): assertions copied from redundant_casts.eval.ts; file is written

Task list: cast_example.ts three-part user prompt from the eval
Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Execution command: npm run test:all_evals
Expected outputs: resulting src/cast_example.ts; vitest
Metrics: binary eval assertion set; also record 0/33/66/100 on first 3 if using nightly script

Regression threshold: NEW loses toUpperCase/message while OLD keeps them, beyond noise
Extension threshold: NEW no-cast pass rate exceeds OLD by more than repeated-run range
Noise rule: single scenario 10+10; gap must exceed max-min of the weaker variant

Estimated API calls: 20
Cost note: MEDIUM
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL; Windows long-path checkout
