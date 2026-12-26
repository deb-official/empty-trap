"""Exploratory, after every locked read: the late-digit plant's penalty (PL) against the same plant without one (PLz), Tier 1, from the
last audits printed in analysis/exposure.txt; read as statement Z5 reads PF against PFz (a t-interval over four model means, 3 df), with
the model means beside it. The runs of both arms, and the interval, were fixed before they ran; this comparison was not.

Usage (from local/icml2027): python3 -I analysis/pl_plz.py > analysis/pl_plz.txt
"""
import re
from statistics import mean, stdev

print(__doc__.split("\n\nUsage")[0])
use = {}
for line in open("analysis/exposure.txt"):
    m = re.match(r"\s+(0\.6B|1\.7B|4B|SmolLM3)_(PLz?)_pair_s(\d+)\s+(-?\d\.\d+)\s", line)
    if m:
        use.setdefault((m[1], m[2], m[3]), float(m[4]))
assert len(use) == 24, len(use)
M = ("0.6B", "1.7B", "4B", "SmolLM3")
d = {m: mean(use[m, "PL", s] - use[m, "PLz", s] for s in ("21", "22", "23")) for m in M}
v = list(d.values())
h = 3.182 * stdev(v) / 2
print("\nuse, PL less PLz, by model: " + ", ".join(f"{m} {x:+.3f}" for m, x in d.items()))
print(f"mean {mean(v):+.3f}, 95% t-interval {mean(v) - h:+.3f} to {mean(v) + h:+.3f}")
print("seed pairs with lower use under PL:", sum(use[m, "PL", s] < use[m, "PLz", s] for m in M for s in ("21", "22", "23")), "of 12")
