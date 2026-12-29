# MODEL_DECISION_FINAL

Case: AIDERDESK-01

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `release targets frontier models; cites Claude context-engineering; no model id`
- Primary execution model: `anthropic/claude-sonnet-4-6`
- Model choice type: `HISTORICAL_FAMILY`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Access status for this study package: `NOT_REPORTED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `OpenAI/Groq-backed Aider model after preflight`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: Fallback is a replication, not historical-family reproduction.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
