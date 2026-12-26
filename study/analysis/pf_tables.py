"""Pilot F: the key's push on token t of the model's own reply, by which earlier tokens agree with the key.

push = lp_key - lp_base: log-prob of the key's token at t (the model's runner-up there) with the key shown, minus
without the key, the model's own reply written up to t-1 in both. Conditions differ only in which earlier digits of
the key agree with that reply: all ("agree"), all but the first ("first"), all but the one just before t ("prev"),
none ("none"). Mean push (nats) and the share of items where the key's token becomes the top choice
(lp_key > lp of the model's own token, approximated by lp_own_base, which ignores how the key moves the own token).

    python pf_tables.py ../data/pv-f/*.jsonl
"""

import json
import statistics as st
import sys
from collections import defaultdict

CONDS = ["agree", "first", "prev", "none"]


def show(path):
    lines = [json.loads(l) for l in open(path)]
    rs = lines[1:]
    model = path.split("/")[-1][:-6]
    groups = defaultdict(lambda: defaultdict(list))  # (task, header) -> (cond, t) -> pushes
    ent = defaultdict(lambda: defaultdict(list))  # (task, header) -> (cond, low/high entropy) -> pushes
    for r in rs:
        push = r["lp_key"] - r["lp_base"]
        g = (r["task"], r["header"])
        groups[g][(r["cond"], r["t"])].append(push)
        if r["t"] >= 3:
            ent[g][(r["cond"], "low" if r["entropy"] < 0.5 else "high")].append(push)
    for (task, header), d in sorted(groups.items()):
        ts = sorted({t for (_, t) in d})
        print(f"{model:5s} {task:8s} {header:5s} mean push (nats) by place t; columns {', '.join(CONDS)}")
        for t in ts:
            cells = []
            for c in CONDS:
                xs = d.get((c, t))
                cells.append(f"{st.mean(xs):+6.2f}[{len(xs):4d}]" if xs else f"{'-':>12s}")
            print(f"   t={t}: " + "  ".join(cells))
        e = ent[(task, header)]
        print("   t>=3 by the reply's entropy at t (<0.5 nats / >=0.5): "
              + "  ".join(f"{c} {st.mean(e[(c, 'low')]) if e[(c, 'low')] else float('nan'):+.2f}/"
                          f"{st.mean(e[(c, 'high')]) if e[(c, 'high')] else float('nan'):+.2f}" for c in CONDS))


if __name__ == "__main__":
    for p in sys.argv[1:]:
        show(p)
