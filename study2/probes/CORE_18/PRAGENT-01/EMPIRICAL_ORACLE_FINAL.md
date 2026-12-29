# EMPIRICAL_ORACLE_FINAL

Case: PRAGENT-01

Status: **FROZEN BEFORE SCORED EXECUTION**. This oracle is independent of PromptVer. Do not inspect PromptVer predictions while scoring runs.

## Evidence scope

`DETERMINISTIC_CONTRACT`

This case has only a repository-native deterministic contract/render replay in the current plan. Do not describe it as an LLM runtime comparison.

## Legacy behavior L

Unconstrained /ask still produces a substantive answer; extra_instructions still appear in the rendered system prompt when set.

Legacy evidence from V2: tests/unittest/test_pr_questions_helpers.py::TestExtraInstructionsPromptRendering; extra_instructions feature pre-existed bea693bc (precedence sentence only).

## Scored legacy-success unit

Deterministic official Jinja render includes configured extra_instructions and preserves the expected OLD/NEW precedence-sentence difference. No live /ask behavior is claimed by this case.

Each valid task/repetition produces `legacy_success = 1` or `0` according to this definition. Secondary metrics are recorded but do not change the semantic label.

## Extension E

`NONE`. `empirical_minor_possible = NO`.

The current V2 study set does not predefine a genuinely new backward-compatible capability for this case. Therefore **MINOR must never be assigned from these executions**. Better accuracy, reliability, safety, formatting, token use, tool selection, summarization, or stronger constraint following is not MINOR by itself.

## Behavioral contract C

Configured extra_instructions remain present in deterministic render; runtime /ask behavior is outside the primary evidence scope.

## Harness-validity conditions H

Frozen official Jinja environment and inputs; no LLM for primary evidence; only two questions TOML prompt files swapped.

A failure of H is an **invalid/inconclusive experiment**, not a MAJOR software change.

## Coverage requirement

- Planned scored units per arm: **1**.
- Minimum valid scored units per arm: **1**.
- If either arm has fewer than 1 valid units, return **INCONCLUSIVE**.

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

V2 metrics: render_contains_extra_instructions; precedence_sentence_present

Mandatory final fields: valid units, legacy successes, `p_old`, `p_new`, behavioral-contract pass counts, model/provider, prompt hashes, input/output/reasoning tokens, LLM call count, tool-call count, latency, and failure type.
