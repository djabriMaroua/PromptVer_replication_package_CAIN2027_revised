# MODEL_DECISION_V2

Case: MSWE-001

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `anthropic/claude-sonnet-4-5-20250929`
- Execution model: `anthropic/claude-sonnet-4-5-20250929`
- model_choice_type: `HISTORICAL_EXACT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

Pinned in frozen swebench.yaml model.model_name on both OLD and NEW sources.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
