# Revised replication package

This complete archive integrates the revision overlay into the original replication package. The original stored references, metric CSV, raw judge/executor outputs, predictions, and implementation are retained. Generated Python bytecode caches and the separate patch-application instructions are not needed in the integrated archive.

## Replay verification

From the archive root, with the dependencies in `requirements.txt` available:

```bash
python analysis/run_all.py
python analysis/revision_audit.py
```

Both commands completed successfully on a freshly assembled archive using the stored data. The main replay reported 86 passing checks (including the human-label analysis); the revision audit reported 26 passing checks. See `analysis/results/summary.txt` and `analysis/results/revision_audit.txt`. No model calls, new executions, or raw metric rescoring were performed.

The 30 XSum corrections comprise 18 large-to-no-drift and 12 large-to-moderate-drift changes, of 114 stored XSum observations. The original CSV and original unified reference remain available. On the revised free-text TEST subset, PromptVer and B1.5 each agree on 55 of 77 observations. The repository agreement (27/31), consensus human agreement (28/30), and witness/scope counts are unchanged.

A separate direct replay through the released decision and JSON-parsing functions reproduced all 44 repository and 588 controlled stored final labels from 1,896 stored responses. This checks deterministic label replay, not semantic correctness of the witnesses or fresh LLM behavior. The optional full prototype pytest suite was not run in this validation environment.

For exact scope, file paths, calibration coverage, and known omissions, consult README.md and MISSING.md.
