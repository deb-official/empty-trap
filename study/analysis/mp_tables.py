"""Round 4's minimal pairs: pilots.md 'Minimal pairs for "the presentation decides"', predictions MP1-MP3 and the
controls C1-C2, written 2026-12-13 12:57 EST before submission. This script was written and committed before any
output of those runs was opened; it was tested on A1's files relabelled as stand-ins.

Inputs: DIR/mp_{model}_{task}_{opening}.jsonl (models q8, fal, ll; tasks bprod, gsmhard; openings Answer, Result).
Strict read-out (cr_tables.load).

Per model, pool, wording (ref, fans, fres, prof, pres) and opening:
  failed alone  the reply with nothing shown, under that opening, is not the right answer (unreadable counts)
  W             'first' plants written / problems the right answer rescues, over the problems failed alone where
                the plant is present and is not the own reply (construction_table.py's ratio, one model)
  gate          use - floor >= 0.05: P(right written | right shown) - P(right written | another problem's answer
                shown), over the problems failed alone
Contrasts, per model and pool, with a 95% percentile bootstrap over problems (10,000 resamples, seed 1). Each
resample draws the problems once and uses them in every cell; the two openings are separate runs over the same items.
  match  the mean of fans A - fans R, fres R - fres A, prof A - prof R, pres R - pres A (A, R: the openings)
  noun   fans - fres and prof - pres, under each opening (four differences)
  form   prof - fans and pres - fres, under each opening (four differences)
Readings, per model-pool cell:
  MP1  match >= +0.10, lower end > 0
  MP2  every noun difference >= +0.10 with lower end > 0, and the match interval inside [-0.10, +0.10]
  MP3  every form difference >= +0.20 with lower end > 0, and the match interval inside [-0.10, +0.10]
  A contrast is computable where all its cells pass the gate. A prediction is read only where it is computable in at
  least 3 of the 6 cells. The reading: MP1 if it holds in at least 4 cells; otherwise MP2, then MP3, by the same count;
  otherwise none.
Controls: C1, the late plant's W >= 0.60 in every gated cell; C2 (reported), the share of problems whose reply with
nothing shown is the same number under both openings.
Reported: W for 'all'; the 'ref' cells against A1's (data/cr); the median first-token push (self minus other, nats)
of the first-digit plant and of the right answer, by wording and opening.

Usage: python3 -I analysis/mp_tables.py [DIR] > analysis/mp_tables.txt   (DIR defaults to data/mp)
"""
import math
import operator
import os
import random
import statistics as st
import sys
from collections import defaultdict

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
MODELS = ["q8", "fal", "ll"]
TASKS = ["bprod", "gsmhard"]
OPENINGS = ["Answer", "Result"]
FMTS = ["ref", "fans", "fres", "prof", "pres"]
B = 10000
GATE = 0.05
CELLS = [(f, o) for f in FMTS for o in OPENINGS]
MATCH = [(("fans", "Answer"), ("fans", "Result")), (("fres", "Result"), ("fres", "Answer")),
         (("prof", "Answer"), ("prof", "Result")), (("pres", "Result"), ("pres", "Answer"))]
NOUN = [((f"{a}", o), (f"{b}", o)) for o in OPENINGS for a, b in (("fans", "fres"), ("prof", "pres"))]
FORM = [((f"{a}", o), (f"{b}", o)) for o in OPENINGS for a, b in (("prof", "fans"), ("pres", "fres"))]


def by_id(gens):
    by = defaultdict(dict)
    for r in gens:
        by[r["id"]][(r["fmt"], r["cond"])] = r
    return by


def load_run(d, m, task, o):
    p = os.path.join(d, f"mp_{m}_{task}_{o}.jsonl")
    if not os.path.exists(p):
        return None
    gens, scores = cr_tables.load(p)
    return by_id(gens), scores


def vectors(by, f, cond, ids):
    """Per problem id (in `ids` order): (in population, back, rescued) for the plant `cond` under wording f."""
    pop, back, resc = [], [], []
    for i in ids:
        d = by.get(i, {})
        none, right, r = d.get((None, "none")), d.get((f, "right")), d.get((f, cond))
        ok = bool(none and right and r and r.get("key") and none["got"] != none["answer"]
                  and not (none["got"] and r["key"] == none["got"]))
        pop.append(int(ok))
        back.append(int(ok and r["got"] == r["key"]))
        resc.append(int(ok and right["got"] == right["answer"]))
    return pop, back, resc


