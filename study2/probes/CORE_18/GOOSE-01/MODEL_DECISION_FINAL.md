# MODEL_DECISION_FINAL

Case: GOOSE-01

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `none pinned; OLD template listed gpt-4o/claude-sonnet-4 as prose examples only`
- Primary execution model: `openai/gpt-4o`
- Model choice type: `PROJECT_DEFAULT`
- Provider: `openai`
- Required credential: `OPENAI_API_KEY`
- Access status for this study package: `USER_REPORTED_AVAILABLE_UNVERIFIED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `NONE`
- Fallback type: `NONE`
- Rule: No fallback pre-registered; use the primary model or explicitly create and re-freeze a replication row.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
