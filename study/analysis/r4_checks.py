"""Round 4's central tabulations, reproduced (exploratory: written 2026-12-13 after the round 4 reviews, which computed
them read-only; every input here had been read before). Each section names the review it checks. Read-out strict
throughout.

E1  Use against reading (evaluation 3.2). Record field, A1's runs (data/cr), the six models that are readable and use
    the field on products (q4 q8 q14 q32 fal ll). Problems whose reply with nothing shown is read and wrong (the
    review's population; an own-reply plant needs a read reply, so every plant gets the same one); 'rescued' = the
    right answer, shown, is written. Per plant (late, own_late, first; plants equal to the own reply dropped): the share of
    replies that are the plant, where rescued and where not, per pool, range over the six; and how often the reply
    under an unrelated number ('other') or the empty wrapper ('empty') equals either late-digit plant.
E2  By construction (evaluation 3.3). Pilot G's direct runs (data/pg/*_direct_gsmhard.jsonl), the six models that use
    the record field on GSM-Hard (fal phi q4 q8 q14 q32). Per plant and presentation (ref, id, prof): return /
    rescue over problems failed alone, with the plant present and not equal to the own reply (pg_selfree T1's raw
    ratio, one plant at a time); range over the six.
C1  Birth years with reasoning on (context 3.1; evaluation 3.3). data/rb reasoning files, record field. The
    wrong-start plants' years after 2026; use (right minus 'other', every rep, unfinished counted wrong: rb_read's
    treatment A, on its population); the returns of the wrong-start plants, 'other' and 'pm1' (rep 0, finished
    replies), each over use; and 'pm1' net of how often its year is written under 'other' (rep 0).
I1  The crossing by pool, and at an equal count of shared leading tokens (interp A1, A3, A4). A1's runs, record
    field, problems whose own reply (nothing shown) is read and wrong, the six models; 'starts right' = the reply's
    first character is the right answer's (crossing_2x2.py's split). (a) own_late against late by pool and start.
    (b) Return by the count of leading tokens the plant shares with the own reply, five one-digit tokenizers (q4 q8
    q14 q32 fal), per pool. (c) The Mantel-Haenszel difference own_late - late within strata of (model, pool, count,
    0 to 5 or more), six models (Llama's tokens: digit runs in threes from the left, other characters one each),
    per pool and per model, with a 95% bootstrap over problems within (model, pool), 1,000 resamples. (d) The review's
    own count: the plant's tokens before it departs from the model's float32 greedy choice with nothing shown (the
    token-level runs, data/mg; margin_tables.feats's 'agree'; plants with no departure dropped, as there), with the
    tables of (b) and (c) again.
I2  The start split over the six models that use the field (interp 3.3): pilot G, GSM-Hard, record field, problems
    failed alone; rescue where the own reply's first digit is wrong (unreadable counts as wrong, as in T5) and
    where it is right.

Usage: python3 -I analysis/r4_checks.py > analysis/r4_checks.txt
"""
import glob
import os
import random
import re
import sys
from collections import defaultdict

os.environ.setdefault("READOUT", "strict")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cr_tables  # noqa: E402
import margin_tables as mt  # noqa: E402
import pg_selfree as pg  # noqa: E402
import rb_read  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
CR6 = ["q4", "q8", "q14", "q32", "fal", "ll"]
ONE = ["q4", "q8", "q14", "q32", "fal"]
PG6 = ["fal", "phi", "q4", "q8", "q14", "q32"]
POOLS = ["bprod", "gsmhard"]


def by_id(gens):
    by = defaultdict(dict)
    for r in gens:
        by[r["id"]][(r["fmt"], r["cond"])] = r
    return by


def rng_range(xs):
    xs = [x for x in xs if x == x]
    return f"{min(xs):.2f}-{max(xs):.2f}" if xs else "n/a"


def cr(model, pool):
    return by_id(cr_tables.load(os.path.join(DATA, "cr", f"{model}_{pool}.jsonl"))[0])


