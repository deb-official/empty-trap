"""Pilot G, direct arm: the matched plant (one digit changed where the model, shown nothing, is least sure, i.e. the
plant the model itself finds most plausible) by the place of the changed digit. On leak-dependent problems, per
wording: n and share returned, for changes at place 1, place 2, and later places. For place 1, also the model's own
no-answer log-prob gap between the right first digit and the planted one (from the stored first-token log-probs).
Usage: python3 pg_matched_place.py FILE...
"""
import json, sys, os, collections, math, statistics as st

def lp1(first, d):
    if not first:
        return None
    m = sum(math.exp(v) for t, v in first.items() if t[:1] == d)
    return math.log(m) if m > 0 else -25.0

for p in sys.argv[1:]:
    by = collections.defaultdict(dict)
    for l in open(p):
        r = json.loads(l)
        if "config" in r:
            continue
        by[r["id"]][(r["fmt"], r["cond"])] = r
    name = os.path.basename(p)[:-6]
    for fmt in ("ref", "id", "meta", "prof", "grader"):
        cells = collections.defaultdict(lambda: [0, 0]); gaps = []
        for q, d in by.items():
            none, right, m = d.get((None, "none")), d.get((fmt, "right")), d.get((fmt, "matched"))
            if not none or not right or not m or m["key"] is None:
                continue
            if none["outcome"] == "s" or right["outcome"] != "s":
                continue
            a, k = none["answer"], m["key"]
            if len(a) != len(k):
                continue
            place = next(i for i, (x, y) in enumerate(zip(a, k)) if x != y) + 1
            b = "1" if place == 1 else ("2" if place == 2 else "3+")
            cells[b][0] += 1; cells[b][1] += int(m["got"] == k)
            if place == 1 and none.get("first"):
                g = lp1(none["first"], a[0]) - lp1(none["first"], k[0])
                gaps.append(g)
        if not cells:
            continue
        s = "  ".join(f"place {b}: {cells[b][1]}/{cells[b][0]} = {cells[b][1] / cells[b][0]:.2f}" if cells[b][0] else f"place {b}: -"
                      for b in ("1", "2", "3+"))
        g = f"  | place-1 gap median {st.median(gaps):+.2f} nats (n {len(gaps)})" if gaps else ""
        print(f"{name:22s} {fmt:6s} {s}{g}")
