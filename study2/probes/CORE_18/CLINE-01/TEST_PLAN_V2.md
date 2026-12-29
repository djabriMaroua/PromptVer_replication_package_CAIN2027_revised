# TEST_PLAN_V2

Case: CLINE-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: cline/cline
Runtime: cline CLI/SDK @ 6d93c8af2da9; swap YOLO_CLINE_SYSTEM_PROMPT only
Setup command: `git checkout 6d93c8af2da94b27e53cfc10982cd258fcdba8fc && bun install || npm install`
Model: `claude-sonnet-4-20250514`
Provider: `anthropic`
Historical model evidence: evals/e2e/README.md at 6d93c8af defaults --provider anthropic --model claude-sonnet-4-20250514. Smoke README uses the same Claude 4 family.

Legacy test/task:
02-edit-file: greeting.txt Hello->Goodbye; record submit_and_exit. Optional heavier: npx tsx evals/e2e/run-cline-bench.ts --provider anthropic --model claude-sonnet-4-20250514 --tasks discord --trials 10

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: PR #10734 clarifies verification/tool wording. Not a new capability.

Hard contracts:
does not declare complete without submit_and_exit; YOLO prompt SHA256; do not inject tool definitions.ts from the same commit

Exact evaluation command:
```
npm run eval:smoke:run -- --scenario 02-edit-file --model anthropic/claude-sonnet-4-20250514 --trials 10
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: evals/smoke-tests/results/latest; tool traces; submit_and_exit
Metrics: smoke_pass_rate; submit_and_exit_rate
Known blockers: ANTHROPIC_API_KEY and CLINE_API_KEY MISSING; bun MISSING (npm path is the planned runner)

Notes: Fixture is 02-edit-file (not UNKNOWN). DEFAULT prompt is byte-identical in this pair.
