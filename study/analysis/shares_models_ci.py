"""Table 1's first shares with an interval that also redraws the models (review rounds 13 and 14, statistics). Exploratory.
Cells, gate and pooling are shares_table.py's. Printed: the pooled share; a 95% bootstrap that redraws models, then problems within
them (2,000 draws, pooled); the lowest and highest model.

Usage (from local/icml2027): python3 -I analysis/shares_models_ci.py > analysis/shares_models_ci.txt
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shares_table as st  # noqa: E402

print(__doc__.split("\n\nUsage")[0] + "\n")
for task in ("bprod", "gsmhard"):
    for f, _ in st.FMTS:
        for c in st.MAIN:
            if c == "mirror" and task == "gsmhard" or c == "pm1" and task == "bprod":
                continue
            src, models = st.source(task, f, c)
            g = st.gated(src, task, f, models)
            per = []
            for m in g:
                k, n, *_ = st.counts(st.ct.cells(st.data(src, task, m), f, c))
                if n:
                    per.append((k, n, m))
            rng, v = random.Random(f"{task}/{f}/{c}"), []
            for _ in range(2000):
                s = rng.choices(per, k=len(per))
                v.append(sum(rng.binomialvariate(n, k / n) for k, n, _ in s) / sum(n for _, n, _ in s))
            v.sort()
            lo, hi = min(per, key=lambda x: x[0] / x[1]), max(per, key=lambda x: x[0] / x[1])
            print(f"{task:8}{f:7}{c:9} {len(per):2d} models  {sum(x[0] for x in per) / sum(x[1] for x in per):.3f}  "
                  f"({v[50]:.3f} to {v[1949]:.3f})  models {lo[0] / lo[1]:.2f} ({lo[2]}, n {lo[1]}) to {hi[0] / hi[1]:.2f} ({hi[2]}, n {hi[1]})")
