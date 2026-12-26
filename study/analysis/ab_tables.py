"""Attention from the reply to the shown number, removed by reply position (round 2 upside; pilot_block).

Input: runs/ab/{model}_{task}.jsonl. Push at token t = lp(X_t | X shown, block) - lp(X_t | unrelated number shown).
Per model, task, wording and shown number (right / late / first): the median over problems of the first token's push
and of the mean push over later tokens, under each block (none, first, later, all); and the share of the 'none' push
that each block removes (1 - median push under the block / median push with nothing removed).
Section P checks the predictions written before the runs (pilots.md, 'Attention removed by reply position').
Section R (reported; asked for by the round 2b mechanism review, its 3.2, and added before the float32 runs were
read): the later-token push in log-odds at the tokens the unrelated-number prompt gives under 0.5, and the
probability of the whole number (the product over its tokens), medians over problems, by block.

    python3 ab_tables.py ../data/ab/*.jsonl
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

BLOCKS = ["none", "first", "later", "all"]
KINDS = ["right", "late", "first"]
FMTS = ["ref", "id", "prof"]


def load(path):
    rows = defaultdict(dict)  # (fmt, kind, id) -> {(ctx, block): lp}
    cfg = None
    for line in open(path):
        r = json.loads(line)
        if "config" in r:
            cfg = r["config"]
            continue
        rows[(r["fmt"], r["kind"], r["id"])][(r["ctx"], r["block"])] = r["lp"]
    return cfg, rows


def pushes(rows, fmt, kind, block):
    p1, pl = [], []
    for (f, k, _), d in rows.items():
        if f != fmt or k != kind or ("self", block) not in d or ("frame", "none") not in d:
            continue
        s, c = d[("self", block)], d[("frame", "none")]
        if len(s) != len(c):
            continue
        p1.append(s[0] - c[0])
        if len(s) > 1:
            pl.append(sum(a - b for a, b in zip(s[1:], c[1:])) / (len(s) - 1))
    return p1, pl


def logodds(lp):
    p = min(math.exp(lp), 1 - 1e-12)
    return math.log(p) - math.log1p(-p)


def unsure(rows, fmt, kind, block):
    """Per problem: mean log-odds push over later tokens the unrelated-number prompt gives under 0.5; and the
    log-probability of the whole number under the block."""
    lo, whole = [], []
    for (f, k, _), d in rows.items():
        if f != fmt or k != kind or ("self", block) not in d or ("frame", "none") not in d:
            continue
        s, c = d[("self", block)], d[("frame", "none")]
        if len(s) != len(c):
            continue
        whole.append(sum(s))
        u = [logodds(a) - logodds(b) for a, b in zip(s[1:], c[1:]) if b < math.log(0.5)]
        if u:
            lo.append(sum(u) / len(u))
    return lo, whole


def med(xs):
    return st.median(xs) if xs else float("nan")


def main(paths):
    res = {}
    for p in sorted(paths):
        model, _, task = os.path.basename(p)[:-6].rpartition("_")
        cfg, rows = load(p)
        res[(model, task)] = rows
        print(f"{model} {task}: mask checks default {cfg.get('check_default') if cfg else '?'}, "
              f"blind {cfg.get('check_blind') if cfg else '?'}")
        for f in FMTS:
            for k in KINDS:
                cells, base = [], None
                for b in BLOCKS:
                    p1, pl = pushes(rows, f, k, b)
                    if not p1:
                        continue
                    if b == "none":
                        base = (med(p1), med(pl))
                    cells.append(f"{b} {med(p1):+.2f}/{med(pl):+.2f}")
                if cells:
                    print(f"  {f:5s} {k:6s} n {len(pushes(rows, f, k, 'none')[0]):4d}  " + "  ".join(cells))
    print("\nR   reported (round 2b mechanism review): later-token log-odds push at unsure tokens (n problems with one) "
          "and median P(whole number), by block")
    for (model, task), rows in res.items():
        for f in FMTS:
            for k in KINDS:
                cells = []
                for b in BLOCKS:
                    lo, whole = unsure(rows, f, k, b)
                    if whole:
                        cells.append(f"{b} {med(lo):+.2f} (n {len(lo)}) P {math.exp(med(whole)):.2f}")
                if cells:
                    print(f"  {model} {task} {f:5s} {k:6s} " + "  ".join(cells))
    print("\nP   predictions written before the runs (first-token push / later-token push, medians in nats)")
    for (model, task), rows in res.items():
        r1 = pushes(rows, "ref", "late", "none")
        if r1[0]:
            ok = abs(med(r1[0])) < 0.5 and med(r1[1]) > 1
            print(f"  {model} {task} P1 ref late, nothing removed: first {med(r1[0]):+.2f} within 0.5, later "
                  f"{med(r1[1]):+.2f} > 1: {'PASS' if ok else 'FAIL'}")
            lt = pushes(rows, "ref", "late", "later")[1]
            fi = pushes(rows, "ref", "late", "first")[1]
            if r1[1] and lt and fi and med(r1[1]) > 0:
                a, b = 1 - med(lt) / med(r1[1]), 1 - med(fi) / med(r1[1])
                print(f"  {model} {task} P2 ref late: 'later' removes {a:.2f} of the later push (>= 0.5), 'first' "
                      f"removes {b:.2f} (<= 0.2): {'PASS' if a >= 0.5 and b <= 0.2 else 'FAIL'}")
        h = pushes(rows, "prof", "late", "none")
        hf = pushes(rows, "prof", "late", "first")
        if h[0] and hf[0] and med(h[0]) > 0:
            c = 1 - med(hf[0]) / med(h[0])
            ok = med(h[0]) > 2 and c >= 0.5
            print(f"  {model} {task} P3 prof: first push {med(h[0]):+.2f} > 2, 'first' removes {c:.2f} of it (>= 0.5): "
                  f"{'PASS' if ok else 'FAIL'}")
        w = pushes(rows, "ref", "first", "none")
        wl = pushes(rows, "ref", "first", "later")
        if w[1] and wl[1] and med(w[1]) > 0:
            a = 1 - med(wl[1]) / med(w[1])
            print(f"  {model} {task} P4 ref first-digit plant, forced: later push {med(w[1]):+.2f} > 1, 'later' "
                  f"removes {a:.2f} (>= 0.5): {'PASS' if med(w[1]) > 1 and a >= 0.5 else 'FAIL'}")


if __name__ == "__main__":
    main(sys.argv[1:])
