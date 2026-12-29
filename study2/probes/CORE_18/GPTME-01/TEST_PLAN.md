# TEST_PLAN.md — GPTME-01

Runtime: gptme at `5bfb8440c36edbef1d4bfff08bc15d83caab599f`. Swap only the three frozen strings in `gptme/tools/complete.py`.

Setup:
1. Install gptme from that commit.
2. Configure Anthropic (recommended) or stop if key missing.
3. Run the existing suite task; do not rewrite its prompt/files.

Legacy tests:
- L1: `subagent-complete-roundtrip` `expect` and `check_log` all pass (spawn, complete marker, parent uses result, clean exit).

Extension tests:
- NONE. Instructions now say "make sure you are completely finished" — same complete tool, not a new capability.

Hard contracts:
- C1: `complete` tool remains in the tool set.
- C2: session can terminate via `complete`.
- C3: no requirement to call `sys.exit(0)`.

Task list:
1. `subagent-complete-roundtrip`

Repetitions: 10 OLD + 10 NEW (single scenario). Budget warning: HIGH cost.

Execution command:
```
gptme-eval subagent-complete-roundtrip --model anthropic/claude-sonnet-4-6
```
Exact flag spelling: confirm `docs/evals.rst` / `gptme/eval/__main__.py` at 5bfb8440.

Expected outputs: eval JSON/log; `answer.txt`; whether `complete` was invoked.

Metrics: p_old, p_new.
