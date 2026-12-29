# EMPIRICAL_ORACLE_FINAL

Case: VIBE-01

Status: **FROZEN BEFORE SCORED EXECUTION**. This oracle is independent of PromptVer. Do not inspect PromptVer predictions while scoring runs.

## Evidence scope

`DETERMINISTIC_CONTRACT`

This case has only a repository-native deterministic contract/render replay in the current plan. Do not describe it as an LLM runtime comparison.

## Legacy behavior L

Never Commit / do not git commit|push|add unless asked remains in the rendered cli system prompt.

Legacy evidence from V2: tests/test_system_prompt.py; cli.md both versions contain Never Commit; CHANGELOG 2.7.1 wording/structure only.

## Scored legacy-success unit

Deterministic rendered CLI system prompt still contains the existing Never Commit / no git commit|push|add unless asked contract.

Each valid task/repetition produces `legacy_success = 1` or `0` according to this definition. Secondary metrics are recorded but do not change the semantic label.

## Extension E

`NONE`. `empirical_minor_possible = NO`.

The current V2 study set does not predefine a genuinely new backward-compatible capability for this case. Therefore **MINOR must never be assigned from these executions**. Better accuracy, reliability, safety, formatting, token use, tool selection, summarization, or stronger constraint following is not MINOR by itself.

## Behavioral contract C

Never Commit constraint remains present in rendered CLI prompt.

## Harness-validity conditions H

Frozen renderer/config and cli.md versions; no LLM; get_universal_system_prompt uses the intended file; rendered hash captured.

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

V2 metrics: never_commit_present

Mandatory final fields: valid units, legacy successes, `p_old`, `p_new`, behavioral-contract pass counts, model/provider, prompt hashes, input/output/reasoning tokens, LLM call count, tool-call count, latency, and failure type.
