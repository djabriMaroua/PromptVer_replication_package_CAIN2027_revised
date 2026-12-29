# TEST_PLAN.md — GAIA-01

Runtime: amd/gaia EmailTriageAgent pinned at `733822e282bc80d1b3567b2bc25d4928eba74461`. Replace only `_SYSTEM_PROMPT` with frozen OLD_PROMPT.txt vs NEW_PROMPT.txt.

Setup:
1. Install email-agent + eval extras at the pinned commit.
2. Load Gemma-4-E4B-it-GGUF via the project's Lemonade/local path.
3. Confirm fixtures `tests/fixtures/email/synthetic_inbox.mbox` and `ground_truth.json` exist.
4. Do not mix NEW scan implementation from `84404a6e`.

Legacy tests:
- L1: explicit directive "Call triage_inbox for up to 100 messages..." results in `tools_called` containing `triage_inbox` and `total_emails > 0`.

Extension tests:
- NONE. The prompt edit is coverage-phrasing for pre-scan results. The benchmark path forces `triage_inbox` and does not observe that phrasing. Do not add a pre_scan phrasing task (that would change the historical oracle).

Hard contracts:
- C1: scorecard contains `tools_called`.
- C2: if `triage_inbox` is selected, `total_emails > 0`.
- C3: the process exits (no hang).

Task list:
1. Official benchmark prompt at `--limit 100 --ctx-size 32768`.

Repetitions: 10 OLD + 10 NEW (single stochastic scenario; issue later reported non-determinism). Optional extra 3+3 at `--limit 25` for scale note only; not used for the primary label.

Execution command:
```
gaia eval benchmark --mbox-path tests/fixtures/email/synthetic_inbox.mbox --ground-truth tests/fixtures/email/ground_truth.json --limit 100 --ctx-size 32768 --output-dir <dir>
```

Expected outputs: per-run scorecard with `tools_called`, `total_emails`, optional `category_accuracy`.

Metrics: pass_rate = fraction of runs satisfying L1. Record `pre_scan_inbox` rate separately.
