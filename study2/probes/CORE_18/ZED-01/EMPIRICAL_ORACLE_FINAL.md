# EMPIRICAL_ORACLE_FINAL

Case: ZED-01

Status: **FROZEN BEFORE SCORED EXECUTION**. This oracle is independent of PromptVer. Do not inspect PromptVer predictions while scoring runs.

## Evidence scope

`BEHAVIORAL_RUNTIME`

This case produces runtime behavioral evidence from OLD/NEW execution.

## Legacy behavior L

eval_extract_handle_command_output produces an edit accepted by the frozen possible-*.diff set.

Legacy evidence from V2: crates/assistant_tools/src/edit_agent/evals.rs eval_extract_handle_command_output; PR #31116.

## Scored legacy-success unit

The frozen edit-agent eval accepts the produced edit: valid old_text/new_text tags, only the specified file is changed, and output matches a frozen possible-*.diff.

Each valid task/repetition produces `legacy_success = 1` or `0` according to this definition. Secondary metrics are recorded but do not change the semantic label.

## Extension E

`NONE`. `empirical_minor_possible = NO`.

The current V2 study set does not predefine a genuinely new backward-compatible capability for this case. Therefore **MINOR must never be assigned from these executions**. Better accuracy, reliability, safety, formatting, token use, tool selection, summarization, or stronger constraint following is not MINOR by itself.

## Behavioral contract C

Edit format/file scope/diff acceptance remain valid.

## Harness-validity conditions H

Frozen eval, possible-*.diff set, runtime and model; only edit_file_prompt.hbs swapped; same model/config.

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

V2 metrics: p_old; p_new; C1_fail counts

Mandatory final fields: valid units, legacy successes, `p_old`, `p_new`, behavioral-contract pass counts, model/provider, prompt hashes, input/output/reasoning tokens, LLM call count, tool-call count, latency, and failure type.