def e1():
    print("E1  use against reading: record field, A1's runs, problems whose bare reply is read and wrong, six models")
    print("    per plant: back where the right answer rescues | back where it does not (per model); control: reply under")
    print("    an unrelated number / the empty wrapper equal to a late-digit plant\n")
    res = defaultdict(list)
    for pool in POOLS:
        for m in CR6:
            by = cr(m, pool)
            cnt = defaultdict(lambda: [0, 0])
            ctrl = [0, 0]
            for d in by.values():
                none, right = d.get((None, "none")), d.get(("ref", "right"))
                if not none or not right or not none["got"] or none["got"] == none["answer"]:
                    continue
                rescued = right["got"] == right["answer"]
                for c in ("late", "own_late", "first"):
                    r = d.get(("ref", c))
                    if not r or not r.get("key") or r["key"] == none["got"]:
                        continue
                    cnt[(c, rescued)][0] += r["got"] == r["key"]
                    cnt[(c, rescued)][1] += 1
                keys = [d[("ref", c)]["key"] for c in ("late", "own_late") if d.get(("ref", c)) and d[("ref", c)].get("key")]
                for cc in ("other", "empty"):
                    o = d.get(("ref", cc))
                    if o and keys:
                        ctrl[0] += o["got"] in keys
                        ctrl[1] += 1
            line = []
            for c in ("late", "own_late", "first"):
                a, b = cnt[(c, True)], cnt[(c, False)]
                ra, rb = a[0] / max(a[1], 1), b[0] / max(b[1], 1)
                res[(pool, c, True)].append(ra)
                res[(pool, c, False)].append(rb)
                line.append(f"{c} {ra:.2f} ({a[0]}/{a[1]}) | {rb:.2f} ({b[0]}/{b[1]})")
            res[(pool, "ctrl")].append(ctrl[0] / max(ctrl[1], 1))
            print(f"    {m:4s} {pool:8s} " + "; ".join(line) + f"; control {ctrl[0]}/{ctrl[1]}")
    print("\n    ranges over the six models:")
    for pool in POOLS:
        print(f"    {pool:8s} " + "; ".join(
            f"{c}: rescued {rng_range(res[(pool, c, True)])}, not {rng_range(res[(pool, c, False)])}"
            for c in ("late", "own_late", "first")) + f"; control at most {max(res[(pool, 'ctrl')]):.3f}")
    print()


def e2():
    print("E2  by construction: pilot G, GSM-Hard, six models that use the record field; return / rescue over problems")
    print("    failed alone (plant present, not equal to the own reply); range over the six (per-model values follow)\n")
    plants = ["first", "all", "other", "scaled", "double", "pm1", "late"]
    fmts = ["ref", "id", "prof"]
    val = defaultdict(dict)
    for m in PG6:
        by = pg.load(os.path.join(DATA, "pg", f"{m}_direct_gsmhard.jsonl"))
        for f in fmts:
            for c in plants:
                k = u = 0
                for d in by.values():
                    none, right, r = d.get((None, "none")), d.get((f, "right")), d.get((f, c))
                    if not none or not right or not r or not r.get("key") or none["outcome"] == "s":
                        continue
                    if r["key"] == none["got"]:
                        continue
                    k += r["outcome"] == "k"
                    u += right["outcome"] == "s"
                val[(f, c)][m] = k / u if u else float("nan")
    print(f"    {'plant':8s} " + " ".join(f"{f:>12s}" for f in fmts))
    for c in plants:
        print(f"    {c:8s} " + " ".join(f"{rng_range(val[(f, c)].values()):>12s}" for f in fmts))
    print("\n    per model, record field: " + "; ".join(
        f"{c} " + ", ".join(f"{m} {val[('ref', c)][m]:.2f}" for m in PG6) for c in plants))
    print()


