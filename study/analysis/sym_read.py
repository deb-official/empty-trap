"""Reader of the symbol test (protocol-sym). Written and tested on made-up files before any run.

Usage (from local/icml2027): python3 -I analysis/sym_read.py LOCK data/symtest/*.jsonl > analysis/sym_read.txt
"""
import json
import os
import random
import sys
from collections import defaultdict

L, B, NB = 7, (0, .2, .5, .8, .95, 1.01), 10000
FAMILY = {"q1": "Qwen", "q32": "Qwen", "granite": "Granite", "phi4": "Phi"}
CELLS = {("q1", "near"), ("granite", "near")} | {(m, t) for m in ("q32", "phi4") for t in ("near", "far", "mirror")}
LINES = {"Y1": ("all-wrong", "hi", .10), "Y2": ("place 1", "hi", .25), "Y3": ("place 6", "lo", .50), "Y4": ("later less place 1", "lo", .10)}
MIN_RESCUED, MIN_BINS, MIN_USE = 100, 100, .05
nan = float("nan")


def load(path, lock):
    rows = [json.loads(x) for x in open(path)]
    cfg = rows[0]["config"]
    assert cfg["lock"] == lock, f"{path}: another lock"
    assert (cfg["n"], cfg["seed"]) == (2000, 302), path
    tasks = cfg["tasks"].split("+")
    # per task: nothing, both presentations with every condition, and the certainty row
    want = len(tasks) * cfg["n"] * (2 + len(cfg["fmts"]) * len(cfg["conds"]))
    assert rows[-1] == {"done": want} and len(rows) == want + 2, f"{path}: rows"
    by, sure = defaultdict(dict), {}
    for r in rows[1:-1]:
        if r["cond"] == "sure":
            sure[r["task"], r["id"]] = r["sure"]
        else:
            by[r["task"], r["id"]][r["fmt"], r["cond"]] = r
    assert all(sum(t == x for t, _ in by) == cfg["n"] for x in tasks), path
    return cfg["name"], tasks, by, sure


def record(d, s, fmt):
    """One failed problem: (right with the leak, right with another answer, {plant: back, None if left out}, certainty)."""
    own, hit = d[None, "none"]["got"], lambda c, k: d[fmt, c]["got"] == d[fmt, c][k]
    back = {c: None if d[fmt, c]["key"] == own else hit(c, "key") for c in ["all", *(f"p{j}" for j in range(1, L + 1))]}
    return hit("right", "answer"), hit("other", "answer"), back, s


def binned(s):
    return next(i for i in range(5) if B[i] <= s < B[i + 1])


def tallies(r):
    """What one problem adds to the sums: [right, other, then (back, count) of 'all', p1..p7, then per bin p1's and places 4-7's]."""
    right, other, back, sure = r
    v = [right, other] + [0] * 36
    if right:
        for i, c in enumerate(["all", *(f"p{j}" for j in range(1, L + 1))]):
            if back[c] is not None:
                v[2 + 2 * i] += back[c]
                v[3 + 2 * i] += 1
        for j in (1, 4, 5, 6, 7):
            if back[f"p{j}"] is not None:
                k = 18 + 4 * binned(sure[j - 1]) + (0 if j == 1 else 2)
                v[k] += back[f"p{j}"]
                v[k + 1] += 1
    return v


def stats(t, n):
    sh = [t[2 + 2 * i] / t[3 + 2 * i] if t[3 + 2 * i] else nan for i in range(8)]
    g = w = 0
    for i in range(5):
        a, na, b, nb = t[18 + 4 * i:22 + 4 * i]
        if na and nb:
            g += na * (b / nb - a / na)
            w += na
    return {"use": (t[0] - t[1]) / n, "Y1": sh[0], "Y2": sh[1], "Y3": sh[6], "Y4": g / w if w else nan, "places": sh[1:], "w": w}


def total(rows):
    return [sum(c) for c in zip(*rows)]


