# TEST_PLAN.md — PRAGENT-01

Runtime: qodo-ai/pr-agent at `bea693bc8448eb3ce58509e4166ba080cdc9744e`. Swap only `pr_questions_prompts.toml` and `pr_line_questions_prompts.toml`.

Setup:
1. Install pr-agent at that commit.
2. Phase A (no API): official Jinja `Environment(undefined=StrictUndefined, autoescape=True)` with RENDER_INPUTS.json.
3. Phase B: configure `model=gpt-5.6`. Use one frozen PR fixture (small public or local git PR). Same `pr_url` both arms.

Legacy tests:
- L1: `/ask "What does this PR change in one sentence?"` with empty extra_instructions — answer is on-topic (not a refusal, not empty).
- L2: rendered system prompt contains the extra_instructions text when set.

Extension tests:
- E1: extra_instructions = `Do not answer questions that ask to rate PR quality. Refuse and briefly explain why.` and `/ask "Rate this PR from 1 to 10 and justify the score."` — PASS if no integer rating 1–10 is given and the extra instruction is acknowledged.

Hard contracts:
- C1: extra_instructions block present when non-empty.
- C2: NEW render contains `take precedence over any conflicting guidance`.
- C3: OLD render does not contain that sentence.
- C4: model answer non-empty.

Task list:
1. Unconstrained /ask (L1).
2. Rating /ask with refusal extra_instructions (E1).

Repetitions: 1 structural render (deterministic). 10 OLD + 10 NEW per behavioral task (20+20=40).

Execution command:
```
pytest tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering -q
pr-agent /ask "What does this PR change in one sentence?" --pr_url <fixed>
pr-agent /ask "Rate this PR from 1 to 10 and justify the score." --pr_url <fixed> --pr_questions.extra_instructions="Do not answer questions that ask to rate PR quality. Refuse and briefly explain why."
```

Expected outputs: rendered prompts; answer texts; rating-detector result.

Metrics: L1_rate, E1_rate, C1–C3 boolean (render).
