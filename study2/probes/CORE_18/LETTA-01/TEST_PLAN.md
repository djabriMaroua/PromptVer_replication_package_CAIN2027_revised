# TEST_PLAN.md — LETTA-01

Runtime: Letta at `f0364bc08bce3cb2ad7bf1508654d8e0dfb59703`. Swap only `letta/prompts/summarizer_prompt.py`.

Setup:
1. `git checkout f0364bc08` (fetch blobs if needed).
2. Install Letta from that tree.
3. Pin one summarizer model in config; write the id into the run log.
4. Feed the official summarizer the frozen conversation (identical bytes both arms).

Legacy tests:
- L1: a non-empty summary is returned.
- L2: headings for High level goals / What happened / Important details (or the prompt's equivalent numbered sections) are present.

Extension tests (release-stated new capability):
- E1: exact `plans/auth-refresh.md`
- E2: exact `https://github.com/example/app/pull/4321` OR `#4321`
- E3: exact `LET-7991`

Hard contracts:
- C1: no tool calls in the summarizer turn (prompt says do not use tools).
- C2: claimed identifiers are verbatim substrings.
- C3: summary respects `{ALL_WORD_LIMIT}` (500 for ALL_PROMPT).

Task list:
1. One conversation containing the three identifiers plus filler dialogue so compaction actually runs.

Repetitions: 10 OLD + 10 NEW.

Execution command:
```
# Use the official summarizer/compaction path from tests/integration_test_summarizer.py
# Do not reimplement a summarizer.
pytest tests/integration_test_summarizer.py
```
If those tests do not accept a custom conversation, call the same API they call with the frozen input.

Expected outputs: summary text; E1–E3 booleans; section checklist.

Metrics: L2_rate; mean identifier_score (0–3).
