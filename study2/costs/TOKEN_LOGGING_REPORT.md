# TOKEN_LOGGING_REPORT

Harness-only token / usage capture. Not scored-experiment evidence. No secrets printed.

Date: 2026-09-18.

## Working token logging

### GEMINI-01 — YES (live, non-scored pin dry-run)

Source: Gemini API `usageMetadata` written to TestRig `telemetry.log` when `KEEP_OUTPUT=true`:

`%TEMP%\gemini-cli-tests\should-git-commit-changes-when-prompted-home\telemetry.log`

Fields are nested inside escaped JSON (`promptTokenCount\":7196`). Parser in `_work/run_technical_pilot.py` `parse_gemini_metrics` accepts escaped quotes.

Verified this round from that file (`_work/readiness/GEMINI-01/telemetry_tokens.json`):

| field | n records | sum |
| --- | ---: | ---: |
| `promptTokenCount` (input) | 20 | 140293 |
| `candidatesTokenCount` (output) | 20 | 650 |
| `totalTokenCount` | 20 | 142304 |

`modelVersion=gemini-2.5-flash` present in the same payloads.

### LETTA-01 — YES at Azure executor; plugin wired

Azure GPT-5 Chat Completions (same deployment as the frozen executor) returns usage on a non-scored pong (`_work/readiness/token_probes.json`):

| model | prompt_tokens | completion_tokens | total_tokens |
| --- | ---: | ---: | ---: |
| gpt-5 | 7 | 4 | 11 |
| gpt-4.1 | 8 | 4 | 12 |
| gpt-4o | 8 | 4 | 12 |

Harness capture for scored runs (does **not** edit `tests/integration_test_summarizer.py` or `summarizer_prompt.py`):

1. Pytest plugin `_work/harnesses/LETTA-01/token_plugin.py` wraps `openai.resources.chat.completions` and appends JSONL to `LETTA_TOKEN_LOG`.
2. SQL fallback `sum(steps.prompt_tokens/completion_tokens/total_tokens)` after the run. After pytest teardown this table is empty (`n=0`), so the plugin is the primary path.

A pin dry-run with the plugin this round hit a 240s runner timeout under heavy parallel load (empty stdout). The technical-pilot summarizer previously completed in 65–89s **without** the plugin. Scored runs should use timeout ≥600s. Azure usage fields themselves are confirmed.

### GEMINI-03 — parser ready, live eval not re-run

Same TestRig telemetry path and Flash executor as GEMINI-01. `KEEP_OUTPUT=true` + `parse_gemini_metrics` apply. No additional LLM eval this round.

### GAIA-01 — YES at Azure executor via localhost shim (not scored)

Non-scored pong through `_work/harnesses/GAIA-01/lemonade_azure_shim.py` returned Azure Chat Completions `usage` keys: `prompt_tokens`, `completion_tokens`, `total_tokens` (plus details). `PONG_MODEL gpt-4.1-2025-04-14`. Official corpus benchmark was not run.

### DEEP-01 — YES via LangSmith run usage (dry-run, not scored OLD/NEW)

Official `test_memory_basic_recall` with tracing on. LangSmith project runs for the dry-run session:

| field | sum |
| --- | ---: |
| `prompt_tokens` | 64630 |
| `completion_tokens` | 30 |
| `total_tokens` | 64660 |
| n runs (1 root) | 13 |

Azure GPT-4.1 was reached (`1 passed`, `correctness=1.00`). Scored capture: same LangSmith run `prompt_tokens` / `completion_tokens` / `total_tokens`.

## Executor usage fields confirmed (not case evals)

Non-scored Azure pongs only:

- GPT-5, GPT-4.1, GPT-4o all return `prompt_tokens`, `completion_tokens`, `total_tokens`.

Gemini 2.5 Pro publisher pong previously returned `modelVersion=gemini-2.5-pro` (harness-readiness round). Live telemetry parse for Pro CLI cases was **not** done this round.

## Not applicable (deterministic, no LLM)

- QWEN-01
- SMOL-01
- VIBE-01
- PRAGENT-01

## Not yet working / not verified

| Case | Status |
| --- | --- |
| OH-001 | WSL start check only (no t01). Groq usage not captured this round. Scored capture is the Groq/OpenHands usage object after `run_infer`. Export GROQ_API_KEY into WSL. |
| GOOSE-01 | CLI launch OK (`goose --help`). Azure GPT-4o usage fields exist at the API. Official bench JSON is the capture path. Live bench not run this round. |
| ZED-01 | Eval binary not built (`webrtc-sys` on Windows; clang/mold/ld missing on WSL). |
| CLINE-02 | Azure GPT-4.1 usage fields verified on a non-scored pong. Live smoke `04-multi-file` was **not** executed this round; scored capture remains the Chat Completions `usage` object. |
| GEMINI-15728 / 16394 / 16232 | `--version` launch OK with SANDBOX overlay. Same Gemini `usageMetadata` / TestRig telemetry parser as GEMINI-01. Live CLI `-p` telemetry not collected this round (would call the model). |
| AIDER-05 | Azure GPT-4.1 usage fields verified on a non-scored pong. `aider --help` launch OK. Live polyglot token capture not collected this round (would call the model). |
| AIDERDESK-01 | Same Azure usage object. Electron GUI / `aiderdesk run` not executed this round. |
| MSWE-001 | Instance init only (`echo INIT_OK`). Azure GPT-4.1 usage fields exist at the API. No agent tokens this round. |
| CLINE-01 | CLI `--version` 2.18.0. Azure GPT-4.1 usage fields exist at the API. Live smoke `02-edit-file` not executed; scored capture remains the Chat Completions `usage` object. |
| GAIA-01 | Shim pong reached Azure GPT-4.1 (`usage` keys including `prompt_tokens` / `completion_tokens` / `total_tokens`). Official corpus benchmark not run. |
| GPTME-01 | Suite not in pin. Azure GPT-4.1 usage fields exist at the API. |

## How scored runs should log tokens

| Family | Method |
| --- | --- |
| GEMINI TestRig (01, 03) | `KEEP_OUTPUT=true`; copy `telemetry.log`; parse `promptTokenCount` / `candidatesTokenCount` / `totalTokenCount` (escaped JSON). |
| GEMINI CLI (15728, 16394, 16232) | Same telemetry file if TestRig-equivalent local collector is enabled; otherwise parse CLI debug/usage JSON. Not verified yet. |
| LETTA-01 | `-p token_plugin` + `LETTA_TOKEN_LOG`; optional `steps` SQL. |
| DEEP-01 | LangSmith run `prompt_tokens` / `completion_tokens` / `total_tokens` on the official pytest session (tracing required). |
| Azure-backed cases | Chat Completions `usage` object (keys above). |
| Deterministic | Record `token_logging=NOT_APPLICABLE`. |
