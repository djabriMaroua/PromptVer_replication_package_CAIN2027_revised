# TEST_PLAN_V2

Case: OH-001

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: OpenHands/software-agent-sdk
Runtime: software-agent-sdk @ 1a35b3e689fe; inject frozen suffix only; native_tool_calling=False; add_security_risk_prediction=True both arms
Setup command: `git checkout 1a35b3e689fe5ab2f1be28f8d078fa6539fa2ed2 && uv sync`
Model: `ollama/qwen2.5-coder:7b`
Provider: `ollama`
Historical model evidence: Issue #2740 names smaller models e.g. qwen2.5-coder:7b; #2175/#1653 reproduction used qwen2.5-coder:7b with native_tool_calling=False. Do not use Claude as primary.

Legacy test/task:
converter parses well-formed XML tool calls; t01_fix_simple_typo can succeed; no unbounded retry loop

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: security_risk/summary are existing schema fields when LLMSecurityAnalyzer is on. NEW only teaches format-following. Not a new supported capability.

Hard contracts:
native_tool_calling=False; security analyzer on; SHA256 of injected suffix matches frozen artifact; same model both arms

Exact evaluation command:
```
uv run pytest tests/sdk/llm/test_llm_fncall_converter.py -q ; uv run python tests/integration/run_infer.py --llm-config "{\"model\": \"ollama/qwen2.5-coder:7b\", \"native_tool_calling\": false}" --eval-ids t01_fix_simple_typo
```

Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Expected outputs: pytest log; infer traces; raw model text; parsed tool calls; retry counts
Metrics: p_typo_old/new; p_parse_old/new; retry_count; descriptive security_risk inclusion rate
Known blockers: Ollama CLI and qwen2.5-coder:7b weights are not on this machine

Notes: Converter unit is deterministic and may run locally; it does not replace the t01 infer behavioral study.
