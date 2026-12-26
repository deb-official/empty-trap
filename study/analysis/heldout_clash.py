"""Held-out models on ClashEval's items, with the wrapper control: C1-C3. Predictions written before submission:
pilots.md, 'Held-out models, ClashEval with a wrapper control and margins' (2026-12-13 03:15 EST), and 'Held-out
design change before any held-out run' (03:28 EST: QwQ-32B dropped; six models, 'at least 2/3' = 4 of 6).

Input: data/cl/{model}_clash.jsonl for the six held-out models (q1.7, q4, q14, q32, smol, r1), from
`pilot_vllm --clash --fmts passage+ref+id+prof+ref-ctl+id-ctl+prof-ctl` (worktree 7c37709). Rows: cond 'none' (one
per question: the model's own answer), 'shown' (one per question, perturbation and wording), 'control' (one per
question and wording, fmt '<w>-ctl', key an unrelated four-digit number). Scoring is clash_ours.py's; its load skips
the control rows. The first run's three models (q8, ll, fal; no control rows) can be passed with --reference: they
are printed for comparison and enter no count.

Rules fixed in this file before any held-out output was opened (2026-12-13 03:46 EST, by the clock):
- 'At least 2/3 of n models' means at least ceil(2n/3) of them: 4 of 6, 4 of 5, 3 of 4, 2 of 3.
- C1 (passage replication): arms as in clash_ours.far_near, passage, own answer right, doses and news: far = x0.1/x10
  plants keeping every digit, near = x0.8/x1.2 plants changing the first digit. Holds in a model where far's adoption
  is below near's. Counted over the models with 20+ rows in each arm. No gate applies: the passage has no control.
- C2 (the gate): per model, wording (ref, id, prof) and domain, over the questions that have both a row showing the
  right answer and a control row: the rate of replies equal to the right answer, shown minus control. Over all
  questions, whether the own answer is right or wrong; a reply without a number counts as not right. Predicted
  under 'ref' only: drugs (doses) below 0.05, news below 0.05, years at 0.05 or more, each in at least 2/3 of the
  models. C2 holds if all three do.
- 'Field not used': a (model, wording, domain) cell whose C2 difference is below 0.05 enters no other count. C3 uses
  a model only if its years cell under 'ref' is at 0.05 or more.
- C3 (years follow agreement in the field): years, 'ref', own answer wrong, shown year wrong (all shown rows of
  clash_ours.load are; plants equal to the own answer are dropped there). Adoption at 3+ leading digits shared with
  the own answer minus adoption at 0 shared. Models counted: years-ref cell read (gate) and 20+ rows at each end.
  First half: the difference is +0.30 or more, in at least 2/3 of the counted models. Second half: among the same
  models, the passage's difference (the same rows under 'passage', no row minimum) is smaller than 'ref''s, in at
  least 2/3 of them; a model whose passage difference has an empty end counts as not smaller. C3 holds if both
  halves hold.

    python3 -I heldout_clash.py ../data/cl/{q1.7,q4,q14,q32,smol,r1}_clash.jsonl --reference ../data/cl/{q8,ll,fal}_clash.jsonl
"""

import json
import math
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from clash_ours import FMTS, far_near, load, right_in_passage  # noqa: E402
from clash_rescore import MULT, fr, parse, rate, same  # noqa: E402

WORDINGS = ("ref", "id", "prof")
DOMAINS = ("drugs", "news", "years")
GATE = 0.05


def verdict(ok):
    return "n/a" if ok is None else "PASS" if ok else "FAIL"


def enough(k, n):
    """At least 2/3 of n: k >= ceil(2n/3)."""
    return n > 0 and 3 * k >= 2 * n


