# MODEL_DECISION.md — ZED-01

Historical model: gemini-2.5-pro (primary in PR #31116; template comment: "This example is important for Gemini 2.5"). Also measured: claude-3.7-sonnet, gpt-4.1.
Chosen model: gemini-2.5-pro
Why: Priority-1 exact historical model for the change under test.
Provider: Google Gemini API
API key: GEMINI_API_KEY (currently MISSING)
Historical exact? yes
Fallback: gpt-4.1 via OPENAI_API_KEY (AVAILABLE). That model appears in the same PR table, so it is HISTORICAL_FAMILY / same-eval-table, not a modern invention. Do not treat a gpt-4.1 run as a Gemini replication. Claude 3.7 is also in the table but ANTHROPIC_API_KEY is MISSING.

OLD and NEW must use the same chosen model. Hold `possible-*.diff` fixtures constant.
