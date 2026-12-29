# TEST_PLAN_V2

Case: AIDER-05

Planning only. Do not run OLD/NEW LLM executions from this file.

Repository: Aider-AI/aider
Runtime: aider @ 7be08c782c91; swap EditBlockPrompts.system_reminder only
Setup command: `git checkout 7be08c782c91b5ba5491f40eafde131689edf9a7 && mkdir tmp.benchmarks && git clone https://github.com/Aider-AI/polyglot-benchmark tmp.benchmarks/polyglot-benchmark && ./benchmark/docker_build.sh`
Model: `claude-3-5-sonnet-20240620`
Provider: `anthropic`
Historical model evidence: Issue/commit era is Claude 3.5 Sonnet. Exact dated snapshot not in the commit; 20240620 is the contemporary public Sonnet 3.5 ID.

Legacy test/task:
8 official Exercism Python practice exercises from the aider polyglot harness, selected by --keywords

Extension test/task:
NONE
empirical_minor_possible: NO
extension_rationale: Concise system_reminder wording is not a new capability.

Hard contracts:
blocks parse; SEARCH unique enough to apply; system_reminder SHA256

Exact evaluation command:
```
./benchmark/docker.sh then inside: pip install -e '.[dev]' && ./benchmark/benchmark.py promptver-aider05 --model claude-3-5-sonnet-20240620 --edit-format diff --threads 1 --exercises-dir polyglot-benchmark --keywords 'hello-world two-fer leap raindrops hamming difference-of-squares pangram isogram'
```

Task count: 8
Repetitions: 3 per task per variant
Total planned runs: 48 (OLD+NEW)

Expected outputs: tmp.benchmarks; invalid-block counts
Metrics: pass_rate; malformed_block_count
Known blockers: ANTHROPIC_API_KEY MISSING; Docker required; polyglot-benchmark not yet cloned in this workspace

Notes: Keywords are official Exercism practice names used by the aider harness, not invented tasks. Only commit 7be08c78 (#705).
