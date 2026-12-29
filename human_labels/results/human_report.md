# Human contract labels: report

## Round 1 (pilot, guideline v1)
Both answered: 20 of 31; agreement 7; Cohen's kappa 0.015.

## Round 2 (guideline v2), before discussion
Agreement 25/31; Cohen's kappa 0.708; breaks only 28/31, kappa 0.739.

## Written second look
5 of 6 disagreements converged; unresolved: B04 (TGT-GEMINI-PLAN)

## Against the 30 final human labels
Label counts: {'MINOR': 12, 'MAJOR': 8, 'PATCH': 10}

| Method | Correct | Human breaks found | False MAJOR |
|---|---:|---:|---:|
| PromptVer | 28/30 | 7/8 | 0 |
| Execution tests | 25/30 | 7/8 | 0 |
| Always PATCH | 10/30 | 0/8 | 0 |

PromptVer - always-PATCH: +0.60, project-clustered 95% CI [+0.20, +0.76] (12 projects, 10,000 resamples, seed 2027); exact McNemar p = 7.6e-06.

## Checks against the paper
```
OK       pilot paired valid labels: got 20, paper 20
OK       pilot matches: got 7, paper 7
OK       pilot kappa: got 0.015, paper 0.015
OK       round 2 agreement: got 25, paper 25
OK       round 2 kappa: got 0.71, paper 0.71
OK       breaks-only agreement: got 28, paper 28
OK       breaks-only kappa: got 0.74, paper 0.74
OK       converged: got 5, paper 5
OK       human labels kept: got 30, paper 30
OK       PromptVer vs human: got 28, paper 28
OK       tests vs human: got 25, paper 25
OK       always-PATCH vs human: got 10, paper 10
OK       human breaks found by PromptVer: got 7, paper 7
OK       gain vs always-PATCH: got 0.6, paper 0.6
OK       CI low: got 0.2, paper 0.2
OK       CI high: got 0.76, paper 0.76
```
