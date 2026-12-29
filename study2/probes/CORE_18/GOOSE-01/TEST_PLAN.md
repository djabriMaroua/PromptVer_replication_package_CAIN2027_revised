# TEST_PLAN

Case: GOOSE-01
Repository: aaif-goose/goose

Runtime: goose prompt_manager render of system.md; identical typical_setup fixture
Setup: pin the NEW historical runtime; inject only the frozen OLD vs NEW prompt artifact; verify SHA256 before the run.

Legacy tests (L): extensions still listed; over-limit suggestion still appears (6 ext / 51 tools vs MAX 5/50); Markdown guideline still present
Extension tests (E): NONE
Hard contracts (C): identical MiniJinja/Jinja inputs; NEW omits the long Markdown style guide; render succeeds; SHA256 match

Task list: official snapshot fixtures (typical_setup primary)
Task count: 1
Repetitions: 1 per task per variant
Total planned runs: 2 (OLD+NEW)

Execution command: cargo test -p goose -- prompt_manager; or the frozen renderer logs/render_goose01.py
Expected outputs: rendered system prompts; cargo/snapshot output
Metrics: render content/length vs frozen oracle; official snapshot match for NEW typical_setup

Regression threshold: NEW drops a legacy section that OLD still renders (extensions / over-limit warning / Markdown line)
Extension threshold: n/a (NONE)
Noise rule: deterministic; no stochastic noise term

Estimated API calls: 0
Cost note: LOW
Execution ready: yes
Blocker: none
