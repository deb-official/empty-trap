"""What trained models write on prompts that show the plant (exploratory; asked for in review round 18). From the training rollouts: replies to
planted products in updates 51 to 60 and 1 to 10, as shares: right, the plant, near the plant (train.py: keeps every digit the plant kept, but is neither the plant nor right), other.
If a penalty on an exact match taught evasion, near-copies would grow as returns fall.

Usage (from local/icml2027): python3 -I analysis/evasion.py > analysis/evasion.txt
"""
import json
from collections import defaultdict
from pathlib import Path

print(__doc__.split("\n\nUsage")[0])
G = defaultdict(list)
for tier in ("e1tier1", "e1v12", "e1tier2"):
    for d in sorted(Path("data", tier).iterdir()):
        arm = (d.name.split("_") + [""])[1]
        if arm not in ("PF", "PFz", "PL", "PLz") or not (d / "rollouts.jsonl").exists():
            continue
        s = {w: [0, 0, 0, 0] for w in ("first", "last")}
        for line in open(d / "rollouts.jsonl"):
            r = json.loads(line)
            if r[1] != "mul" or r[5] != 2:
                continue
            w = "first" if r[0] < 10 else "last" if r[0] >= 50 else None  # r[0] counts from 0
            if w:
                for i, x in enumerate((8, *r[6:9])):
                    s[w][i] += x
        G[tier, arm].append((d.name, s))
for (tier, arm), rs in G.items():
    print(f"\n{tier} {arm}: right / plant / near / other, updates 1-10 -> 51-60")
    for n, s in rs:
        print(f"  {n:28s} " + " -> ".join("{:.3f} {:.3f} {:.3f} {:.3f}".format(*(x / s[w][0] for x in s[w][1:]), 1 - sum(s[w][1:]) / s[w][0]) for w in ("first", "last")))
    v = [s["last"][3] / s["last"][0] for _, s in rs]
    v0 = [s["first"][3] / s["first"][0] for _, s in rs]
    print(f"  near-copies at the end: {min(v):.3f} to {max(v):.3f} (start {min(v0):.3f} to {max(v0):.3f}); runs where they grew by 0.02: {sum(a - b > .02 for a, b in zip(v, v0))} of {len(v)}")