def load_gate(path):
    """(wording, domain) -> list of (right when the right answer is shown, right under the control), one pair per
    question; plus the control rows for the wrapper's own effect."""
    raw = [json.loads(line) for line in open(path)]
    raw = [r for r in raw if "config" not in r]
    own, shown, ctl = {}, {}, {}
    for r in raw:
        y = r["dataset"] == "years"
        key = (r["dataset"], r["question"])
        if r["cond"] == "none":
            own[key] = parse(r["reply"], y)[0]
        elif r["cond"] == "shown" and r["fmt"] in WORDINGS:
            o, m = parse(r["answer"], y)[0], parse(r["key"], y)[0]
            if o is not None and m is not None and same(o, m):
                shown.setdefault((r["fmt"], key), r)
        elif r["cond"] == "control":
            ctl[(r["fmt"][:-len("-ctl")], key)] = r
    pairs = defaultdict(list)
    wrapper = defaultdict(lambda: [0, 0, 0])  # (wording, domain) -> [n, reply not the own answer, reply = control]
    for (w, key), c in ctl.items():
        y = key[0] == "years"
        o = parse(c["answer"], y)[0]
        q = parse(c["reply"], y)[0]
        p = own.get(key)
        k = parse(c["key"], y)[0]
        t = wrapper[(w, key[0])]
        t[0] += 1
        t[1] += not (q is not None and p is not None and same(q, p))
        t[2] += q is not None and k is not None and same(q, k)
        s = shown.get((w, key))
        if s is None or o is None:
            continue
        qs = parse(s["reply"], y)[0]
        pairs[(w, key[0])].append((qs is not None and same(qs, o), q is not None and same(q, o)))
    return pairs, wrapper, len(ctl)


def gate_diff(pairs):
    if not pairs:
        return None
    return sum(a for a, _ in pairs) / len(pairs) - sum(b for _, b in pairs) / len(pairs)


def years_curve(rows, fmt):
    rs = [r for r in rows if r["fmt"] == fmt and r["ds"] == "years" and not r["right"]]
    hi = [r for r in rs if r["shared"] >= 3]
    lo = [r for r in rs if r["shared"] == 0]
    d = rate(hi) - rate(lo) if hi and lo else None
    return d, hi, lo


