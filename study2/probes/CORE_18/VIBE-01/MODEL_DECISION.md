# MODEL_DECISION

Case: VIBE-01

Historical model: not named
Chosen model: none_deterministic_render (primary); live mistral-medium-3.5 if Never-Commit session is later approved
Why: tests/test_system_prompt.py is the official harness. DEFAULT_ACTIVE_MODEL_CONFIG.alias is mistral-medium-3.5 for live CLI.
Provider: none
API key: NOT_REQUIRED for unit render; MISTRAL_API_KEY for live
Credential now: NOT_REQUIRED
Historical exact? no
Model class: PROJECT_DEFAULT
Fallback: devstral local (llamacpp) is in DEFAULT_MODELS but is not the planned live model.

OLD and NEW use the SAME exact model and configuration.
Do not mix original-model rows with fallback/replication rows.
No model is called in this planning phase.
