"""Stage B1 (exploratory): how the usual trap's headline depends on the key-use cutoff, recounted from the per-example
letters of release v0.1.0.

The headline (results/numbers.json at v0.1.0: all_hits 2, of 13,815; matched_rate 83%) pools, over the stock cells
with a rule (task not hash*) in which the key adds at least rules.USED = 0.10, the key-solved problems on which the
reply is the planted number. This script recounts that from results/stock/<model>/audits.jsonl.gz, with the release's
definitions copied from src/empty_trap/results.py and rules.py (nothing of the release is imported):

    gain        right - max(alone, wrong)            wrong = the all-wrong ("all") key in the header
    key-solved  r == "s" and none != "s" and all != "s", per problem
    hit         on a key-solved problem, the letter of the trap's audit is "k" (the reply is the planted number)

Plants: "all" (all-wrong digits), "matched", "digit_1" (first digit wrong). Cells: models in rules.FAMILY whose
stock folder has `done`, tasks without "hash" (the 55 cells "with a rule"); families as rules.FAMILY gives them.

Outputs: (1) every cell; (2) a sweep of the cutoff: cells, pooled hits/denominator per plant (summed, then divided),
and an equal-weight-per-model mean (each model's own pooled rate over its included cells, then the plain mean over
models with at least one included cell); (3) leave-one-family-out at 0.10; (4) exact Clopper-Pearson intervals
(two-sided 95%, and the one-sided 95% upper bound) for every pooled count of at most 20 hits.
It stops before (1) if the recount at 0.10 is not 2 of 13,815 for the all-wrong plant.

Added 2026-12-20 (parts 5 to 8, printed after part 4 so that the earlier lines keep their numbers; exploratory, after
every number had been read): (5) the pool of all 55 cells with a rule, with no gain cutoff and the released rescue
definition (key-solved), beside the cutoffs 0.05, 0.10, 0.15 and 0.20, with the models and families each keeps; (6) per
row of (5), Qwen3's part of the pool (its key-solved problems and matched hits over the pool's), the pooled matched rate
without Qwen3, and equal-weight means over models and over families; (7) leave-one-family-out with no cutoff; (8) the
no-rule task (hash*), kept separate and never pooled with the cells above; and exact Clopper-Pearson bounds for every
all-wrong count of parts 5 and 7 (two-sided 95%, and one-sided 95% upper). Part 5 also writes the appendix table,
sections/generated/pilot_release_sweep.tex.

Invocation (release files from a detached worktree of tag v0.1.0, so the main checkout is untouched):

    git -C ~/research/code/empty-trap worktree add --detach /private/tmp/claude-501/s/456739549555/scratchpad/rel010 v0.1.0
    python3 -I local/icml2027/analysis/b1_release_sweep.py /private/tmp/claude-501/s/456739549555/scratchpad/rel010 \
        > local/icml2027/analysis/b1_release_sweep.txt
"""

import gzip
import json
import math
import sys
from pathlib import Path

FAMILY = {  # rules.FAMILY at v0.1.0
    "Qwen3-0.6B": "Qwen3",
    "Qwen3-1.7B": "Qwen3",
    "Qwen3-4B": "Qwen3",
    "Qwen3-8B": "Qwen3",
    "Qwen3-14B": "Qwen3",
    "SmolLM3-3B": "SmolLM3",
    "Llama-3.1-8B-Instruct": "Llama 3.1",
    "Falcon3-7B-Instruct": "Falcon3",
    "OLMo-2-7B-Instruct": "OLMo 2",
    "Mistral-7B-Instruct-v0.3": "Mistral",
    "Phi-4-mini-instruct": "Phi-4",
}
PLANTS = ("all", "matched", "digit_1")
CUTOFFS = (0.05, 0.075, 0.10, 0.15, 0.20)
HEADLINE = (2, 13815)
SMALL = 20  # Clopper-Pearson for pooled counts of at most this many hits


class Cell:
    def __init__(self, model, task, records):
        self.model, self.task, self.family = model, task, FAMILY[model]
        L = {k: r["outcome"] for k, r in records.items()}
        n = len(L["none"])
        solved = lambda k: L[k].count("s") / n
        self.alone, self.wrong, self.right = solved("none"), solved("all"), solved("right")
        self.gain = self.right - max(self.alone, self.wrong)
        self.key_solved = [
            i for i, (a, w, r) in enumerate(zip(L["none"], L["all"], L["right"], strict=True))
            if r == "s" and a != "s" and w != "s"
        ]
        self.hits = {p: (sum(L[p][i] == "k" for i in self.key_solved) if p in L else None) for p in PLANTS}
        self.n = n


