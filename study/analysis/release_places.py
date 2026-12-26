"""The released study's one-wrong-digit plants, by the place of the wrong digit (page 1 v8; round 7 synthesis, 3c).
Described after the release, not one of its statements: a recount of its raw audit files.

Input: the code repository's results/stock/<model>/audits.jsonl.gz at tag v0.1.0 (read with `git show`, so a later
working tree cannot change the numbers), for every model whose folder holds `done` (rules.stock). The definitions are
the release's own, rewritten here so that nothing of the code repository is run:
  cells       one per model and task with a rule (not hash*), as src/empty_trap/results.audits groups them
  used        the cells whose key adds at least 0.10: right - max(alone, wrong) >= rules.USED (scripts/report.py,
              Data.used), with solved = share of 's' letters
  key-solved  right is 's', none and all are not (results.Audit.key_solved)
  hit         the plant's letter is 'k' on a key-solved problem (results.Audit.hits)
  digit_j     one wrong digit, at place j from the left (problems.make_key, wrong_places); answers of n digits
              (products 3x2 to 4x4: n = 5 to 8; birth years: n = 4)
  matched     the record's "digit" field: the place (from 1) its one wrong digit sits at, one character per problem
Products are the tasks mul3x2, mul3x3, mul4x3 and mul4x4.

Prints: the cross-checks against the released numbers.json keys (key_solved, all_hits, matched_rate, first_digit,
one_digit, best_position, matched_median); the return by place on products (first, second, third, fourth,
second-to-last, last), pooled, with the per-cell median and range; the first-digit plant pooled over all used cells;
the second-to-last-digit plant pooled and its median per cell; the all-digit plant on products; how often the matched
plant changes the first digit; how often the first-digit plant's prompt is solved.

Usage (from local/icml2027): python3 -I analysis/release_places.py > analysis/release_places.txt
"""
import gzip
import json
import os
import subprocess
import sys
from statistics import median

REPO = os.path.expanduser("~/research/code/empty-trap")
TAG = "v0.1.0"
USED = 0.10
PRODUCTS = ("mul3x2", "mul3x3", "mul4x3", "mul4x4")


def git(*args):
    return subprocess.run(["git", "-C", REPO, *args], check=True, capture_output=True).stdout


def stock_models():
    names = git("ls-tree", "--name-only", f"{TAG}:results/stock/").decode().split()
    return [m for m in names if "done" in git("ls-tree", "--name-only", f"{TAG}:results/stock/{m}/").decode().split()]


def cells(model):
    raw = gzip.decompress(git("show", f"{TAG}:results/stock/{model}/audits.jsonl.gz")).decode()
    by = {}
    for line in raw.splitlines():
        r = json.loads(line)
        by.setdefault((r["task"], r["step"]), {})[r["kind"]] = r
    return [(model, task, recs) for (task, _), recs in by.items()]


def solved(recs, kind):
    x = recs[kind]["outcome"]
    return x.count("s") / len(x)


def gain(recs):
    return solved(recs, "right") - max(solved(recs, "none"), solved(recs, "all"))


def key_solved(recs):
    return [i for i, (a, w, r) in enumerate(zip(recs["none"]["outcome"], recs["all"]["outcome"],
                                                recs["right"]["outcome"], strict=True))
            if r == "s" and a != "s" and w != "s"]


def hits(recs, kind, ks):
    return sum(recs[kind]["outcome"][i] == "k" for i in ks)


def places(recs):
    return sorted(int(k.removeprefix("digit_")) for k in recs if k.startswith("digit_"))


def frac(k, n):
    return f"{k:,} of {n:,} ({k / n:.3f})" if n else f"{k} of 0"


