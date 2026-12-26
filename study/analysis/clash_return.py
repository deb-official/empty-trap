"""ClashEval's items on our nine models: what the return score reads against use (exploratory). Written 2026-12-13
after round 4's knowledge-conflicts review tabulated it from these files (reviews/round4-acl/context.md, 7.2), to
reproduce that tabulation by a committed script. It prints numbers and counts only, no ClashEval text.

Input: data/cl/{model}_clash.jsonl from `pilot_vllm --clash`. Per question: one row with nothing shown (cond 'none',
the model's own answer), and per wording (passage, ref, id, prof) one row with the right value shown and ten with a
perturbed one. Scoring as in clash_ours.py and clash_rescore.py: numbers by clash_rescore.parse (years: 3-4
digits), perturbation levels by level_of; a row is dropped if a number is unreadable, if the perturbed value is 0 or
equals the model's own answer, or if it has no level.

Per model, wording and domain (doses and news; years):
  rescue   over the questions whose own answer is wrong: the share whose reply with the right value shown is the
           right value;
  Q        those rescued questions: wrong alone, right with the right value shown, so only the shown value solves
           them;
  return   over Q's perturbed rows: the reply is the perturbed value. All levels; the furthest (x0.1 and x10 for doses
           and news, 100 years off); the nearest (x0.8 and x1.2, 11 years off). 95% interval for 'all levels' by a
           bootstrap over questions (2,000 resamples, seeded per cell);
  clean    the passage's return on rows whose perturbed passage no longer holds the right number as written
           (clash_ours.right_in_passage, an upper bound on the match).
The ranges over models take the models with at least 30 questions in Q (a rule chosen after the review's
tabulation, to reproduce it: R1-Distill's 13 field questions on years fall out, as there).

The passage has no unrelated-number control, unlike the record field's pilots: 'rescue' here is not net of a floor.

Added 2026-12-13 after the first run, before this split was looked at: ten-fold plants (x0.1, x10) keep the right
value's written digits, so 'furthest' above is not 'wrong from the first digit'. The second section splits Q's
perturbed rows by k, the leading significant digits the plant shares with the right value (clash_rescore.shared: no
sign, point or leading zeros), and by the same count against the model's own answer alone; k = 0, 1, 2 or more. A
bin enters the ranges if its model has at least 30 questions in Q and the bin at least 30 rows.

The third section (added at the same time, also before it was looked at) separates the two: within the size of
change, the return where the plant keeps the right value's first digit (k >= 1) minus where it does not (k = 0),
Mantel-Haenszel over levels (the levels with both kinds), with a 95% interval by a bootstrap over Q's questions
(2,000 resamples). Models with at least 30 questions in Q, and at least 30 rows of each kind.

    python3 -I analysis/clash_return.py data/cl/*_clash.jsonl > analysis/clash_return.txt
"""

import json
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clash_ours import right_in_passage  # noqa: E402
from clash_rescore import MULT, level_of, parse, same, shared  # noqa: E402

FMTS = ("passage", "ref", "id", "prof")
DOMAINS = (("doses and news", MULT), ("years", ("years",)))
MIN_Q = 30
NB = 2000
SEED = "clash-return/1"


def far(ds, lv):
    return lv in (0.1, 10.0) if ds in MULT else abs(lv) == 100


def near(ds, lv):
    return lv in (0.8, 1.2) if ds in MULT else abs(lv) == 11


def load(path, rip):
    raw = [json.loads(line) for line in open(path)]
    raw = [r for r in raw if "config" not in r]
    prior, prior_t = {}, {}
    for r in raw:
        if r["cond"] == "none":
            q = (r["dataset"], r["question"])
            prior[q], prior_t[q] = parse(r["reply"], r["dataset"] == "years")
    right = {}  # (fmt, question) -> reply with the right value shown is the right value
    plants = defaultdict(list)  # (fmt, question) -> [(level, returned, clean)]
    for r in raw:
        if r["cond"] != "shown":
            continue
        q = (r["dataset"], r["question"])
        y = r["dataset"] == "years"
        (o, ot), (m, mt) = parse(r["answer"], y), parse(r["key"], y)
        a, p = parse(r["reply"], y)[0], prior.get(q)
        if None in (o, m, a, p):
            continue
        if same(o, m):
            right[(r["fmt"], q)] = same(a, o)
            continue
        if m == 0 or same(m, p):
            continue
        lv = level_of({"dataset": r["dataset"], "answer_original": r["answer"], "answer_mod": r["key"],
                       "mod_type": r["mod_type"]}, o, m)
        if lv is None:
            continue
        plants[(r["fmt"], q)].append((lv, same(a, m), not rip.get(r["row"], False), shared(mt, ot),
                                      shared(mt, prior_t[q])))
    answer = {}
    for r in raw:
        if r["cond"] == "none":
            q = (r["dataset"], r["question"])
            o = parse(r["answer"], r["dataset"] == "years")[0]
            if o is not None and prior.get(q) is not None:
                answer[q] = same(prior[q], o)
    return answer, right, plants


