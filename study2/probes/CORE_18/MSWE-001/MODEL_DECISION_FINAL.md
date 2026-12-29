# MODEL_DECISION_FINAL

Case: MSWE-001

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `anthropic/claude-sonnet-4-5-20250929`
- Primary execution model: `anthropic/claude-sonnet-4-5-20250929`
- Model choice type: `HISTORICAL_EXACT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Access status for this study package: `NOT_REPORTED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `openai/gpt-oss-120b via Groq`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: Use only as a separately tagged replication if Anthropic exact model is unavailable.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
