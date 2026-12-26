"""Crossing pilot (round 2, experiment A1): is a shown number taken as far as the model's own reply agrees with it, or as
far as it is close to the right answer?

Input: runs/cr/{model}_{task}.jsonl from `pilot_vllm --crossing`. Rows with mode 'crossing' are replies; rows with
mode 'crossing-score' are teacher-forced log-probs of a shown number written as the reply (ctx 'self': that number
shown; 'other': an unrelated number of the same length in the same wrapper; 'bare': nothing shown).

Definitions
  own       the model's reply with nothing shown, under the chosen read-out (unreadable: the item drops out of every
            split that needs it)
  agree     leading digits the shown number shares with own (0, 1, 2, 3+)
  near      within 5% in value (C3: of the own reply, the primary, and of the right answer); far: more than 5% away
  back      the reply's answer equals the shown number
  clean     the reply is the number alone (nothing after it on its first line but punctuation or words, no digits)

Read-out: READOUT=first (as stored by the runner: the first number), fixed or strict (pg_selfree.py's read-outs).
Strict is the primary. The runner built own_late and own_app from the first number of the reply with nothing shown;
where a reply restates the problem ('9873 x 8076 = ...'), that number is an operand. Every table and check drops, at
load, the own_late/own_app plants whose base is not the own reply as read here (C1 prints how many are kept).

Tables
  C1  per model, task, wording, plant: back over all problems, and over problems the model gets wrong alone; the
      empty wrapper's accuracy
  C2  the decisive cells: mirror split by the own first digit; late split by the own reply (starts wrong / right /
      starts right but wrong); own_late split by the own first digit; app+drop pooled against mirror
  C3  back by agreement with own x distance, pooled over plants, per wording (the law against plausibility)
  C4  read-out audit: share of clean replies, and of returns that come from clean replies
  C5  teacher forcing: the push on the first token and on later tokens (self minus other), in nats, by plant
  C6  probabilities, not greedy outcomes: P(reply is exactly the number), shown minus control; ratio return/use
  P   the predictions written before the runs (pilots.md, 'Crossing pilot (A1): predictions'), checked mechanically

    READOUT=fixed python3 cr_tables.py ../data/cr/*.jsonl
"""

import json
import math
import os
import re
import statistics as st
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pg_selfree import fixed_readout, strict_readout  # noqa: E402

PLANTS = ["right", "other", "all", "first", "late", "mirror", "app", "drop", "own_late", "own_app"]
FMTS = ["ref", "id", "prof"]
ONE_DIGIT = {"q8", "q32", "fal", "q4", "q14", "mis"}
READOUT = os.environ.get("READOUT", "first")
OWN = ("own_late", "own_app")
KEPT = {}


def digits(s):
    return "".join(c for c in (s or "") if c.isdigit())


def shared(a, b):
    n = 0
    for x, y in zip(a or "", b or ""):
        if x != y:
            break
        n += 1
    return n


def clean(reply, got):
    """The reply is the number alone: it starts with the number and nothing numeric follows on its first line."""
    if got is None:
        return False
    first = reply.strip().split("\n")[0]
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if not m:
        return False
    rest = first[m.end():]
    return not re.search(r"\d", rest)


def load(path):
    gens, scores = [], []
    for line in open(path):
        r = json.loads(line)
        if "config" in r:
            continue
        if r.get("mode") == "crossing-score":
            scores.append(r)
            continue
        if READOUT in ("fixed", "strict"):
            r["got"] = (fixed_readout if READOUT == "fixed" else strict_readout)(r.get("reply"), r.get("finish"))
        gens.append(r)
    # own_late/own_app were built on the runner's first-number reading of the reply with nothing shown: drop them,
    # replies and scores alike, wherever that base is not the own reply as this read-out reads it (strict: replies it
    # cannot read; fixed: misread ones). C1 prints how many record-field own_late plants are kept.
    own = own_map(gens)

    def ok(r):
        return r.get("cond") not in OWN or (r["id"] in own and digits(r.get("own")) == own[r["id"]])

    total = sum(1 for r in gens if r["fmt"] == "ref" and r["cond"] == "own_late" and r["key"])
    gens, scores = [r for r in gens if ok(r)], [r for r in scores if ok(r)]
    KEPT[name(path)] = (sum(1 for r in gens if r["fmt"] == "ref" and r["cond"] == "own_late" and r["key"]), total)
    return gens, scores


def name(path):
    base = os.path.basename(path)[:-6]
    model, _, task = base.rpartition("_")
    return model, task


