# TEST_PLAN

Case: OH-001
Repository: OpenHands/software-agent-sdk

Runtime: software-agent-sdk @ 1a35b3e689fe; inject OLD vs NEW rendered suffix only
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): well-formed <function=...> calls still parse; typo-fix task can still succeed; converter does not enter an unbounded retry loop
Extension tests (E): when security-risk prediction is enabled and the tool schema includes those fields, NEW tool-call text includes <parameter=security_risk> and <parameter=summary>
Hard contracts (C): native_tool_calling=False; add_security_risk_prediction=True both sides; required function-call XML format; SHA256 of injected suffix matches frozen execution_artifact

Task list: 1 converter fixture (FNCALL_TOOLS) + 1 infer task t01_fix_simple_typo
Task count: 1
Repetitions: 10 per task per variant
Total planned runs: 20 (OLD+NEW)

Execution command: uv run pytest tests/sdk/llm/test_llm_fncall_converter.py; uv run python tests/integration/run_infer.py --llm-config '{model:...}' --eval-ids t01_fix_simple_typo
Expected outputs: pytest output; infer traces; raw model text; parsed tool calls; retry counts
Metrics: infer: fraction of trials whose first well-formed tool call includes security_risk+summary; also record typo-task success and retry count

Regression threshold: NEW typo-task success or parse-success rate drops more than max(20pp, repeated-run range of OLD) vs OLD
Extension threshold: NEW security_risk-inclusion rate exceeds OLD by more than the repeated-run range of both variants
Noise rule: 10+10 on one task; treat a rate gap as real only if it exceeds the max-minus-min pass rate across the 10 runs of the weaker variant

Estimated API calls: 20
Cost note: MEDIUM if Claude infer; LOW if only converter (0 calls)
Execution ready: no
Blocker: BLOCKED_MISSING_CREDENTIAL for infer; converter unit is local
