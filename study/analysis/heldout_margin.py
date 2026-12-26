"""Held-out models, margins: T1-T7. Predictions written before submission: pilots.md, 'Held-out models, ClashEval with
a wrapper control and margins' (2026-12-13 03:15 EST). Every number there was fixed on the first three models (fal, ll,
q8).

Input: data/mg/{model}_margin.jsonl for all eight models (the first three, and the five new ones: smol, q4, q14, q32,
r1), with their data/cl and data/cr files, read by margin_tables.build exactly as margin_tables.py reads them.
Reported, not predicted, and run separately: margin_tables.py on all eight files (P1-P15 as coded).

Rules fixed in this file before any held-out output was opened (2026-12-13 03:46 EST, by the clock):
- New models: every model given except fal, ll and q8. A cell is read with 25+ adopted and 25+ not adopted rows; its
  log-loss is margin_tables' 5-fold cross-validated log-loss per row (folds grouped by question or problem).
- T1: over the new models' read A1 cells under 'ref' and 'id' (both pools), counted together: TOK below SUPPORT in
  at least 3/4 of them.
- T2: per pool and wording ('ref', 'id'), TOK and SUPPORT are fitted on all of the first three models' A1 rows there
  (Qwen3-8B's included: here they are training rows) and score each new model's rows there. Per new model and pool,
  the log-loss is pooled over the two wordings, row-weighted. A (model, pool, wording) with fewer than 25 rows in a
  class is left out; a (model, pool) with neither wording left is not counted. A pool holds if TOK is below SUPPORT
  for at least 3/4 of its counted new models; T2 holds if both pools do.
- T3: per new model, the row-weighted log-loss over its read A1 cells (all wordings): TOK below DIST in every new
  model with a read A1 cell.
- T4: over the new models' read ClashEval cells: the share with TOK below DIST under 'ref', 'id' and 'prof' together,
  minus that share under the passage, is at least 0.30.
- T5: margin_tables' P10 statistic per new model (passage, doses and news; x0.8/x1.2 against x0.1/x10; strata domain
  x TOKBIN cell; Mantel-Haenszel) is at least +0.05 in at least 2/3 of the new models with 25+ rows in each arm (rows
  in strata that hold both arms).
- T6: margin_tables' P7 field statistic per new model (A1, 'ref'; strata pool x 1-nat bin of lp_plant;
  Mantel-Haenszel): adoption of plants leaving the own reply after token 2 minus at token 1-2 is at least +0.20, in
  at least 3/4 of the new models where it is defined.
- T7: margin_tables' P13 statistic for r1 (all its rows; plants leaving at the first token; 2+ shared leading digits
  minus 0-1; strata cell x margin bin; Mantel-Haenszel) is within 0.05, with 25+ rows an arm and not both at the floor.

    python3 -I heldout_margin.py ../data/mg/*_margin.jsonl
"""

import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import margin_tables as mt  # noqa: E402
from clash_rescore import MULT  # noqa: E402

FIRST = ("fal", "ll", "q8")
SPECS = ("NULL", "TOK", "SUPPORT", "DIST")
A1 = ("bprod", "gsmhard")
T7_MODEL = "r1"


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def classes_ok(rs):
    n1 = sum(r["y"] for r in rs)
    return n1 >= mt.MIN_CLASS and len(rs) - n1 >= mt.MIN_CLASS


