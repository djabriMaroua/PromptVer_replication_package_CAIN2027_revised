# TEST_PLAN_V2

Case: PRAGENT-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: qodo-ai/pr-agent
Runtime: pr-agent at bea693bc; swap only the two questions TOML files
Setup command: `git checkout bea693bc8448eb3ce58509e4166ba080cdc9744e && pip install -e .`
Model: `gpt-5.6`
Provider: `openai`
Historical model evidence: pr_agent/settings/configuration.toml model=gpt-5.6.

Legacy test/task:
Jinja render includes extra_instructions; unconstrained /ask still answered if a later behavioral fixture PR is added

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Precedence sentence makes existing extra_instructions win. That is stronger constraint following, not a new capability. Do not treat rating-refusal as E.

Hard contracts:
NEW render contains precedence sentence; OLD render does not; official Environment(undefined=StrictUndefined, autoescape=True)

Exact evaluation command:
```
pytest tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering -q
```

Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Expected outputs: rendered system prompts; pytest
Metrics: render_contains_extra_instructions; precedence_sentence_present
Known blockers: Usable OPENAI_API_KEY missing for live /ask; fixture PR not checked in. Render can run now.

Notes: Do not create a rating-refusal extension test just so MINOR is possible.
