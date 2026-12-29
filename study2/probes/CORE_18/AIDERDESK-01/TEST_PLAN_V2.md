# TEST_PLAN_V2

Case: AIDERDESK-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: hotovo/aider-desk
Runtime: AiderDesk v0.77.0 / cd49ed0f; swap the three hbs templates or legacy extension vs default; same tools.ts
Setup command: `Use v0.77.0 / cd49ed0f app; aiderdesk start ; configure Anthropic`
Model: `anthropic/claude-sonnet-4-6`
Provider: `anthropic`
Historical model evidence: v0.77.0 notes target latest frontier / Claude-family motivation. No exact snapshot. Use one Claude Sonnet; do not use a small model (release warns smaller models may regress).

Legacy test/task:
Official README prompt: What does this project do? Non-empty response_completed content.

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Token-optimized templates. Token reduction is not a new capability.

Hard contracts:
templates render non-empty; usage stats logged in json -q; same tools.ts

Exact evaluation command:
```
aiderdesk start && aiderdesk run -q -f json -m anthropic/claude-sonnet-4-6 "What does this project do?"
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: JSONL response-completed; usage stats
Metrics: task_success; input_tokens; output_tokens
Known blockers: ANTHROPIC_API_KEY MISSING; Electron/server must be running for aiderdesk run

Notes: Do not invent a coding-task fixture. Use the documented README prompt.
