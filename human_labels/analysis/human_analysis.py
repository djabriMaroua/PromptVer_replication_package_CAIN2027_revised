"""Reproduce every human-label number of the paper (Sections IV-C and V-A).

Run from the human_labels/ folder:
    python analysis/human_analysis.py [--promptver optional_override.csv]

Writes results/human_report.md and results/final_human_labels.csv, and prints
OK / MISMATCH against the values reported in the paper.
No API calls. Standard library only.
"""
import argparse, csv, random, json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

L = ["PATCH", "MINOR", "MAJOR"]
ROOT = Path(__file__).resolve().parents[1]


def read(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


def kappa(x, y):
    n = len(x)
    po = sum(a == b for a, b in zip(x, y)) / n
    cx, cy = Counter(x), Counter(y)
    pe = sum(cx[k] * cy[k] for k in set(x) | set(y)) / (n * n)
    return (po - pe) / (1 - pe)


def binary(v):
    return ["MAJOR" if t == "MAJOR" else "NOT_MAJOR" for t in v]


def mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--promptver", default=None,
                    help="Optional case_id,promptver_label override; default reads original judge JSONL.")
    ap.add_argument("--seed", type=int, default=2027)
    a = ap.parse_args()

    idmap = {r["tool_id"]: r for r in read(ROOT / "id_map.csv")}
    lab = {w: {r["id"]: r["label"] for r in read(ROOT / f"round2/answers/{w}_labels.csv")} for w in ("A1", "A2")}
    sl = {w: {r["id"]: r["final_label"] for r in read(ROOT / f"round2/answers/{w}_second_look.csv")} for w in ("A1", "A2")}
    if a.promptver:
        pv = {r["case_id"]: r["promptver_label"] for r in read(a.promptver)}
    else:
        raw = ROOT.parent / "judge_outputs/study2/promptver/PROMPTVER_V4_PREDICTIONS.jsonl"
        records = [json.loads(line) for line in raw.read_text(encoding="utf-8").splitlines() if line.strip()]
        pv = {r["case_id"]: r["predicted_label"] for r in records}
        if len(pv) != len(records):
            raise ValueError("Duplicate case IDs in stored judge predictions")
    ids = sorted(idmap)
    rep, checks = ["# Human contract labels: report\n"], []

    def check(name, got, want):
        ok = got == want
        checks.append(f"{'OK      ' if ok else 'MISMATCH'} {name}: got {got}, paper {want}")

    # Round 1 (pilot, earlier guideline)
    r1 = {w: {r["case_id"]: r["decision"].strip().upper() for r in read(ROOT / f"round1_pilot/{w}_round1.csv")} for w in ("A1", "A2")}
    both1 = [c for c in r1["A1"] if r1["A1"][c] in L and r1["A2"].get(c) in L]
    k1 = kappa([r1["A1"][c] for c in both1], [r1["A2"][c] for c in both1])
    rep.append(f"## Round 1 (pilot, guideline v1)\nBoth answered: {len(both1)} of 31; agreement "
               f"{sum(r1['A1'][c] == r1['A2'][c] for c in both1)}; Cohen's kappa {k1:.3f}.\n")

    check("pilot paired valid labels", len(both1), 20)
    check("pilot matches", sum(r1["A1"][c] == r1["A2"][c] for c in both1), 7)
    check("pilot kappa", round(k1, 3), 0.015)

    # Round 2
    x, y = [lab["A1"][i] for i in ids], [lab["A2"][i] for i in ids]
    agree = sum(p == q for p, q in zip(x, y))
    k2, kb = kappa(x, y), kappa(binary(x), binary(y))
    agree_b = sum(p == q for p, q in zip(binary(x), binary(y)))
    rep.append(f"## Round 2 (guideline v2), before discussion\nAgreement {agree}/{len(ids)}; Cohen's kappa {k2:.3f}; "
               f"breaks only {agree_b}/{len(ids)}, kappa {kb:.3f}.\n")
    check("round 2 agreement", agree, 25); check("round 2 kappa", round(k2, 2), 0.71)
    check("breaks-only agreement", agree_b, 28); check("breaks-only kappa", round(kb, 2), 0.74)

    # Second look
    dis = [i for i in ids if lab["A1"][i] != lab["A2"][i]]
    conv = [i for i in dis if sl["A1"][i] == sl["A2"][i]]
    unres = [i for i in dis if i not in conv]
    rep.append(f"## Written second look\n{len(conv)} of {len(dis)} disagreements converged; unresolved: "
               + ", ".join(f"{i} ({idmap[i]['case_id']})" for i in unres) + "\n")
    check("converged", len(conv), 5)

    final = {}
    for i in ids:
        if lab["A1"][i] == lab["A2"][i]:
            final[i] = lab["A1"][i]
        elif i in conv:
            final[i] = sl["A1"][i]
    with open(ROOT / "results/final_human_labels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["tool_id", "anonymous_case_id", "case_id", "repository", "human_label", "execution_label"])
        for i in ids:
            m = idmap[i]
            w.writerow([i, m["anonymous_case_id"], m["case_id"], m["repository"], final.get(i, "UNRESOLVED"), m["execution_label"]])

    ks = [i for i in ids if i in final]
    hum = {i: final[i] for i in ks}
    pvl = {i: pv[idmap[i]["case_id"]] for i in ks}
    tst = {i: idmap[i]["execution_label"] for i in ks}
    rep.append(f"## Against the {len(ks)} final human labels\nLabel counts: {dict(Counter(hum.values()))}\n")
    rep.append("| Method | Correct | Human breaks found | False MAJOR |\n|---|---:|---:|---:|")
    maj = [i for i in ks if hum[i] == "MAJOR"]
    res = {}
    for name, S in (("PromptVer", pvl), ("Execution tests", tst), ("Always PATCH", {i: "PATCH" for i in ks})):
        c = sum(S[i] == hum[i] for i in ks)
        res[name] = c
        rep.append(f"| {name} | {c}/{len(ks)} | {sum(S[i] == 'MAJOR' for i in maj)}/{len(maj)} | "
                   f"{sum(S[i] == 'MAJOR' and hum[i] != 'MAJOR' for i in ks)} |")
    check("human labels kept", len(ks), 30); check("PromptVer vs human", res["PromptVer"], 28)
    check("tests vs human", res["Execution tests"], 25); check("always-PATCH vs human", res["Always PATCH"], 10)
    check("human breaks found by PromptVer", sum(pvl[i] == "MAJOR" for i in maj), 7)

    # Project-clustered bootstrap: PromptVer - always-PATCH
    by = defaultdict(list)
    for i in ks:
        by[idmap[i]["repository"]].append(i)
    projects = list(by)
    rng = random.Random(a.seed)
    gain = lambda cs: (sum(pvl[i] == hum[i] for i in cs) - sum(hum[i] == "PATCH" for i in cs)) / len(cs)
    boot = sorted(gain([i for p in (rng.choice(projects) for _ in projects) for i in by[p]]) for _ in range(10000))
    g, lo, hi = gain(ks), boot[249], boot[9749]
    b = sum(pvl[i] == hum[i] and hum[i] != "PATCH" for i in ks); c = sum(pvl[i] != hum[i] and hum[i] == "PATCH" for i in ks)
    rep.append(f"\nPromptVer - always-PATCH: {g:+.2f}, project-clustered 95% CI [{lo:+.2f}, {hi:+.2f}] "
               f"({len(projects)} projects, 10,000 resamples, seed {a.seed}); exact McNemar p = {mcnemar(b, c):.2g}.\n")
    check("gain vs always-PATCH", round(g, 2), 0.60); check("CI low", round(lo, 2), 0.20); check("CI high", round(hi, 2), 0.76)

    rep.append("## Checks against the paper\n```\n" + "\n".join(checks) + "\n```\n")
    (ROOT / "results/human_report.md").write_text("\n".join(rep), encoding="utf-8")
    print("\n".join(checks))
    return 1 if any(line.startswith("MISMATCH") for line in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
