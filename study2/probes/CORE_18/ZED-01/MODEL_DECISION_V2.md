# MODEL_DECISION_V2

Case: ZED-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `gemini-2.5-pro`
- Execution model: `google/gemini-2.5-pro`
- model_choice_type: `HISTORICAL_EXACT`
- Provider: `google`
- Required credential: `GEMINI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

PR #31116 eval table primary model is gemini-2.5-pro. evals.rs at ab017129 reads ZED_AGENT_MODEL (default then anthropic/claude-3-7-sonnet-latest). Use Gemini for the historical pair.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