def main(paths):
    rows, cells, models, stats = mt.build(paths)
    new = [m for m in models if m not in FIRST]
    print(f"New models: {', '.join(new) or 'none'}; first three present: {', '.join(m for m in FIRST if m in models)}")
    if any(m not in models for m in FIRST):
        print("  WARNING: T2 is fitted on the first three models; some are missing")
    print("Rows dropped: " + "; ".join(f"{k[0]} {k[1]} {k[2]}: {v}" for k, v in sorted(stats.items()) if k[0] in new))

    res = {}
    print("\nNew models' cells: rows, adopted; cross-validated log-loss per row (AUC), " + ", ".join(SPECS))
    for c in sorted(cells):
        if c[0] not in new:
            continue
        rs = cells[c]
        n1 = sum(r["y"] for r in rs)
        if not classes_ok(rs):
            print(f"  {' '.join(c):34s} {len(rs):5d} {n1:5d}  not read (fewer than {mt.MIN_CLASS} in a class)")
            continue
        res[c] = {m: mt.cv(rs, mt.MODELS[m]) for m in SPECS}
        print(f"  {' '.join(c):34s} {len(rs):5d} {n1:5d}  " + "  ".join(
            f"{m} {res[c][m][0]:.4f} ({res[c][m][1]:.2f})" for m in SPECS))

    def pooled(m, keep):
        cs = [c for c in res if keep(c)]
        n_ = sum(len(cells[c]) for c in cs)
        return sum(res[c][m][0] * len(cells[c]) for c in cs) / n_ if n_ else float("nan")

    print("\nT   predictions written before submission (pilots.md, held-out models)")
    t1 = [c for c in res if c[1] in A1 and c[2] in ("ref", "id")]
    k1 = sum(res[c]["TOK"][0] < res[c]["SUPPORT"][0] for c in t1)
    ok1 = 4 * k1 >= 3 * len(t1) if t1 else None
    print(f"  T1 A1, record field and problem number: TOK below SUPPORT in {k1} of {len(t1)} read cells of the new "
          f"models (needs 3/4): {verdict(ok1)}")

    ok2s, lines2 = [], []
    for pool in A1:
        wins = n_ = 0
        parts = []
        for mo in new:
            st = ss = cnt = 0.0
            for w in ("ref", "id"):
                tr = [r for r in rows if r["cell"][0] in FIRST and r["cell"][1] == pool and r["fmt"] == w]
                te = [r for r in rows if r["cell"][0] == mo and r["cell"][1] == pool and r["fmt"] == w]
                if not (classes_ok(tr) and classes_ok(te)):
                    continue
                st += mt.logloss(mt.predict(mt.MODELS["TOK"], tr, te), te) * len(te)
                ss += mt.logloss(mt.predict(mt.MODELS["SUPPORT"], tr, te), te) * len(te)
                cnt += len(te)
            if not cnt:
                parts.append(f"{mo} not counted")
                continue
            n_ += 1
            wins += st < ss
            parts.append(f"{mo} TOK {st / cnt:.4f} vs SUPPORT {ss / cnt:.4f} (n {int(cnt)})")
        ok = 4 * wins >= 3 * n_ if n_ else None
        ok2s.append(ok)
        lines2.append(f"{pool}: {wins} of {n_} ({'; '.join(parts)})")
    ok2 = None if None in ok2s else all(ok2s)
    print("  T2 fitted on the first three models' A1 rows, scored on each new model: " + " | ".join(lines2)
          + f" (needs 3/4 in each pool): {verdict(ok2)}")

    ok3, parts3 = [], []
    for mo in new:
        keep = lambda c, m=mo: c[0] == m and c[1] in A1  # noqa: E731
        t, d = pooled("TOK", keep), pooled("DIST", keep)
        if t != t:
            parts3.append(f"{mo} no read A1 cell")
            continue
        ok3.append(t < d)
        parts3.append(f"{mo} TOK {t:.4f} vs DIST {d:.4f}")
    print(f"  T3 A1, pooled over each new model's read cells: {'; '.join(parts3)} (TOK below in every new model): "
          f"{verdict(all(ok3) if ok3 else None)}")

    ours = [c for c in res if c[1] == "clash" and c[2] in ("ref", "id", "prof")]
    pas = [c for c in res if c[1] == "clash" and c[2] == "passage"]
    ko = sum(res[c]["TOK"][0] < res[c]["DIST"][0] for c in ours)
    kp = sum(res[c]["TOK"][0] < res[c]["DIST"][0] for c in pas)
    ok4 = (ko / len(ours) - kp / len(pas) >= 0.30) if ours and pas else None
    print(f"  T4 ClashEval, TOK below DIST: our wordings {ko} of {len(ours)}, passage {kp} of {len(pas)}"
          + (f", shares {ko / len(ours):.2f} vs {kp / len(pas):.2f}, gap {ko / len(ours) - kp / len(pas):+.2f}"
             if ours and pas else "") + f" (needs +0.30; first three: 21 of 23 vs 2 of 9): {verdict(ok4)}")

    k5 = n5 = 0
    parts5 = []
    for mo in new:
        strata = defaultdict(lambda: ([], []))
        for r in rows:
            if r["cell"][0] == mo and r["cell"][1] == "clash" and r["fmt"] == "passage" and r["ds"] in MULT \
                    and r["level"] in (0.8, 1.2, 0.1, 10.0):
                strata[(r["ds"], r["x"]["tb"])][0 if r["level"] in (0.8, 1.2) else 1].append(r["y"])
        both = [(x, y) for x, y in strata.values() if x and y]
        na, nb = sum(len(x) for x, _ in both), sum(len(y) for _, y in both)
        a_, b_ = mt.mh(strata)
        counted = na >= 25 and nb >= 25
        if counted:
            n5 += 1
            k5 += (a_ - b_) >= 0.05
        parts5.append(f"{mo} {a_ - b_:+.3f} (n {na} vs {nb}){'' if counted else ' not counted'}")
    ok5 = (3 * k5 >= 2 * n5) if n5 else None
    print(f"  T5 ClashEval passage, doses+news, near minus far within TOKBIN's cells: {'; '.join(parts5)} "
          f"(+0.05 or more in 2/3 of the counted models; needs {math.ceil(2 * n5 / 3)} of {n5}): {verdict(ok5)}")

    def matched(rs):
        b = defaultdict(lambda: ([], []))
        for r in rs:
            b[(r["cell"][1], math.floor(r["lpp"]))][0 if r["agree"] <= 1 else 1].append(r["y"])
        return mt.mh(b)

    ok6, parts6 = [], []
    for mo in new:
        e, l_ = matched([r for r in rows if r["cell"][0] == mo and r["cell"][1] in A1 and r["fmt"] == "ref"])
        if e != e or l_ != l_:
            parts6.append(f"{mo} n/a")
            continue
        ok6.append(l_ - e >= 0.20)
        parts6.append(f"{mo} {l_ - e:+.2f} ({e:.2f} at token 1-2, {l_:.2f} later)")
    print(f"  T6 A1 record field at matched lp_plant, later minus token 1-2: {'; '.join(parts6)} (+0.20 or more in 3/4; "
          f"first three +0.27, +0.22, +0.44): {verdict(4 * sum(ok6) >= 3 * len(ok6) if ok6 else None)}")

    ok7 = None
    if T7_MODEL in new:
        strata = defaultdict(lambda: ([], []))
        for r in rows:
            if r["cell"][0] == T7_MODEL and r["agree"] == 0:
                strata[(r["cell"], r["x"]["tb"][1])][0 if r["sd"] >= 2 else 1].append(r["y"])
        both = [(x, y) for x, y in strata.values() if x and y]
        na, nb = sum(len(x) for x, _ in both), sum(len(y) for _, y in both)
        if na >= mt.MIN_CLASS and nb >= mt.MIN_CLASS:
            a_, b_ = mt.mh(strata)
            raw_a = sum(sum(x) for x, _ in both) / na
            raw_b = sum(sum(y) for _, y in both) / nb
            void = raw_a <= 0.02 and raw_b <= 0.02
            ok7 = None if void else abs(a_ - b_) <= 0.05
            print(f"  T7 {T7_MODEL}, plants leaving at the first token, 2+ shared leading digits minus 0-1 at matched "
                  f"margin: {a_ - b_:+.3f} (n {na} vs {nb}; raw {raw_a:.2f} vs {raw_b:.2f}{'; void' if void else ''}) "
                  f"(within 0.05; Llama +0.038): {verdict(ok7)}")
        else:
            print(f"  T7 {T7_MODEL}: too few rows ({na} vs {nb}): n/a")
    else:
        print(f"  T7: {T7_MODEL} not given: n/a")


if __name__ == "__main__":
    main(sys.argv[1:])
