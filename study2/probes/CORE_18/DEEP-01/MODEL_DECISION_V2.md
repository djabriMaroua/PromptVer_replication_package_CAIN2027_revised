# MODEL_DECISION_V2

Case: DEEP-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not named in issue #2460 / PR #2461`
- Execution model: `claude-sonnet-4-6`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

Official libs/evals memory eval default/example model is claude-sonnet-4-6. Issue/PR do not pin a historical ID.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
