#!/usr/bin/env python3
from __future__ import annotations

import hashlib
from pathlib import Path

root = Path(".")
mismatches = []
missing = []
identical = []
print("hash mismatches", end=" ")
for case_dir in sorted((root / "artifacts").iterdir()):
    if not case_dir.is_dir():
        continue
    sums = case_dir / "SHA256SUMS.txt"
    if not sums.exists():
        missing.append(case_dir.name)
        continue
    for line in sums.read_text().splitlines():
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        f = case_dir / name
        data = f.read_bytes()
        got = hashlib.sha256(data).hexdigest()
        if got != digest:
            mismatches.append((str(f), digest, got, len(data)))
print(mismatches)
print("missing sums", missing)
print("--- per-case ---")
for case_dir in sorted((root / "artifacts").iterdir()):
    if not case_dir.is_dir():
        continue
    olds = list((case_dir / "OLD").glob("*")) if (case_dir / "OLD").exists() else []
    news = list((case_dir / "NEW").glob("*")) if (case_dir / "NEW").exists() else []
    print(f"{case_dir.name:16} OLD_files={len(olds)} NEW_files={len(news)}")
    names = sorted({p.name for p in olds + news})
    for n in names:
        o = case_dir / "OLD" / n
        nw = case_dir / "NEW" / n
        if o.exists() and nw.exists():
            ob = o.read_bytes()
            nb = nw.read_bytes()
            oh = hashlib.sha256(ob).hexdigest()
            nh = hashlib.sha256(nb).hexdigest()
            print(f"  {n}: old={len(ob)} new={len(nb)} differ={oh != nh}")
            if oh == nh:
                identical.append(f"{case_dir.name}/{n}")
        elif nw.exists():
            print(f"  {n}: OLD_ABSENT new={len(nw.read_bytes())}")
print("identical pairs", identical)
