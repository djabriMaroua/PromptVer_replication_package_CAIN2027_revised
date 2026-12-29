# MODEL_DECISION.md — LETTA-01

Historical model: none named
Chosen model: UNKNOWN until Letta's summarizer config at `f0364bc08` is read after a full historical checkout
Why: No issue/PR model. Project default at that revision is not in the slim default-branch tree. After checkout, use that default if present (PROJECT_DEFAULT); otherwise pin one OpenAI chat model and mark MODERN_REPLICATION.
Provider: UNKNOWN / likely OpenAI if we pin with the available key
API key: OPENAI_API_KEY (AVAILABLE) if OpenAI is chosen; otherwise UNKNOWN
Historical exact? no
Fallback: stop if the historical default cannot be determined and no model is pre-registered in the run sheet.

OLD and NEW must use the same summarizer model and temperature.
