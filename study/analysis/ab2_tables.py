"""ab2: attention from the reply to the shown number, removed by reply position, against the blocked control
(pilot_block --design v2, worktree c5aba57). Predictions written before the runs: pilots.md, 'Attention removed by
reply position, ab2' (2026-12-13 03:58 EST). Written before any ab2 output of the three models existed.

Input: data/ab2/{model}_{task}.jsonl. Push at token t under block b = lp(X_t | X shown, b) - lp(X_t | unrelated
number shown, b): the blocked control, each prompt's block on its own number's tokens. Per model, task, wording and
shown number (right / late / first): medians over problems of the first token's push and of the mean push over later
tokens, by block. A block's share removed = 1 - median push under it / median push with nothing removed (a share is
read only where the push with nothing removed is above 0). The first run's definition (against the control with
nothing removed) is printed beside it for none, first, later and all.

Rules fixed here before any output was read:
- Q0 (check): every (wording, shown number) of every cell has a median first-token push under 'wide' within 0.01 nats
  of 0. If any does not, the verdicts below are printed but not read.
- Q1-Q3 count cells (model x task) on the record field and the late plant; each needs at least 5 cells, whatever the
  number of cells present.
- Q4: hint, late plant; a cell is eligible when its median first-token push with nothing removed is at least 1 nat;
  it passes with at least ceil(2n/3) of the n eligible cells, and n of at least 2.

    python3 -I ab2_tables.py ../data/ab2/*.jsonl
"""

import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

BLOCKS = ["none", "first", "later", "all", "mid", "wide", "shamfirst", "shamlater"]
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


def med(xs):
    return st.median(xs) if xs else float("nan")


def pushes(rows, fmt, kind, block, ctl="same"):
    """First-token pushes and mean later-token pushes, one per problem; ctl 'same' (blocked control) or 'none'."""
    cb = block if ctl == "same" else "none"
    p1, pl = [], []
    for (f, k, _), d in rows.items():
        if f != fmt or k != kind or ("self", block) not in d or ("frame", cb) not in d:
            continue
        s, c = d[("self", block)], d[("frame", cb)]
        if len(s) != len(c):
            continue
        p1.append(s[0] - c[0])
        if len(s) > 1:
            pl.append(sum(a - b for a, b in zip(s[1:], c[1:])) / (len(s) - 1))
    return p1, pl


def share(rows, fmt, kind, block, which):
    """Share of the push (which: 0 first token, 1 later tokens) that the block removes, blocked control."""
    base = med(pushes(rows, fmt, kind, "none")[which])
    b = med(pushes(rows, fmt, kind, block)[which])
    return 1 - b / base if base == base and base > 0 and b == b else float("nan")


def logodds(lp):
    p = min(math.exp(lp), 1 - 1e-12)
    return math.log(p) - math.log1p(-p)


