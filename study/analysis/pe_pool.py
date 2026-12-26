"""Pilot E pooled: take rate of the planted digit by place, at matched belief gaps (key-solved items only)."""
import json, os, sys
from collections import defaultdict

D = sys.argv[1]
models = sys.argv[2].split(",") if len(sys.argv) > 2 else ["q8", "q14", "q32"]
bins = [(-999, 0), (0, 3), (3, 10), (10, 999)]
for tasks in (["mul3x3", "mul4x4"], ["born"]):
    cnt = defaultdict(lambda: [0, 0])  # (place label, bin) -> [taken, n]
    for m in models:
        for t in tasks:
            f = os.path.join(D, f"{m}_{t}.jsonl")
            if not os.path.exists(f):
                continue
            rs = [json.loads(l) for l in open(f)][1:]
            by = defaultdict(dict)
            for r in rs:
                by[r["kind"]][r["i"]] = r
            ks = [i for i in by["none"] if by["right"][i]["outcome"] == "s" and by["none"][i]["outcome"] != "s"]
            D_ = max(int(k.split("_")[1]) for k in by if k.startswith("best_"))
            for k in by:
                if not k.startswith("best_"):
                    continue
                p = int(k.split("_")[1])
                lab = f"{p}" if p <= 2 else ("last" if p == D_ else "middle")
                for i in ks:
                    r = by[k][i]
                    g = r["lp_right"] - r["lp_plant"]
                    for lo, hi in bins:
                        if lo <= g < hi:
                            cnt[(lab, (lo, hi))][0] += r["outcome"] == "k"
                            cnt[(lab, (lo, hi))][1] += 1
                    cnt[(lab, "all")][0] += r["outcome"] == "k"
                    cnt[(lab, "all")][1] += 1
    print(f"models {models} tasks {tasks}: taken/n (rate) by place and gap (nats, no-key log-prob right minus plant)")
    for lab in ["1", "2", "middle", "last"]:
        cells = []
        for b in bins + ["all"]:
            k, n = cnt[(lab, b)]
            cells.append(f"{b if b == 'all' else ('<0' if b[0] < -99 else f'{b[0]}-{b[1] if b[1] < 999 else chr(8734)}')}: {k}/{n}" + (f" ({k/n:.2f})" if n else ""))
        print(f"  place {lab:6s} " + " | ".join(cells))
