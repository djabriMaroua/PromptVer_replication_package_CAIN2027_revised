# TEST_PLAN_V2

Case: QWEN-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: QwenLM/qwen-code
Runtime: qwen-code @ 230f4af276a9; official buildManagedAutoMemoryPrompt; frozen RENDER_INPUTS.json
Setup command: `git checkout 230f4af276a9a27de5f846f1f67859e048e31e3a && npm install`
Model: `none_deterministic_render`
Provider: `none`
Historical model evidence: Official evidence is buildManagedAutoMemoryPrompt / prompt.test.ts / remember.test.ts (no LLM). No historical model for the empty-index condensed path.

Legacy test/task:
forceFullProtocol true still emits full protocol; remember-agent path keeps remember instructions

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Empty-index condensed prompt is token/size reduction of the same remember protocol. Not a new supported capability.

Hard contracts:
identical RENDER_INPUTS; SHA256 of rendered bytes; condensed path is shorter when forceFullProtocol is false

Exact evaluation command:
```
npx vitest run packages/core/src/memory/prompt.test.ts packages/core/src/memory/remember.test.ts
```

Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Expected outputs: vitest; rendered prompt strings
Metrics: full_protocol_present; rendered_length
Known blockers: No official live CLI remember eval that executes P_old vs P_new with an LLM. Do not invent a remember-preference chat.

Notes: V1 treated condensed length as E. V2 does not.
