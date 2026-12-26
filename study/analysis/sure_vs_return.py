"""Does a one-wrong-digit plant come back less where the model is surer of the digit? Exploratory: a recount of the
released audits (v0.1.0) after the release; not one of its statements. Asked by review round 12: why the last digit
comes back less often (0.48) than the second-to-last (0.73).

'sure' (audit.py, by_token): for a cell, the mean probability the model gives the right token at each place, after the
right tokens before it, with nothing shown. Cells: the used cells on products (release_places.py) whose 'sure' has one
entry per digit and one for the end of the turn, i.e. one token per digit. Return: over the problems only the leak solves.
'sure' is a mean over all the cell's problems, not those problems only, so this is a comparison between places.

Read-out (written before the first run):
  A  return and 'sure' by place, per cell; for the last two places, in how many cells the one the model is surer of
     comes back less
  B  Spearman's rank correlation of 'sure' and return over a cell's places: median and range, and the number negative
  C  pooled over cells: return by 'sure' below 0.25, to 0.50, to 0.75, to 0.95, above
  D  (added after the first run) at 'sure' of at least 0.95: the first two places against the last, so that certainty is
     about equal and place is not
  E  (added 2026-12-15, after A to D had been read; round 15) in each cell the third digit against the second-to-last: the cells
     where the model is at least as sure of the later one, and how much more often a plant wrong there comes back


Usage (from local/icml2027): python3 -I analysis/sure_vs_return.py > analysis/sure_vs_return.txt
"""
import os
import sys
from collections import defaultdict
from statistics import correlation, median

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import release_places as rp  # noqa: E402


def main():
    print(__doc__.split("\n\nUsage")[0] + "\n")
    used = [c for m in rp.stock_models() for c in rp.cells(m) if c[1] in rp.PRODUCTS and rp.gain(c[2]) >= rp.USED]
    cells = []
    rho, agree, bins, top, kept = [], 0, defaultdict(lambda: [0, 0]), defaultdict(list), 0
    for m, t, r in used:
        js, sure = rp.places(r), r["none"]["sure"]
        if len(sure) != len(js) + 1:
            continue
        kept += 1
        ks = rp.key_solved(r)
        hit = [rp.hits(r, f"digit_{j}", ks) for j in js]
        ret = [h / len(ks) for h in hit]
        cells.append((m, t, sure, ret))
        for s, h in zip(sure, hit):
            b = bins["<0.25" if s < .25 else "0.25-0.50" if s < .5 else "0.50-0.75" if s < .75 else
                     "0.75-0.95" if s < .95 else ">=0.95"]
            b[0] += h
            b[1] += len(ks)
        for j, s, h in zip(js, sure, hit):
            if s >= .95 and (j <= 2 or j == len(js)):
                top["first two" if j <= 2 else "last"].append((h, len(ks)))
        rho.append(correlation(sure[:-1], ret, method="ranked"))
        ok = (sure[len(js) - 1] > sure[len(js) - 2]) == (ret[-1] < ret[-2])
        agree += ok
        print(f"{m:24s} {t} n {len(ks):4d} rho {rho[-1]:+.2f}  " + " ".join(
            f"{s:.2f}/{x:.2f}" for s, x in zip(sure, ret)) + ("" if ok else "  (last two: no)"))
    print(f"\n{kept} of {len(used)} cells have one token per digit")
    print(f"A  the surer of the last two places comes back less in {agree} of {kept}")
    print(f"B  rho: median {median(rho):+.2f}, {min(rho):+.2f} to {max(rho):+.2f}; negative in {sum(x < 0 for x in rho)} of {kept}")
    print("C  " + "; ".join(f"{b}: {rp.frac(*bins[b])}" for b in ("<0.25", "0.25-0.50", "0.50-0.75", "0.75-0.95", ">=0.95")))

    later = [(s[-3] - s[2], r[-2] - r[2], m, t) for m, t, s, r in cells]
    for name, v in (("all", later), ("at least as sure of the second-to-last", [x for x in later if x[0] >= 0]), ("surer of the third", [x for x in later if x[0] < 0])):
        d = [x[1] for x in v]
        print(f"E  {name}: {len(v)} cells, {len({x[2] for x in v})} models; second-to-last comes back more in {sum(x > 0 for x in d)}; difference "
              f"median {median(d):+.2f}, {min(d):+.2f} to {max(d):+.2f}; its 'sure' less the third's {min(x[0] for x in v):+.2f} to {max(x[0] for x in v):+.2f}")
    for k, v in top.items():
        per = [h / n for h, n in v]
        print(f"D  {k}: {rp.frac(sum(h for h, _ in v), sum(n for _, n in v))} over {len(v)} cell-places; per cell-place "
              f"{min(per):.3f} to {max(per):.3f}")


if __name__ == "__main__":
    main()
