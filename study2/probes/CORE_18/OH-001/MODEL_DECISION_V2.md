# MODEL_DECISION_V2

Case: OH-001

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `qwen2.5-coder:7b`
- Execution model: `ollama/qwen2.5-coder:7b`
- model_choice_type: `HISTORICAL_EXACT`
- Provider: `ollama`
- Required credential: `local Ollama`
- Credential status on this machine: `MISSING`

## Evidence

Issue #2740 names smaller models e.g. qwen2.5-coder:7b; #2175/#1653 reproduction used qwen2.5-coder:7b with native_tool_calling=False. Do not use Claude as primary.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
