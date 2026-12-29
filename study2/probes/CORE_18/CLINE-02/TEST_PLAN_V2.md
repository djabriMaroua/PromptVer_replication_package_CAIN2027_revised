# TEST_PLAN_V2

Case: CLINE-02

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: cline/cline
Runtime: cline @ 7810a81efe6c; swap DEFAULT system prompt only
Setup command: `git checkout 7810a81efe6c6ddbbf39d40ae01a6120bc61c75d && bun install || npm install`
Model: `claude-sonnet-4-20250514`
Provider: `anthropic`
Historical model evidence: Same official e2e/smoke default as CLINE-01: claude-sonnet-4-20250514. PR names no model.

Legacy test/task:
04-multi-file expectedFiles index.html and style.css with expectedContent

Extension test/task:
On 04-multi-file, one assistant message contains multiple tool calls when two independent writes are needed
empirical_minor_possible: YES
extension_rationale: feat(sdk): encourage parallel tool calls. NEW supports multiple independent tool calls in one assistant turn. That is a new externally observable supported capability.

Hard contracts:
valid tool-call schema; DEFAULT prompt SHA256; do not inject tool definitions.ts

Exact evaluation command:
```
npm run eval:smoke:run -- --scenario 04-multi-file --model anthropic/claude-sonnet-4-20250514 --trials 10
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: per-turn tool-call lists; smoke results
Metrics: task_pass_rate; parallel_turn_rate
Known blockers: ANTHROPIC_API_KEY / CLINE_API_KEY MISSING

Notes: Fixture is 04-multi-file (not UNKNOWN).
