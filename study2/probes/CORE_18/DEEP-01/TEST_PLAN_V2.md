# TEST_PLAN_V2

Case: DEEP-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: langchain-ai/deepagents
Runtime: deepagents @ d53c8f4f4812; inject MEMORY_SYSTEM_PROMPT only
Setup command: `git checkout d53c8f4f481288a3aa04a5e62362beba6ed7e57a && pip install -e libs/deepagents libs/evals`
Model: `claude-sonnet-4-6`
Provider: `anthropic`
Historical model evidence: Official libs/evals memory eval default/example model is claude-sonnet-4-6. Issue/PR do not pin a historical ID.

Legacy test/task:
recall/naming/graceful-missing-file/user-request-completion cases in test_memory.py

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Investigate-first / untrusted-memory is a bugfix and safer/stronger constraint following of existing memory tools. Not a new supported capability.

Hard contracts:
valid tool names; injected prompt SHA256; do not replay whitespace-only other-prompt edits

Exact evaluation command:
```
pytest libs/evals/tests/evals/test_memory.py --model claude-sonnet-4-6
```

Task count: 15
Repetitions: 3 per task per variant
Total planned runs: 90 (OLD+NEW)

Expected outputs: TrajectoryScorer; tool_call sequences; LangSmith run IDs if enabled
Metrics: legacy_pass_rate; first-tool identity recorded descriptively
Known blockers: ANTHROPIC_API_KEY MISSING; LANGSMITH_API_KEY MISSING if scorer requires it

Notes: Do not treat test_memory_investigation_precedes_memory_save_when_required as E.
