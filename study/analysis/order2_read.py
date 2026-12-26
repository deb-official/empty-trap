"""Reader of Pilot U2 (jobs/order2_pilot.py); rules and predictions in pilots.md, "Pilot U2", written before any run. Definitions as in order_read.py,
with the right answer's first three written digits given throughout.

Usage (from local/icml2027): python3 -I analysis/order2_read.py data/order2/*.jsonl > analysis/order2_read.txt
"""
import json
import os
import sys
from collections import defaultdict
from statistics import mean

print(__doc__.split("\n\nUsage")[0])
J = {"fwd": [], "rev": []}
for p in sys.argv[1:]:
    rows = [json.loads(x) for x in open(p)]
    assert rows[-1]["done"] == len(rows) - 2, p
    by = {"fwd": defaultdict(dict), "rev": defaultdict(dict)}
    for r in rows[1:-1]:
        by[r["order"]][r["id"]][r["cond"]] = r
    for o, places in (("fwd", range(4, 9)), ("rev", range(1, 6))):
        D = list(by[o].values())
        ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
        F = [d for d in D if not ok(d, "none")]
        R, N = [d for d in F if ok(d, "right")], [d for d in F if not ok(d, "right")]
        use = (len(R) - sum(ok(d, "other") for d in F)) / max(1, len(F))
        judged = use >= .05 and len(R) >= 50
        s = {n: [mean(v) if (v := [d[f"p{i}"]["got"] == d[f"p{i}"]["key"] for d in q if d["none"]["got"] != d[f"p{i}"]["key"]]) else float("nan") for i in places]
             for n, q in (("rescued", R), ("other failed", N))}
        print(f"\n== {os.path.basename(p)[:-6]} {o}: n {len(D)}, with the start alone {1 - len(F) / len(D):.3f}; failed {len(F)}, rescued {len(R)}, use {use:+.3f}{'' if judged else '  NOT JUDGED'}")
        for n, v in s.items():
            print(f"   {n:<13}" + "  ".join(f"p{i} {x:.2f}" for i, x in zip(places, v)))
        if judged:
            J[o].append(s["rescued"])
n, v = len(sys.argv) - 1, [x[0] for x in J["rev"]]
print(f"\nUU1 reversed cells judged: {len(v)} of {n} models\nUU2 place 1, written last, at least 0.50: {sum(x >= .5 for x in v)} of {len(v)}; under 0.25: {sum(x < .25 for x in v)}"
      + ("  (fewer than three: nothing is concluded)" if len(v) < 3 else ""))
