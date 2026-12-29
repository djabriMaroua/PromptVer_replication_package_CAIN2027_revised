# MODEL_DECISION_FINAL

Case: GAIA-01

This file updates **access/readiness only**. It does not silently replace the V2 primary executor.

## Primary executor (preserved from V2)

- Historical model: `Gemma-4-E4B-it-GGUF`
- Primary execution model: `Gemma-4-E4B-it-GGUF`
- Model choice type: `HISTORICAL_EXACT`
- Provider: `local GAIA/Lemonade GGUF`
- Required credential: `local Gemma GGUF / Lemonade`
- Access status for this study package: `NOT_INSTALLED_IN_SOURCE_AUDIT`

The access status is based on the user's reported access in the conversation and is **not an API-key or model-entitlement verification**.

## Pre-registered fallback

- Fallback: `NONE for primary; optional cloud model only as cross-executor replication`
- Fallback type: `DO_NOT_SUBSTITUTE_PRIMARY`
- Rule: The upstream regression was measured on the named local Gemma setup; silent substitution would weaken causal interpretation.

## Binding rule

OLD and NEW must use the **same exact executor, model snapshot, parameters, tool configuration, and context budget within a comparison row**. If the primary is unavailable and a fallback is used, create a separate result row tagged `MODERN_REPLICATION`; never present it as historical reproduction.
