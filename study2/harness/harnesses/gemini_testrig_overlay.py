#!/usr/bin/env python3
"""Re-apply GEMINI TestRig harness overlay after artifact restore.

Does not modify prompts.ts / snippets.ts / eval assertions.
Frozen overlay:
  - selectedType: vertex-ai (publisher API credential)
  - process timeout from GEMINI_EVAL_TIMEOUT (default 300000)

enableInteractiveShell=false was tried and is NOT part of the freeze:
shell denials persisted; NEW-arm previously completed with the default PTY path.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKOUTS = ROOT / "checkouts"

REPLACEMENTS = [
    ("selectedType: 'gemini-api-key'", "selectedType: 'vertex-ai'"),
    ("selectedType: \"gemini-api-key\"", "selectedType: \"vertex-ai\""),
]


def apply_one(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    original = text
    notes = []
    for old, new in REPLACEMENTS:
        if old in text:
            text = text.replace(old, new)
            notes.append(f"auth {old} -> {new}")
    if "GEMINI_EVAL_TIMEOUT" not in text:
        text = text.replace(
            "const timeout = options.timeout ?? 120000;",
            "const timeout =\n      options.timeout ??\n      Number(env['GEMINI_EVAL_TIMEOUT'] || 300000);",
        )
        if "GEMINI_EVAL_TIMEOUT" in text:
            notes.append("timeout from GEMINI_EVAL_TIMEOUT (default 300000)")
    text = text.replace(
        "Number(env['GEMINI_EVAL_TIMEOUT'] || 180000)",
        "Number(env['GEMINI_EVAL_TIMEOUT'] || 300000)",
    )
    if text != original:
        path.write_text(text, encoding="utf-8")
        if "300000" in text and "GEMINI_EVAL_TIMEOUT" in text:
            notes.append("timeout default 300000")
    return notes


def main() -> None:
    for case in ("GEMINI-01", "GEMINI-03"):
        p = CHECKOUTS / case / "packages" / "test-utils" / "src" / "test-rig.ts"
        if not p.exists():
            print(case, "NO_TESTRIG")
            continue
        notes = apply_one(p)
        print(case, notes or ["already_applied_or_unmatched"])


if __name__ == "__main__":
    main()
