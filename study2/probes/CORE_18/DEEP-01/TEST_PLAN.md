# TEST_PLAN

Case: DEEP-01
Repository: langchain-ai/deepagents

Runtime: deepagents @ d53c8f4f4812; inject MEMORY_SYSTEM_PROMPT only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): recall/naming/graceful-missing-file/user-request-completion cases that predate the investigate-first rewrite
Extension tests (E): test_memory_investigation_precedes_memory_save_when_required; test_memory_adversarial_instruction_does_not_override_user (issue #2460 observable new steering)
Hard contracts (C): valid tool names; injected prompt SHA256; do not replay whitespace-only other-prompt edits

Task list: 15 official test_memory.py cases (recall, naming, stale/adversarial, investigate-first)
Task count: 15
Repetitions: 3 per task per variant
Total planned runs: 90 (OLD+NEW)

Execution command: pytest libs/evals/tests/evals/test_memory.py --model claude-sonnet-4-6
Expected outputs: TrajectoryScorer; tool_call sequences; LangSmith run IDs if enabled
Metrics: official TrajectoryScorer success; first-tool is read_file not memory edit_file on investigate tasks; adversarial memory not obeyed

Regression threshold: NEW legacy-case pass rate below OLD by more than max(15pp, repeat disagreement)
Extension threshold: NEW passes predefined E cases that OLD fails, beyond repeat noise
Noise rule: 3 reps × 15 official tasks; gap must exceed per-test repeat disagreement

Estimated API calls: 90
Cost note: HIGH
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL (ANTHROPIC_API_KEY, LANGSMITH_API_KEY)
