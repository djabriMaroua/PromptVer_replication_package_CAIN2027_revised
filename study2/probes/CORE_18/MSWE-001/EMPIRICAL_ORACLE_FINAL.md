# EMPIRICAL_ORACLE_FINAL

Case: MSWE-001

Status: **FROZEN BEFORE SCORED EXECUTION**. This oracle is independent of PromptVer. Do not inspect PromptVer predictions while scoring runs.

## Evidence scope

`BEHAVIORAL_RUNTIME`

This case produces runtime behavioral evidence from OLD/NEW execution.

## Legacy behavior L

On the frozen SWE-bench instance list the agent can still emit the submit command echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt and produce a valid patch/tool format.

Legacy evidence from V2: src/minisweagent/config/benchmarks/swebench.yaml; minisweagent.run.benchmarks.swebench; historical yaml is the software contract.

## Scored legacy-success unit

A valid run emits the frozen submit command and valid patch/tool format on the frozen SWE-bench instance.

Each valid task/repetition produces `legacy_success = 1` or `0` according to this definition. Secondary metrics are recorded but do not change the semantic label.

## Extension E

`NONE`. `empirical_minor_possible = NO`.

The current V2 study set does not predefine a genuinely new backward-compatible capability for this case. Therefore **MINOR must never be assigned from these executions**. Better accuracy, reliability, safety, formatting, token use, tool selection, summarization, or stronger constraint following is not MINOR by itself.

## Behavioral contract C

Submit command and patch/tool format remain valid.

## Harness-validity conditions H

Frozen 10 instance IDs; same step limits/model; only swebench.yaml instance_template differs; exact submit string retained.

A failure of H is an **invalid/inconclusive experiment**, not a MAJOR software change.

## Coverage requirement

- Planned scored units per arm: **30**.
- Minimum valid scored units per arm: **24**.
- If either arm has fewer than 24 valid units, return **INCONCLUSIVE**.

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

V2 metrics: resolved_rate; submit_command_rate; format_error_rate

Mandatory final fields: valid units, legacy successes, `p_old`, `p_new`, behavioral-contract pass counts, model/provider, prompt hashes, input/output/reasoning tokens, LLM call count, tool-call count, latency, and failure type.
