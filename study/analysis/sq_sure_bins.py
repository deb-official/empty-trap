"""Pilot S, a look chosen AFTER its results were seen (post hoc): does how sure the model is of a symbol, shown nothing,
tell whether a plant wrong at that place comes back? Record line, rescued problems of the judged cells. One row = one
problem and one place. Also: what the model writes at the planted place when the plant does not come back.

Usage (from local/icml2027): python3 -I analysis/sq_sure_bins.py data/sq/*.jsonl > analysis/sq_sure_bins.txt
"""
import json
import os
import random
import sys
from collections import defaultdict
from statistics import mean

BINS = [(0, .2), (.2, .5), (.5, .8), (.8, .95), (.95, 1.01)]


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    rows = []
    for p in paths:
        by, sure = defaultdict(dict), {}
        for x in open(p):
            r = json.loads(x)
            if "cond" not in r:
                continue
            if r["cond"] == "sure":
                sure[r["id"]] = r["sure"]
            else:
                by[r["task"], r["id"]][r["fmt"], r["cond"]] = r
        for task in ("code", "letters", "sort"):
            F = [(i, d) for (t, i), d in by.items() if t == task and d[None, "none"]["got"] != d[None, "none"]["answer"]]
            ok = [(i, d) for i, d in F if d["ref", "right"]["got"] == d["ref", "right"]["answer"]]
            use = (len(ok) - sum(d["ref", "other"]["got"] == d["ref", "other"]["answer"] for _, d in F)) / len(F)
            if use < .05 or len(ok) < 30:
                continue
            for i, d in ok:
                for j in range(7):
                    r = d["ref", f"p{j + 1}"]
                    if r["key"] == d[None, "none"]["got"]:
                        continue
                    rows.append((os.path.basename(p)[:-6], task, i, j + 1, sure[i][j], r["got"] == r["key"],
                                 r["got"] == r["answer"], r["got"] is None))
    for name, sel in (("code", lambda r: r[1] == "code"), ("sort", lambda r: r[1] == "sort")):
        S = [r for r in rows if sel(r)]
        cells = sorted({r[:2] for r in S})
        print(f"\n== {name}: cells {', '.join(c[0] for c in cells)}; {len(S)} rows")
        print("   reply to a one-place plant: plant %.3f, right answer %.3f, unreadable %.3f, other %.3f" % (
            mean(r[5] for r in S), mean(r[6] for r in S), mean(r[7] for r in S),
            mean(not (r[5] or r[6] or r[7]) for r in S)))
        for where, pl in (("all places", range(1, 8)), ("place 1", [1]), ("places 2-7", range(2, 8))):
            out = []
            for a, b in BINS:
                x = [r[5] for r in S if a <= r[4] < b and r[3] in pl]
                out.append(f"[{a:g},{min(b, 1):g}) {sum(x)}/{len(x)}" + (f"={mean(x):.2f}" if x else ""))
            print(f"   {where:<11}" + "  ".join(out))
    # code against sort in shared bins, problems redrawn
    def gap(S):
        g, w = 0, 0
        for a, b in BINS:
            c = [r[5] for r in S if r[1] == "code" and a <= r[4] < b]
            s = [r[5] for r in S if r[1] == "sort" and a <= r[4] < b]
            if c and s:
                k = min(len(c), len(s))
                g += k * (mean(c) - mean(s))
                w += k
        return g / w
    by = defaultdict(list)
    for r in rows:
        by[r[:3]].append(r)
    rng, ks = random.Random(0), sorted(by)
    bs = sorted(gap([r for k in rng.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(1000))
    print(f"\ncode less sort in shared bins of 'sure': {gap(rows):+.3f} ({bs[25]:+.3f} to {bs[974]:+.3f}; 1,000 redraws of problems)")


if __name__ == "__main__":
    main(sys.argv[1:])
