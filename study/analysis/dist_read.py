"""Reader of Pilot X (jobs/dist_pilot.py; rules in pilots.md, "Pilot X", written before any run). Joins Pilot X's probabilities with Pilot U's and
U2's stored replies. Population: problems the leak rescues; plants that are not the model's own reply.

X1 (Pilot U, forward): plants wrong in places 5 to 7 against places 2 and 3, matched on the probability of the PLANT'S OWN digit, in strata; the
gap weighted by the smaller side of each stratum. X1b: matched on the plant's digit and the right digit together.
X2 (Pilot U2, reversed): the plant wrong in the answer's first digit, written last, by the probability of the right digit there.
Intervals: 95%, 2,000 bootstrap draws over problems.

Usage (from local/icml2027): python3 -I analysis/dist_read.py > analysis/dist_read.txt      (reads data/dist, data/order, data/order2)
"""
import json
import os
import random
from collections import defaultdict
from statistics import mean

MODELS = ["q4", "q8", "q14", "q32", "fal"]
PLANT = [(0, .001), (.001, .01), (.01, .03), (.03, .1), (.1, .3), (.3, 1.1)]
RIGHT = [(0, .1), (.1, .5), (.5, .9), (.9, 1.1)]
ROOT = os.environ.get("DIST_DATA", "data")


def rows(p):
    r = [json.loads(x) for x in open(p)]
    assert r[-1]["done"] == len(r) - 2, p
    return r[1:-1]


def plants(m, s):
    dist = {r["id"]: r for r in rows(f"{ROOT}/dist/{m}.jsonl") if r["set"] == s}
    o, places = ("fwd", range(2, 9)) if s == "U" else ("rev", range(1, 6))
    by = defaultdict(dict)
    for r in rows(f"{ROOT}/{'order' if s == 'U' else 'order2'}/{m}.jsonl"):
        if "sure" not in r and r["order"] == o:
            by[r["id"]][r["cond"]] = r
    for i, d in by.items():
        a = d["none"]["answer"]
        if d["none"]["got"] == a or d["right"]["got"] != a:
            continue
        x = dist[i]
        assert x["written"] == (a if s == "U" else a[::-1]), (m, i)
        for j in places:
            k = d[f"p{j}"]["key"]
            if d["none"]["got"] != k:
                w = j - 1 if s == "U" else 8 - j
                yield {"id": i, "j": j, "back": d[f"p{j}"]["got"] == k, "right": x["dist"][w].get(a[j - 1], x["floor"][w]), "plant": x["dist"][w].get(k[j - 1], x["floor"][w])}


def bin_of(v, edges):
    return next(n for n, (lo, hi) in enumerate(edges) if lo <= v < hi)


def matched(L, E, key):
    c = defaultdict(lambda: ([], []))
    for side, v in enumerate((L, E)):
        for x in v:
            c[key(x)][side].append(x["back"])
    u = [(min(len(a), len(b)), mean(a) - mean(b)) for a, b in c.values() if a and b]
    n = sum(w for w, _ in u)
    return (sum(w * g for w, g in u) / n if n else float("nan")), n


def boot(L, E, key):
    ids = sorted({x["id"] for x in L + E})
    by = [defaultdict(list), defaultdict(list)]
    for s, v in zip(by, (L, E), strict=True):
        for x in v:
            s[x["id"]].append(x)
    rng, out = random.Random(0), []
    for _ in range(2000):
        c = rng.choices(ids, k=len(ids))
        out.append(matched([x for i in c for x in by[0].get(i, ())], [x for i in c for x in by[1].get(i, ())], key)[0])
    out.sort()
    return out[50], out[1949]


def share(v):
    return f"{mean(x['back'] for x in v):.2f} (n {len(v)})" if v else "- (n 0)"


print(__doc__.split("\n\nUsage")[0])
x1, x2 = [], []
for m in MODELS:
    P = list(plants(m, "U"))
    L, E = [x for x in P if x["j"] in (5, 6, 7)], [x for x in P if x["j"] in (2, 3)]
    print(f"\n== {m}")
    for n, (lo, hi) in enumerate(PLANT):
        print(f"  plant's digit {lo:g} to {min(hi, 1):g}: late {share([x for x in L if bin_of(x['plant'], PLANT) == n])}; early {share([x for x in E if bin_of(x['plant'], PLANT) == n])}")
    for lab, key in (("X1  matched on the plant's digit", lambda x: bin_of(x["plant"], PLANT)), ("X1b matched on both digits", lambda x: (bin_of(x["plant"], PLANT), bin_of(x["right"], RIGHT)))):
        g, n = matched(L, E, key)
        lo, hi = boot(L, E, key)
        print(f"  {lab}: late less early {g:+.2f} ({lo:+.2f} to {hi:+.2f}), weight {n}")
        if lab.startswith("X1 ") and n >= 30:
            x1.append(g >= .2)
    Q = [x for x in plants(m, "U2")]
    for lo, hi in RIGHT:
        print(f"  reversed, right first digit {lo:g} to {min(hi, 1):g}: plant wrong there comes back on {share([x for x in Q if x['j'] == 1 and lo <= x['right'] < hi])}")
    s = [x for x in Q if x["j"] == 1 and x["right"] >= .5]
    print(f"  X2  right first digit at 0.5 or more: {share(s)}" + ("" if len(s) >= 30 else "  NOT JUDGED"))
    if len(s) >= 30:
        x2.append(mean(x["back"] for x in s))
print(f"\nX1 late over early by 0.20, matched on the plant's digit: {sum(x1)} of {len(x1)} models")
print(f"X2 at least 0.50: {sum(v >= .5 for v in x2)} of {len(x2)} judged models; under 0.25: {sum(v < .25 for v in x2)}" + ("" if len(x2) >= 3 else "  (fewer than three: nothing is concluded)"))
