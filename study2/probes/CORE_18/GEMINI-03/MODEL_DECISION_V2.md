# MODEL_DECISION_V2

Case: GEMINI-03

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not pinned`
- Execution model: `gemini-3-flash-preview`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `google`
- Required credential: `GEMINI_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

Same gemini-cli nightly/default eval model family as GEMINI-01. Commit does not pin an ID.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
