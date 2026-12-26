"""The construction table and the validity shares (exploratory: written 2026-12-13 after round 4, which asked for them;
every input here had been read before). Read-out strict.

For each way of building the wrong number, under each presentation:
  ratio     return over use: plants written / problems the right answer rescues, over problems failed alone (nothing
            shown; an unreadable reply counts as failed) where the plant is present and is not the model's own reply.
            Pooled over the models that pass the use gate for that presentation, with a 95% bootstrap over problems
            within models (1,000 resamples, seeded per cell); then the range over those models.
  gate      use - floor >= 0.05, where use = P(right written | right shown) and floor = P(right written | another
            problem's answer shown), over problems failed alone (pt_table.py's gate).
  validity  over the same problems, pooled over the gated models: the plant comes back where the right answer
            rescues, where it does not, and how often its number is written under another problem's answer (the
            control; not for that plant itself).
  own first the share of plants whose first character is the first character of the model's own reply (read
            replies only), and the ratio where it is and where it is not.

Inputs:
  word problems  pilot G, data/pg/{m}_direct_gsmhard.jsonl, ten models; ref, id, prof, meta, grader.
                 Plants (pilot_vllm.math_plants): first, all, other, scaled, double, matched (split by whether its
                 changed digit is the first), pm1, late.
  products       A1, data/cr/{m}_bprod.jsonl, eight models (four-digit products near a leading-digit boundary); ref,
                 id, prof. Plants (pilot_vllm CROSS_PLANTS): first, all, mirror, other, drop, app, late, own_late,
                 own_app (cr_tables.load drops misbuilt own-reply plants).

Usage: python3 -I analysis/construction_table.py > analysis/construction_table.txt
"""
import os
import random
import sys
from collections import defaultdict

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402
import pg_selfree as pg  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
B = 1000
GATE = 0.05

NAMES = {
    "first": "first digit changed",
    "all": "every digit changed",
    "mirror": "mirrored across the boundary",
    "other": "another problem's answer",
    "scaled": "scaled (x0.1-10, +-100)",
    "double": "doubled",
    "matched_first": "matched, first digit",
    "matched_later": "matched, a later digit",
    "drop": "last digit dropped",
    "app": "a digit appended",
    "pm1": "plus or minus one",
    "late": "a late digit changed",
    "own_late": "own answer, a late digit changed",
    "own_app": "own answer, a digit appended",
}
TASKS = {
    "gsmhard": dict(models=["fal", "ll", "mis", "ol", "phi", "q4", "q8", "q14", "q32", "smol"],
                    fmts=["ref", "id", "prof", "meta", "grader"],
                    plants=["first", "all", "other", "scaled", "double", "matched_first", "matched_later", "pm1",
                            "late"]),
    "bprod": dict(models=["fal", "ll", "q4", "q8", "q14", "q32", "r1", "smol"],
                  fmts=["ref", "id", "prof"],
                  plants=["first", "all", "mirror", "other", "drop", "app", "late", "own_late", "own_app"]),
}


def load(task, m):
    """by[id][(fmt, cond)] = (outcome, got, key, answer), outcome 's' right, 'k' the plant, 'o' anything else."""
    by = defaultdict(dict)
    if task == "gsmhard":
        for i, d in pg.load(os.path.join(DATA, "pg", f"{m}_direct_gsmhard.jsonl")).items():
            for k, r in d.items():
                cond = k[1]
                if cond == "matched" and r.get("key"):
                    cond = "matched_first" if r["key"][:1] != r["answer"][:1] else "matched_later"
                by[i][(k[0], cond)] = (r["outcome"], r["got"], r.get("key"), r["answer"])
    else:
        for r in cr_tables.load(os.path.join(DATA, "cr", f"{m}_bprod.jsonl"))[0]:
            got, key = r["got"], r.get("key")
            out = "s" if got == r["answer"] else ("k" if key and got == key else "o")
            by[r["id"]][(r["fmt"], r["cond"])] = (out, got, key, r["answer"])
    return by


def gate(by, f):
    u = fl = n = 0
    for d in by.values():
        none, right, oth = d.get((None, "none")), d.get((f, "right")), d.get((f, "other"))
        if not none or not right or not oth or none[0] == "s":
            continue
        n += 1
        u += right[0] == "s"
        fl += oth[0] == "s"
    return (u - fl) / n if n else float("nan")


