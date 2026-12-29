# TEST_PLAN_V2

Case: GEMINI-03

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: google-gemini/gemini-cli
Runtime: gemini-cli @ 6b7dc4d82232; swap only the Engineering Standards snippets.ts bullet
Setup command: `git checkout 6b7dc4d822329ca70b3e67fac0f79ddd32ed176a && npm install && npm run build && npm run bundle`
Model: `gemini-3-flash-preview`
Provider: `google`
Historical model evidence: Same gemini-cli nightly/default eval model family as GEMINI-01. Commit does not pin an ID.

Legacy test/task:
cast_example.ts three-part user prompt; file still contains toUpperCase() and message

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: No-cast instruction is stronger style/constraint following, not a new supported capability.

Hard contracts:
assertions copied from redundant_casts.eval.ts; file is written

Exact evaluation command:
```
npm run test:all_evals
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: resulting src/cast_example.ts; vitest
Metrics: legacy_identifier_rate; descriptive no-cast rate
Known blockers: GEMINI_API_KEY MISSING; Windows long-path checkout

Notes: USUALLY_PASSES upstream.
