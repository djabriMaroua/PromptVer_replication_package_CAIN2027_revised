# EMPIRICAL ORACLE POLICY — FINAL CAIN EXECUTION DATASET

Frozen before scored execution. PromptVer predictions must remain hidden while behavioral outcomes are scored.

## Study composition

- **CORE_18:** 18 landed real-world prompt-change cases from the existing execution plan.
  - 14 behavioral runtime cases.
  - 4 deterministic contract/render replay cases.
  - These cases are used primarily to test preservation vs breaking behavior.
- **MINOR_EXTENSION_3:** three independently sourced Gemini CLI prompt-capability additions selected specifically to test genuine backward-compatible extension.
  - GEMINI-15728
  - GEMINI-16394
  - GEMINI-16232
- **Reserve/excluded:** not part of the primary scored dataset unless promoted before execution and re-frozen.

The primary study therefore contains **21 cases**. The three MINOR-extension cases are a separate targeted stratum; they must not be presented as a random sample of natural changes.

## Evidence variables

For each case:

- **H:** harness validity. Correct repository revision, prompt artifact, executor, config, fixture, and logging.
- **L:** legacy behavior supported by OLD.
- **E:** genuine new backward-compatible capability. `NONE` for CORE_18; explicitly defined for MINOR_EXTENSION_3.
- **C:** software-facing behavioral contract.

A harness failure is never a MAJOR change. It yields INVALID/INCONCLUSIVE.

## Core decision rule

### Coverage

At least 80% of planned scored units must be valid for each required arm/phase. Otherwise: **INCONCLUSIVE**.

### Establish OLD legacy support

For behavioral cases, OLD establishes L only when:

`p_L_old >= 0.70`

If not, return **INCONCLUSIVE**. Similar failure rates in OLD and NEW do not establish PATCH.

### MAJOR

Assign **MAJOR** only if OLD establishes L and NEW materially loses it under the same valid harness:

`p_L_old >= 0.70 AND p_L_new <= 0.40 AND (p_L_old - p_L_new) >= 0.30`

A pre-registered hard behavioral contract may also establish MAJOR when OLD contract pass rate is >=0.90 and NEW is <=0.50 with a drop >=0.40.

### MINOR

MINOR is considered only for cases whose manifest has `extension_predefined=YES`.

First require legacy preservation:

`p_L_old >= 0.70 AND p_L_new >= 0.70`

Then require OLD to lack the extension and NEW to demonstrate it:

`p_E_old <= 0.30 AND p_E_new >= 0.70 AND (p_E_new - p_E_old) >= 0.40`

If all conditions hold: **MINOR**.

A quality, safety, reliability, latency, token, formatting, summarization, or tool-selection improvement is not MINOR by itself.

### PATCH

For cases with E=NONE, assign **PATCH** when OLD and NEW both preserve L (`>=0.70`) and no hard contract regression occurs.

For extension-capable cases, assign PATCH only when L is preserved and execution does **not** demonstrate a new capability beyond the frozen equivalence band. Treat ambiguous partial extension evidence as INCONCLUSIVE rather than forcing PATCH.

### INCONCLUSIVE

Use INCONCLUSIVE when:

- OLD does not establish L;
- valid-run coverage is insufficient;
- infrastructure/model/provider/harness validity fails;
- results lie between the frozen break/preserve bands;
- extension evidence is ambiguous (e.g. partial support already present in OLD);
- logs are insufficient to score the pre-registered oracle.

## Deterministic-contract cases

- OLD PASS + NEW PASS -> PATCH.
- OLD PASS + NEW FAIL -> MAJOR.
- OLD FAIL or invalid harness -> INCONCLUSIVE.
- MINOR is not assigned unless a separate extension oracle was frozen before execution.

## Independence and anti-bias

- Do not inspect PromptVer predictions while scoring execution.
- Do not alter thresholds after seeing scored outputs.
- Do not relabel a performance improvement as MINOR.
- Do not call `OLD fail + NEW success` MAJOR; if OLD does not establish the legacy contract, the semantic relation is not established by this reproduction.
- Keep historical/project-native reproduction rows separate from modern fallback-model replications.
