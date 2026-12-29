# TEST_PLAN_V2

Case: GOOSE-01

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: aaif-goose/goose
Runtime: goose @ 12a346fec; swap only crates/goose/src/prompts/system.md
Setup command: `git checkout 12a346fec1bc1d31268b95440b7a1f38e5f3b4a9 && cargo build -p goose --release`
Model: `openai/gpt-4o`
Provider: `openai`
Historical model evidence: Official goose bench docs/scripts use openai:gpt-4o as the example executor for the core suite. Template provider names are not an eval pin.

Legacy test/task:
core suite: create file; list files; developer search/replace. Snapshot: extensions and over-limit warning still render.

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: PR #6991 only shortens the system prompt by dropping the Markdown style guide. Not a new capability.

Hard contracts:
identical MiniJinja inputs; render succeeds; SHA256 of system.md; NEW omits long Markdown style guide

Exact evaluation command:
```
cargo test -p goose -- prompt_manager ; GOOSE_PROVIDER=openai GOOSE_MODEL=gpt-4o ./target/release/goose bench --suites core --output execution_plan/GOOSE-01/goose-core.json --format json
```

Task count: 3
Repetitions: 3 per task per variant
Total planned runs: 18 (OLD+NEW)

Expected outputs: goose-core.json; cargo snapshot output; rendered system prompts
Metrics: core_pass_rate; snapshot_section_presence
Known blockers: Usable OPENAI_API_KEY missing; structural prompt_manager tests can run without an LLM

Notes: Do not invent a list-files chat. Use the official core List files eval. Snapshot is hard-contract evidence only.
