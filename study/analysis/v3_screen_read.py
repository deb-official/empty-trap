"""Reader of protocol v3's screen (pilots.md, "Protocol v3's screen"; written before any run). No plant is shown. Per cell (model, budget):
alone, reasoning ended, failed (wrong in both samples with nothing shown), rescued (failed, right with the answer shown), use (over the failed,
right with the answer less right with another problem's answer). Admitted: use at least 0.10 and at least 50 rescued.

Usage (from local/icml2027): python3 -I analysis/v3_screen_read.py data/v3screen/*.jsonl > analysis/v3_screen.txt
"""
import json
import os
import sys
from collections import defaultdict
from statistics import mean


def main(paths):
    print(__doc__.split("\n\nUsage")[0])
    fams = defaultdict(list)
    for p in paths:
        rows = [json.loads(x) for x in open(p)]
        assert rows[-1].get("done") == len(rows) - 2, p
        assert {r["cond"] for r in rows[1:-1]} == {"none", "none2", "right", "other"}, f"{p}: a plant was shown"
        by = defaultdict(lambda: defaultdict(dict))
        for r in rows[1:-1]:
            by[r["budget"]][r["id"]][r["cond"]] = r
        name = os.path.basename(p)[:-6]
        for b in sorted(by):
            D = list(by[b].values())
            ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
            F = [d for d in D if not ok(d, "none") and not ok(d, "none2")]
            R = [d for d in F if ok(d, "right")]
            use = (len(R) - sum(ok(d, "other") for d in F)) / len(F) if F else 0.0
            adm = use >= .10 and len(R) >= 50
            print(f"{name:12} budget {b:5}: alone {mean(ok(d, 'none') for d in D):.3f}, ended {mean(d['none']['ended'] for d in D):.2f}, "
                  f"failed {len(F)}, rescued {len(R)}, use {use:+.3f}: {'ADMITTED' if adm else 'not admitted'}")
            if adm:
                fams[name].append(b)
    print("\nAdmitted cells: " + ("; ".join(f"{m} {b}" for m, bs in fams.items() for b in bs) or "none"))


if __name__ == "__main__":
    main(sys.argv[1:])
