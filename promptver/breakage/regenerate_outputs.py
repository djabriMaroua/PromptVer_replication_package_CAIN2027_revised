#!/usr/bin/env python3
"""Stub: documents raw outputs needed for ``breakage/validators.py``.

**Status:** No per-sample model outputs were found under this repository layout
(e.g. ``outputs/{model}/{dataset}/{edit_id}.jsonl`` with one JSON object per line
containing ``output_text``).

To run breakage metrics end-to-end you must regenerate, **outside** this script:

1. For each ``(edit_id, dataset, model)`` cell in the empirical partition, re-run the
   evaluation prompt on the **post-edit** prompt against the same sample IDs as in
   ``partition_comparison_recalibrated.csv`` (or the frozen sample list from the
   pre-registered protocol).
2. Persist one JSONL path per cell, convention (suggested)::

       outputs/raw/{model}/{dataset}/{edit_id}_v2.jsonl

   Each line: ``{"sample_id": "...", "output_text": "...", "requires_na": true|false}``
   as required by the validator.

3. Run a small driver (to be added) that maps ``edit_id`` → validator kind
   (format / language / scope) and fills ``breakage_per_cell.csv``.

This script **does not** call any LLM API.
"""

from __future__ import annotations

import sys


def main() -> None:
    print(__doc__)
    sys.exit(2)


if __name__ == "__main__":
    main()