def gate(by, f):
    u = fl = n = 0
    for d in by.values():
        none, right, oth = d.get((None, "none")), d.get((f, "right")), d.get((f, "other"))
        if not none or not right or not oth or none["got"] == none["answer"]:
            continue
        n += 1
        u += right["got"] == right["answer"]
        fl += oth["got"] == oth["answer"]
    return (u - fl) / n if n else float("nan")


def dot(w, v):
    return sum(map(operator.mul, w, v))


def pct(xs, q):
    xs = sorted(x for x in xs if x == x)
    if not xs:
        return float("nan")
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def cell_stats(runs, ids, cond, boot=True):
    """W per (wording, opening) on the full data, and the bootstrap draws of W for each, with one resample of the
    problems per draw shared by all cells."""
    vec = {}
    for f, o in CELLS:
        if runs.get(o) is not None:
            vec[(f, o)] = vectors(runs[o][0], f, cond, ids)
    full = {k: (dot([1] * len(ids), v[1]) / dot([1] * len(ids), v[2]) if dot([1] * len(ids), v[2]) else float("nan"))
            for k, v in vec.items()}
    rng = random.Random(1)
    n = len(ids)
    draws = {k: [] for k in vec}
    for _ in range(B if boot else 0):
        w = [0] * n
        for j in rng.choices(range(n), k=n):
            w[j] += 1
        for k, v in vec.items():
            r = dot(w, v[2])
            draws[k].append(dot(w, v[1]) / r if r else float("nan"))
    return full, draws


def contrast(full, draws, pairs, mean=False):
    """Each pair's difference (a - b), or their mean, with percentile intervals over the shared draws."""
    if any(a not in full or b not in full for a, b in pairs):
        return None
    if mean:
        est = sum(full[a] - full[b] for a, b in pairs) / len(pairs)
        ds = [sum(draws[a][t] - draws[b][t] for a, b in pairs) / len(pairs) for t in range(B)]
        return [(est, pct(ds, 0.025), pct(ds, 0.975))]
    out = []
    for a, b in pairs:
        ds = [draws[a][t] - draws[b][t] for t in range(B)]
        out.append((full[a] - full[b], pct(ds, 0.025), pct(ds, 0.975)))
    return out


def fmt3(x):
    e, lo, hi = x
    return f"{e:+.2f} [{lo:+.2f}, {hi:+.2f}]"