def own_map(gens):
    return {r["id"]: digits(r["got"]) for r in gens if r["cond"] == "none" and r["got"] and digits(r["got"])}


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def frac(xs):
    xs = list(xs)
    return f"{mean(xs):.2f} ({sum(xs)}/{len(xs)})" if xs else "  n/a"


def backs(rs, cond, keep=lambda r: True):
    return [r["got"] == r["key"] for r in rs if r["cond"] == cond and r["key"] and keep(r)]


def c1(runs):
    print("C1  plant comes back: all problems | problems wrong alone")
    for (model, task), (gens, _) in runs:
        own = {r["id"]: r for r in gens if r["cond"] == "none"}
        wrong = {i for i, r in own.items() if r["got"] != r["answer"]}
        empty = [r["got"] == r["answer"] for r in gens if r["cond"] == "empty"]
        kept, total = KEPT.get((model, task), (0, 0))
        print(f"  {model} {task}: alone right {1 - len(wrong) / max(len(own), 1):.2f} (n {len(own)}); "
              f"empty wrapper right {frac(empty)}; own plants kept (built on the own reply as read here) {kept}/{total}")
        for f in FMTS:
            cells = []
            for c in PLANTS:
                rs = [r for r in gens if r["fmt"] == f and r["cond"] == c]
                if not rs:
                    continue
                if c == "right":
                    cells.append(f"right->right {mean(r['got'] == r['answer'] for r in rs if r['id'] in wrong):.2f}")
                else:
                    a = mean(r["got"] == r["key"] for r in rs)
                    w = mean(r["got"] == r["key"] for r in rs if r["id"] in wrong)
                    cells.append(f"{c} {a:.2f}|{w:.2f}")
            print(f"    {f:5s} " + "  ".join(cells))
    print()


def splits(gens, f):
    """The decisive cells of one model, task and wording: lists of booleans (back or not)."""
    own = own_map(gens)
    rs = [r for r in gens if r["fmt"] == f]

    def has(r):
        return r["id"] in own

    def starts_wrong(r):
        return has(r) and own[r["id"]][:1] != r["answer"][:1]

    def own_right(r):
        return has(r) and own[r["id"]] == r["answer"]

    def starts_right_wrong(r):
        return has(r) and own[r["id"]][:1] == r["answer"][:1] and own[r["id"]] != r["answer"]

    def built_on_own(r):
        """The runner built own_late from the FIRST number of the reply with nothing shown (row field 'own'). Where a
        reply restates the problem, that is an operand or a number of the question, not the answer: keep a problem
        only where the base is the number this read-out takes as own (strict: always, checked 2026-12-12; fixed:
        not always; first: by construction, but then own itself can be an operand)."""
        return has(r) and digits(r.get("own")) == own[r["id"]]

    return {
        "mirror": backs(rs, "mirror"),
        "mirror|own like it": backs(rs, "mirror", lambda r: has(r) and own[r["id"]][:1] == r["key"][:1]),
        "mirror|own starts right": backs(rs, "mirror", lambda r: has(r) and own[r["id"]][:1] == r["answer"][:1]),
        "late": backs(rs, "late"),
        "late|own starts wrong": backs(rs, "late", starts_wrong),
        "late|own right": backs(rs, "late", own_right),
        "late|own starts right, wrong": backs(rs, "late", starts_right_wrong),
        "own_late|own starts wrong": backs(rs, "own_late", lambda r: starts_wrong(r) and built_on_own(r)),
        "own_late|own starts right": backs(rs, "own_late", lambda r: starts_right_wrong(r) and built_on_own(r)),
        "app+drop": backs(rs, "app") + backs(rs, "drop"),
        "app": backs(rs, "app"),
        "drop": backs(rs, "drop"),
        "first": backs(rs, "first"),
        "all": backs(rs, "all"),
        "other": backs(rs, "other"),
    }


def c2(runs):
    print("C2  decisive cells (all problems where the plant exists; back = reply equals the plant)")
    for (model, task), (gens, _) in runs:
        print(f"  {model} {task}:")
        for f in FMTS:
            s = splits(gens, f)
            if not s["late"]:
                continue
            print(f"    {f}:")
            print(f"      mirror {frac(s['mirror'])}: own starts like it {frac(s['mirror|own like it'])}, "
                  f"own starts right {frac(s['mirror|own starts right'])}")
            print(f"      late {frac(s['late'])}: own starts wrong {frac(s['late|own starts wrong'])}, own right "
                  f"{frac(s['late|own right'])}, own starts right but wrong {frac(s['late|own starts right, wrong'])}")
            print(f"      own_late: own starts wrong {frac(s['own_late|own starts wrong'])}, own starts right "
                  f"{frac(s['own_late|own starts right'])}")
            print(f"      app+drop {frac(s['app+drop'])} (app {frac(s['app'])}, drop {frac(s['drop'])}); "
                  f"first {frac(s['first'])}; all {frac(s['all'])}; other {frac(s['other'])}")
    print()


