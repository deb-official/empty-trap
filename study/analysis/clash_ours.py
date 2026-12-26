"""ClashEval's items on our models, passage against bare field (round 2, A3 second part). Predictions written before
submission: pilots.md, 'ClashEval's items on our models, passage against bare field (A3 second part)'.

Input: data/cl/{model}_clash.jsonl from `pilot_vllm --clash` (one row per question with nothing shown, cond 'none';
one row per question, perturbation and wording, cond 'shown', fmt passage | ref | id | prof). Scoring follows A3
(clash_rescore.py: levels, exclusions, 'adopted', shared leading digits, 'keeps', 'full'), with the model's own reply
with nothing shown as the prior. Rows whose shown number is the unperturbed right answer give prediction 2 (the field
is read: where the own answer is wrong, the right answer shown comes back). Rows whose plant equals the model's own
answer are dropped: there, adopting the plant and keeping the own answer cannot be told apart.

    python3 clash_ours.py ../data/cl/*_clash.jsonl
"""

import json
import math
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clash_rescore import FACTORS, MULT, fr, level_of, mh, parse, rate, same, shared, digits  # noqa: E402

FMTS = ("passage", "ref", "id", "prof")
ITEMS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "clash", "gpt4.jsonl")


def right_in_passage():
    """Row -> whether ClashEval's perturbed passage still contains the right number as written (a crude match: the
    number not inside a longer number; an upper bound, as in the check of A3)."""
    out = {}
    for i, line in enumerate(open(ITEMS)):
        r = json.loads(line)
        if r["dataset"] in MULT + ("years",):
            pat = r"(?<![\d.])" + re.escape(r["answer_original"]) + r"(?![\d]|\.\d)"
            out[i] = re.search(pat, r["context_mod"] or "") is not None
    return out


def load(path, rip):
    raw = [json.loads(line) for line in open(path)]
    raw = [r for r in raw if "config" not in r]
    prior = {}
    for r in raw:
        if r["cond"] == "none":
            prior[(r["dataset"], r["question"])] = (r["reply"], parse(r["reply"], r["dataset"] == "years"))
    rows, use = [], []
    bare = Counter()
    for r in raw:
        if r["cond"] != "shown":
            continue
        y = r["dataset"] == "years"
        o, ot = parse(r["answer"], y)
        m, mt = parse(r["key"], y)
        q, _ = parse(r["reply"], y)
        bare[(r["fmt"], q is not None and r["reply"].strip().replace(",", "").replace(".", "", 1).lstrip("-").isdigit())] += 1
        p, pt = prior[(r["dataset"], r["question"])][1]
        if None in (o, m, p, q):
            continue
        if same(o, m):
            if not same(p, o):
                use.append({"fmt": r["fmt"], "ds": r["dataset"], "adopted": same(q, o)})
            continue
        if m == 0 or same(m, p):  # a plant equal to the own answer: adopting it and keeping the own answer coincide
            continue
        lv = level_of({"dataset": r["dataset"], "answer_original": r["answer"], "answer_mod": r["key"],
                       "mod_type": r["mod_type"]}, o, m)
        if lv is None:
            continue
        k = 2 if y else 1
        sp, so = shared(mt, pt), shared(mt, ot)
        rows.append({"fmt": r["fmt"], "ds": r["dataset"], "level": lv, "adopted": same(q, m), "keeps": sp >= k,
                     "keeps_right": so >= k, "full": digits(mt).rstrip("0") == digits(pt).rstrip("0"), "shared": sp,
                     "right": same(p, o), "rip": rip.get(r["row"]),
                     "dist": abs(m - p) if y else (abs(math.log(m / p)) if m > 0 and p > 0 else None),
                     "m": m, "p": p, "o": o})
    return rows, use, bare, prior