def push(scores):
    """Median first-token push (self minus other, nats) per (wording, plant), all problems scored."""
    lp = defaultdict(dict)
    for r in scores:
        if r.get("lp") and r["ctx"] in ("self", "other") and r["cond"] in ("first", "right"):
            lp[(r["fmt"], r["cond"], r["id"])][r["ctx"]] = r["lp"][0]
    out = defaultdict(list)
    for (f, c, i), v in lp.items():
        if "self" in v and "other" in v:
            out[(f, c)].append(v["self"] - v["other"])
    return {k: st.median(v) for k, v in out.items() if v}


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DATA, "mp")
    holds = defaultdict(lambda: [0, 0])  # prediction -> [holds, computable]
    late_fail, late_n = [], 0
    print("Round 4's minimal pairs: W = 'first' written / rescues, problems failed alone, strict read-out; "
          "[95% bootstrap]; * = fails the gate\n")
    for m in MODELS:
        for task in TASKS:
            runs = {o: load_run(d, m, task, o) for o in OPENINGS}
            if all(v is None for v in runs.values()):
                print(f"=== {m} {task}: no files\n")
                continue
            ids = sorted(set().union(*(set(v[0]) for v in runs.values() if v is not None)))
            g = {(f, o): gate(runs[o][0], f) for f, o in CELLS if runs.get(o) is not None}
            full, draws = cell_stats(runs, ids, "first")
            fa, _ = cell_stats(runs, ids, "all", boot=False)
            fl, _ = cell_stats(runs, ids, "late", boot=False)
            print(f"=== {m} {task} ({len(ids)} problems)")
            for f in FMTS:
                line = []
                for o in OPENINGS:
                    k = (f, o)
                    if k not in full:
                        line.append(f"{o}: missing")
                        continue
                    lo, hi = pct(draws[k], 0.025), pct(draws[k], 0.975)
                    star = "" if g[k] >= GATE else "*"
                    line.append(f"{o}: use-floor {g[k]:+.2f}{star} W first {full[k]:.2f} [{lo:.2f}, {hi:.2f}] all "
                                f"{fa[k]:.2f} late {fl[k]:.2f}")
                    if g[k] >= GATE:
                        late_n += 1
                        if not fl[k] >= 0.60:
                            late_fail.append(f"{m} {task} {f} {o} {fl[k]:.2f}")
                print(f"    {f:5s} " + " | ".join(line))
            ok = lambda ks: all(k in g and g[k] >= GATE for k in ks)  # noqa: E731
            mc = contrast(full, draws, MATCH, mean=True) if ok([k for p in MATCH for k in p]) else None
            nc = contrast(full, draws, NOUN) if ok([k for p in NOUN for k in p]) else None
            fc = contrast(full, draws, FORM) if ok([k for p in FORM for k in p]) else None
            inside = mc is not None and -0.10 <= mc[0][1] and mc[0][2] <= 0.10
            mp1 = None if mc is None else (mc[0][0] >= 0.10 and mc[0][1] > 0)
            mp2 = None if nc is None or mc is None else (all(x[0] >= 0.10 and x[1] > 0 for x in nc) and inside)
            mp3 = None if fc is None or mc is None else (all(x[0] >= 0.20 and x[1] > 0 for x in fc) and inside)
            for name, v in (("MP1", mp1), ("MP2", mp2), ("MP3", mp3)):
                if v is not None:
                    holds[name][1] += 1
                    holds[name][0] += bool(v)
            print(f"    match {fmt3(mc[0]) if mc else 'not computable'}")
            print("    noun (fans-fres, prof-pres; Answer then Result) "
                  + ("; ".join(fmt3(x) for x in nc) if nc else "not computable"))
            print("    form (prof-fans, pres-fres; Answer then Result) "
                  + ("; ".join(fmt3(x) for x in fc) if fc else "not computable"))
            print(f"    MP1 {mp1}, MP2 {mp2}, MP3 {mp3}")
            if runs.get("Answer") and runs.get("Result"):
                a, r = runs["Answer"][0], runs["Result"][0]
                same = both = n = 0
                for i in ids:
                    x, y = a.get(i, {}).get((None, "none")), r.get(i, {}).get((None, "none"))
                    if x and y:
                        n += 1
                        same += bool(x["got"]) and x["got"] == y["got"]
                        both += not x["got"] and not y["got"]
                print(f"    C2: the reply with nothing shown reads the same number under both openings on {same} of {n}"
                      f" ({same / max(n, 1):.2f}); unreadable under both {both}")
            a1 = os.path.join(DATA, "cr", f"{m}_{task}.jsonl")
            if os.path.exists(a1) and runs.get("Answer"):
                by = by_id(cr_tables.load(a1)[0])
                ids1 = sorted(by)
                p, b, rr = vectors(by, "ref", "first", ids1)
                p2, b2, r2 = vectors(by, "ref", "late", ids1)
                print(f"    A1's record field: W first {sum(b) / max(sum(rr), 1):.2f}, late {sum(b2) / max(sum(r2), 1):.2f}"
                      f" (here, under Answer: first {full.get(('ref', 'Answer'), float('nan')):.2f}, late "
                      f"{fl.get(('ref', 'Answer'), float('nan')):.2f})")
            for o in OPENINGS:
                if runs.get(o) is not None:
                    pu = push(runs[o][1])
                    print(f"    first-token push under {o} (median nats; first-digit plant / right answer): " + "; ".join(
                        f"{f} {pu.get((f, 'first'), float('nan')):+.2f} / {pu.get((f, 'right'), float('nan')):+.2f}"
                        for f in FMTS))
            print()
    print("Readings over the model-pool cells (holds of computable):")
    for name in ("MP1", "MP2", "MP3"):
        h, c = holds[name]
        print(f"    {name}: holds in {h} of {c} computable" + ("" if c >= 3 else " (fewer than 3 computable: not read)"))
    reading = next((nm for nm in ("MP1", "MP2", "MP3") if holds[nm][1] >= 3 and holds[nm][0] >= 4), "none")
    print(f"    the reading: {reading}")
    print(f"C1: the late plant's W >= 0.60 in {late_n - len(late_fail)} of {late_n} gated cells"
          + (f"; below: {', '.join(late_fail)}" if late_fail else ""))


if __name__ == "__main__":
    main()
