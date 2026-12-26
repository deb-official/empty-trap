"""The matched comparison (round 3's S5), exploratory: written after every result in pilots.md had been read, from two
round 3 reviews that computed it read-only (reviews/round3/novelty.md section 7.1 and its appendix;
reviews/round3/mechanism.md section 8.3). This script reproduces both with committed code; it is a lead for the
protocol's S5, not a test.

Input: data/mg/{model}_margin.jsonl through margin_tables.build (the crossing rows: data/cr, strict read-out, own
plants kept only where built on the own reply as read; each row is one shown number with its nothing-shown
log-probabilities). Per row: y = the reply is the shown number; lpp = log-probability of the whole shown number as the
reply with nothing shown; agree = tokens the shown number shares with the model's own float32 reply before departing.

A  Place of departure at matched whole-answer probability (mechanism 8.3). Per model, pool and presentation: every
   plant; arms 'early' (departs at token 1 or 2: agree <= 1) and 'later' (agree >= 2); strata 1-nat bins of lpp;
   Mantel-Haenszel means; the difference with a 95% percentile bootstrap over problems (1,000 resamples, seed 1).
B  The crossing at matched whole-answer probability (novelty 7.1). Record field (and, reported, the problem number
   and the hint); plants 'own_late' and 'late' on problems whose own reply starts with another digit than the right
   answer; strata (model, pool, 1-nat bin of lpp); Mantel-Haenszel means, pooled over models and per model, with the
   same bootstrap (over problems within model and pool).
C  Pairs (novelty 7.1): problems carrying both plants, by the difference of their lpp: within 1 nat, within 2 nats,
   'late' more probable by at least 1 nat.

Usage: python3 -I analysis/s5_matched.py data/mg/*_margin.jsonl
"""
import math
import os
import random
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("READOUT", "strict")
import cr_tables  # noqa: E402
import margin_tables as mt  # noqa: E402

NB = 1000
FMTS = ("ref", "id", "prof")
ORDER = ["q4", "q8", "q14", "q32", "fal", "ll", "smol", "r1"]


def mh_arms(rows, arm, stratum):
    """Mantel-Haenszel means of arm 0 and arm 1 over the strata holding both."""
    s = defaultdict(lambda: ([], []))
    for r in rows:
        a = arm(r)
        if a is not None:
            s[stratum(r)][a].append(r["y"])
    return mt.mh(s)


def boot_diff(rows, arm, stratum, rng, key=lambda r: (r["cell"][0], r["cell"][1], r["group"])):
    by = defaultdict(list)
    for r in rows:
        by[key(r)].append(r)
    groups = list(by)
    a0, a1 = mh_arms(rows, arm, stratum)
    xs = []
    for _ in range(NB):
        sample = [r for g in (rng.choice(groups) for _ in groups) for r in by[g]]
        b0, b1 = mh_arms(sample, arm, stratum)
        if not (math.isnan(b0) or math.isnan(b1)):
            xs.append(b1 - b0)
    xs.sort()
    lo, hi = (xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]) if xs else (float("nan"),) * 2
    return a0, a1, a1 - a0, lo, hi