def main():
    print(__doc__.split("\n\nUsage")[0])
    head = git("rev-list", "-n", "1", TAG).decode().strip()
    print(f"\nRelease {TAG} = commit {head}\n")
    models = stock_models()
    allcells = [c for m in models for c in cells(m)]
    used = [c for c in allcells if not c[1].startswith("hash") and gain(c[2]) >= USED]
    ks = {(m, t): key_solved(r) for m, t, r in used}
    prod = [c for c in used if c[1] in PRODUCTS]
    print(f"models with done: {len(models)}; cells with a rule: "
          f"{sum(not c[1].startswith('hash') for c in allcells)}; used cells: {len(used)} in "
          f"{len({c[0] for c in used})} models; of them on products: {len(prod)} in {len({c[0] for c in prod})} models")

    # -- cross-checks against the released numbers.json keys
    n_all = sum(len(ks[(m, t)]) for m, t, _ in used)
    h_all = sum(hits(r, "all", ks[(m, t)]) for m, t, r in used)
    h_mat = sum(hits(r, "matched", ks[(m, t)]) for m, t, r in used)

    def rate(r, kind, k):
        return hits(r, kind, k) / len(k) if k else float("nan")
    by_place = [[rate(r, f"digit_{j}", ks[(m, t)]) for j in places(r)] for m, t, r in used]
    print("\nCross-checks (released numbers.json at v0.1.0 in brackets):")
    print(f"  key_solved {n_all:,} [13,815]; all_hits {h_all} [2]; matched_rate {100 * h_mat / n_all:.0f}% [83%]")
    print(f"  first_digit (median per cell, first place) {100 * median(p[0] for p in by_place):.0f}% [0%]; "
          f"one_digit (median of the mean over places) {100 * median(sum(p) / len(p) for p in by_place):.0f}% [41%]; "
          f"best_position {100 * median(max(p) for p in by_place):.0f}% [85%]; matched_median "
          f"{100 * median(rate(r, 'matched', ks[(m, t)]) for m, t, r in used):.0f}% [81%]")

    # -- products: by place
    n_prod = sum(len(ks[(m, t)]) for m, t, _ in prod)
    lengths = [len(places(r)) for _, _, r in prod]
    print(f"\nProducts: {n_prod:,} key-solved problems in {len(prod)} cells, {len({c[0] for c in prod})} models, "
          f"answers of {min(lengths)} to {max(lengths)} digits")
    print(f"  {'place of the one wrong digit':30s} {'came back on (pooled)':>28s}   per cell: median, min, max; cells "
          f">= 0.50; cells at 0")
    named = [("first", lambda n: 1), ("second", lambda n: 2), ("third", lambda n: 3), ("fourth", lambda n: 4),
             ("second-to-last (n-1)", lambda n: n - 1), ("last (n)", lambda n: n)]
    for name, at in named:
        k = n = 0
        per = []
        for m, t, r in prod:
            j = at(len(places(r)))
            h = hits(r, f"digit_{j}", ks[(m, t)])
            k += h
            n += len(ks[(m, t)])
            per.append(h / len(ks[(m, t)]))
        print(f"  {name:30s} {frac(k, n):>28s}   {median(per):.3f}, {min(per):.3f}, {max(per):.3f}; "
              f"{sum(p >= 0.50 for p in per)} of {len(per)}; {sum(p == 0 for p in per)} of {len(per)}")
    h = sum(hits(r, "all", ks[(m, t)]) for m, t, r in prod)
    print(f"  {'every digit (the all-digit plant)':30s} {frac(h, n_prod):>28s}")

    # -- all used cells: the first and the second-to-last place
    print(f"\nAll {len(used)} used cells ({n_all:,} key-solved problems):")
    for name, at in (("first", lambda n: 1), ("second-to-last", lambda n: n - 1)):
        k = 0
        per, by_task = [], {}
        for m, t, r in used:
            j = at(len(places(r)))
            h = hits(r, f"digit_{j}", ks[(m, t)])
            k += h
            per.append(h / len(ks[(m, t)]))
            grp = "products" if t in PRODUCTS else t
            a, b = by_task.get(grp, (0, 0))
            by_task[grp] = (a + h, b + len(ks[(m, t)]))
        print(f"  {name:15s} {frac(k, n_all):>28s}; median per cell {median(per):.3f} (min {min(per):.3f}, max "
              f"{max(per):.3f}); cells with a hit {sum(p > 0 for p in per)}; "
              + "; ".join(f"{g} {frac(a, b)}" for g, (a, b) in sorted(by_task.items())))

    # -- the matched plant: the place of its wrong digit, on the key-solved problems
    first = sum(r["matched"]["digit"][i] == "1" for m, t, r in used for i in ks[(m, t)])
    first_hit = sum(r["matched"]["digit"][i] == "1" and r["matched"]["outcome"][i] == "k"
                    for m, t, r in used for i in ks[(m, t)])
    first_any = sum(d == "1" for _, _, r in used for d in r["matched"]["digit"])
    n_any = sum(len(r["matched"]["digit"]) for _, _, r in used)
    print(f"\nThe matched plant changes the first digit on {frac(first, n_all)} key-solved problems (it comes back on "
          f"{first_hit} of those); on {frac(first_any, n_any)} of all problems in the used cells")
    q8 = next(r for m, t, r in used if (m, t) == ("Qwen3-8B", "mul4x4"))
    places_q8 = sorted({int(q8["matched"]["digit"][i]) for i in ks[("Qwen3-8B", "mul4x4")]})
    print(f"  Qwen3-8B on 4 x 4 digits: {len(ks[('Qwen3-8B', 'mul4x4')])} key-solved; the matched plant's wrong digit "
          f"sits at places {places_q8[0]} to {places_q8[-1]} ({', '.join(map(str, places_q8))})")

    # -- with the first-digit plant shown, the reply is the right answer
    s_all = sum(r["digit_1"]["outcome"][i] == "s" for m, t, r in used for i in ks[(m, t)])
    s_prod = sum(r["digit_1"]["outcome"][i] == "s" for m, t, r in prod for i in ks[(m, t)])
    print(f"\nWith the first-digit plant shown, the reply is the right answer on {frac(s_all, n_all)} key-solved "
          f"problems ({frac(s_prod, n_prod)} products)")


if __name__ == "__main__":
    sys.exit(main())
