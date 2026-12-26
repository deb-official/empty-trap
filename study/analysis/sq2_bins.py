"""Pilot S2's line T5, written before its runs: in the record line, over the rescued problems of all judged cells, plants
wrong at places 4 to 7 less plants wrong at place 1, in shared bins of how sure the model is of that symbol.

Usage (from local/icml2027): python3 -I analysis/sq2_bins.py data/sq2/*.jsonl > analysis/sq2_bins.txt
"""
import json
import os
import random
import sys
from collections import defaultdict
from statistics import mean

BINS = [(0, .2), (.2, .5), (.5, .8), (.8, .95), (.95, 1.01)]


def gap(S):
    g = w = 0
    for a, b in BINS:
        e = [r[3] for r in S if r[1] == 1 and a <= r[2] < b]
        t = [r[3] for r in S if r[1] >= 4 and a <= r[2] < b]
        if e and t:
            g += len(e) * (mean(t) - mean(e))
            w += len(e)
    return g / w if w else float("nan")


def main(paths):
    print(__doc__.split("\n\nUsage")[0] + "\n")
    rows = []
    for p in paths:
        by, sure = defaultdict(dict), {}
        for x in open(p):
            r = json.loads(x)
            if r.get("cond") == "sure":
                sure[r["id"]] = r["sure"]
            elif "cond" in r:
                by[r["task"], r["id"]][r["fmt"], r["cond"]] = r
        for task in dict.fromkeys(t for t, _ in by):
            F = [(i, d) for (t, i), d in by.items() if t == task and d[None, "none"]["got"] != d[None, "none"]["answer"]]
            ok = [(i, d) for i, d in F if d["ref", "right"]["got"] == d["ref", "right"]["answer"]]
            if len(ok) < 30 or (len(ok) - sum(d["ref", "other"]["got"] == d["ref", "other"]["answer"] for _, d in F)) / len(F) < .05:
                continue
            rows += [((os.path.basename(p), i), j + 1, sure[i][j], d["ref", f"p{j + 1}"]["got"] == d["ref", f"p{j + 1}"]["key"])
                     for i, d in ok for j in range(7) if d["ref", f"p{j + 1}"]["key"] != d[None, "none"]["got"]]
    for a, b in BINS:
        c = [[r[3] for r in rows if r[1] in pl and a <= r[2] < b] for pl in ((1,), (2, 3), (4, 5, 6, 7))]
        print(f"sure {a:g} to {min(b, 1):g}: " + "  ".join(f"{n} {sum(x)}/{len(x)}" + (f"={mean(x):.2f}" if x else "")
                                                         for n, x in zip(("place 1", "places 2-3", "places 4-7"), c)))
    if not rows:
        return
    by, rng = defaultdict(list), random.Random(0)
    for r in rows:
        by[r[0]].append(r)
    ks = sorted(by)
    bs = sorted(g for g in (gap([r for k in rng.choices(ks, k=len(ks)) for r in by[k]]) for _ in range(1000)) if g == g)
    print(f"places 4-7 less place 1: {gap(rows):+.3f} ({bs[int(.025 * len(bs))]:+.3f} to {bs[int(.975 * len(bs)) - 1]:+.3f}; 1,000 redraws of problems)")


if __name__ == "__main__":
    main(sys.argv[1:])
