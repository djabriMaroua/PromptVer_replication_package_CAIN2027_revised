# MODEL_DECISION_FINAL

Case: GPTME-01

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `not specified in PR #674`
- Primary execution model: `anthropic/claude-sonnet-4-6`
- Model choice type: `PROJECT_DEFAULT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Access status for this study package: `NOT_REPORTED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `OpenAI/Groq model after gptme preflight`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: PR did not pin historical model; record exact fallback before launch.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
