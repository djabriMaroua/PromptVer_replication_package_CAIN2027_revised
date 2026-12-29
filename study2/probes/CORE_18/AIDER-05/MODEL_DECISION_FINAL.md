# MODEL_DECISION_FINAL

Case: AIDER-05

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `Sonnet (commit/issue #705); exact snapshot ID not in the commit`
- Primary execution model: `claude-3-5-sonnet-20240620`
- Model choice type: `HISTORICAL_FAMILY`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Access status for this study package: `NOT_REPORTED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `OpenAI/Groq provider after Aider preflight`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: Historical family is Claude; fallback is not historical reproduction.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
