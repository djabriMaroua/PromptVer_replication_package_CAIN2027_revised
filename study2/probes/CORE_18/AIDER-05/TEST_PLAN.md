# TEST_PLAN

Case: AIDER-05
Repository: Aider-AI/aider

Runtime: aider @ 7be08c782c91; swap EditBlockPrompts.system_reminder only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): emits SEARCH/REPLACE blocks that apply; exercises can pass unit tests
Extension tests (E): NONE
Hard contracts (C): blocks parse; SEARCH is unique enough to apply; system_reminder SHA256

Task list: pre-registered Exercism subset (count frozen at 8; exact slugs UNKNOWN until listed before launch)
Task count: 8
Repetitions: 3 per task per variant
Total planned runs: 48 (OLD+NEW)

Execution command: ./benchmark/docker_build.sh && ./benchmark/docker.sh with frozen exercise subset
Expected outputs: tmp.benchmarks; invalid-block counts
Metrics: exercise pass rate; invalid/malformed block count; mean SEARCH lines (record only)

Regression threshold: NEW pass rate below OLD by more than max(10pp, repeat variability); or apply-failure rate jumps beyond noise
Extension threshold: n/a (NONE) — concise wording is not a new capability
Noise rule: 3 reps × 8 tasks; gap must exceed per-exercise repeat disagreement

Estimated API calls: 48
Cost note: HIGH. Full polyglot dump is not scheduled.
Execution ready: no
Blocker: ORIGINAL_MODEL_UNAVAILABLE / BLOCKED_MISSING_CREDENTIAL (ANTHROPIC_API_KEY + Docker)
