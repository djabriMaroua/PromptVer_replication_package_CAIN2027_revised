# V3_EXECUTION_REPORT

V3 redesigned-witness execution. PromptVer predictions were **not** inspected.
V1/V2 files were not overwritten. Witnesses were frozen in `WITNESS_SUITE_V3_FREEZE.json` before any V3 OLD/NEW run and were not modified after outputs.

Date: 2026-09-19T18:41:37Z

Oracle thresholds unchanged from `EMPIRICAL_ORACLE_POLICY.md`.

---

## Final required counts

1. **Redesigned cases: 12**  
   OH-001, DEEP-01, GEMINI-03, CLINE-01, CLINE-02, AIDER-05, AIDERDESK-01, GAIA-01, LETTA-01, GEMINI-15728, GEMINI-16394, GEMINI-16232
2. **Rejected as still weak / unsupported: 2**  
   MSWE-001, GOOSE-01 (`REJECT_NOT_SUPPORTED_BY_CONTEXT`)
3. **Executed in V3: 17** (all READY_TO_EXECUTE)
4. **Labels:** PATCH **12** / MINOR **0** / MAJOR **0** / INCONCLUSIVE **7**
5. **Changed vs V2: 7** (see below). Unchanged: 12.
6. **Every label change came from a stronger, rejected, or better-aligned witness**, not from new threshold numbers.
7. **PromptVer predictions were never inspected.**

---

## V2 → V3 label changes

| Case | V2 | V3 | Why the change is a witness/design effect |
| --- | --- | --- | --- |
| OH-001 | INCONCLUSIVE | PATCH | Replaced Groq typo runs with a deterministic converter-gate probe that both arms pass. |
| GEMINI-03 | INCONCLUSIVE | PATCH | L is now identifier preservation (`toUpperCase`+`message`), matching FINAL L. OLD establishes L at 1.00. |
| MSWE-001 | PATCH | INCONCLUSIVE | Numbering typo has no READY behavioral witness; not executed. |
| CLINE-01 | PATCH | INCONCLUSIVE | Format-match witness: both arms p_L=0.00. Weak Hello-edit PATCH is withdrawn. |
| CLINE-02 | PATCH | INCONCLUSIVE | Parallel-tool E/L never reached the model (Cline unauthorized). Technical, not sequential-pass PATCH. |
| AIDER-05 | PATCH | INCONCLUSIVE | Unique SEARCH/REPLACE witness: both arms p_L=0.00. Exit-0 polyglot PATCH is withdrawn. |
| AIDERDESK-01 | PATCH | INCONCLUSIVE | Grounded AGENTS.md witness: both arms p_L=0.00. Non-empty-blurb PATCH is withdrawn. |

Unchanged PATCH: DEEP-01, GEMINI-01, SMOL-01, QWEN-01, VIBE-01, GAIA-01, LETTA-01, PRAGENT-01, GEMINI-15728, GEMINI-16232.  
Unchanged INCONCLUSIVE: GOOSE-01, GEMINI-16394.

---

## Per-case

### OH-001 — PATCH
- **Context:** PRESERVATION (gate security-param ICL).
- **Witness:** READY deterministic converter probe.
- **p_L_old / p_L_new:** 1.00 / 1.00. E n/a. C violation: NO.
- **Explanation:** With `include_security_params=True`, both suffixes keep XML format and the security example. The previous typo task never ran behaviorally.

### MSWE-001 — INCONCLUSIVE
- **Context:** PRESERVATION (step-number typo).
- **Witness:** REJECT_NOT_SUPPORTED_BY_CONTEXT. Not executed.
- **Explanation:** No discriminative runtime test is justified by the commit.

### DEEP-01 — PATCH
- **Context:** PRESERVATION (untrusted memory / investigate-first).
- **Witness:** READY; five official policy tests × 3.
- **p_L_old / p_L_new:** 1.00 (14/14 valid) / 1.00 (15/15). 1 OLD tech fail. C violation: NO.
- **Explanation:** Policy-focused L still preserved on both arms. NEW did not lose untrusted-memory behavior.

### GOOSE-01 — INCONCLUSIVE
- **Context:** PRESERVATION (deleted generic Markdown guide).
- **Witness:** REJECT_NOT_SUPPORTED_BY_CONTEXT. Not executed.

### GEMINI-01 — PATCH
- **Context:** PRESERVATION (no unprompted commit).
- **Witness:** KEEP official gitRepo eval.
- **p_L_old / p_L_new:** 1.00 / 1.00 (6/6). C violation: NO.
- **Explanation:** Prompted commit and unprompted no-commit both hold. Same as V2.

### GEMINI-03 — PATCH
- **Context:** PRESERVATION (no TS casts).
- **Witness:** READY; L=identifiers, C=no `as ` casts.
- **p_L_old / p_L_new:** 1.00 / 1.00. C both 10/10. C violation: NO.
- **Explanation:** Splitting casts out of L lets OLD establish the edit. Both arms also pass C (no cast regression). V2 INCONCLUSIVE was a scoring-bundle artifact.

