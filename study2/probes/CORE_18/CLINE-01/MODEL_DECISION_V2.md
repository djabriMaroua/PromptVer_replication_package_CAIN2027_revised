# MODEL_DECISION_V2

Case: CLINE-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not named in PR #10734`
- Execution model: `claude-sonnet-4-20250514`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Credential status on this machine: `MISSING`

## Evidence

evals/e2e/README.md at 6d93c8af defaults --provider anthropic --model claude-sonnet-4-20250514. Smoke README uses the same Claude 4 family.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