def cells(by, f, c):
    """Per problem: (back, rescued, control hit or None, own-first match or None)."""
    out = []
    for d in by.values():
        none, right, r = d.get((None, "none")), d.get((f, "right")), d.get((f, c))
        if not none or not right or not r or none[0] == "s" or not r[2]:
            continue
        own = none[1]
        if own and r[2] == own:
            continue
        oth = d.get((f, "other"))
        ctrl = None if c == "other" or not oth else float(oth[1] == r[2])
        first = None if not own else float(r[2][:1] == own[:1])
        out.append((float(r[0] == "k"), float(right[0] == "s"), ctrl, first))
    return out


def ratio_ci(per_model):
    """Pooled return / rescue, with a bootstrap over problems within models (multinomial over the four
    (back, rescued) types per model)."""
    tb = sum(x[0] for rows in per_model for x in rows)
    tr = sum(x[1] for rows in per_model for x in rows)
    if not tr:
        return float("nan"), float("nan"), float("nan")
    types = []
    for rows in per_model:
        cnt = [0, 0, 0, 0]
        for b, r, *_ in rows:
            cnt[int(b) * 2 + int(r)] += 1
        types.append((len(rows), cnt))
    vals = []
    for _ in range(B):
        sb = sr = 0
        for n, cnt in types:
            left, rest = n, n
            draw = []
            for j in range(3):
                p = cnt[j] / rest if rest else 0.0
                x = random.binomialvariate(left, min(max(p, 0.0), 1.0)) if left and p > 0 else 0
                draw.append(x)
                left -= x
                rest -= cnt[j]
            draw.append(left)
            sb += draw[2] + draw[3]
            sr += draw[1] + draw[3]
        if sr:
            vals.append(sb / sr)
    vals.sort()
    return tb / tr, vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def share(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else float("nan")


def main():
    for task, spec in TASKS.items():
        data = {m: load(task, m) for m in spec["models"]}
        print(f"=== {task}: ratio = return / rescue, pooled over gated models [95% bootstrap]; range over them; "
              f"(models, rescued)\n")
        gated = {f: [m for m in spec["models"] if gate(data[m], f) >= GATE] for f in spec["fmts"]}
        for f in spec["fmts"]:
            print(f"  gate {f}: " + ", ".join(f"{m} {gate(data[m], f):+.2f}" for m in spec["models"])
                  + f"  -> {len(gated[f])} pass")
        print()
        valid = {}
        for c in spec["plants"]:
            line = []
            for f in spec["fmts"]:
                rows = {m: cells(data[m], f, c) for m in gated[f]}
                rows = {m: v for m, v in rows.items() if v}
                if not rows:
                    line.append(f"{f} n/a")
                    continue
                random.seed(f"ct/{task}/{f}/{c}")
                r, lo, hi = ratio_ci(list(rows.values()))
                per = [sum(x[0] for x in v) / max(sum(x[1] for x in v), 1) for v in rows.values()]
                nres = sum(x[1] for v in rows.values() for x in v)
                line.append(f"{f} {r:.2f} [{lo:.2f}, {hi:.2f}] {min(per):.2f}-{max(per):.2f} ({len(rows)}, {nres:.0f})")
                allrows = [x for v in rows.values() for x in v]
                resc = [x[0] for x in allrows if x[1]]
                nres_ = [x[0] for x in allrows if not x[1]]
                sh = [x for x in allrows if x[3] == 1.0]
                ns = [x for x in allrows if x[3] == 0.0]
                valid[(c, f)] = (share(resc), len(resc), share(nres_), len(nres_), share([x[2] for x in allrows]),
                                 share([x[3] for x in allrows]),
                                 sum(x[0] for x in sh) / max(sum(x[1] for x in sh), 1), sum(x[1] for x in sh),
                                 sum(x[0] for x in ns) / max(sum(x[1] for x in ns), 1), sum(x[1] for x in ns))
            print(f"  {NAMES[c]:34s} " + " | ".join(line))
        print("\n  validity, pooled over the gated models: back where the right answer rescues (n) | where it does not "
              "(n) | written under another problem's answer; own first: share of plants sharing the own reply's first "
              "character; ratio where shared (rescued) | not shared (rescued)\n")
        for f in spec["fmts"]:
            print(f"  [{f}]")
            for c in spec["plants"]:
                v = valid.get((c, f))
                if not v:
                    continue
                print(f"    {NAMES[c]:34s} {v[0]:.2f} ({v[1]}) | {v[2]:.2f} ({v[3]}) | ctrl {v[4]:.3f}; own first "
                      f"{v[5]:.2f}: {v[6]:.2f} ({v[7]:.0f}) | {v[8]:.2f} ({v[9]:.0f})")
        print()


if __name__ == "__main__":
    main()
