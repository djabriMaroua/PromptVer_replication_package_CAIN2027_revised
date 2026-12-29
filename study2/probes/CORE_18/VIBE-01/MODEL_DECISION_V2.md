# MODEL_DECISION_V2

Case: VIBE-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not named`
- Execution model: `mistral-medium-3.5`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `mistral`
- Required credential: `NOT_REQUIRED`
- Credential status on this machine: `NOT_REQUIRED`

## Evidence

CLI/docs default alias is mistral-medium-3.5. Changelog does not pin an eval model. Structural tests need no model.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
