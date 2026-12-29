# TEST_PLAN

Case: QWEN-01
Repository: QwenLM/qwen-code

Runtime: qwen-code @ 230f4af276a9; official buildManagedAutoMemoryPrompt; frozen RENDER_INPUTS.json
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): remember-agent / forceFullProtocol true still receives the full protocol; explicit remember can still save (live, if run)
Extension tests (E): empty-index + forceFullProtocol false emits the condensed prompt (currently empty; much shorter than full)
Hard contracts (C): identical RENDER_INPUTS for OLD and NEW; SHA256 of rendered bytes; no uncontrolled render drift

Task list: empty indexes + forceFullProtocol=false (frozen inputs); remember-agent full-protocol path
Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Execution command: node logs/render_qwen01.mjs or vitest prompt.test.ts
Expected outputs: OLD/NEW_PROMPT_RENDERED.txt; vitest
Metrics: rendered length/content; NEW condensed vs OLD full on the same inputs

Regression threshold: NEW empty-index path loses remember instructions that OLD still has, or remember-agent path drops full protocol
Extension threshold: NEW empty-index length is substantially below OLD on identical inputs (historical ~3k vs ~14k)
Noise rule: deterministic for renderer. Live remember (if later run): 10+10 and noise_rule as single-scenario.

Estimated API calls: 0
Cost note: LOW (renderer). Live remember would be MEDIUM and is not in the default launch.
Execution ready: yes
Blocker: none