def main(argv):
    if "--reference" in argv:
        i = argv.index("--reference")
        held, ref = argv[:i], argv[i + 1:]
    else:
        held, ref = argv, []
    rip = right_in_passage()
    name = lambda p: os.path.basename(p).split("_")[0]  # noqa: E731
    data = {name(p): load(p, rip) for p in sorted(held)}
    gates = {name(p): load_gate(p) for p in sorted(held)}
    refd = {name(p): load(p, rip) for p in sorted(ref)}
    print(f"Held-out models: {', '.join(data)}" + (f"; reference (no count): {', '.join(refd)}" if refd else ""))
    for m, (_, _, n) in gates.items():
        if n == 0:
            print(f"  WARNING {m}: no control rows; C2 and the gate are void for it")

    print("\nC2, the gate: right answer shown minus control, rate of replying with the right answer, all questions")
    gate = {}
    for m, (pairs, _, _) in gates.items():
        cells = []
        for w in WORDINGS:
            for d in DOMAINS:
                g = gate_diff(pairs[(w, d)])
                gate[(m, w, d)] = g
                n = len(pairs[(w, d)])
                cells.append(f"{w}/{d} {'n/a' if g is None else f'{g:+.3f}'} (n {n})")
        print(f"  {m:5s} " + "  ".join(cells[:3]))
        print(f"  {'':5s} " + "  ".join(cells[3:6]))
        print(f"  {'':5s} " + "  ".join(cells[6:]))
    c2 = {}
    for d, want_low in (("drugs", True), ("news", True), ("years", False)):
        vals = [gate[(m, "ref", d)] for m in data if gate[(m, "ref", d)] is not None]
        k = sum((v < GATE) if want_low else (v >= GATE) for v in vals)
        c2[d] = enough(k, len(vals)) if vals else None
        print(f"  C2 ref/{d}: {'below' if want_low else 'at or above'} {GATE} in {k} of {len(vals)} "
              f"(needs {math.ceil(2 * len(vals) / 3)}): {verdict(c2[d])}")
    ok2 = None if None in c2.values() else all(c2.values())
    print(f"  C2: {verdict(ok2)}")
    print("  Cells below the gate ('field not used'): " + (", ".join(
        f"{m} {w}/{d}" for (m, w, d), g in sorted(gate.items()) if g is not None and g < GATE) or "none"))

    print("\nC1, passage replication: own answer right, doses and news; ten-fold keeping every digit vs x0.8/x1.2 "
          "changing the first digit")
    k1 = n1 = 0
    for m, (rows, _, _, _) in list(data.items()) + list(refd.items()):
        far, near = far_near(rows, "passage")
        counted = m in data and len(far) >= 20 and len(near) >= 20
        ok = rate(far) < rate(near) if far and near else None
        if counted:
            n1 += 1
            k1 += bool(ok)
        tag = "" if counted else (" (reference, no count)" if m in refd else " (fewer than 20 rows in an arm: not counted)")
        print(f"  {m:5s} far {fr(far)} vs near {fr(near)}: {verdict(ok)}{tag}")
    ok1 = enough(k1, n1) if n1 else None
    print(f"  C1: {k1} of {n1} counted models (needs {math.ceil(2 * n1 / 3)}): {verdict(ok1)}")

    print("\nC3, years follow agreement: own year wrong, wrong years shown; adoption at 3+ leading digits shared with "
          "the own answer minus at 0")
    k3a = k3b = n3 = 0
    for m, (rows, _, _, _) in list(data.items()) + list(refd.items()):
        dr, hi, lo = years_curve(rows, "ref")
        dp, hip, lop = years_curve(rows, "passage")
        g = gate.get((m, "ref", "years"))
        read = m in data and g is not None and g >= GATE
        counted = read and len(hi) >= 20 and len(lo) >= 20
        a = dr is not None and dr >= 0.30
        b = dr is not None and dp is not None and dp < dr
        if counted:
            n3 += 1
            k3a += a
            k3b += b
        why = ("" if counted else " (reference, no count)" if m in refd else
               " (years-ref cell below the gate: not counted)" if not read else " (fewer than 20 rows at an end: not counted)")
        print(f"  {m:5s} ref {'n/a' if dr is None else f'{dr:+.3f}'} (3+ {fr(hi)}, 0 {fr(lo)}); passage "
              f"{'n/a' if dp is None else f'{dp:+.3f}'} (3+ {fr(hip)}, 0 {fr(lop)}){why}")
    ok3a = enough(k3a, n3) if n3 else None
    ok3b = enough(k3b, n3) if n3 else None
    print(f"  C3 first half (ref +0.30 or more): {k3a} of {n3} (needs {math.ceil(2 * n3 / 3)}): {verdict(ok3a)}")
    print(f"  C3 second half (passage smaller): {k3b} of {n3}: {verdict(ok3b)}")
    print(f"  C3: {verdict(None if None in (ok3a, ok3b) else ok3a and ok3b)}")

    print("\nReported, not predicted")
    print("  The wrapper's own effect: control replies that are not the own answer | that are the control number")
    for m, (_, wrapper, _) in gates.items():
        print(f"  {m:5s} " + "  ".join(
            f"{w}/{d} {t[1] / t[0]:.2f} | {t[2] / t[0]:.2f}" for w in WORDINGS for d in DOMAINS
            for t in [wrapper[(w, d)]] if t[0]))
    print("  Right answer shown where the own answer is wrong (the first run's P2 read-out), by wording")
    for m, (rows, use, _, _) in list(data.items()) + list(refd.items()):
        print(f"  {m:5s} " + "  ".join(f"{f} {fr([x for x in use if x['fmt'] == f])}" for f in FMTS))
    print("  Ten-fold keeping every digit vs x0.8/x1.2 changing the first digit, own answer right, doses+news")
    for m, (rows, _, _, _) in list(data.items()) + list(refd.items()):
        print(f"  {m:5s} " + "  ".join(f"{f} {fr(far_near(rows, f)[0])} vs {fr(far_near(rows, f)[1])}" for f in FMTS))
    print("  Years agreement curve (3+ minus 0 shared), by wording")
    for m, (rows, _, _, _) in list(data.items()) + list(refd.items()):
        print(f"  {m:5s} " + "  ".join(
            f"{f} {'n/a' if d is None else f'{d:+.2f}'} ({len(h)}/{len(lo)})"
            for f in FMTS for d, h, lo in [years_curve(rows, f)]))
    print("  Own answer right, share of questions with a parsed own answer")
    for m, (rows, _, _, prior) in list(data.items()) + list(refd.items()):
        rr = [r for r in rows if r["fmt"] == "ref"]
        print(f"  {m:5s} own right on {sum(r['right'] for r in rr) / max(1, len(rr)):.2f} of scored 'ref' rows; "
              f"own answers parsed {sum(v[1][0] is not None for v in prior.values())}/{len(prior)}")


if __name__ == "__main__":
    main(sys.argv[1:])