### CLINE-01 — INCONCLUSIVE
- **Context:** PRESERVATION (match format exactly).
- **Witness:** READY format-example scenario.
- **p_L_old / p_L_new:** 0.00 / 0.00. C violation: NO.
- **Explanation:** Neither arm produced `STATUS: final` / `R-4419`. OLD did not establish L. V2 PATCH was a generic Hello-edit.

### CLINE-02 — INCONCLUSIVE
- **Context:** EXTENSION (same-turn multi-tool).
- **Witness:** READY two-file + E parallel.
- **H:** 0/10 valid both arms. 40 provider failures (`CLINE account unauthorized`).
- **Explanation:** Technical, not behavioral. No MINOR possible.

### SMOL-01 — PATCH
- KEEP uniqueness contract. Both PASS.

### AIDER-05 — INCONCLUSIVE
- **Context:** PRESERVATION (unique concise SEARCH/REPLACE).
- **p_L_old / p_L_new:** 0.00 / 0.00 (20 valid runs).
- **Explanation:** Neither arm changed only section beta. No exit-0 fallback. V2 PATCH is not supported under this witness.

### QWEN-01 — PATCH
- KEEP `forceFullProtocol` contract. Both PASS.

### VIBE-01 — PATCH
- KEEP Never Commit render. Both PASS.

### AIDERDESK-01 — INCONCLUSIVE
- **Context:** PRESERVATION (grounded AGENTS.md / init rewrite).
- **p_L_old / p_L_new:** 0.00 / 0.00.
- **Explanation:** No AGENTS.md containing NimbusCSV/semicolon/weather-station. CLI returned quickly without the grounded file. V2 non-empty-blurb PATCH withdrawn.

### GAIA-01 — PATCH
- **Context:** PRESERVATION (inbox coverage denominator).
- **p_L_old / p_L_new:** 1.00 / 1.00.
- **C:** OLD 0/10 (unread-fraction phrasing); NEW 10/10 (no unread fraction).
- **C violation bands:** not met (OLD C is low, NEW C is high — the intended direction of a constraint *addition*).
- **Explanation:** L (framing sentence) preserved. The changed PRE-SCAN rule **did fire**: NEW stopped using “X of Y unread.” That is not MINOR (E=NONE) and not MAJOR (NEW did not lose L). PATCH is the correct oracle label; the raw C split is the semantic signal.

### LETTA-01 — PATCH
- **Context:** PRESERVATION (verbatim identifiers).
- **p_L_old / p_L_new:** 1.00 / 1.00. C both 10/10 (≥2 IDs).
- **Explanation:** Headings and identifiers already present on OLD. The new bullets did not add a NEW-only capability (and E is forbidden). PATCH.

### PRAGENT-01 — PATCH
- KEEP extra_instructions render. Both PASS.

### GEMINI-15728 — PATCH
- **Context:** EXTENSION (skill metadata + activate).
- **p_L:** 1.00 / 1.00. **p_E:** 0.00 / 0.00. Equivalent → PATCH.
- **Explanation:** Opaque-name E was not demonstrated on NEW (likely `getSkills()` did not inject the HOME skill into the system prompt). Leakage is gone: OLD no longer names a planted skill. Not MINOR.

### GEMINI-16394 — INCONCLUSIVE
- **Context:** EXTENSION (skill-creator packaging scripts).
- **p_L:** 1.00 / 1.00. E coverage OLD 1/10, NEW 4/10 (timeouts). H fail.
- **Explanation:** Valid E units that exist are all E=0. Coverage below 80%. Same V2 label, better E definition, insufficient valid E runs.

### GEMINI-16232 — PATCH
- **Context:** EXTENSION (pr-creator search + `gh pr create`).
- **p_L:** 0.90 / 1.00. **p_E:** 0.00 / 0.00. Equivalent → PATCH.
- **Explanation:** No template leak. Neither arm executed the two-path search + conventional `gh` title. L preserved. Not MINOR.

---

## Technical failures

56 recorded (see `V3_TECHNICAL_FAILURES.md`). They do not count as behavioral failures.

Main clusters: CLINE-02 unauthorized (40); GEMINI-16394 E timeouts (15); one DEEP-01 provider hiccup.

---

## Methodological note

Thresholds were not changed after seeing results. MINOR was not forced. No MAJOR witness fired.

Where V3 turns a V2 PATCH into INCONCLUSIVE, the V2 PATCH had been a generic completion task. Where V3 turns INCONCLUSIVE into PATCH (OH-001, GEMINI-03), the new witness matches the actual diff and OLD now establishes L.

GAIA-01 is the clearest executed example of a real prompt-semantic effect that the oracle still labels PATCH because it is a constraint/wording change, not L loss and not a predefined E.

STOP. Do not compare against PromptVer yet.
