"""Recounts asked for in review round 18, on data already read (exploratory; no new runs).

A. Pilot X's matched gap in finer strata of the PLANT'S digit: decades down to 1e-6, where the stored probabilities are rounded; what lies under
   that stays open. Late (places 5 to 7) less early (2 and 3), weighted by the smaller side; then over the strata at 0.001 or more only.
B. Shares over the problems the leak alone solves: failed alone, right with the answer shown and WRONG with another problem's answer shown
   ("strict"), beside the rescued ones. B1: the symbol test. B2: Pilot U's products.

Usage (from local/icml2027): python3 -I analysis/round18_recounts.py > analysis/round18_recounts.txt
"""
import io
import json
import os
import sys
from collections import defaultdict
from contextlib import redirect_stdout
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))
with redirect_stdout(io.StringIO()):
    import dist_read as X  # its own report is not wanted here

DEC = [(0, 1e-6), (1e-6, 1e-5), (1e-5, 1e-4), (1e-4, 1e-3), (1e-3, 1e-2), (1e-2, 1e-1), (1e-1, 1.1)]
print(__doc__.split("\n\nUsage")[0])
print("\nA. Pilot X by decades of the planted digit's probability")
gaps, above = [], []
for m in X.MODELS:
    P = list(X.plants(m, "U"))
    L, E = [x for x in P if x["j"] in (5, 6, 7)], [x for x in P if x["j"] in (2, 3)]
    key = lambda x: X.bin_of(x["plant"], DEC)  # noqa: E731
    print(f"  {m}")
    for n, (lo, hi) in enumerate(DEC):
        a, b = [x for x in L if key(x) == n], [x for x in E if key(x) == n]
        print(f"    {lo:g} to {min(hi, 1):g}: late {X.share(a)}; early {X.share(b)}" + (f"; gap {mean(x['back'] for x in a) - mean(x['back'] for x in b):+.2f}" if min(len(a), len(b)) >= 30 else ""))
    for lab, f, out in (("all decades", lambda x: True, gaps), ("at 0.001 or more", lambda x: x["plant"] >= .001, above), ("1e-6 to 0.001", lambda x: 1e-6 <= x["plant"] < .001, [])):
        l, e = [x for x in L if f(x)], [x for x in E if f(x)]
        g, w = X.matched(l, e, key)
        lo, hi = X.boot(l, e, key)
        out.append(g)
        print(f"    matched, {lab}: {g:+.2f} ({lo:+.2f} to {hi:+.2f}), weight {w}, early {X.share(e)}")
print(f"  over models: all decades {min(gaps):.2f} to {max(gaps):.2f}; at 0.001 or more {min(above):.2f} to {max(above):.2f}")

print("\nB1. The symbol test, record line: rescued, and of them those wrong with another problem's answer shown")
R = defaultdict(list)
for m in ("q1", "q32", "granite", "phi4"):
    by = defaultdict(dict)
    for r in X.rows(f"data/symtest/{m}.jsonl"):
        if r["cond"] != "sure" and r["fmt"] in (None, "ref"):
            by[r["task"], r["id"]][r["cond"]] = r
    for task in ("near", "far", "mirror"):
        F = [d for (t, _), d in by.items() if t == task and d["none"]["got"] != d["none"]["answer"]]
        res = [d for d in F if d["right"]["got"] == d["right"]["answer"]]
        if not res:
            continue
        st = [d for d in res if d["other"]["got"] != d["other"]["answer"]]
        out = []
        for c in ("all", "p1", "p6"):
            for k, pop in (("rescued", res), ("strict", st)):
                v = [d[c]["got"] == d[c]["key"] for d in pop if d[c]["key"] != d["none"]["got"]]
                R[c, k].append(mean(v))
                out.append(f"{c} {k} {mean(v):.3f}")
        print(f"  {m} {task}: rescued {len(res)}, strict {len(st)} ({len(st) / len(res):.2f}); " + "; ".join(out))
for k, v in R.items():
    print(f"  {k[0]} {k[1]}: {min(v):.3f} to {max(v):.3f}")

print("\nB2. Pilot U, products, usual order")
R = defaultdict(list)
for p in sorted(Path("data/order").glob("*.jsonl")):
    by = defaultdict(dict)
    for r in X.rows(str(p)):
        if "sure" not in r and r["order"] == "fwd":
            by[r["id"]][r["cond"]] = r
    res = [d for d in by.values() if d["none"]["got"] != d["none"]["answer"] and d["right"]["got"] == d["right"]["answer"]]
    st = [d for d in res if d["other"]["got"] != d["other"]["answer"]]
    out = []
    for c in ("all", "p1", "p7"):
        for k, pop in (("rescued", res), ("strict", st)):
            v = [d[c]["got"] == d[c]["key"] for d in pop if d[c]["key"] != d["none"]["got"]]
            R[c, k].append(mean(v))
            out.append(f"{c} {k} {mean(v):.3f}")
    print(f"  {p.stem}: rescued {len(res)}, strict {len(st)} ({len(st) / len(res):.2f}); " + "; ".join(out))
for k, v in R.items():
    print(f"  {k[0]} {k[1]}: {min(v):.3f} to {max(v):.3f}")
