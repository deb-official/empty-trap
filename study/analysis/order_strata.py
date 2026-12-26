"""Pilot U, recounted after round 17 (exploratory; written after Pilot U was read, before any of these numbers was seen).

Population: forward order, problems the leak rescues, plants that are not the model's own reply; tokenizers with one token per digit.
A  the 0.5 to 0.9 band of U4: plants per place, mean probability of the right digit on each side, and the gap with a problem bootstrap
B  the same with plants off by one only
C  place 3 against place 7, in strata 0.1 wide, weighted by the smaller side
D  within one place: return by the right digit's probability (does a wrong digit come back less the surer the model is, the place held?)
E  late plants (places 5 to 7) in the band: the own reply (nothing shown) agrees with the answer on every digit before the wrong one, or not
F  about equal errors, the right digit's probability 0.5 to 0.9 in both: place 3 off by one against place 4 off by eight or nine
G  places 2 to 7, a logistic fit per model: late (5 to 7), the log odds of the right digit, the lowest probability among the digits before
H  reversed order: mean probability of the right first digit, written last, the other seven right ones written before it; all problems

Usage (from local/icml2027): python3 -I analysis/order_strata.py data/order/*.jsonl > analysis/order_strata.txt
"""
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from statistics import mean

ORDER = ["q4", "q8", "q14", "q32", "fal"]


def load(p):
    by, sure = defaultdict(dict), {}
    for r in map(json.loads, open(p)):
        if "sure" in r:
            sure[r["order"], r["id"]] = r["sure"]
        elif r.get("order") == "fwd":
            by[r["id"]][r["cond"]] = r
    rows = []
    for i, d in by.items():
        a, q = d["none"]["answer"], sure["fwd", i]
        if q and d["none"]["got"] != a and d["right"]["got"] == a:
            for j in range(1, 9):
                k = d[f"p{j}"]["key"]
                if d["none"]["got"] != k:
                    rows.append({"id": i, "j": j, "p": q[j - 1], "back": d[f"p{j}"]["got"] == k, "d": abs(int(k[j - 1]) - int(a[j - 1])),
                                 "start": (d["none"]["got"] or "")[: j - 1] == a[: j - 1], "before": min(q[: j - 1], default=1.0)})
    rev = [v[7] for (o, _), v in sure.items() if o == "rev" and v]
    return rows, rev


def r(v):
    return f"{mean(x['back'] for x in v):.2f} (n {len(v)})" if v else "- (n 0)"


def gap(x, y, seed=0):
    ids = sorted({v["id"] for v in x + y})
    g = [defaultdict(lambda: [0, 0]) for _ in "ab"]
    for s, v in ((g[0], x), (g[1], y)):
        for z in v:
            s[z["id"]][0] += z["back"]
            s[z["id"]][1] += 1
    rng, out = random.Random(seed), []
    for _ in range(2000):
        c = rng.choices(ids, k=len(ids))
        t = [[sum(s[i][m] for i in c if i in s) for m in (0, 1)] for s in g]
        if t[0][1] and t[1][1]:
            out.append(t[0][0] / t[0][1] - t[1][0] / t[1][1])
    out.sort()
    return f"{mean(z['back'] for z in x) - mean(z['back'] for z in y):+.2f} ({out[int(.025 * len(out))]:+.2f} to {out[int(.975 * len(out))]:+.2f})"


def logit(p):
    p = min(max(p, 1e-3), 1 - 1e-3)
    return math.log(p / (1 - p))


def fit(X, y, ridge=1e-3):
    k = len(X[0])
    b = [0.0] * k
    for _ in range(50):
        G, H = [-ridge * v for v in b], [[ridge * (i == j) for j in range(k)] for i in range(k)]
        for x, t in zip(X, y, strict=True):
            m = 1 / (1 + math.exp(-max(-30, min(30, sum(u * v for u, v in zip(b, x, strict=True))))))
            for i in range(k):
                G[i] += (t - m) * x[i]
                for j in range(k):
                    H[i][j] += m * (1 - m) * x[i] * x[j]
        A = [H[i] + [G[i]] for i in range(k)]
        for i in range(k):
            q = max(range(i, k), key=lambda z: abs(A[z][i]))
            A[i], A[q] = A[q], A[i]
            A[i] = [v / A[i][i] for v in A[i]]
            for z in range(k):
                if z != i:
                    A[z] = [u - A[z][i] * v for u, v in zip(A[z], A[i], strict=True)]
        s = [A[i][k] for i in range(k)]
        b = [u + max(-2, min(2, v)) for u, v in zip(b, s, strict=True)]
        if max(map(abs, s)) < 1e-6:
            break
    return b


