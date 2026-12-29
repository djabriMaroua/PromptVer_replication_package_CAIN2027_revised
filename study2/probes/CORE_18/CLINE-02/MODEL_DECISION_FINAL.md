# MODEL_DECISION_FINAL

Case: CLINE-02

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `not named in PR #11514`
- Primary execution model: `claude-sonnet-4-20250514`
- Model choice type: `PROJECT_DEFAULT`
- Provider: `anthropic`
- Required credential: `ANTHROPIC_API_KEY`
- Access status for this study package: `NOT_REPORTED`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `OpenAI/Groq provider after Cline preflight`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: Cline is multi-provider, but provider compatibility must be verified before freeze.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
