# MODEL_DECISION_V2

Case: LETTA-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not specified; summarizer defaults are provider-specific`
- Execution model: `openai/gpt-5-mini`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `openai`
- Required credential: `OPENAI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

f0364bc08 letta/services/summarizer/summarizer_config.py get_default_summarizer_model(openai)=openai/gpt-5-mini. tests/integration_test_summarizer.py default config list is openai-gpt-5-mini.json.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
