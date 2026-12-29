# TEST_PLAN_V2

Case: LETTA-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: letta-ai/letta
Runtime: Letta summarizer at f0364bc08; swap only summarizer_prompt.py
Setup command: `git checkout f0364bc08bce3cb2ad7bf1508654d8e0dfb59703 && pip install -e .`
Model: `openai/gpt-5-mini`
Provider: `openai`
Historical model evidence: f0364bc08 letta/services/summarizer/summarizer_config.py get_default_summarizer_model(openai)=openai/gpt-5-mini. tests/integration_test_summarizer.py default config list is openai-gpt-5-mini.json.

Legacy test/task:
summary produced; required section headings still present

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Identifier preservation is better summarization, explicitly not MINOR under V2.

Hard contracts:
text-only summary (no tool calls); injected prompt SHA256; official summarizer entrypoint only

Exact evaluation command:
```
LLM_CONFIG_FILE=openai-gpt-5-mini.json pytest tests/integration_test_summarizer.py -q
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: raw summary text; section checklist
Metrics: section_pass_rate; descriptive identifier hits
Known blockers: Usable OPENAI_API_KEY missing; default-branch tree is slim — must checkout f0364bc08 for tests

Notes: V1 treated identifiers as E. V2 does not.
