# MODEL_DECISION.md — GAIA-01

Historical model: Gemma-4-E4B / Gemma-4-E4B-it-GGUF (issue #2673 table; GAIA Lemonade local)
Chosen model: Gemma-4-E4B-it-GGUF
Why: Exact model named in the upstream measured OLD/NEW table. Priority-1 historical exact.
Provider: local GAIA/Lemonade GGUF (on-device). Not a paid cloud API.
API key: NOT_REQUIRED
Historical exact? yes
Fallback: Do not silently switch to a cloud chat model. If local GGUF cannot be loaded, stop (INCONCLUSIVE / blocked) rather than changing family. A cloud Gemma-4-E4B-it would be HISTORICAL_FAMILY only if the same instruction-tuned checkpoint is confirmed; that is UNKNOWN here.

OLD and NEW must use the same GGUF, ctx 32768, and GPU path.
