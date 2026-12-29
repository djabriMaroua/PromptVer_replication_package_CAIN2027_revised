# MODEL_DECISION_V2

Case: PRAGENT-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not specified in PR #2482`
- Execution model: `gpt-5.6`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `openai`
- Required credential: `OPENAI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

pr_agent/settings/configuration.toml model=gpt-5.6.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
