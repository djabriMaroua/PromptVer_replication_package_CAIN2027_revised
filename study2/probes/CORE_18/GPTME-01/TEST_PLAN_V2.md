# TEST_PLAN_V2

Case: GPTME-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: gptme/gptme
Runtime: gptme eval at 5bfb8440; swap only complete.py prompt strings
Setup command: `git checkout 5bfb8440c36edbef1d4bfff08bc15d83caab599f && pip install -e .`
Model: `anthropic/claude-sonnet-4-6`
Provider: `anthropic`
Historical model evidence: gptme project/eval default documented as anthropic/claude-sonnet-4-6.

Legacy test/task:
suite expect/check_log pass (complete used; SUM marker; clean exit)

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Wording now says make sure you are completely finished. Same complete capability.

Hard contracts:
complete tool still callable; session can end via complete; no required sys.exit(0)

Exact evaluation command:
```
gptme-eval subagent-complete-roundtrip --model anthropic/claude-sonnet-4-6
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: gptme eval log; complete tool calls; answer.txt
Metrics: suite_pass_rate
Known blockers: ANTHROPIC_API_KEY MISSING

Notes: Do not invent a premature-complete extra task.