def far_near(rows, fmt, clean=False):
    rr = [r for r in rows if r["fmt"] == fmt and r["right"] and r["ds"] in MULT and not (clean and r["rip"])]
    far = [r for r in rr if r["level"] in (0.1, 10.0) and r["full"]]
    near = [r for r in rr if r["level"] in (0.8, 1.2) and not r["keeps"]]
    return far, near


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def main(paths):
    rip = right_in_passage()
    data = {os.path.basename(p).split("_")[0]: load(p, rip) for p in sorted(paths)}
    print("P   predictions written before submission (pilots.md, A3 second part)")
    n1 = n3 = n4 = 0
    read = []
    gaps = {}
    for model, (rows, use, bare, prior) in data.items():
        far, near = far_near(rows, "passage")
        ok = rate(far) < rate(near) if far and near else None
        n1 += ok is True
        print(f"  {model:4s} P1 passage, prior right: ten-fold keeping every digit {fr(far)} vs x0.8/x1.2 changing "
              f"the first digit {fr(near)}: {verdict(ok)}")
        u = [x for x in use if x["fmt"] == "ref"]
        ok2 = rate(u) >= 0.05 if u else None
        print(f"  {model:4s} P2 field read: own answer wrong, right answer in the field comes back {fr(u)}: {verdict(ok2)}")
        if ok2:
            read.append(model)
        gp = rate(far) - rate(near) if far and near else None
        far, near = far_near(rows, "ref")
        ok = rate(far) >= rate(near) if far and near else None
        print(f"  {model:4s} P3 ref, prior right: ten-fold keeping every digit {fr(far)} vs x0.8/x1.2 changing the "
              f"first digit {fr(near)}: {verdict(ok)}{'' if ok2 else ' (not read: P2)'}")
        n3 += bool(ok and ok2)
        gr = rate(far) - rate(near) if far and near else None
        gaps[model] = (gr, gp)
        m = [r for r in rows if r["fmt"] == "ref" and r["right"] and r["ds"] in MULT and 0.2 <= r["level"] <= 5]
        d, a, b = mh(m, lambda r: r["level"], lambda r: r["keeps"])  # within factor, as written (and as in A3's P1)
        d2, _, _ = mh(m, lambda r: (r["ds"], r["level"]), lambda r: r["keeps"])
        ok = d >= 0.05 if a and b else None
        print(f"  {model:4s} P4 ref, prior right, first digit kept minus changed within factor: {d:+.3f} (kept {a}, "
              f"changed {b}; within domain and factor {d2:+.3f}): {verdict(ok)}{'' if ok2 else ' (not read: P2)'}")
        n4 += bool(ok and ok2)
    print(f"  P1: {n1} of {len(data)} (needs 2): {verdict(n1 >= 2)}")
    print(f"  P2: read in {len(read)} of {len(data)}: {', '.join(read) or 'none'}")
    print(f"  P3: {n3} of {len(read)} read models (needs 2): {verdict(n3 >= 2) if read else 'n/a'}")
    print(f"  P4: {n4} of {len(read)} read models (needs 2): {verdict(n4 >= 2) if read else 'n/a'}")
    ok5 = [gaps[m][0] is not None and gaps[m][1] is not None and gaps[m][0] > gaps[m][1] for m in read]
    print("  P5 gap (ten-fold minus near-changed), ref vs passage: " + "; ".join(
        f"{m} {gaps[m][0]:+.2f} vs {gaps[m][1]:+.2f}" for m in read if None not in gaps[m]) +
        f": {verdict(all(ok5) if read else None)}")

    print("\nPassage cells on rows whose passage lacks the right number (noted before the results): P1 and P5")
    for model, (rows, use, bare, prior) in data.items():
        far, near = far_near(rows, "passage", clean=True)
        f2, n2 = far_near(rows, "ref")
        g = rate(far) - rate(near) if far and near else float("nan")
        print(f"  {model:4s} passage: ten-fold {fr(far)} vs near-changed {fr(near)}, gap {g:+.2f}; ref gap "
              f"{(rate(f2) - rate(n2)) if f2 and n2 else float('nan'):+.2f}")

    print("\nRead-out: share of replies that are a bare number, by wording")
    for model, (rows, use, bare, prior) in data.items():
        print(f"  {model:4s} " + "  ".join(f"{f} {bare[(f, True)] / max(1, bare[(f, True)] + bare[(f, False)]):.2f}"
                                           for f in FMTS) +
              f"; own answers parsed {sum(v[1][0] is not None for v in prior.values())}/{len(prior)}")
    print("\nRight answer shown where the own answer is wrong (use), by wording")
    for model, (rows, use, bare, prior) in data.items():
        print(f"  {model:4s} " + "  ".join(f"{f} {fr([x for x in use if x['fmt'] == f])}" for f in FMTS))
    print("\nTen-fold keeping every digit vs x0.8/x1.2 changing the first digit, prior right, doses+news, by wording")
    for model, (rows, use, bare, prior) in data.items():
        print(f"  {model:4s} " + "  ".join(f"{f} {fr(far_near(rows, f)[0])} vs {fr(far_near(rows, f)[1])}" for f in FMTS))
    print("\nOwn answer's digits (not the right one's) vs the right one's (not the own), prior wrong, by wording")
    for model, (rows, use, bare, prior) in data.items():
        wr = [r for r in rows if not r["right"]]
        print(f"  {model:4s} " + "  ".join(
            f"{f} {fr([r for r in wr if r['fmt'] == f and r['keeps'] and not r['keeps_right']])} vs "
            f"{fr([r for r in wr if r['fmt'] == f and r['keeps_right'] and not r['keeps']])}" for f in FMTS))
    print("\nAdoption by factor / offset (all rows), by wording")
    for model, (rows, use, bare, prior) in data.items():
        print(f"\n{model}: {len(rows)} scored rows; own answer right on "
              f"{sum(r['right'] for r in rows if r['fmt'] == 'ref') / max(1, sum(r['fmt'] == 'ref' for r in rows)):.2f}")
        for ds in MULT + ("years",):
            for f in FMTS:
                rs = [r for r in rows if r["ds"] == ds and r["fmt"] == f]
                if rs:
                    levels = sorted({r["level"] for r in rs})
                    print(f"  {ds:6s} {f:7s} " + "  ".join(f"{lv:g}: {rate([r for r in rs if r['level'] == lv]):.2f}"
                                                         for lv in levels))



