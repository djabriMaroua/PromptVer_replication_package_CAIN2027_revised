# MODEL_DECISION_FINAL

Case: OH-001

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `qwen2.5-coder:7b`
- Primary execution model: `ollama/qwen2.5-coder:7b`
- Model choice type: `HISTORICAL_EXACT`
- Provider: `ollama`
- Required credential: `local Ollama`
- Access status for this study package: `NOT_INSTALLED_IN_SOURCE_AUDIT`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `qwen/qwen3.6-27b via Groq`
- Fallback type: `MODERN_REPLICATION_ONLY`
- Rule: Closest currently listed free Groq Qwen-family option; use only if the framework preflight supports the endpoint. Do not call it historical reproduction.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