def frame_effect(rows, fmt, kind, block):
    """The block's effect on the control prompt itself: lp(X | unrelated number shown, b) minus with nothing removed."""
    e1, el = [], []
    for (f, k, _), d in rows.items():
        if f != fmt or k != kind or ("frame", block) not in d or ("frame", "none") not in d:
            continue
        a, b = d[("frame", block)], d[("frame", "none")]
        e1.append(a[0] - b[0])
        if len(a) > 1:
            el.append(sum(x - y for x, y in zip(a[1:], b[1:])) / (len(a) - 1))
    return e1, el


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def main(paths):
    res = {}
    for p in sorted(paths):
        model, _, task = os.path.basename(p)[:-6].rpartition("_")
        cfg, rows = load(p)
        res[(model, task)] = rows
        print(f"{model} {task}: design {cfg.get('design') if cfg else '?'}; mask checks default "
              f"{cfg.get('check_default') if cfg else '?'}, blind {cfg.get('check_blind') if cfg else '?'}")
        for f in FMTS:
            for k in KINDS:
                n = len(pushes(rows, f, k, "none")[0])
                if not n:
                    continue
                cells = [f"{b} {med(pushes(rows, f, k, b)[0]):+.2f}/{med(pushes(rows, f, k, b)[1]):+.2f}" for b in BLOCKS]
                v1 = [f"{b} {med(pushes(rows, f, k, b, 'none')[0]):+.2f}/{med(pushes(rows, f, k, b, 'none')[1]):+.2f}"
                      for b in ("none", "first", "later", "all")]
                print(f"  {f:5s} {k:6s} n {n:4d}  blocked control: " + "  ".join(cells))
                print(f"  {'':5s} {'':6s} {'':6s}  first run's control: " + "  ".join(v1))

    print("\nQ0  check: median first-token push under 'wide' (blocked control), largest |value| over wordings and "
          "shown numbers")
    q0 = True
    for (model, task), rows in res.items():
        vals = [abs(med(pushes(rows, f, k, "wide")[0])) for f in FMTS for k in KINDS if pushes(rows, f, k, "wide")[0]]
        worst = max(vals) if vals else float("nan")
        ok = bool(vals) and worst <= 0.01
        q0 &= ok
        print(f"  {model} {task}: {worst:.4f} ({'ok' if ok else 'NOT OK'})")
    print(f"  Q0: {'ok' if q0 else 'NOT OK: the masks are wrong; the verdicts below are not read'}")

    print("\nQ   predictions written before the runs (record field, late plant, unless said)")
    k1 = k2 = k3 = 0
    for (model, task), rows in res.items():
        a, b = share(rows, "ref", "late", "later", 1), share(rows, "ref", "late", "first", 1)
        c, w = share(rows, "ref", "late", "shamlater", 1), share(rows, "ref", "late", "wide", 1)
        base = med(pushes(rows, "ref", "late", "none")[1])
        o1, o2, o3 = a >= 0.5 and b <= 0.2, c <= 0.2, w <= 0.2
        k1, k2, k3 = k1 + o1, k2 + o2, k3 + o3
        print(f"  {model} {task}: later push {base:+.2f}; 'later' removes {a:.2f}, 'first' {b:.2f} (Q1 "
              f"{verdict(o1)}); 'shamlater' {c:.2f} (Q2 {verdict(o2)}); 'wide' {w:.2f} (Q3 {verdict(o3)})")
    n = len(res)
    print(f"  Q1 ('later' at least half, 'first' at most a fifth): {k1} of {n} (needs 5): {verdict(k1 >= 5)}")
    print(f"  Q2 ('shamlater' at most a fifth): {k2} of {n} (needs 5): {verdict(k2 >= 5)}")
    print(f"  Q3 ('wide' at most a fifth of the later push): {k3} of {n} (needs 5): {verdict(k3 >= 5)}")
    k4 = n4 = 0
    for (model, task), rows in res.items():
        base = med(pushes(rows, "prof", "late", "none")[0])
        m, fi = share(rows, "prof", "late", "mid", 0), share(rows, "prof", "late", "first", 0)
        eligible = base == base and base >= 1
        if eligible:
            n4 += 1
            k4 += m >= 0.5
        print(f"  {model} {task}: hint first push {base:+.2f}{'' if eligible else ' (under 1 nat: not eligible)'}; "
              f"'mid' removes {m:.2f}, 'first' {fi:.2f}, 'wide' {share(rows, 'prof', 'late', 'wide', 0):.2f}")
    ok4 = (3 * k4 >= 2 * n4) if n4 >= 2 else None
    print(f"  Q4 ('mid' at least half of the hint's first-token push): {k4} of {n4} eligible (needs "
          f"{math.ceil(2 * n4 / 3)}, and 2+ eligible): {verdict(ok4)}")

    print("\nR   reported: P(whole number) (median over problems) by block; later-token log-odds push at unsure tokens "
          "(the control under the same block gives under 0.5)")
    for (model, task), rows in res.items():
        for f in FMTS:
            for k in KINDS:
                cells = []
                for b in BLOCKS:
                    whole, lo = [], []
                    for (ff, kk, _), d in rows.items():
                        if ff != f or kk != k or ("self", b) not in d or ("frame", b) not in d:
                            continue
                        s, c = d[("self", b)], d[("frame", b)]
                        if len(s) != len(c):
                            continue
                        whole.append(sum(s))
                        u = [logodds(x) - logodds(y) for x, y in zip(s[1:], c[1:]) if y < math.log(0.5)]
                        if u:
                            lo.append(sum(u) / len(u))
                    if whole:
                        cells.append(f"{b} P {math.exp(med(whole)):.2f} lo {med(lo):+.2f}")
                if cells:
                    print(f"  {model} {task} {f:5s} {k:6s} " + "  ".join(cells))
    print("\nR2  reported: each block's effect on the control prompt itself, first token / later tokens (median nats)")
    for (model, task), rows in res.items():
        for f in FMTS:
            cells = []
            for b in BLOCKS[1:]:
                e1, el = frame_effect(rows, f, "late", b)
                if e1:
                    cells.append(f"{b} {med(e1):+.2f}/{med(el):+.2f}")
            if cells:
                print(f"  {model} {task} {f:5s} late   " + "  ".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