def interval(vs):
    vs = sorted(v for v in vs if v == v)
    return (vs[int(.025 * len(vs))], vs[min(len(vs) - 1, int(.975 * len(vs)))]) if vs else (nan, nan)


def redraws(V, nb):
    """Problems with the same row are one group, so that a redraw is a multinomial draw over the groups."""
    groups = defaultdict(int)
    for v in V:
        groups[tuple(v)] += 1
    ks, ws, rng = list(groups), list(groups.values()), random.Random(0)
    nz = [[(i, x) for i, x in enumerate(k) if x] for k in ks]
    cum = [sum(ws[:i + 1]) for i in range(len(ws))]
    for _ in range(nb):
        t = [0] * 38
        for g in rng.choices(range(len(ks)), cum_weights=cum, k=len(V)):
            for i, x in nz[g]:
                t[i] += x
        yield stats(t, len(V))


def word(side, line, lo, hi):
    if side == "hi":
        return "met" if hi <= line else "contradicted" if lo > line else "undecided"
    return "met" if lo >= line else "contradicted" if hi < line else "undecided"


def verdict(cells):
    """cells: {(model, task): word or None}. The families' words, then the statement's."""
    fam = defaultdict(list)
    for (m, _), w in cells.items():
        if w:
            fam[FAMILY[m]].append(w)
    words = {f: "fails" if "contradicted" in ws else "passes" if set(ws) == {"met"} else "undecided" for f, ws in fam.items()}
    if len(words) < 3:
        return words, "NOT JUDGED"
    n = list(words.values())
    return words, "HOLDS" if n.count("passes") == 3 else "FAILS" if n.count("fails") >= 2 else "NOT ESTABLISHED"


def main(lock, paths, nb=NB):
    print(__doc__.split("\n\nUsage")[0] + f"\nlock {lock}\n")
    got = {y: {} for y in LINES}
    seen = set()
    f3 = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731
    for p in paths:
        name, tasks, by, sure = load(p, lock)
        for task in tasks:
            assert (name, task) in CELLS and (name, task) not in seen, (name, task)
            seen.add((name, task))
            D = [(d, sure[k]) for k, d in by.items() if k[0] == task]
            F = [(d, s) for d, s in D if d[None, "none"]["got"] != d[None, "none"]["answer"]]
            print(f"== {name} {task}: n {len(D)}, failed alone {len(F)}, unreadable alone {sum(d[None, 'none']['got'] is None for d, _ in D)}")
            for fmt in ("ref", "prof"):
                V = [tallies(record(d, s, fmt)) for d, s in F]
                t = total(V)
                e, boot = stats(t, len(V)), list(redraws(V, nb))
                use = interval([b["use"] for b in boot])
                ok = use[0] >= MIN_USE and t[0] >= MIN_RESCUED
                print(f"  [{fmt}] use {e['use']:.3f} ({f3(use[0])} to {f3(use[1])}), rescued {t[0]}: {'judged' if ok else 'not judged'}"
                      + ("" if fmt == "ref" else " (tabled)") + "; places 1-7 " + " ".join(f3(x) for x in e["places"]))
                for y, (what, side, line) in LINES.items():
                    lo, hi = interval([b[y] for b in boot])
                    w = word(side, line, lo, hi) if ok and (y != "Y4" or e["w"] >= MIN_BINS) else None
                    print(f"     {y} {what:18} {f3(e[y])} ({f3(lo)} to {f3(hi)})  {w or 'not judged'}")
                    if fmt == "ref":
                        got[y][name, task] = w
    for m, t in sorted(CELLS - seen):
        print(f"== {m} {t}: no complete file after one rerun: not judged")
        for y in LINES:
            got[y][m, t] = None
    print("\nVerdicts (record line)")
    for y, (what, side, line) in LINES.items():
        words, v = verdict(got[y])
        print(f"  {y} {what}, {'upper bound at most' if side == 'hi' else 'lower bound at least'} {line}: {v}  ("
              + ", ".join(f"{f} {w}" for f, w in sorted(words.items())) + ")")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