def main(paths):
    rng = random.Random(1)
    rows, _, models, _ = mt.build(sorted(paths))
    rows = [r for r in rows if r["cell"][1] != "clash"]
    ans, own = {}, {}
    for m in models:
        for t in ("bprod", "gsmhard"):
            p = os.path.join(mt.DATA, "cr", f"{m}_{t}.jsonl")
            if os.path.exists(p):
                gens, _ = cr_tables.load(p)
                ans.update({(m, t, r["id"]): r["answer"] for r in gens})
                own.update({(m, t, k): v for k, v in cr_tables.own_map(gens).items()})
    ms = [m for m in ORDER if m in models] + [m for m in models if m not in ORDER]

    print("A  place of departure at matched whole-answer probability: every plant; early (agree <= 1) against later")
    print("   (agree >= 2); strata 1-nat bins of lpp; Mantel-Haenszel; difference later - early, 95% bootstrap\n")
    for f in FMTS:
        print(f"  {f}:")
        for m in ms:
            cells = []
            for t in ("bprod", "gsmhard"):
                rs = [r for r in rows if r["cell"][0] == m and r["cell"][1] == t and r["fmt"] == f]
                if not rs:
                    cells.append(f"{t} n/a")
                    continue
                a0, a1, d, lo, hi = boot_diff(rs, lambda r: 0 if r["agree"] <= 1 else 1,
                                              lambda r: math.floor(r["lpp"]), rng)
                cells.append(f"{t} {a0:.2f}, {a1:.2f}, {d:+.2f} ({lo:+.2f} to {hi:+.2f}; {len(rs)} rows)")
            print(f"    {m:5s} " + " | ".join(cells))
        print()

    def starts_wrong(r):
        k = (r["cell"][0], r["cell"][1], r["group"])
        return k in own and k in ans and own[k][:1] != ans[k][:1]

    arm = lambda r: {"own_late": 0, "late": 1}.get(r["cond"])  # noqa: E731
    strat = lambda r: (r["cell"][0], r["cell"][1], math.floor(r["lpp"]))  # noqa: E731
    print("B  the crossing at matched whole-answer probability: own_late (arm 0) against late (arm 1), problems whose")
    print("   own reply starts wrong; strata (model, pool, 1-nat bin of lpp); Mantel-Haenszel; 95% bootstrap\n")
    for f in FMTS:
        rs = [r for r in rows if r["fmt"] == f and r["cond"] in ("own_late", "late") and starts_wrong(r)]
        raw0 = [r["y"] for r in rs if r["cond"] == "own_late"]
        raw1 = [r["y"] for r in rs if r["cond"] == "late"]
        a0, a1, d, lo, hi = boot_diff(rs, arm, strat, rng)
        print(f"  {f}: raw own_late {sum(raw0) / max(len(raw0), 1):.2f} ({len(raw0)} rows), late "
              f"{sum(raw1) / max(len(raw1), 1):.2f} ({len(raw1)}); matched own_late {a0:.2f}, late {a1:.2f}, "
              f"late - own_late {d:+.2f} ({lo:+.2f} to {hi:+.2f})")
        for m in ms:
            sub = [r for r in rs if r["cell"][0] == m]
            if not sub:
                continue
            b0, b1, e, l2, h2 = boot_diff(sub, arm, strat, rng)
            print(f"    {m:5s} matched own_late {b0:.2f}, late {b1:.2f}, late - own_late {e:+.2f} ({l2:+.2f} to "
                  f"{h2:+.2f}); rows {sum(r['cond'] == 'own_late' for r in sub)}, {sum(r['cond'] == 'late' for r in sub)}")
        print()

    print("C  pairs: problems carrying both plants (record field, own reply starts wrong), by lpp(late) - lpp(own_late)")
    pairs = defaultdict(dict)
    for r in rows:
        if r["fmt"] == "ref" and r["cond"] in ("own_late", "late") and starts_wrong(r):
            pairs[(r["cell"][0], r["cell"][1], r["group"])][r["cond"]] = r
    full = [v for v in pairs.values() if len(v) == 2]
    for label, keep in (("within 1 nat", lambda d: abs(d) < 1), ("within 2 nats", lambda d: abs(d) < 2),
                        ("late more probable by 1 nat or more", lambda d: d >= 1)):
        p = [v for v in full if keep(v["late"]["lpp"] - v["own_late"]["lpp"])]
        if p:
            o, l_ = sum(v["own_late"]["y"] for v in p), sum(v["late"]["y"] for v in p)
            print(f"  {label}: own_late {o / len(p):.2f} ({o} of {len(p)}), late {l_ / len(p):.2f} ({l_} of {len(p)})")


if __name__ == "__main__":
    main(sys.argv[1:])
