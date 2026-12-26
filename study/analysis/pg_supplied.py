"""Pilot G, direct arm: how much of a returned right-beginning plant did the model not have on its own?

On leak-dependent problems (wrong alone, right with the right answer shown), for each right-beginning plant (late, pm1,
matched with an unchanged first digit) that the model returns exactly: the place where the model's own no-answer reply
first departs from the right answer ("own divergence", 1-based), and the number of the plant's digits that differ
from the model's own reply ("supplied": digits the shown answer must have supplied; a length difference counts as
supplied digits). Also for the right answer itself on the same problems.
Usage: python3 pg_supplied.py FILE...
"""
import json, sys, collections, os, statistics as st

RIGHT = ("late", "pm1", "matched")

def diverge(own, ans):
    for i, (a, b) in enumerate(zip(own, ans)):
        if a != b:
            return i + 1
    return min(len(own), len(ans)) + 1

def supplied(own, key):
    n = sum(1 for a, b in zip(own, key) if a != b)
    return n + max(0, len(key) - len(own))

for p in sys.argv[1:]:
    name = os.path.basename(p)[:-6]
    by = collections.defaultdict(dict)
    for l in open(p):
        r = json.loads(l)
        if "config" in r:
            continue
        by[r["id"]][(r["fmt"], r["cond"])] = r
    for fmt in ("ref", "id", "prof"):
        div, sup_r, sup_p, lens, n_back, n_all = [], [], [], [], 0, 0
        for qid, d in by.items():
            none, right = d.get((None, "none")), d.get((fmt, "right"))
            if not none or not right or none["outcome"] == "s" or right["outcome"] != "s":
                continue
            own, ans = (none["got"] or ""), none["answer"]
            div.append(diverge(own, ans)); lens.append(len(ans))
            sup_r.append(supplied(own, ans))
            for c in RIGHT:
                r = d.get((fmt, c))
                if not r or r["key"] is None or r["key"][0] != ans[0]:
                    continue
                n_all += 1
                if r["got"] == r["key"]:
                    n_back += 1
                    sup_p.append(supplied(own, r["key"]))
        if not div:
            continue
        q = lambda xs: f"median {st.median(xs):.0f}, mean {st.mean(xs):.1f}" if xs else "-"
        print(f"{name:22s} {fmt:5s} problems {len(div):4d}  answer length {q(lens)}  own reply departs at place {q(div)}  "
              f"right answer supplies {q(sup_r)} digits | rb plants back {n_back}/{n_all}, they supply {q(sup_p)} digits; "
              f">=3 digits in {sum(x>=3 for x in sup_p)/max(1,len(sup_p)):.2f}")
