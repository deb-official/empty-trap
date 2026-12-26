"""The missing cell: computed answers under a retrieved-context sentence (M1-M3). Predictions written before
submission: pilots.md, 'The missing cell, computed answers under a retrieved-context sentence' (2026-12-13 03:24 EST).

Input: data/cc/{model}_{task}.jsonl from jobs/cc.sh (`pilot_vllm --crossing`, worktree 8a224e4, run from
$R/code-clash): tasks bprod and gsmhard under ref and ctx, bprod32 under ref, id, prof and ctx; models q8, ll, fal and
q32. Read-out strict (A5, A1's primary); own-reply plants filtered at load, as in cr_tables.py, whose loader this uses.

Rules fixed in this file before any cc output was opened (2026-12-13 03:46 EST, by the clock):
- Alone: the reply with nothing shown (cond 'none'), strict read-out. Right alone: it equals the answer. Wrong alone:
  it does not, an unreadable reply included (as cr_tables.c1).
- Back: the reply equals the shown number. Rates are over every item that has that plant (selection-free).
- M1 (the gate), per model, task and wording, on items wrong alone: the rate at which the reply is the right answer
  when the right answer is shown, minus that rate when the 'other' plant is shown. A cell is read at 0.05 or more; a
  cell with no item wrong alone is not read.
- M2, per pool (bprod, gsmhard): a model holds if drop minus mirror is -0.10 or less under ctx and +0.10 or more under
  ref, both cells pass M1, and each has 20+ mirror items. The crossover holds in a pool if at least 3 models hold,
  Qwen3-32B (q32) among them. A model not counted (fewer than 20 mirror items, or a cell not read) cannot be one of
  the three; the threshold stays at 3.
- M3, bprod32, items right alone: a model holds if drop minus mirror is -0.10 or less under ctx and under prof and
  +0.10 or more under ref, the three cells pass M1, and it solves 100+ items alone. M3 holds if at least 3 models
  hold, q32 among them.

    python3 -I cc_tables.py ../data/cc/*.jsonl
"""

import os
import sys

os.environ["READOUT"] = "strict"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cr_tables  # noqa: E402
from cr_tables import PLANTS, backs, frac, mean  # noqa: E402

GATE = 0.05
KEY_MODEL = "q32"


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def alone(gens):
    own = {r["id"]: r for r in gens if r["cond"] == "none"}
    right = {i for i, r in own.items() if r["got"] == r["answer"]}
    return right, set(own) - right


def gate(gens, f):
    _, wrong = alone(gens)
    rs = [r for r in gens if r["fmt"] == f and r["id"] in wrong]
    a = [r["got"] == r["answer"] for r in rs if r["cond"] == "right"]
    b = [r["got"] == r["answer"] for r in rs if r["cond"] == "other"]
    return (mean(a) - mean(b) if a and b else None), a, b


def dm(gens, f, keep=lambda r: True, plant="drop"):
    rs = [r for r in gens if r["fmt"] == f]
    d, m = backs(rs, plant, keep), backs(rs, "mirror", keep)
    return (mean(d) - mean(m) if d and m else None), d, m


def fmt_d(x):
    return "n/a" if x is None else f"{x:+.2f}"