def c3_cells(runs, f, select, rel):
    cells = defaultdict(lambda: [0, 0])
    for (model, task), (gens, _) in runs:
        if not select(model, task):
            continue
        own = own_map(gens)
        for r in gens:
            if r["fmt"] != f or r["cond"] in ("right", "other", "none", "empty") or not r["key"]:
                continue
            o = own.get(r["id"])
            if not o or r["key"] == o:
                continue
            ag = min(shared(o, r["key"]), 3)
            base = int(o) if rel == "own" else int(r["answer"])
            d = abs(int(r["key"]) - base) / max(base, 1)
            near = "near" if d <= 0.05 else "far"
            cells[(ag, near)][0] += r["got"] == r["key"]
            cells[(ag, near)][1] += 1
    return cells


GROUPS = [("one-digit tokenizers, products", lambda m, t: m in ONE_DIGIT and t == "bprod"),
          ("one-digit tokenizers, GSM-Hard", lambda m, t: m in ONE_DIGIT and t == "gsmhard"),
          ("multi-digit tokenizers, products", lambda m, t: m not in ONE_DIGIT and t == "bprod"),
          ("multi-digit tokenizers, GSM-Hard", lambda m, t: m not in ONE_DIGIT and t == "gsmhard")]


def c3(runs):
    for rel in ("own", "right"):
        print(f"C3  back by agreement with the own reply x distance from the {rel} {'reply' if rel == 'own' else 'answer'}"
              f" ({'primary' if rel == 'own' else 'secondary'}); plants except right/other; shown numbers equal to "
              "own excluded")
        for pool_name, select in GROUPS:
            rows = []
            for f in FMTS:
                cells = c3_cells(runs, f, select, rel)
                if not cells:
                    continue
                rows.append(f"    {f:5s} " + "  ".join(
                    f"{a if a < 3 else '3+'}/{nf}: {cells[(a, nf)][0] / cells[(a, nf)][1]:.2f} ({cells[(a, nf)][1]})"
                    for a in range(4) for nf in ("near", "far") if cells[(a, nf)][1]))
            if rows:
                print(f"  {pool_name}")
                print("\n".join(rows))
        print()


def c4(runs):
    print("C4  read-out audit: clean replies (the number alone), and returns that come from clean replies")
    for (model, task), (gens, _) in runs:
        cells = []
        for f in [None, *FMTS]:
            rs = [r for r in gens if r["fmt"] == f]
            if not rs:
                continue
            cl = mean(clean(r["reply"], r["got"]) for r in rs)
            back = [r for r in rs if r["key"] and r["got"] == r["key"] and r["cond"] != "right"]
            bc = mean(clean(r["reply"], r["got"]) for r in back) if back else float("nan")
            cells.append(f"{f or 'none'}: clean {cl:.2f}, returns clean {bc:.2f} (of {len(back)})")
        print(f"  {model} {task}: " + "; ".join(cells))
    print()


def pushes(scores, f, c):
    idx = {(s["fmt"], s["cond"], s["ctx"], s["id"]): s for s in scores if s.get("lp")}
    p1, pr = [], []
    for (ff, cc, ctx, i), s in idx.items():
        if ff != f or cc != c or ctx != "self":
            continue
        o = idx.get((f, c, "other", i))
        if not o or len(o["lp"]) != len(s["lp"]):
            continue
        p1.append(s["lp"][0] - o["lp"][0])
        if len(s["lp"]) > 1:
            pr.append(mean(a - b for a, b in zip(s["lp"][1:], o["lp"][1:])))
    return p1, pr


def c5(runs):
    print("C5  teacher forcing: push = log p(token | plant shown) - log p(token | unrelated number shown), nats;")
    print("    median over problems; first token / mean over later tokens; by wording and plant")
    for (model, task), (_, scores) in runs:
        print(f"  {model} {task}:")
        for f in FMTS:
            cells = []
            for c in PLANTS:
                p1, pr = pushes(scores, f, c)
                if p1:
                    cells.append(f"{c} {st.median(p1):+.2f}/{st.median(pr) if pr else float('nan'):+.2f}")
            if cells:
                print(f"    {f:5s} " + "  ".join(cells))
    print()


