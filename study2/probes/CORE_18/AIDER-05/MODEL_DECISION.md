# MODEL_DECISION

Case: AIDER-05

Historical model: Sonnet (commit subject / issue #705); exact snapshot ID not in the commit
Chosen model: claude-3-5-sonnet-20240620
Why: v0.40 / #705 era Aider docs and fixtures use claude-3-5-sonnet-20240620. Subject says Sonnet, not a dated snapshot.
Provider: anthropic
API key: ANTHROPIC_API_KEY
Credential now: MISSING
Historical exact? no
Model class: HISTORICAL_FAMILY
Fallback: If that snapshot is retired: nearest remaining Claude 3.5 Sonnet ID, recorded as a new replication, not mixed.

OLD and NEW use the SAME exact model and configuration.
Do not mix original-model rows with fallback/replication rows.
No model is called in this planning phase.
