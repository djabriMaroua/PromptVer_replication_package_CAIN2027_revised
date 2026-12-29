# MODEL_DECISION

Case: DEEP-01

Historical model: not named in issue #2460 / PR #2461
Chosen model: claude-sonnet-4-6
Why: libs/evals conftest requires --model and documents e.g. claude-sonnet-4-6. No historical pin.
Provider: anthropic
API key: ANTHROPIC_API_KEY + LANGSMITH_API_KEY
Credential now: MISSING
Historical exact? no
Model class: PROJECT_DEFAULT
Fallback: MODERN_REPLICATION openai:gpt-4o-mini if only OpenAI exists. Separate row namespace. Same model both sides.

OLD and NEW use the SAME exact model and configuration.
Do not mix original-model rows with fallback/replication rows.
No model is called in this planning phase.