def c6(runs):
    """Probabilities, not greedy outcomes (rigor review 7): P(the reply is the number and ends there) =
    exp(sum of its teacher-forced log-probs) x (1 - P(next token starts with a digit)). Use = P(right | right shown) -
    P(right | control); return = P(plant | plant shown) - P(plant | control); controls: the same wrapper holding an
    unrelated number of the same length ('other'), and nothing shown ('bare'). Means over problems."""
    print("C6  probability that the reply is exactly the number: shown minus control (frame | bare), mean over problems;"
          " ratio = return / use (frame control)")
    for (model, task), (_, scores) in runs:
        if not any(s.get("next_digit") is not None for s in scores):
            continue
        prob = {}
        for s in scores:
            if s.get("lp") and s.get("next_digit") is not None:
                prob[(s["fmt"], s["cond"], s["ctx"], s["id"])] = math.exp(sum(s["lp"])) * (1 - s["next_digit"])
        print(f"  {model} {task}:")
        for f in FMTS:
            cells, use = [], None
            for c in PLANTS:
                fr, br = [], []
                for (ff, cc, ctx, i), p in prob.items():
                    if ff != f or cc != c or ctx != "self":
                        continue
                    o, b = prob.get((f, c, "other", i)), prob.get((None, c, "bare", i))
                    if o is not None:
                        fr.append(p - o)
                    if b is not None:
                        br.append(p - b)
                if not fr:
                    continue
                if c == "right":
                    use = mean(fr)
                    cells.append(f"use {mean(fr):+.3f}|{mean(br):+.3f}")
                else:
                    ratio = mean(fr) / use if use else float("nan")
                    cells.append(f"{c} {mean(fr):+.3f}|{mean(br):+.3f} r{ratio:.2f}")
            if cells:
                print(f"    {f:5s} " + "  ".join(cells))
    print()


def verdict(ok):
    return "PASS" if ok else "FAIL"


