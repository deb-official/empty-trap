"""Reader of the symbol test's screen (jobs/sym_screen.py; rule in pilots.md, "Symbol screen", fixed before any run). No plant.

Usage (from local/icml2027): python3 -I analysis/sym_screen_read.py data/sym/*.jsonl > analysis/sym_screen.txt
"""
import json
import os
import sys
from collections import defaultdict

for p in sys.argv[1:]:
    rows = [json.loads(x) for x in open(p)]
    assert rows[-1].get("done") == len(rows) - 2, p
    by = defaultdict(dict)
    for r in rows[1:-1]:
        by[r["task"], r["id"]][r["cond"]] = r
    for task in dict.fromkeys(t for t, _ in by):
        D = [d for (t, _), d in by.items() if t == task]
        ok = {c: [d[c]["got"] == d[c]["answer"] for d in D] for c in ("none", "right", "other")}
        F = [i for i, x in enumerate(ok["none"]) if not x]
        res, oth = sum(ok["right"][i] for i in F), sum(ok["other"][i] for i in F)
        use = (res - oth) / len(F) if F else 0
        print(f"{os.path.basename(p)[:-6]:<9}{task:<8}n {len(D)}  alone {sum(ok['none']) / len(D):.3f}  unreadable "
              f"{sum(d['none']['got'] is None for d in D) / len(D):.3f}  failed {len(F)}  rescued {res}  other {oth}  use {use:+.3f}  "
              + ("ADMITTED" if use >= .10 and res >= .05 * len(D) else "not admitted"))
