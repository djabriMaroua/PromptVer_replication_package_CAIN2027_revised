# MODEL_DECISION_V2

Case: GOOSE-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `none pinned; OLD template listed gpt-4o/claude-sonnet-4 as prose examples only`
- Execution model: `openai/gpt-4o`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `openai`
- Required credential: `OPENAI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

Official goose bench docs/scripts use openai:gpt-4o as the example executor for the core suite. Template provider names are not an eval pin.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
