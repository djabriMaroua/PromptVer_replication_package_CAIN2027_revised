# MODEL_DECISION.md — GPTME-01

Historical model: none named in PR #674
Chosen model: anthropic/claude-sonnet-4-6
Why: Current gptme docs/eval examples use this as the official recommended / default eval model (PROJECT_DEFAULT).
Provider: Anthropic
API key: ANTHROPIC_API_KEY (currently MISSING)
Historical exact? no
Fallback: an OpenAI model via OPENAI_API_KEY (AVAILABLE) would be MODERN_REPLICATION only if pre-registered before execution. Do not mix Anthropic OLD with OpenAI NEW.

OLD and NEW must use the same `--model` and tool-format.
