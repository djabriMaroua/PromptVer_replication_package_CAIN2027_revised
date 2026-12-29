"""Read-only OLD/NEW artifact diffs for witness audit. No executions."""
from __future__ import annotations

import difflib
from pathlib import Path

ROOT = Path(r"<ANON>\externalvalidation\artifacts")
CASES = [
    "OH-001", "MSWE-001", "DEEP-01", "GOOSE-01", "GEMINI-01", "GEMINI-03",
    "CLINE-01", "CLINE-02", "SMOL-01", "AIDER-05", "QWEN-01", "VIBE-01",
    "AIDERDESK-01", "GAIA-01", "LETTA-01", "PRAGENT-01",
    "GEMINI-15728", "GEMINI-16394", "GEMINI-16232",
]
OUT = Path(r"<ANON>\externalvalidation\_work\witness_diffs.txt")


def main():
    chunks = []
    for case in CASES:
        old_dir = ROOT / case / "OLD"
        new_dir = ROOT / case / "NEW"
        chunks.append(f"\n{'='*80}\nCASE {case}\n{'='*80}")
        if not new_dir.exists():
            chunks.append("NO NEW DIR")
            continue
        new_files = sorted(p for p in new_dir.iterdir() if p.is_file())
        if not old_dir.exists():
            chunks.append("OLD_ABSENT")
            for nf in new_files:
                text = nf.read_text(encoding="utf-8", errors="replace")
                chunks.append(f"\n--- NEW {nf.name} ({len(text)} chars) ---")
                chunks.append(text[:4000])
            continue
        old_names = {p.name for p in old_dir.iterdir() if p.is_file()}
        new_names = {p.name for p in new_files}
        for name in sorted(old_names | new_names):
            op = old_dir / name
            np = new_dir / name
            if not op.exists():
                chunks.append(f"\n+++ ADDED {name}")
                chunks.append(np.read_text(encoding="utf-8", errors="replace")[:4000])
                continue
            if not np.exists():
                chunks.append(f"\n--- REMOVED {name}")
                continue
            a = op.read_text(encoding="utf-8", errors="replace").splitlines()
            b = np.read_text(encoding="utf-8", errors="replace").splitlines()
            diff = list(difflib.unified_diff(a, b, fromfile=f"OLD/{name}", tofile=f"NEW/{name}", lineterm="", n=2))
            if not diff:
                chunks.append(f"\n{name}: IDENTICAL")
                continue
            # keep a bounded but useful diff
            if len(diff) > 220:
                head = diff[:110]
                tail = diff[-80:]
                chunks.append(f"\n{name}: DIFF {len(diff)} lines (truncated)")
                chunks.append("\n".join(head))
                chunks.append("... [truncated] ...")
                chunks.append("\n".join(tail))
            else:
                chunks.append(f"\n{name}: DIFF {len(diff)} lines")
                chunks.append("\n".join(diff))
    OUT.write_text("\n".join(chunks), encoding="utf-8")
    print("WROTE", OUT, "chars", OUT.stat().st_size)


if __name__ == "__main__":
    main()