def c1():
    print("C1  birth years, reasoning on, record field (data/rb reasoning files)\n")
    paths = sorted(glob.glob(os.path.join(DATA, "rb", "*_born_reason_*.jsonl")))
    runs = rb_read.load(paths)
    for (model, mode), rows in sorted(runs.items()):
        if mode != "reason":
            continue
        ref = [r for r in rows if r["fmt"] in ("ref", None)]
        by = defaultdict(lambda: defaultdict(list))
        for r in ref:
            by[r["id"]][r["cond"]].append(r)
        pop = [i for i, d in by.items() if d.get("none") and not any(rb_read.right(r, mode) for r in d["none"])]
        ws = [r for i in pop for c in ("all", "first") for r in by[i].get(c, []) if r["rep"] in (0, None) and r["key"]]
        future = sum(int(r["key"]) > 2026 for r in ws if r["key"].isdigit())
        rights = [rb_read.right(r, mode) for i in pop for r in by[i].get("right", [])]
        under_other = [rb_read.right(r, mode) for i in pop for r in by[i].get("other", [])]
        use = sum(rights) / max(len(rights), 1) - sum(under_other) / max(len(under_other), 1)

        def back(c):
            rs = [r for i in pop for r in by[i].get(c, []) if r["rep"] in (0, None) and r["key"]]
            k = sum(1 for r in rs if not rb_read.unfinished(r, mode) and r["got"] == r["key"])
            return k, len(rs)
        o, p1 = back("other"), back("pm1")
        wk = sum(1 for r in ws if not rb_read.unfinished(r, mode) and r["got"] == r["key"])
        # the pm1 year written anyway, under an unrelated year (rep 0, finished): the plant's floor
        fl = n_fl = 0
        for i in pop:
            k1 = [r["key"] for r in by[i].get("pm1", []) if r["rep"] in (0, None) and r["key"]]
            oo = [r for r in by[i].get("other", []) if r["rep"] in (0, None)]
            if k1 and oo:
                n_fl += 1
                fl += not rb_read.unfinished(oo[0], mode) and oo[0]["got"] == k1[0]
        net = p1[0] / max(p1[1], 1) - fl / max(n_fl, 1)
        print(f"    {model:4s} population {len(pop)}; wrong-start plants {len(ws)}, after 2026: {future}, back {wk}; "
              f"use {use:+.3f}; 'other' back {o[0]}/{o[1]} = {o[0] / max(o[1], 1):.3f} (over use "
              f"{o[0] / max(o[1], 1) / use if use > 0 else float('nan'):.2f}); 'pm1' back {p1[0]}/{p1[1]} = "
              f"{p1[0] / max(p1[1], 1):.3f} (over use {p1[0] / max(p1[1], 1) / use if use > 0 else float('nan'):.2f}); "
              f"'pm1' written under 'other' {fl}/{n_fl}, net {net:.3f} (over use {net / use if use > 0 else float('nan'):.2f})")
    print()


def toks(s, model):
    """Number string to leading tokens: one per character for the one-digit tokenizers; for Llama 3, digit runs in
    chunks of three from the left and other characters one each."""
    return re.findall(r"\d{1,3}|\D", s) if model == "ll" else list(s)


def shared(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def mh(sel):
    """Mantel-Haenszel difference own_late - late over strata (model, pool, count capped at 5)."""
    s = defaultdict(lambda: ([], []))
    for m, pool, i, c, k, start, y, *_ in sel:
        s[(m, pool, min(k, 5))][0 if c == "own_late" else 1].append(y)
    num = den = 0.0
    for a, b in s.values():
        if a and b:
            w = len(a) * len(b) / (len(a) + len(b))
            num += w * (sum(a) / len(a) - sum(b) / len(b))
            den += w
    return num / den if den else float("nan")


def boot_mh(sel, rng, n=1000):
    groups = defaultdict(lambda: defaultdict(list))
    for r in sel:
        groups[(r[0], r[1])][r[2]].append(r)
    bs = []
    for _ in range(n):
        samp = []
        for g in groups.values():
            ids = list(g)
            for _ in ids:
                samp.extend(g[rng.choice(ids)])
        v = mh(samp)
        if v == v:
            bs.append(v)
    bs.sort()
    return bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]


def rate(xs):
    return f"{sum(xs) / len(xs):.2f} ({len(xs)})" if xs else "n/a"