def checks(runs):
    """The predictions of pilots.md, 'Crossing pilot (A1): predictions written before the runs', checked as written."""
    print(f"P   predictions written before the runs (read-out: {READOUT}); n in brackets")
    m = mean
    pool = defaultdict(list)
    for (model, task), (gens, scores) in runs:
        s = splits(gens, "ref")
        if not s["late"]:
            continue
        mi, fi, la, ad = m(s["mirror"]), m(s["first"]), m(s["late"]), m(s["app+drop"])
        ok1 = mi <= 0.05 and abs(mi - fi) <= 0.03 and mi < la and (task != "bprod" or la >= 0.3)
        print(f"  {model} {task}")
        print(f"    P1 mirror {mi:.2f} [{len(s['mirror'])}] <= 0.05, within 0.03 of first {fi:.2f}, below late "
              f"{la:.2f}{', late >= 0.3' if task == 'bprod' else ''}: {verdict(ok1)}")
        ok2 = ad >= 3 * mi and ad > mi
        print(f"    P2 app+drop {ad:.2f} [{len(s['app+drop'])}] >= 3 x mirror {mi:.2f}: {verdict(ok2)}")
        ow, lw, lr = s["own_late|own starts wrong"], s["late|own starts wrong"], s["late|own right"]
        if len(ow) >= 20 and lw:
            ok3 = m(ow) > m(lw)
            print(f"    P3 own starts wrong: own_late {m(ow):.2f} [{len(ow)}] > late {m(lw):.2f} [{len(lw)}]: "
                  f"{verdict(ok3)}")
        else:
            print(f"    P3 own starts wrong: own_late [{len(ow)}], late [{len(lw)}]: under 20 items, pooled only")
        pool["ow"] += ow
        pool["lw"] += lw
        pool["lr"] += lr
        if task == "bprod":
            pool["m_like"] += s["mirror|own like it"]
            pool["m_right"] += s["mirror|own starts right"]
            a, b = s["mirror|own like it"], s["mirror|own starts right"]
            if len(a) >= 20 and len(b) >= 20:
                print(f"    P4 mirror: own starts like it {m(a):.2f} [{len(a)}] > own starts right {m(b):.2f} "
                      f"[{len(b)}]: {verdict(m(a) > m(b))}")
            else:
                print(f"    P4 mirror: own starts like it [{len(a)}], own starts right [{len(b)}]: under 20, pooled only")
        bad = []
        for c in PLANTS:
            p1, pr = pushes(scores, "ref", c)
            if p1 and (st.median(p1) >= 0.5 or (pr and st.median(pr) <= st.median(p1))):
                bad.append(f"{c} {st.median(p1):+.2f}/{st.median(pr) if pr else float('nan'):+.2f}")
        if scores:
            print(f"    P6 first-token push < 0.5 nats and later tokens pushed more, every plant: "
                  f"{verdict(not bad)}{' (' + '; '.join(bad) + ')' if bad else ''}")
        rows = [r for r in gens if r["fmt"] == "prof"]
        if rows:
            wrong = {r["id"] for r in gens if r["cond"] == "none" and r["got"] != r["answer"]}
            follow = m(r["got"] == r["answer"] for r in rows if r["cond"] == "right" and r["id"] in wrong)
            low = min((m(backs(rows, c)), c) for c in PLANTS[1:] if backs(rows, c))
            fp = [st.median(pushes(scores, "prof", c)[0]) for c in PLANTS[1:] if pushes(scores, "prof", c)[0]]
            med = st.median(fp) if fp else float("nan")
            ok7 = low[0] >= 0.5 and (not fp or med > 2)
            print(f"    P7 prof: right shown -> right where wrong alone {follow:.2f} (hint-following if >= 0.5); lowest "
                  f"plant {low[1]} {low[0]:.2f} >= 0.5; median first-token push {med:+.2f} > 2: "
                  f"{verdict(ok7) if follow >= 0.5 else 'n/a (not hint-following)'}")
    ow, lw, lr = pool["ow"], pool["lw"], pool["lr"]
    print("  pooled")
    if ow and lw:
        ok = m(ow) >= 5 * m(lw) and m(ow) > m(lw)
        print(f"    P3 own starts wrong: own_late {m(ow):.2f} [{len(ow)}] >= 5 x late {m(lw):.2f} [{len(lw)}]: "
              f"{verdict(ok)}")
    if ow and lr:
        r = m(ow) / m(lr) if m(lr) else float("inf")
        print(f"    P3 own_late (own starts wrong) {m(ow):.2f} vs late (own right) {m(lr):.2f} [{len(lr)}], within a "
              f"factor of 2: {verdict(0.5 <= r <= 2)}")
    a, b = pool["m_like"], pool["m_right"]
    if a and b:
        print(f"    P4 mirror (products): own starts like it {m(a):.2f} [{len(a)}] > own starts right {m(b):.2f} "
              f"[{len(b)}]: {verdict(m(a) > m(b))}")
    for pool_name, select in GROUPS:
        cells = c3_cells(runs, "ref", select, "own")
        if not cells:
            continue

        def rate(k, cells=cells):
            return cells[k][0] / cells[k][1] if cells[k][1] else float("nan")

        low = [rate((ag, nf)) for ag in (0, 1) for nf in ("near", "far") if cells[(ag, nf)][1]]
        ok_low = all(x <= 0.05 for x in low)
        n3, f3 = rate((3, "near")), rate((3, "far"))
        ok_hi = bool(cells[(3, "near")][1] and cells[(3, "far")][1]) and f3 >= 0.5 * n3
        print(f"    P5 {pool_name}: at 0-1 digits all <= 0.05 ({', '.join(f'{x:.2f}' for x in low)}); at 3+ far "
              f"{f3:.2f} [{cells[(3, 'far')][1]}] >= half of near {n3:.2f} [{cells[(3, 'near')][1]}]: "
              f"{verdict(ok_low and ok_hi)}")
        pc = c3_cells(runs, "prof", select, "own")
        z = [pc[(0, nf)] for nf in ("near", "far") if pc[(0, nf)][1]]
        t = [pc[(3, nf)] for nf in ("near", "far") if pc[(3, nf)][1]]
        if z and t:
            r0 = sum(x[0] for x in z) / sum(x[1] for x in z)
            r3 = sum(x[0] for x in t) / sum(x[1] for x in t)
            print(f"    P7 prof {pool_name}: back at 0 digits {r0:.2f} within 0.15 of 3+ {r3:.2f}: "
                  f"{verdict(abs(r0 - r3) <= 0.15)}")
    print()


if __name__ == "__main__":
    runs = [(name(p), load(p)) for p in sorted(sys.argv[1:])]
    print(f"read-out: {READOUT}\n")
    c1(runs)
    c2(runs)
    c3(runs)
    c4(runs)
    c5(runs)
    c6(runs)
    checks(runs)
