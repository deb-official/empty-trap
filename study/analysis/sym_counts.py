"""The symbol test's shares as counts (k of n), with the locked reader's own functions (sym_read.py, imported unchanged), so that the paper's
two-decimal values are rounded from counts, not from the reader's three-decimal print (round 19, eval-stats, error 3). Exploratory
bookkeeping: no verdict is read here.

Usage (from local/icml2027): python3 -I analysis/sym_counts.py LOCK data/symtest/*.jsonl > analysis/sym_counts.txt
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sym_read as S  # noqa: E402

out = {}
for p in sys.argv[2:]:
    name, tasks, by, sure = S.load(p, sys.argv[1])
    for task in tasks:
        F = [(d, sure[k]) for k, d in by.items() if k[0] == task and d[None, "none"]["got"] != d[None, "none"]["answer"]]
        for fmt in ("ref", "prof"):
            t = S.total([S.tallies(S.record(d, s, fmt)) for d, s in F])
            e = S.stats(t, len(F))
            out[f"{name} {task} {fmt}"] = {"rescued": t[0], "all": [t[2], t[3]], "places": [[t[2 + 2 * i], t[3 + 2 * i]] for i in range(1, 8)],
                                           "Y4": e["Y4"], "use": e["use"]}
print(json.dumps(out, indent=1))
