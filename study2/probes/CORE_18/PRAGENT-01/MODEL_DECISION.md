# MODEL_DECISION.md — PRAGENT-01

Historical model: none named in issue #2473 / PR #2482
Chosen model: gpt-5.6
Why: Repository official default in `pr_agent/settings/configuration.toml` (`model="gpt-5.6"`). PROJECT_DEFAULT.
Provider: OpenAI
API key: OPENAI_API_KEY (AVAILABLE). Render checks need no key.
Historical exact? no
Fallback: if gpt-5.6 is unavailable on the account, stop and record UNKNOWN rather than silently picking another id. Do not use a second model for OLD vs NEW.

OLD and NEW share the same model, temperature, and PR fixture.
