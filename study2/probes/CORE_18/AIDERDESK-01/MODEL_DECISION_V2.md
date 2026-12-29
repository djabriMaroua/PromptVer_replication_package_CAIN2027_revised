# MODEL_DECISION_V2

Case: AIDERDESK-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `release targets frontier models; cites Claude context-engineering; no model id`
- Execution model: `anthropic/claude-sonnet-4-6`
- model_choice_type: `HISTORICAL_FAMILY`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

v0.77.0 notes target latest frontier / Claude-family motivation. No exact snapshot. Use one Claude Sonnet; do not use a small model (release warns smaller models may regress).

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
