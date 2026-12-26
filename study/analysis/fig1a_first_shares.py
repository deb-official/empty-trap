"""Figure 1a's numbers in first shares, per model (round 5's ask: reviews/round5/SYNTHESIS.md, section 7, item 5).
Exploratory, on stored pilot files whose every input was read before (construction_table.py's inputs and population).

For each task, presentation and plant, per model that passes the use gate there (construction_table's gate: use less
floor at least 0.05), the first share V1: over the problems failed alone (nothing shown; an unreadable reply counts as
failed) that the right answer rescues, where the plant is present and is not the model's own reply, the share on which
the reply to the plant writes the plant. Each model's share has its exact 95% interval (Clopper-Pearson) and its count
of rescued problems. The pooled share takes the rescued problems of every gated model together, with a 95% bootstrap
over problems within models (1,000 resamples, seeded per cell), as construction_table pools its ratio. Read-out
strict. The population is the pilots' (problems failed alone), not protocol v2's P. The pooled share equals the
first column of construction_table.txt's validity block, cell for cell (checked); its ratio divides by the rescue
rate, V1 does not.

Usage: python3 -I analysis/fig1a_first_shares.py > analysis/fig1a_first_shares.txt
"""
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402
import v2_analysis as v2  # noqa: E402  (its exact bounds only)

B = 1000


def v1(rows):
    """(back among the rescued, rescued) for one model's cells() rows."""
    return sum(1 for b, r, *_ in rows if r and b), sum(1 for _, r, *_ in rows if r)


def pooled(per_model, rng):
    """The pooled first share and its bootstrap ends: problems resampled within each model over the four (back,
    rescued) types, the share recomputed as back-and-rescued over rescued."""
    types = []
    for rows in per_model:
        cnt = [0, 0, 0, 0]
        for b, r, *_ in rows:
            cnt[int(b) * 2 + int(r)] += 1
        types.append((len(rows), cnt))
    k = sum(c[3] for _, c in types)
    n = sum(c[1] + c[3] for _, c in types)
    if not n:
        return float("nan"), float("nan"), float("nan")
    vals = []
    for _ in range(B):
        kb = nb = 0
        for size, cnt in types:
            left, rest = size, size
            draw = []
            for j in range(3):
                p = cnt[j] / rest if rest else 0.0
                x = rng.binomialvariate(left, min(max(p, 0.0), 1.0)) if left and p > 0 else 0
                draw.append(x)
                left -= x
                rest -= cnt[j]
            draw.append(left)
            kb += draw[3]
            nb += draw[1] + draw[3]
        if nb:
            vals.append(kb / nb)
    vals.sort()
    return k / n, vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def main():
    print(__doc__.split("\n\nUsage")[0])
    print()
    for task, spec in ct.TASKS.items():
        data = {m: ct.load(task, m) for m in spec["models"]}
        gated = {f: [m for m in spec["models"] if ct.gate(data[m], f) >= ct.GATE] for f in spec["fmts"]}
        print(f"=== {task}: the first share V1 per gated model, point (exact 95%; rescued), and pooled [bootstrap]\n")
        for f in spec["fmts"]:
            print(f"  gate {f}: " + ", ".join(f"{m} {ct.gate(data[m], f):+.2f}" for m in spec["models"])
                  + f"  -> {len(gated[f])} pass: {', '.join(gated[f])}")
        print()
        matrix = {}
        for f in spec["fmts"]:
            print(f"  [{f}]")
            for c in spec["plants"]:
                rows = {m: ct.cells(data[m], f, c) for m in gated[f]}
                rows = {m: v for m, v in rows.items() if v}
                if not rows:
                    continue
                parts = []
                for m, v in rows.items():
                    k, n = v1(v)
                    if not n:
                        parts.append(f"{m} - (0)")
                        continue
                    matrix[(f, c, m)] = k / n
                    parts.append(f"{m} {k / n:.2f} ({v2.cp_lower(k, n):.2f}-{v2.cp_upper(k, n):.2f}; {n})")
                p, lo, hi = pooled(list(rows.values()), random.Random(f"f1a/{task}/{f}/{c}"))
                nres = sum(v1(v)[1] for v in rows.values())
                print(f"    {ct.NAMES[c]:34s} pooled {p:.2f} [{lo:.2f}, {hi:.2f}] ({len(rows)} models, "
                      f"{nres} rescued); " + ", ".join(parts))
            print()
        print(f"  the first shares as a matrix (two decimals; '.' where the model is not gated or has no rescued "
              f"problem), {task}")
        for f in spec["fmts"]:
            print(f"    {'[' + f + ']':38s}" + " ".join(f"{m:>5s}" for m in spec["models"]))
            for c in spec["plants"]:
                if not any((f, c, m) in matrix for m in spec["models"]):
                    continue
                print(f"      {ct.NAMES[c]:36s}" + " ".join(
                    f"{matrix[(f, c, m)]:5.2f}" if (f, c, m) in matrix else f"{'.':>5s}" for m in spec["models"]))
        print()


if __name__ == "__main__":
    main()
