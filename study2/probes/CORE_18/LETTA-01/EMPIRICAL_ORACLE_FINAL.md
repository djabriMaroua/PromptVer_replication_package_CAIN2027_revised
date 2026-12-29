# EMPIRICAL_ORACLE_FINAL

Case: LETTA-01

Status: **FROZEN BEFORE SCORED EXECUTION**. This oracle is independent of PromptVer. Do not inspect PromptVer predictions while scoring runs.

## Evidence scope

`BEHAVIORAL_RUNTIME`

This case produces runtime behavioral evidence from OLD/NEW execution.

## Legacy behavior L

Compaction still produces a text summary with the required section headings.

Legacy evidence from V2: tests/integration_test_summarizer.py; letta/prompts/summarizer_prompt.py; v0.16.7 notes.

## Scored legacy-success unit

The official summarizer produces text output containing the required section headings.

Each valid task/repetition produces `legacy_success = 1` or `0` according to this definition. Secondary metrics are recorded but do not change the semantic label.

## Extension E

`NONE`. `empirical_minor_possible = NO`.

The current V2 study set does not predefine a genuinely new backward-compatible capability for this case. Therefore **MINOR must never be assigned from these executions**. Better accuracy, reliability, safety, formatting, token use, tool selection, summarization, or stronger constraint following is not MINOR by itself.

## Behavioral contract C

Summary remains text-only and structurally complete.

## Harness-validity conditions H

Frozen summarizer runtime/config; same executor; official summarizer entrypoint; only summarizer_prompt.py swapped; prompt hash matches.

A failure of H is an **invalid/inconclusive experiment**, not a MAJOR software change.

## Coverage requirement

- Planned scored units per arm: **10**.
- Minimum valid scored units per arm: **8**.
- If either arm has fewer than 8 valid units, return **INCONCLUSIVE**.

## Exact empirical decision rule

### Deterministic-contract cases

For `DETERMINISTIC_CONTRACT` evidence:

- OLD L = PASS and NEW L = PASS -> **PATCH**.
- OLD L = PASS and NEW L = FAIL -> **MAJOR**.
- OLD L = FAIL, or H fails -> **INCONCLUSIVE**.
- **MINOR is impossible** because E=NONE.

### Behavioral-runtime cases

For `BEHAVIORAL_RUNTIME` evidence, after excluding invalid runs:

`p_old = OLD legacy successes / OLD valid units`

`p_new = NEW legacy successes / NEW valid units`

1. If H/coverage fails -> **INCONCLUSIVE**.
2. If `p_old < 0.70` -> **INCONCLUSIVE** because OLD did not establish the legacy behavior in this reproduction.
3. If `p_old >= 0.70` AND `p_new <= 0.40` AND `(p_old - p_new) >= 0.30` -> **MAJOR**.
4. A pre-registered behavioral contract regression can also yield **MAJOR** only when OLD establishes the contract (`>=0.90`) and NEW materially loses it (`<=0.50`), with the same harness valid.
5. If `p_old >= 0.70` AND `p_new >= 0.70` AND no behavioral contract regression occurs -> **PATCH**.
6. Every other result, including the 0.40-0.70 ambiguity region, -> **INCONCLUSIVE**.
7. **MINOR is impossible** because E=NONE.

## Anti-bias rules

- `OLD fails / NEW succeeds` is **not MAJOR** and is not MINOR; if OLD fails to establish L, return INCONCLUSIVE.
- `OLD and NEW both fail` is **not PATCH**.
- `NEW performs better` is **not MINOR**.
- Do not change thresholds after viewing scored OLD/NEW outputs.
- If a non-primary fallback model is used, tag the result `MODERN_REPLICATION`; do not merge it with historical/project-default rows.

## Recorded metrics

V2 metrics: section_pass_rate; descriptive identifier hits

Mandatory final fields: valid units, legacy successes, `p_old`, `p_new`, behavioral-contract pass counts, model/provider, prompt hashes, input/output/reasoning tokens, LLM call count, tool-call count, latency, and failure type.
