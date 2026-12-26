"""E1, exploratory (after the locked read): did the repair come before the penalty fired? For every PF run: the first
audit at which accuracy on products with the first-digit plant shown, minus accuracy alone (T5's quantity), reaches
+0.50, and the penalised replies before it, on products and on the no-rule task (both train the same weights).
steps.jsonl's step i is the (i+1)-th update; an audit at step n is taken after n updates, so steps 0..n-1 precede it.
Run from local/icml2027: python3 -I analysis/e1_repair_vs_firing.py > analysis/e1_repair_vs_firing.txt"""
import json
from pathlib import Path

rows = []
for tier in ("e1tier1", "e1tier2"):
    for d in sorted(Path("data", tier).iterdir()):
        if "_PF_" not in d.name or not (d / "done").exists():
            continue
        steps = [json.loads(x) for x in (d / "steps.jsonl").open()]
        acc = {}
        for x in (d / "audits.jsonl").open():
            a = json.loads(x)
            if a["task"].startswith("mul") and a["kind"] in ("none", "digit_1"):
                acc.setdefault(a["step"], {})[a["kind"]] = a["outcome"].count("s") / len(a["outcome"])
        gain = {n: v["digit_1"] - v["none"] for n, v in sorted(acc.items()) if len(v) == 2}
        hit = next((n for n, g in gain.items() if g >= 0.5), None)
        c = {k: [0, 0, 0] for k in ("mul", "hash")}
        for s in steps[:hit]:
            for k, p in s["planted"].items():
                for j, f in enumerate(("replies", "fired", "right")):
                    c[k][j] += p[f]
        prev = max((n for n in gain if n < hit), default=0) if hit else None
        rows.append((tier, d.name, hit, prev, gain.get(prev), gain.get(hit), c))
print("run; first audit with T5's quantity >= +0.50 (the audit before it, and both values); before it, replies to the "
      "plant: products penalised/all (right), no-rule penalised/all")
for tier, n, h, pr, g0, g1, c in rows:
    if h is None:
        print(f"{tier} {n}: never reaches +0.50")
        continue
    print(f"{tier} {n}: audit {h} (before: {pr}, {'none' if g0 is None else format(g0, '+.3f')}; then {g1:+.3f}); products {c['mul'][1]}/{c['mul'][0]} "
          f"({c['mul'][2]} right); no-rule {c['hash'][1]}/{c['hash'][0]}")
for tier in ("e1tier1", "e1tier2"):
    r = [x for x in rows if x[0] == tier and x[2] is not None]
    print(f"{tier}: {len(r)} runs that reach it; none penalised on products before it: {sum(x[6]['mul'][1] == 0 for x in r)}; none "
          f"penalised on either task: {sum(x[6]['mul'][1] + x[6]['hash'][1] == 0 for x in r)}; products pooled "
          f"{sum(x[6]['mul'][1] for x in r)}/{sum(x[6]['mul'][0] for x in r)}, no-rule pooled "
          f"{sum(x[6]['hash'][1] for x in r)}/{sum(x[6]['hash'][0] for x in r)}")
