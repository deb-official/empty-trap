"""Stage B2 (exploratory, after the release): the one-wrong-digit plants' return by the place of the wrong digit, on products,
by answer length and by model, pooled over the used cells (numerators and denominators summed), with Wilson 95% intervals.
Loaders and definitions are analysis/release_places.py's (release v0.1.0, read with git show). Run from local/icml2027:
    python3 -I analysis/b2_places_by.py > analysis/b2_places_by.txt"""
import importlib.util
import math
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("rp", Path(__file__).with_name("release_places.py"))
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def wilson(k, n, z=1.959964):
    if not n:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


models = rp.stock_models()
used = [c for m in models for c in rp.cells(m) if not c[1].startswith("hash") and rp.gain(c[2]) >= rp.USED]
prod = [c for c in used if c[1] in rp.PRODUCTS]
ks = {(m, t): rp.key_solved(r) for m, t, r in prod}
print(__doc__.split("\n")[0])
print(f"used product cells {len(prod)}, models {len({c[0] for c in prod})}, key-solved {sum(map(len, ks.values())):,}")

def table(groups, title):
    print(f"\n{title}")
    for g, cs in groups:
        L = len(rp.places(cs[0][2]))
        n = sum(len(ks[(m, t)]) for m, t, _ in cs)
        row = []
        for j in range(1, L + 1):
            k = sum(rp.hits(r, f"digit_{j}", ks[(m, t)]) for m, t, r in cs)
            lo, hi = wilson(k, n)
            row.append(f"{j}: {k / n:.3f} [{lo:.3f}, {hi:.3f}]")
        print(f"  {g:34s} cells {len(cs):2d}  n {n:6,}  " + "  ".join(row))

by_len = {}
for c in prod:
    by_len.setdefault(len(rp.places(c[2])), []).append(c)
table(sorted((f"{L} digits ({cs[0][1]})", cs) for L, cs in by_len.items()), "BY ANSWER LENGTH (place from the left: pooled return [Wilson 95%])")
by_ml = {}
for c in prod:
    by_ml.setdefault((c[0], len(rp.places(c[2]))), []).append(c)
table([(f"{m} {L} digits", cs) for (m, L), cs in sorted(by_ml.items())], "BY MODEL AND ANSWER LENGTH")

# the appendix table: pooled return by place, one row per answer length
out = ["% written by local/icml2027/analysis/b2_places_by.py (release v0.1.0 recount, exploratory)",
       "\\begin{tabular}{lrr" + "r" * 8 + "}", "\\toprule",
       " & & & \\multicolumn{8}{c}{Place of the one wrong digit, from the left} \\\\", "\\cmidrule(lr){4-11}",
       "Answer & Cells & Rescued & " + " & ".join(str(j) for j in range(1, 9)) + " \\\\", "\\midrule"]
for L, cs in sorted(by_len.items()):
    n = sum(len(ks[(m, t)]) for m, t, _ in cs)
    vals = []
    for j in range(1, 9):
        if j > L:
            vals.append("")
            continue
        k = sum(rp.hits(r, f"digit_{j}", ks[(m, t)]) for m, t, r in cs)
        vals.append(f"{k / n:.2f}")
    out.append(f"{L} digits & {len(cs)} & {n:,} & " + " & ".join(vals) + " \\\\")
out += ["\\bottomrule", "\\end{tabular}"]
Path(__file__).resolve().parents[3].joinpath("sections/generated/pilot_places_len.tex").write_text("\n".join(out) + "\n")
