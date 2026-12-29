# MODEL_DECISION

Case: OH-001

Historical model: unnamed smaller prompt-based tool-calling models (native_tool_calling=False); issue/commit does not pin an ID
Chosen model: litellm_proxy/anthropic/claude-sonnet-4-5-20250929 WITH native_tool_calling=False
Why: tests/integration/README.md documents this infer example. Historical text only says 'smaller models'; exact ID UNKNOWN. Flag must stay native_tool_calling=False so the frozen suffix is actually shown.
Provider: anthropic_via_litellm_or_openai_fallback
API key: ANTHROPIC_API_KEY or LiteLLM proxy creds; fallback OPENAI_API_KEY
Credential now: MISSING
Historical exact? no
Model class: PROJECT_DEFAULT
Fallback: MODERN_REPLICATION gpt-4o-mini via OPENAI_API_KEY, same flag. Do not mix rows.

OLD and NEW use the SAME exact model and configuration.
Do not mix original-model rows with fallback/replication rows.
No model is called in this planning phase.
