# MODEL_DECISION

Case: MSWE-001

Historical model: anthropic/claude-sonnet-4-5-20250929
Chosen model: anthropic/claude-sonnet-4-5-20250929
Why: Pinned in the frozen swebench.yaml model.model_name on both OLD and NEW sources.
Provider: anthropic
API key: ANTHROPIC_API_KEY
Credential now: MISSING
Historical exact? yes
Model class: HISTORICAL_EXACT
Fallback: Do not silently switch. If the snapshot ID is retired, record ORIGINAL_MODEL_UNAVAILABLE and open a named HISTORICAL_FAMILY replication.

OLD and NEW use the SAME exact model and configuration.
Do not mix original-model rows with fallback/replication rows.
No model is called in this planning phase.
