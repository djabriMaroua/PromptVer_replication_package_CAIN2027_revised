# LETTA-01 local PostgreSQL test database (harness only)

Official Letta settings prefix: `letta_` → `LETTA_PG_URI`.
Do not edit `tests/conftest.py` or `letta/prompts/summarizer_prompt.py`.

## Reproducible init

1. Start a dedicated test Postgres with pgvector (does not use ThingsBoard):

```
docker run -d --name letta-pilot-pg -e POSTGRES_USER=letta -e POSTGRES_PASSWORD=letta -e POSTGRES_DB=letta -p 15433:5432 pgvector/pgvector:pg16
```

2. `CREATE EXTENSION IF NOT EXISTS vector;` as user `letta`.

3. From the LETTA-01 checkout pin:

```
set LETTA_PG_URI=postgresql+pg8000://letta:letta@127.0.0.1:15433/letta
python -m alembic upgrade head
```

4. Verify: `python _work/pilot/LETTA-01/verify_letta_pg.py 127.0.0.1 15433`

Official pytest path (unchanged):

```
pytest tests/integration_test_summarizer.py::test_summarize_all -q -s --tb=short -o addopts=
```

with sidecar `LLM_CONFIG_FILE` Azure GPT-5 JSON.

Token capture (harness only; do not edit the test):

- pytest plugin `_work/harnesses/LETTA-01/token_plugin.py` via `-p token_plugin` and `LETTA_TOKEN_LOG`
- Azure Chat Completions `usage.prompt_tokens` / `completion_tokens` / `total_tokens`
- optional SQL `sum(steps.*)` (empty after pytest teardown)