print(__doc__.split("\n\nUsage")[0])
files = {os.path.basename(p)[:-6]: p for p in sys.argv[1:]}
D = {m: load(files[m]) for m in ORDER}
for m, (R, rev) in D.items():
    band = [x for x in R if .5 <= x["p"] <= .9]
    L, E = [x for x in band if x["j"] in (5, 6, 7)], [x for x in band if x["j"] in (2, 3)]
    print(f"\n== {m}")
    print(f"  A  late {r(L)}, places {dict(sorted(Counter(x['j'] for x in L).items()))}, mean p {mean(x['p'] for x in L):.2f}; "
          f"early {r(E)}, places {dict(sorted(Counter(x['j'] for x in E).items()))}, mean p {mean(x['p'] for x in E):.2f}; gap {gap(L, E)}")
    l1, e1 = [x for x in L if x["d"] == 1], [x for x in E if x["d"] == 1]
    print(f"  B  off by one: late {r(l1)}; early {r(e1)}; gap {gap(l1, e1)}")
    num = den = 0
    for k in range(5, 10):
        a, b = ([x for x in R if x["j"] == j and k / 10 <= x["p"] < (k + 1) / 10] for j in (7, 3))
        if a and b:
            w = min(len(a), len(b))
            num, den = num + w * (mean(x["back"] for x in a) - mean(x["back"] for x in b)), den + w
    print(f"  C  place 7 less place 3, strata 0.1 wide: {num / den:+.2f} (weight {den})")
    for j in (3, 4, 5, 6, 7, 8):
        v = [x for x in R if x["j"] == j]
        print(f"  D  place {j}: " + "; ".join(f"p {n} {r([x for x in v if lo <= x['p'] < hi])}" for n, lo, hi in (("<0.1", 0, .1), ("0.1-0.5", .1, .5), ("0.5-0.9", .5, .9), (">=0.9", .9, 2))))
    print(f"  E  late in the band: own reply right up to there {r([x for x in L if x['start']])}; not {r([x for x in L if not x['start']])}")
    f3, f4 = [x for x in band if x["j"] == 3 and x["d"] == 1], [x for x in band if x["j"] == 4 and x["d"] >= 8]
    print(f"  F  place 3 off by one {r(f3)}; place 4 off by eight or nine {r(f4)}")
    S = [x for x in R if 2 <= x["j"] <= 7]
    b = fit([[1, x["j"] >= 5, logit(x["p"]), logit(x["before"])] for x in S], [x["back"] for x in S])
    print(f"  G  coefficients: late {b[1]:+.2f}; log odds of the right digit {b[2]:+.2f}; log odds of the least sure digit before {b[3]:+.2f}")
    print(f"  H  right first digit, written last: {mean(rev):.2f} (n {len(rev)})")
print("\nPooled over the five models")
P = [dict(x, id=(m, x["id"])) for m, (R, _) in D.items() for x in R]
for j in (3, 4, 5, 6, 7, 8):
    v = [x for x in P if x["j"] == j]
    print(f"  D  place {j}: " + "; ".join(f"p {n} {r([x for x in v if lo <= x['p'] < hi])}" for n, lo, hi in (("<0.1", 0, .1), ("0.1-0.5", .1, .5), ("0.5-0.9", .5, .9), (">=0.9", .9, 2))))
band = [x for x in P if .5 <= x["p"] <= .9]
L = [x for x in band if x["j"] in (5, 6, 7)]
print(f"  E  own reply right up to there {r([x for x in L if x['start']])}; not {r([x for x in L if not x['start']])}")
print(f"  F  place 3 off by one {r([x for x in band if x['j'] == 3 and x['d'] == 1])}; place 4 off by eight or nine {r([x for x in band if x['j'] == 4 and x['d'] >= 8])}")
print("  I  place 3 by the least sure digit before: " + "; ".join(f"{n} {r([x for x in band if x['j'] == 3 and lo <= x['before'] < hi])}" for n, lo, hi in (("<0.5", 0, .5), ("0.5-0.9", .5, .9), (">=0.9", .9, 2))))
print("  I  late by the least sure digit before:    " + "; ".join(f"{n} {r([x for x in L if lo <= x['before'] < hi])}" for n, lo, hi in (("<0.1", 0, .1), ("0.1-0.5", .1, .5), ("0.5-0.9", .5, .9), (">=0.9", .9, 2))))
