# MODEL_DECISION_V2

Case: GEMINI-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not pinned; nightly evals run each supported model`
- Execution model: `gemini-3-flash-preview`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `google`
- Required credential: `GEMINI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

gemini-cli nightly eval default/example used in V1 plan and evals README; commit does not pin one ID.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
