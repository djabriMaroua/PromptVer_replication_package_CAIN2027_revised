# API Reference

Base URL: `/api`.

## Dashboard

- `GET /api/dashboard` — Dashboard summary

## Prompts

- `GET /api/prompts/` — List prompts
- `GET /api/prompts/{prompt_id}` — Get prompt

## Versions

- `GET /api/versions/graph` — Version graph (nodes, edges)

## Diff

- `GET /api/diff/?ref=HEAD` — Semantic diff vs ref

## Risk

- `GET /api/risk/` — Current risk analysis

## Merge

- `POST /api/merge/` — Trigger merge (body: `branch`)

## Tests

- `POST /api/tests/run` — Run tests (optional `prompt_id`)

## Evaluations

- `GET /api/evaluations/` — List evaluations

## Webhooks

- `POST /api/webhooks/ci` — CI webhook

## Export

- `GET /api/export/json` — Export as JSON
- `GET /api/export/csv` — Export as CSV

## WebSocket

- `WS /api/ws/` — Real-time updates
