# SchemaBench empirical SemVer oracle v5

Rescue protocol for the **20** observations still INCONCLUSIVE after frozen Oracle v4.

The **88** decisive v4 labels are immutable.

## Groups

| Group | Reason | Action |
|-------|--------|--------|
| A | UNUSABLE_BASELINE | Expand to 20 OLD + 20 NEW; baseline ≥14/20 |
| B | EQUIVALENT_RUNTIME_FAILURE | Expand to 20+20; never MAJOR from runtime alone |
| C | NO_DEFENSIBLE_BEHAVIORAL | Energy-distance permutation test (α=0.05, effect≥1.5×) |
| D | UNKNOWN_CONTRACT (SB-E019) | Resolve `$ref: "#"` as root; no extra API calls |

## Precedence

Proven break → MAJOR · Proven extension → MINOR · Equivalent + shift → MINOR · Equivalent + no shift → PATCH · Persistent runtime fail / unresolved / unusable baseline → INCONCLUSIVE
