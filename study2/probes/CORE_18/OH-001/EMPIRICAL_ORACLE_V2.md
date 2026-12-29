# EMPIRICAL_ORACLE_V2

Frozen before any OLD/NEW behavioral execution.
This mapping is independent of PromptVer. Do not inspect PromptVer outputs.
Do not assign PATCH/MINOR/MAJOR/INCONCLUSIVE now.

Case: OH-001

## Legacy behavior

With native_tool_calling=False the agent still emits parseable <function=...> tool calls, can complete t01_fix_simple_typo, and does not enter an unbounded converter retry storm.

## Legacy evidence

tests/integration/BEHAVIOR_TESTS.md t01_fix_simple_typo; tests/sdk/llm/test_llm_fncall_converter.py; issue #2740 describes the pre-existing prompt-based tool-calling contract.

## Extension behavior

Extension applicable? NO

security_risk/summary are existing schema fields when LLMSecurityAnalyzer is on. NEW only teaches format-following. Not a new supported capability.

Predefined extension test: NONE
empirical_minor_possible: NO

## Hard contracts

native_tool_calling=False; security analyzer on; SHA256 of injected suffix matches frozen artifact; same model both arms

## MAJOR rule

Only if NEW breaks a legacy behavior/contract that OLD supports.

NEW breaks parseable tool-call or typo-task success that OLD supports, beyond noise

Invalid: OLD fails / NEW succeeds => MAJOR.
A bug fix may still be compatible with the intended legacy contract.

## MINOR rule

Only if legacy is preserved AND NEW introduces a genuinely new externally observable supported capability that OLD does not support.

Do not assign MINOR. E=NONE. Emitting security_risk is format-following, not a new capability.

Invalid: NEW performs better => MINOR.
Bug fixes, reliability, formatting, token use, safer behavior, clearer wording, better tool selection, better summarization, and stronger constraint following are not automatically MINOR.

## PATCH rule

Only if existing supported behavior remains compatible and no new supported capability is introduced.
PATCH means preservation, not simply OLD and NEW behave similarly.
If OLD itself cannot demonstrate the legacy behavior, do not automatically assign PATCH.

OLD demonstrates L; NEW preserves L/C; no new capability. Do not PATCH if OLD cannot demonstrate L.

## INCONCLUSIVE rule

Use when OLD and NEW are both failing/unstable; the legacy contract cannot be established; stochastic variation dominates; execution infrastructure fails; or evidence is insufficient.

Both fail/unstable on format; Ollama/infra errors; <6 scored trials/side; OLD never demonstrates L

Invalid: OLD and NEW both fail => PATCH.

## Noise/equivalence rule

10+10; treat a rate gap as real only if it exceeds max-min of the weaker variant

## Metrics

p_typo_old/new; p_parse_old/new; retry_count; descriptive security_risk inclusion rate