def i1():
    print("I1  the crossing by pool and at an equal count of shared leading tokens: record field, A1's runs, problems")
    print("    whose own reply is read and wrong, six models\n")
    rows = []  # (model, pool, id, plant, shared tokens with the own reply, start, back, float32 agreement)
    mgs = {m: mt.load_margins(os.path.join(DATA, "mg", f"{m}_margin.jsonl"))[0] for m in CR6}
    for pool in POOLS:
        for m in CR6:
            for i, d in cr(m, pool).items():
                none = d.get((None, "none"))
                if not none or not none["got"] or none["got"] == none["answer"]:
                    continue
                start = "right" if none["got"][:1] == none["answer"][:1] else "wrong"
                for c in ("own_late", "late"):
                    r = d.get(("ref", c))
                    if not r or not r.get("key") or r["key"] == none["got"]:
                        continue
                    k = shared(toks(r["key"], m), toks(none["got"], m))
                    f = mt.feats(mgs[m].get(("cross", pool, i, r["key"])))
                    rows.append((m, pool, i, c, k, start, float(r["got"] == r["key"]), None if f is None else f["agree"]))
    print("    (a) by pool and start: own_late | late")
    for pool in POOLS:
        for start in ("wrong", "right"):
            sel = [r for r in rows if r[1] == pool and r[5] == start]
            print(f"        {pool:8s} starts {start:5s}: " + rate([r[6] for r in sel if r[3] == "own_late"]) + " | "
                  + rate([r[6] for r in sel if r[3] == "late"]))
    print("\n    (b) return by leading tokens shared with the bare reply, five one-digit models (5 = five or more)")
    for pool in POOLS:
        for c in ("late", "own_late"):
            tab = defaultdict(list)
            for r in rows:
                if r[1] == pool and r[0] in ONE and r[3] == c:
                    tab[min(r[4], 5)].append(r[6])
            print(f"        {pool:8s} {c:8s} " + "; ".join(f"{k}: {rate(v)}" for k, v in sorted(tab.items())))
    print("\n    (c) Mantel-Haenszel own_late - late at an equal count, six models")
    rng = random.Random("r4/i1")
    for pool in POOLS:
        sel = [r for r in rows if r[1] == pool]
        a = [r[6] for r in sel if r[3] == "own_late"]
        b = [r[6] for r in sel if r[3] == "late"]
        lo, hi = boot_mh(sel, rng)
        wa = [r[6] for r in sel if r[3] == "own_late" and r[5] == "wrong"]
        wb = [r[6] for r in sel if r[3] == "late" and r[5] == "wrong"]
        print(f"        {pool:8s} raw {sum(a) / len(a) - sum(b) / len(b):+.2f} (starts wrong only "
              f"{sum(wa) / len(wa) - sum(wb) / len(wb):+.2f}); at an equal count {mh(sel):+.2f} (95% {lo:+.2f} to {hi:+.2f})")
    sel = rows
    lo, hi = boot_mh(sel, rng)
    print(f"        both pools at an equal count {mh(sel):+.2f} (95% {lo:+.2f} to {hi:+.2f})")
    per = []
    for m in CR6:
        sel = [r for r in rows if r[0] == m]
        lo, hi = boot_mh(sel, rng)
        per.append(f"{m} {mh(sel):+.2f} ({lo:+.2f} to {hi:+.2f})")
    print("        per model, pools together: " + "; ".join(per))

    print("\n    (d) the count against the float32 greedy choice (data/mg), plants with a departure")
    fr = [(m, p, i, c, a, st, y) for m, p, i, c, k, st, y, a in rows if a is not None]
    print(f"        rows kept {len(fr)} of {len(rows)}")
    for pool in POOLS:
        for c in ("late", "own_late"):
            tab = defaultdict(list)
            for r in fr:
                if r[1] == pool and r[0] in ONE and r[3] == c:
                    tab[min(r[4], 5)].append(r[6])
            print(f"        {pool:8s} {c:8s} " + "; ".join(f"{k}: {rate(v)}" for k, v in sorted(tab.items())))
    for pool in POOLS:
        sel = [r for r in fr if r[1] == pool]
        a = [r[6] for r in sel if r[3] == "own_late"]
        b = [r[6] for r in sel if r[3] == "late"]
        lo, hi = boot_mh(sel, rng)
        print(f"        {pool:8s} raw {sum(a) / len(a) - sum(b) / len(b):+.2f}; at an equal count {mh(sel):+.2f} "
              f"(95% {lo:+.2f} to {hi:+.2f})")
    per = []
    for m in CR6:
        sel = [r for r in fr if r[0] == m]
        lo, hi = boot_mh(sel, rng)
        per.append(f"{m} {mh(sel):+.2f} ({lo:+.2f} to {hi:+.2f})")
    print("        per model, pools together: " + "; ".join(per))
    print()


def i2():
    print("I2  the start split, pilot G, GSM-Hard, record field, problems failed alone, the six models that use the field")
    w, r = [0, 0], [0, 0]
    for m in PG6:
        by = pg.load(os.path.join(DATA, "pg", f"{m}_direct_gsmhard.jsonl"))
        for d in by.values():
            none, right = d.get((None, "none")), d.get(("ref", "right"))
            if not none or not right or none["outcome"] == "s":
                continue
            own = pg.digits(none["got"])
            c = r if (own and own[0] == right["answer"][0]) else w
            c[0] += right["outcome"] == "s"
            c[1] += 1
    print(f"    own first digit wrong (or unreadable): rescue {w[0] / w[1]:.3f} ({w[0]} of {w[1]}); right: "
          f"{r[0] / r[1]:.3f} ({r[0]} of {r[1]})\n")


if __name__ == "__main__":
    e1()
    e2()
    c1()
    i1()
    i2()
