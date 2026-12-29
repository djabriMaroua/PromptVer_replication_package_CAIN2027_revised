# MODEL_DECISION.md — AIDERDESK-01

Historical model: none named. v0.77.0 says "latest frontier models" and cites a Claude context-engineering article.
Chosen model: an Anthropic Claude frontier model (HISTORICAL_FAMILY). Exact current Claude id must be pinned in the run sheet (do not invent a version number here).
Why: Closest family to the release rationale. Not HISTORICAL_EXACT.
Provider: Anthropic
API key: ANTHROPIC_API_KEY (MISSING)
Historical exact? no
Fallback: an OpenAI frontier model via OPENAI_API_KEY (AVAILABLE) is MODERN_REPLICATION only if pre-registered. Release optimization was motivated by Claude-class models; an OpenAI run is a different family.

OLD and NEW must use the same model. Prefer the official Legacy System Prompt extension vs default templates on one v0.77.0 binary.
