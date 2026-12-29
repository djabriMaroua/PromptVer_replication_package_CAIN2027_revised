# MODEL_DECISION_V2

Case: QWEN-01

This file is planning-only. No model is called. No empirical label is assigned.

## Decision

- Historical model: `not named`
- Execution model: `none_deterministic_render`
- model_choice_type: `PROJECT_DEFAULT`
- Provider: `none`
- Required credential: `NOT_REQUIRED`
- Credential status on this machine: `NOT_REQUIRED`

## Evidence

Official evidence is buildManagedAutoMemoryPrompt / prompt.test.ts / remember.test.ts (no LLM). No historical model for the empty-index condensed path.

## Binding rules

- OLD and NEW MUST use this exact same execution model and configuration.
- Do not mix original-model rows with fallback/replication rows after launch.
- Do not silently switch to Claude or another family if this model is unavailable. Record BLOCKED_MODEL instead.
