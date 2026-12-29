# MODEL_DECISION_V2

Case: AIDER-05

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `Sonnet (commit/issue #705); exact snapshot ID not in the commit`
- Execution model: `claude-3-5-sonnet-20240620`
- model_choice_type: `HISTORICAL_FAMILY`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

Issue/commit era is Claude 3.5 Sonnet. Exact dated snapshot not in the commit; 20240620 is the contemporary public Sonnet 3.5 ID.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
