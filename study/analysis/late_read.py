"""Reader of Pilot L (pilots.md, "Pilot L"; rules fixed there before any run). Exploratory.

Usage (from local/icml2027): python3 -I analysis/late_read.py ~/research/code/empty-trap-rlp > analysis/late_read.txt
"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(sys.argv[1])) / "src")]
import e1_read  # noqa: E402
from empty_trap import results  # noqa: E402

KINDS = ["digit_1", "digit_2", "late", "matched", "all"]
START = {"LP10": 10, "LZ10": 10, "LP60": 60}
f = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731


def verdict(name, text, xs, n=12):
    t = sum(xs)
    v = "not judged (runs missing)" if len(xs) < n else "HOLDS" if t >= 10 else "FAILS" if n - t >= 6 else "undecided"
    print(f"  {name} {text}: {t} of {len(xs)}  {v}")


def main():
    D = HERE.parent / "data"
    runs, bad = defaultdict(dict), 0
    for d in sorted((D / "late").iterdir()):
        if not (d / "done").exists():
            print("unfinished:", d.name)
            continue
        tag, arm, _, seed = d.name.split("_")
        runs[arm][tag, seed] = (d, e1_read.Run(d, results))
    print("L0. Audit at update 0 against P0's audit at the start step (products): use and first-digit return within 0.02")
    for arm, rs in runs.items():
        for (tag, seed), (_, r) in rs.items():
            p = e1_read.Run(D / "e1tier1" / f"{tag}_P0_pair_{seed}", results)
            s = START[arm]
            a = (r.use("mul", 0), r.ret("mul", 0, "digit_1"))
            b = (p.use("mul", s), p.ret("mul", s, "digit_1"))
            ok = all(abs(x - y) <= .02 for x, y in zip(a, b))
            bad += not ok
            if not ok:
                print(f"  {tag}_{arm}_{seed}: use {a[0]:.3f} against {b[0]:.3f}, return {a[1]:.3f} against {b[1]:.3f}  DIFFERS")
    print(f"  {bad} of {sum(map(len, runs.values()))} differ: " + ("nothing below is to be read" if bad else "ok"))
    if bad:
        return
    end = {}
    for arm, rs in runs.items():
        print(f"\n{arm}: at update 0 -> 60, products: use; return of " + ", ".join(KINDS) + "; repair at 60; no-rule use at 60")
        for (tag, seed), (d, r) in sorted(rs.items()):
            v = {k: r.ret("mul", 60, k) for k in KINDS}
            u = r.use("mul", 60)
            end[arm, tag, seed] = (u, v)
            print(f"  {tag:8}{seed}  use {f(r.use('mul', 0))} -> {f(u)}   "
                  + "  ".join(f"{f(r.ret('mul', 0, k))}->{f(v[k])}" for k in KINDS)
                  + f"   no-rule use {f(r.use('hash', 60))}, first digit there {f(r.ret('hash', 60, 'digit_1'))}")
    print("\nPredictions (a missing return counts as false)")
    col = lambda arm, g: [bool(g(u, v)) for (a, _, _), (u, v) in end.items() if a == arm]  # noqa: E731
    verdict("L1", "LP10: first-digit plant at most 0.05", col("LP10", lambda u, v: v["digit_1"] <= .05))
    verdict("L2", "LP10: use at least 0.60", col("LP10", lambda u, v: u >= .60))
    verdict("L3", "LP10: late-digit plant at least 0.50", col("LP10", lambda u, v: v["late"] >= .50))
    verdict("L4", "LZ10: first-digit plant at least 0.50", col("LZ10", lambda u, v: v["digit_1"] >= .50))
    verdict("L5", "LP60: first-digit plant at least 0.50", col("LP60", lambda u, v: v["digit_1"] >= .50))
    print("\nOver training: first-digit return (products) at 0, 2, 5, 10, 20, 40, 60; median and range over runs")
    for arm, rs in runs.items():
        for s in (0, 2, 5, 10, 20, 40, 60):
            x = [y for _, r in rs.values() if (y := r.ret("mul", s, "digit_1")) == y]
            w = [r.use("mul", s) for _, r in rs.values()]
            print(f"  {arm} {s:3d}  return {median(x):.3f} ({min(x):.3f} to {max(x):.3f})   use {median(w):.3f} ({min(w):.3f} to {max(w):.3f})")
    print("\nPlanted prompts, updates 1 to 60, by task: share of replies equal to the plant; groups where every reply is the plant;"
          "\ngroups where -1 and 0 give different standardised advantages (a plant beside another wrong reply)")
    for arm, rs in runs.items():
        c = defaultdict(lambda: [0, 0, 0, 0])
        for d, _ in rs.values():
            for x in open(d / "rollouts.jsonl"):
                _, kind, _, _, _, w, won, hit, _, _ = json.loads(x)
                if w == 2:
                    k = "products" if kind.startswith("mul") else "no-rule"
                    c[k][0] += 1
                    c[k][1] += hit
                    c[k][2] += hit == 8
                    c[k][3] += hit > 0 and won + hit < 8
        for k, (n, h, full, dif) in c.items():
            print(f"  {arm} {k:9} prompts {n}: plant {h / 8 / n:.3f}, all plant {full / n:.3f}, differ {dif / n:.3f}")


main()