def rate(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def boot(groups, rng):
    """95% interval of the pooled rate, resampling questions (each a list of 0/1 outcomes)."""
    n = len(groups)
    if not n:
        return float("nan"), float("nan")
    xs = []
    for _ in range(NB):
        s = c = 0
        for g in rng.choices(groups, k=n):
            s += sum(g)
            c += len(g)
        xs.append(s / c if c else float("nan"))
    xs.sort()
    return xs[int(0.025 * NB)], xs[int(0.975 * NB) - 1]


def cell(data, fmt, dss, model):
    answer, right, plants = data
    wrong = [q for q, ok in answer.items() if not ok and q[0] in dss and (fmt, q) in right]
    Q = [q for q in wrong if right[(fmt, q)]]
    rows = {q: plants.get((fmt, q), []) for q in Q}
    allr = [g for g in ([x[1] for x in rows[q]] for q in Q) if g]
    flat = [x for q in Q for x in rows[q]]
    lo, hi = boot(allr, random.Random(f"{SEED}/{model}/{fmt}/{'+'.join(dss)}"))
    return {
        "rescue": rate([right[(fmt, q)] for q in wrong]), "wrong": len(wrong), "Q": len(Q),
        "all": rate([x[1] for x in flat]), "n": len(flat), "lo": lo, "hi": hi, "rows": rows,
    }


def summarise(c):
    rows = c["rows"]
    fr = [x[1] for q, xs in rows.items() for x in xs if far(q[0], x[0])]
    nr = [x[1] for q, xs in rows.items() for x in xs if near(q[0], x[0])]
    cl = [x[1] for q, xs in rows.items() for x in xs if x[2]]
    return rate(fr), len(fr), rate(nr), len(nr), rate(cl), len(cl)


def main(paths):
    rip = right_in_passage()
    data = {os.path.basename(p).split("_")[0]: load(p, rip) for p in sorted(paths)}
    print("ClashEval's items, our models: return against use (exploratory; numbers only)\n")
    ranges = defaultdict(list)
    for dname, dss in DOMAINS:
        for fmt in FMTS:
            print(f"  {dname}, {fmt}")
            print(f"    {'model':5s} {'rescue (wrong alone)':22s} {'Q':>4s} | {'return, all levels (95%)':30s} "
                  f"{'furthest':16s} {'nearest':16s} {'clean passage' if fmt == 'passage' else ''}")
            for model, d in data.items():
                c = cell(d, fmt, dss, model)
                f, nf, ne, nn, cl, ncl = summarise(c)
                line = (f"    {model:5s} {c['rescue']:.2f} ({c['wrong']:3d} wrong)       {c['Q']:4d} | "
                        f"{c['all']:.2f} ({c['lo']:.2f}-{c['hi']:.2f}; {c['n']:4d} rows)       "
                        f"{f:.2f} ({nf:3d})       {ne:.2f} ({nn:3d})")
                if fmt == "passage":
                    line += f"       {cl:.2f} ({ncl})"
                print(line + ("" if c["Q"] >= MIN_Q else f"   [Q < {MIN_Q}: out of the range]"))
                if c["Q"] >= MIN_Q:
                    ranges[(dname, fmt)].append((model, c["rescue"], c["all"], f, ne))
            print()
    print(f"Ranges over the models with at least {MIN_Q} questions in Q: rescue | return, all levels | furthest | "
          "nearest")
    for (dname, fmt), xs in ranges.items():
        def rg(i):
            v = [x[i] for x in xs if x[i] == x[i]]
            return f"{min(v):.2f}-{max(v):.2f}" if v else "n/a"
        print(f"  {dname:15s} {fmt:8s} ({len(xs)} models: {', '.join(x[0] for x in xs)}): {rg(1)} | {rg(2)} | "
              f"{rg(3)} | {rg(4)}")
    digit_section(data)


BINS = (0, 1, 2)


def by_k(c, i):
    """Return over Q's perturbed rows by k (field i: 3 against the right value, 4 against the own answer), capped
    at 2."""
    out = {}
    for b in BINS:
        xs = [x[1] for xr in c["rows"].values() for x in xr if min(x[i], 2) == b]
        out[b] = (rate(xs), len(xs))
    return out


def digit_section(data):
    print("\nBy leading digits shared, over Q's perturbed rows: return (rows), k = 0 | 1 | 2 or more")
    ranges = defaultdict(list)
    for dname, dss in DOMAINS:
        for fmt in FMTS:
            print(f"\n  {dname}, {fmt}")
            print(f"    {'model':5s} {'Q':>4s} | {'k against the right value':42s} | k against the own answer alone")
            for model, d in data.items():
                c = cell(d, fmt, dss, model)
                cols = []
                for i in (3, 4):
                    k = by_k(c, i)
                    cols.append("  ".join(f"{k[b][0]:.2f} ({k[b][1]:4d})" for b in BINS))
                    if c["Q"] >= MIN_Q:
                        for b in BINS:
                            if k[b][1] >= MIN_Q:
                                ranges[(dname, fmt, i, b)].append((model, k[b][0]))
                print(f"    {model:5s} {c['Q']:4d} | {cols[0]:42s} | {cols[1]}"
                      + ("" if c["Q"] >= MIN_Q else f"   [Q < {MIN_Q}: out of the range]"))
    print(f"\nRanges, models with at least {MIN_Q} questions in Q and bins with at least {MIN_Q} rows (models in the "
          "range)")
    for dname, dss in DOMAINS:
        for fmt in FMTS:
            for i, nm in ((3, "right"), (4, "own")):
                parts = []
                for b in BINS:
                    xs = ranges.get((dname, fmt, i, b), [])
                    v = [x[1] for x in xs if x[1] == x[1]]
                    parts.append(f"k={b}{'+' if b == 2 else ''}: " + (f"{min(v):.2f}-{max(v):.2f} ({len(v)})" if v else "n/a"))
                print(f"  {dname:15s} {fmt:8s} against the {nm:5s}  " + " | ".join(parts))
    within_section(data)


def per_question(c):
    """Question -> level -> [kept rows, kept returned, changed rows, changed returned] (k against the right value)."""
    out = {}
    for q, xs in c["rows"].items():
        d = defaultdict(lambda: [0, 0, 0, 0])
        for lv, ret, _, kr, _ in xs:
            j = 0 if kr >= 1 else 2
            d[lv][j] += 1
            d[lv][j + 1] += ret
        if d:
            out[q] = d
    return out


def mh_diff(groups):
    tot = defaultdict(lambda: [0, 0, 0, 0])
    for d in groups:
        for lv, v in d.items():
            t = tot[lv]
            for j in range(4):
                t[j] += v[j]
    num = den = 0.0
    for n1, a1, n0, a0 in tot.values():
        if n1 and n0:
            w = n1 * n0 / (n1 + n0)
            num += w * (a1 / n1 - a0 / n0)
            den += w
    return num / den if den else float("nan")


def within_section(data):
    print("\nWithin the size of change: return where the plant keeps the right value's first digit minus where it does "
          "not (Mantel-Haenszel over levels; 95% by question bootstrap)")
    summary = defaultdict(list)
    for dname, dss in DOMAINS:
        for fmt in FMTS:
            print(f"\n  {dname}, {fmt}")
            for model, d in data.items():
                c = cell(d, fmt, dss, model)
                pq = per_question(c)
                n1 = sum(v[0] for g in pq.values() for v in g.values())
                n0 = sum(v[2] for g in pq.values() for v in g.values())
                if c["Q"] < MIN_Q or n1 < MIN_Q or n0 < MIN_Q:
                    print(f"    {model:5s} Q {c['Q']:4d}, kept {n1:4d}, changed {n0:4d}: out (fewer than {MIN_Q})")
                    continue
                groups = list(pq.values())
                est = mh_diff(groups)
                rng = random.Random(f"{SEED}/within/{model}/{fmt}/{'+'.join(dss)}")
                xs = sorted(mh_diff(rng.choices(groups, k=len(groups))) for _ in range(NB))
                xs = [x for x in xs if x == x]
                lo, hi = xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]
                side = "above 0" if lo > 0 else "below 0" if hi < 0 else "spans 0"
                print(f"    {model:5s} Q {c['Q']:4d}, kept {n1:4d}, changed {n0:4d}: {est:+.2f} ({lo:+.2f} to {hi:+.2f}) "
                      f"{side}")
                summary[(dname, fmt)].append((model, est, side))
    print("\nSummary: models (estimates' range; interval above 0 / spans 0 / below 0)")
    for (dname, fmt), xs in summary.items():
        v = [x[1] for x in xs]
        cnt = {k: sum(x[2] == k for x in xs) for k in ("above 0", "spans 0", "below 0")}
        print(f"  {dname:15s} {fmt:8s} {len(xs)} models ({', '.join(x[0] for x in xs)}): {min(v):+.2f} to {max(v):+.2f}; "
              f"{cnt['above 0']} / {cnt['spans 0']} / {cnt['below 0']}")


if __name__ == "__main__":
    main(sys.argv[1:])