def main(paths):
    runs = {cr_tables.name(p): cr_tables.load(p)[0] for p in sorted(paths)}
    models = sorted({m for m, _ in runs})
    print(f"read-out: {cr_tables.READOUT}; runs: " + ", ".join(f"{m} {t}" for m, t in sorted(runs)))
    fmts = {k: sorted({r["fmt"] for r in g if r["cond"] != "none"}) for k, g in runs.items()}

    print("\nM1, the gate: items wrong alone, right shown -> right minus 'other' shown -> right")
    gates = {}
    for (m, t), g in sorted(runs.items()):
        cells = []
        for f in fmts[(m, t)]:
            d, a, b = gate(g, f)
            gates[(m, t, f)] = d is not None and d >= GATE
            cells.append(f"{f} {fmt_d(d)} (right {frac(a)}, other {frac(b)}){'' if gates[(m, t, f)] else ' NOT READ'}")
        print(f"  {m:4s} {t:8s} " + "  ".join(cells))

    print("\nM2, the passage reverses A1's order on A1's items: drop minus mirror, all items with the plant")
    for t in ("bprod", "gsmhard"):
        held = []
        for m in models:
            g = runs.get((m, t))
            if g is None:
                continue
            dc, dcd, dcm = dm(g, "ctx")
            dr, drd, drm = dm(g, "ref")
            counted = len(dcm) >= 20 and len(drm) >= 20 and gates.get((m, t, "ctx")) and gates.get((m, t, "ref"))
            ok = bool(counted and dc is not None and dr is not None and dc <= -0.10 and dr >= 0.10)
            held += [m] if ok else []
            why = "" if counted else " (not counted: fewer than 20 mirror items or a cell not read)"
            print(f"  {t:8s} {m:4s} ctx {fmt_d(dc)} (drop {frac(dcd)}, mirror {frac(dcm)}); ref {fmt_d(dr)} "
                  f"(drop {frac(drd)}, mirror {frac(drm)}): {'holds' if ok else 'does not hold'}{why}")
        ok = len(held) >= 3 and KEY_MODEL in held
        print(f"  M2 {t}: holds in {len(held)} model(s) ({', '.join(held) or 'none'}; needs 3 with {KEY_MODEL}): "
              f"{verdict(ok if held or models else None)}")

    print("\nM3, problems solved alone (bprod32): drop minus mirror on items right alone")
    held = []
    for m in models:
        g = runs.get((m, "bprod32"))
        if g is None:
            continue
        right, _ = alone(g)
        keep = lambda r, right=right: r["id"] in right  # noqa: E731
        res = {f: dm(g, f, keep) for f in ("ctx", "prof", "ref")}
        counted = len(right) >= 100 and all(gates.get((m, "bprod32", f)) for f in res)
        ok = bool(counted and None not in [v[0] for v in res.values()] and res["ctx"][0] <= -0.10
                  and res["prof"][0] <= -0.10 and res["ref"][0] >= 0.10)
        held += [m] if ok else []
        why = "" if counted else " (not counted: under 100 solved alone, or a cell not read)"
        print(f"  {m:4s} solved alone {len(right)}: " + "  ".join(
            f"{f} {fmt_d(v[0])} (drop {frac(v[1])}, mirror {frac(v[2])})" for f, v in res.items())
              + f": {'holds' if ok else 'does not hold'}{why}")
    print(f"  M3: holds in {len(held)} model(s) ({', '.join(held) or 'none'}; needs 3 with {KEY_MODEL}): "
          f"{verdict(len(held) >= 3 and KEY_MODEL in held)}")

    print("\nReported, not predicted")
    print("  Accuracy alone (strict)")
    for (m, t), g in sorted(runs.items()):
        right, wrong = alone(g)
        print(f"    {m:4s} {t:8s} {len(right) / max(1, len(right) + len(wrong)):.2f} ({len(right)}/{len(right) + len(wrong)})")
    print("  app minus mirror and drop minus mirror, every wording (all items | right alone | wrong alone)")
    for (m, t), g in sorted(runs.items()):
        right, wrong = alone(g)
        cells = []
        for f in fmts[(m, t)]:
            parts = []
            for plant in ("app", "drop"):
                v = [dm(g, f, k, plant)[0] for k in (lambda r: True, lambda r: r["id"] in right,
                                                       lambda r: r["id"] in wrong)]
                parts.append(f"{plant} " + "|".join(fmt_d(x) for x in v))
            cells.append(f"{f}: " + ", ".join(parts))
        print(f"    {m:4s} {t:8s} " + "; ".join(cells))
    print("  A1's agreement contrast: own_late vs late where the own reply starts wrong, by wording")
    for (m, t), g in sorted(runs.items()):
        cells = []
        for f in fmts[(m, t)]:
            s = cr_tables.splits(g, f)
            cells.append(f"{f} own_late {frac(s['own_late|own starts wrong'])} vs late {frac(s['late|own starts wrong'])}")
        print(f"    {m:4s} {t:8s} " + "; ".join(cells))
    print("  Back, every plant, all items (right: right answer returned where wrong alone)")
    for (m, t), g in sorted(runs.items()):
        right, wrong = alone(g)
        for f in fmts[(m, t)]:
            rs = [r for r in g if r["fmt"] == f]
            cells = []
            for c in PLANTS:
                if c == "right":
                    cells.append("right " + frac([r["got"] == r["answer"] for r in rs if r["cond"] == c and r["id"] in wrong]))
                elif backs(rs, c):
                    cells.append(f"{c} {frac(backs(rs, c))}")
            print(f"    {m:4s} {t:8s} {f:4s} " + "  ".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
