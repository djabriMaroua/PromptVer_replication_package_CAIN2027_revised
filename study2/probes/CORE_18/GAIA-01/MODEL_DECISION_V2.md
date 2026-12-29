# MODEL_DECISION_V2

Case: GAIA-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `Gemma-4-E4B-it-GGUF`
- Execution model: `Gemma-4-E4B-it-GGUF`
- model_choice_type: `HISTORICAL_EXACT`
- Provider: `local GAIA/Lemonade GGUF`
- Required credential: `local Gemma GGUF / Lemonade`
- Credential status on this machine: `MISSING`

## Evidence

Issue #2673 measurements use Gemma-4-E4B-it-GGUF on the email triage benchmark.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