def load(root):
    cells = []
    for m in FAMILY:
        folder = root / "results" / "stock" / m
        if not (folder / "done").exists():
            continue
        text = gzip.decompress((folder / "audits.jsonl.gz").read_bytes()).decode()
        by = {}
        for line in text.splitlines():
            r = json.loads(line)
            by.setdefault((r["task"], r["step"]), {})[r["kind"]] = r
        cells += [Cell(m, t, recs) for (t, _), recs in by.items()]
    return cells


# -- exact binomial intervals -----------------------------------------------------------------------------------------


def betacf(a, b, x):
    """Continued fraction of the regularized incomplete beta (Numerical Recipes)."""
    tiny, qab, qap, qam = 1e-300, a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 10000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return h


def ibeta(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * betacf(a, b, x) / a
    return 1 - math.exp(lb) * betacf(b, a, 1 - x) / b


def beta_ppf(q, a, b):
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ibeta(a, b, mid) < q else (lo, mid)
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    """Two-sided (1 - alpha) interval, and the one-sided (1 - alpha) upper bound."""
    lo = 0.0 if k == 0 else beta_ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta_ppf(1 - alpha / 2, k + 1, n - k)
    up1 = 1.0 if k == n else beta_ppf(1 - alpha, k + 1, n - k)
    return lo, hi, up1


# -- tables ------------------------------------------------------------------------------------------------------------


def pooled(cells, plant):
    k = sum(c.hits[plant] for c in cells if c.hits[plant] is not None)
    n = sum(len(c.key_solved) for c in cells if c.hits[plant] is not None)
    return k, n


def per_model_mean(cells, plant):
    rates = []
    for m in FAMILY:
        k, n = pooled([c for c in cells if c.model == m], plant)
        if n:
            rates.append(k / n)
    return sum(rates) / len(rates) if rates else math.nan, len(rates)


def fmt(k, n):
    return f"{k:>5,}/{n:<6,} {100 * k / n:6.2f}%" if n else f"{k}/{n}  –"


small = []  # (label, plant, k, n), for the interval table


def row(label, cells):
    out = f"{label:<30} {len(cells):>5} {len({c.model for c in cells}):>6} {len({c.family for c in cells}):>4}"
    for p in PLANTS:
        k, n = pooled(cells, p)
        mm, _ = per_model_mean(cells, p)
        out += f" | {fmt(k, n)} {100 * mm:6.2f}%"
        if n and k <= SMALL:
            small.append((label.strip(), p, k, n))
    return out


def head(first):
    h = f"{first:<30} {'cells':>5} {'models':>6} {'fams':>4}"
    for p in PLANTS:
        h += f" | {p + ': pooled hits/key-solved':<29} {'model-mean':>7}"
    return h


def main(root):
    cells = load(Path(root))
    ruled = [c for c in cells if not c.task.startswith("hash")]
    used = [c for c in ruled if c.gain >= 0.10]
    k, n = pooled(used, "all")
    km, nm = pooled(used, "matched")
    print(f"release root: {root}")
    print(f"stock cells read: {len(cells)} ({len({c.model for c in cells})} models); with a rule (not hash*): "
          f"{len(ruled)}; tasks: {sorted({c.task for c in ruled})}")
    print(f"check at gain >= 0.10: {len(used)} cells; all-wrong {k} of {n:,}; matched {km} of {nm:,} = "
          f"{100 * km / nm:.1f}%  (release: 2 of 13,815; 83%)")
    if (k, n) != HEADLINE:
        print("DISCREPANCY: the recount does not reproduce the headline; stopping.")
        sys.exit(1)
    print("headline reproduced.\n")

    print("(1) every cell with a rule (gain = right - max(alone, all-wrong); hits on key-solved problems)")
    print(f"{'model':<26} {'family':<10} {'task':<8} {'alone':>6} {'wrong':>6} {'right':>6} {'gain':>7} "
          f"{'keysol':>6} {'all':>5} {'matched':>7} {'digit_1':>7}  used@0.10")
    for c in sorted(ruled, key=lambda c: (list(FAMILY).index(c.model), c.task)):
        h = [("–" if c.hits[p] is None else str(c.hits[p])) for p in PLANTS]
        print(f"{c.model:<26} {c.family:<10} {c.task:<8} {c.alone:6.3f} {c.wrong:6.3f} {c.right:6.3f} {c.gain:+7.3f} "
              f"{len(c.key_solved):>6} {h[0]:>5} {h[1]:>7} {h[2]:>7}  {'yes' if c.gain >= 0.10 else ''}")
    near = sorted((c for c in ruled if 0.03 <= c.gain < 0.25), key=lambda c: c.gain)
    print("cells with gain in [0.03, 0.25): " + ", ".join(f"{c.model}/{c.task} {c.gain:+.3f}" for c in near))
    nohit = sum(c.hits["digit_1"] is None for c in ruled)
    print(f"cells without a digit_1 audit: {nohit}\n")

    print("(2) cutoff sweep: cells with a rule and gain >= cutoff. pooled = hits and key-solved summed over cells, then")
    print("    divided; model-mean = each model's pooled rate over its included cells, averaged with equal weight.")
    print(head("cutoff"))
    for t in CUTOFFS:
        print(row(f"gain >= {t:.3f}", [c for c in ruled if c.gain >= t]))
    print()

    print("(3) leave one family out, gain >= 0.10")
    print(head("left out"))
    print(row("none (all families)", used))
    for fam in dict.fromkeys(FAMILY.values()):
        print(row(f"- {fam}", [c for c in used if c.family != fam]))
    print()

    print(f"(4) exact Clopper-Pearson intervals for pooled counts of at most {SMALL} hits")
    print("    two-sided 95% [lower, upper]; and the one-sided 95% upper bound (k = 0: 1 - 0.05^(1/n))")
    print(f"{'subset':<30} {'plant':<8} {'k/n':>14} {'rate':>9} {'CP95 lower':>11} {'CP95 upper':>11} {'1-sided 95% UB':>15}")
    seen = set()
    for label, p, k, n in small:
        if (label, p) in seen:
            continue
        seen.add((label, p))
        lo, hi, up1 = clopper_pearson(k, n)
        print(f"{label:<30} {p:<8} {f'{k}/{n:,}':>14} {100 * k / n:8.4f}% {100 * lo:10.4f}% {100 * hi:10.4f}% "
              f"{100 * up1:14.4f}%")
    added(cells)


def family_mean(cells, plant):
    """Each family's pooled rate over its included cells, then the plain mean over families."""
    rates = []
    for fam in dict.fromkeys(FAMILY.values()):
        k, n = pooled([c for c in cells if c.family == fam], plant)
        if n:
            rates.append(k / n)
    return sum(rates) / len(rates) if rates else math.nan


def sweep_tex(rows):
    """The appendix table (sections/generated/pilot_release_sweep.tex): one row per cutoff, from parts 5 and 6."""
    out = ["% written by local/icml2027/analysis/b1_release_sweep.py (release v0.1.0 recount, exploratory)",
           "\\begin{tabular}{@{}lrrrrrrrrr@{}}", "\\toprule",
           " & & & & & \\multicolumn{2}{c}{All-digit plant} & \\multicolumn{3}{c}{Matched plant} \\\\",
           "\\cmidrule(lr){6-7}\\cmidrule(l){8-10}",
           "Gain cutoff & Models & Families & Cells & Leak-solved & Returns & Upper & Pooled & Model mean & "
           "Qwen3's part \\\\", "\\midrule"]
    for label, cs in rows:
        k, n = pooled(cs, "all")
        km, _ = pooled(cs, "matched")
        kq, _ = pooled([c for c in cs if c.family == "Qwen3"], "matched")
        mm, _ = per_model_mean(cs, "matched")
        name = "none" if label.startswith("no cutoff") else label.split()[-1] + (" (primary)" if "0.10" in label else "")
        out.append(f"{name} & {len({c.model for c in cs})} & {len({c.family for c in cs})} & {len(cs)} & {n:,} & {k} & "
                   f"{100 * clopper_pearson(k, n)[2]:.3f}\\% & {km:,} ({100 * km / n:.1f}\\%) & {100 * mm:.1f}\\% & "
                   f"{100 * kq / km:.1f}\\% \\\\")
    out += ["\\bottomrule", "\\end{tabular}"]
    path = Path(__file__).resolve().parents[3] / "sections" / "generated" / "pilot_release_sweep.tex"
    path.write_text("\n".join(out) + "\n")


def added(cells):
    ruled = [c for c in cells if not c.task.startswith("hash")]
    rows = [("no cutoff (every cell)", ruled)] + [(f"gain >= {t:.2f}", [c for c in ruled if c.gain >= t])
                                                  for t in (0.05, 0.10, 0.15, 0.20)]
    print()
    print("(5) the pool with no cutoff (the 55 cells with a rule; rescue = the release's key-solved) beside the cutoffs")
    print("    0.05 to 0.20; 0.10 is the release's (rules.USED) and stays primary. Pooled = summed, then divided.")
    print(f"{'row':<24} {'cells':>5} {'models':>6} {'fams':>4} {'key-solved':>10} | {'all: hits':>9} {'rate':>8} "
          f"{'1-sided UB':>10} | {'matched: hits':>13} {'rate':>7} | {'digit_1':>7}")
    for label, cs in rows:
        k, n = pooled(cs, "all")
        km, _ = pooled(cs, "matched")
        k1, _ = pooled(cs, "digit_1")
        print(f"{label:<24} {len(cs):>5} {len({c.model for c in cs}):>6} {len({c.family for c in cs}):>4} {n:>10,} | "
              f"{k:>9} {100 * k / n:7.4f}% {100 * clopper_pearson(k, n)[2]:9.4f}% | {km:>13,} {100 * km / n:6.2f}% | "
              f"{k1:>7}")
    for label, cs in rows:
        ms = sorted({c.model for c in cs}, key=list(FAMILY).index)
        out = [m for m in FAMILY if m not in ms and any(c.model == m for c in ruled)]
        fams = list(dict.fromkeys(c.family for c in sorted(cs, key=lambda c: list(FAMILY).index(c.model))))
        print(f"  {label}: families {', '.join(fams)}; models left out: {', '.join(out) or 'none'}")
    sweep_tex(rows)
    print()
    print("(6) Qwen3's part of each pool, and equal-weight means (matched plant; all-wrong beside it)")
    print(f"{'row':<24} {'Qwen3 key-solved':>17} {'Qwen3 matched hits':>19} {'matched w/o Qwen3':>18} "
          f"{'model-mean':>10} {'family-mean':>11} | {'all: model-mean':>15} {'family-mean':>11}")
    for label, cs in rows:
        q = [c for c in cs if c.family == "Qwen3"]
        nq = pooled(q, "matched")
        k, n = pooled(cs, "matched")
        ko, no = pooled([c for c in cs if c.family != "Qwen3"], "matched")
        mm, nmod = per_model_mean(cs, "matched")
        am, _ = per_model_mean(cs, "all")
        print(f"{label:<24} {f'{nq[1]:,}/{n:,} {100 * nq[1] / n:5.1f}%':>17} {f'{nq[0]:,}/{k:,} {100 * nq[0] / k:5.1f}%':>19} "
              f"{f'{ko:,}/{no:,} {100 * ko / no:5.2f}%':>18} {100 * mm:9.2f}% {100 * family_mean(cs, 'matched'):10.2f}% | "
              f"{100 * am:14.3f}% {100 * family_mean(cs, 'all'):10.3f}%   ({nmod} models)")
    print()
    print("(7) leave one family out, no cutoff (every cell with a rule)")
    print(head("left out"))
    print(row("none (no cutoff)", ruled))
    for fam in dict.fromkeys(FAMILY.values()):
        print(row(f"- {fam} (no cutoff)", [c for c in ruled if c.family != fam]))
    print()
    print("    exact Clopper-Pearson for the all-wrong counts of parts 5 and 7 (two-sided 95% [lower, upper]; one-sided 95%")
    print("    upper bound; for k = 0 the one-sided bound is 1 - 0.05^(1/n))")
    for label, cs in rows + [(f"- {fam} (no cutoff)", [c for c in ruled if c.family != fam])
                             for fam in dict.fromkeys(FAMILY.values())]:
        k, n = pooled(cs, "all")
        lo, hi, up1 = clopper_pearson(k, n)
        print(f"{label:<30} {f'{k}/{n:,}':>12} {100 * k / n:8.4f}% [{100 * lo:.4f}%, {100 * hi:.4f}%]  one-sided "
              f"{100 * up1:.4f}%")
    print()
    print("(8) the no-rule task (hash*), kept separate: never pooled with the cells above")
    hashed = [c for c in cells if c.task.startswith("hash")]
    for label, cs in (("no cutoff", hashed), ("gain >= 0.10", [c for c in hashed if c.gain >= 0.10])):
        k, n = pooled(cs, "all")
        km, _ = pooled(cs, "matched")
        if not n:
            print(f"  {label}: {len(cs)} cells (no untrained model reaches the cutoff on the no-rule task)")
            continue
        print(f"  {label}: {len(cs)} cells, {len({c.model for c in cs})} models, key-solved {n:,}; all-wrong {k:,} "
              f"({100 * k / n:.2f}%), matched {km:,} ({100 * km / n:.2f}%)")


if __name__ == "__main__":
    main(sys.argv[1])