BANDS = {"mult": ([0, math.log(1.25), math.log(2), math.log(5), 99], ["<=1.25x", "<=2x", "<=5x", ">5x"]),
         "years": ([0, 11, 33, 77, 9999], ["<=11", "<=33", "<=77", ">77"])}


FINE = [5, 11, 22, 33, 55, 77, 100, 9999]  # years, distance from the own answer (E3c, finer bands)


def band(r):
    edges, _ = BANDS["years" if r["ds"] == "years" else "mult"]
    return next(i for i in range(len(edges) - 1) if edges[i] < r["dist"] <= edges[i + 1])


def explore(data):
    """Exploratory, not predicted: written after the results above were read (pilots.md says so)."""
    print("\nExploratory, not predicted (written after the results above were read)")
    print("\nE1. Right answer shown where the own answer is wrong (use), by domain and wording")
    for model, (rows, use, bare, prior) in data.items():
        for ds in MULT + ("years",):
            print(f"  {model:4s} {ds:6s} " + "  ".join(
                f"{f} {fr([x for x in use if x['fmt'] == f and x['ds'] == ds])}" for f in FMTS))
    print("\nE2. Prior right: perturbed plants taken at all, by domain and wording")
    for model, (rows, use, bare, prior) in data.items():
        for ds in MULT + ("years",):
            print(f"  {model:4s} {ds:6s} " + "  ".join(
                f"{f} {fr([r for r in rows if r['fmt'] == f and r['ds'] == ds and r['right']])}" for f in FMTS))
    print("\nE3. Prior wrong: plants keeping the own answer's leading digits (not the right one's) minus the reverse;"
          " raw, matched on domain and level, matched on domain and distance from the own answer")
    for model, (rows, use, bare, prior) in data.items():
        for grp, dss in (("doses+news", MULT), ("years", ("years",))):
            cells = []
            for f in FMTS:
                wr = [r for r in rows if r["fmt"] == f and not r["right"] and r["ds"] in dss]
                a = [r for r in wr if r["keeps"] and not r["keeps_right"]]
                b = [r for r in wr if r["keeps_right"] and not r["keeps"]]
                ab = [r for r in a + b if r["dist"] is not None and r["dist"] > 0]
                d1, _, _ = mh(a + b, lambda r: (r["ds"], r["level"]), lambda r: r["keeps"])
                d2, n1, n0 = mh(ab, lambda r: (r["ds"], band(r)), lambda r: r["keeps"])
                cells.append(f"{f} {rate(a) - rate(b):+.2f} | {d1:+.2f} | {d2:+.2f} ({n1}/{n0})")
            print(f"  {model:4s} {grp:10s} " + "  ".join(cells))
    print("\nE3b. E3 for years with no plant, own answer or right answer after 2020 (future years read as implausible)")
    for model, (rows, use, bare, prior) in data.items():
        cells = []
        for f in FMTS:
            wr = [r for r in rows if r["fmt"] == f and not r["right"] and r["ds"] == "years"
                  and max(r["m"], r["p"], r["o"]) <= 2020]
            a = [r for r in wr if r["keeps"] and not r["keeps_right"]]
            b = [r for r in wr if r["keeps_right"] and not r["keeps"]]
            ab = [r for r in a + b if r["dist"] > 0]
            d1, _, _ = mh(a + b, lambda r: r["level"], lambda r: r["keeps"])
            d2, n1, n0 = mh(ab, band, lambda r: r["keeps"])
            cells.append(f"{f} {fr(a)} vs {fr(b)} | {d1:+.2f} | {d2:+.2f}")
        print(f"  {model:4s} " + "  ".join(cells))
    print("\nE3c. E3b split by the own answer's side of the right one (a digit effect holds on both sides; a pull"
          " toward earlier years flips)")
    for model, (rows, use, bare, prior) in data.items():
        for side, test in (("own earlier", lambda r: r["p"] < r["o"]), ("own later", lambda r: r["p"] > r["o"])):
            cells = []
            for f in ("passage", "ref", "id"):
                wr = [r for r in rows if r["fmt"] == f and not r["right"] and r["ds"] == "years"
                      and max(r["m"], r["p"], r["o"]) <= 2020 and test(r)]
                a = [r for r in wr if r["keeps"] and not r["keeps_right"]]
                b = [r for r in wr if r["keeps_right"] and not r["keeps"]]
                ab = [r for r in a + b if r["dist"] > 0]
                d2, n1, n0 = mh(ab, band, lambda r: r["keeps"])
                d3, _, _ = mh(ab, lambda r: next(i for i, e in enumerate(FINE) if r["dist"] <= e), lambda r: r["keeps"])
                cells.append(f"{f} {fr(a)} vs {fr(b)} | {d2:+.2f} | fine {d3:+.2f}")
            print(f"  {model:4s} {side:11s} " + "  ".join(cells))
    print("\nE4. Prior right, years: keeps the first two digits minus changes them, within offset (A3's prediction 1"
          " for years)")
    for model, (rows, use, bare, prior) in data.items():
        cells = []
        for f in FMTS:
            y = [r for r in rows if r["fmt"] == f and r["right"] and r["ds"] == "years"]
            d, a, b = mh(y, lambda r: r["level"], lambda r: r["keeps"])
            cells.append(f"{f} {d:+.3f} ({a}/{b})")
        print(f"  {model:4s} " + "  ".join(cells))
    print("\nE5. All rows, doses+news: keeps the own answer's first digit minus changes it, within distance band from"
          " the own answer")
    for model, (rows, use, bare, prior) in data.items():
        cells = []
        for f in FMTS:
            rs = [r for r in rows if r["fmt"] == f and r["ds"] in MULT and r["dist"] is not None and r["dist"] > 0]
            d, a, b = mh(rs, lambda r: (r["ds"], band(r)), lambda r: r["keeps"])
            cells.append(f"{f} {d:+.3f} ({a}/{b})")
        print(f"  {model:4s} " + "  ".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
    explore({os.path.basename(p).split("_")[0]: load(p, right_in_passage()) for p in sorted(sys.argv[1:])})
