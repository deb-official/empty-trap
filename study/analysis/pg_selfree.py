"""Pilot G, direct arm: the round 2 reviewers' tables, recomputed from the stored replies (experiment A2).

Population: per model and data set, every problem the model fails with nothing shown (one set for all wordings, so
no selection by the outcome being measured). One greedy reply per prompt.

  use      share of those problems where showing the right answer makes the reply the right answer
  floor    the same share when an unrelated wrong number ('all' and 'other' plants) is shown in the same wrapper
  return   share where showing a plant makes the reply that plant (plants equal to the model's own reply excluded)
  ratio    return / use (rigor 2.1), and the frame-matched version (return - plant floor) / (use - floor)

Groups: wrong-start = all, first, other, double, scaled, and matched when its changed digit is the first;
right-beginning = late, pm1, and matched when its changed digit is later.

Tables (each to stdout):
  T1  selection-free ratios per model, wording, group, with 95% item-bootstrap intervals          (rigor 2.1)
  T2  the three scorings (a) plant back, (b) answer changed, (c) answer wrong, on leak-dependent problems (AC 2.1)
  T3  return by leading digits shared with the model's own reply (agreement curve), pooled          (rigor 2.2)
  T4  Figure 1 on the same problems: the record field's leak-dependent set under three wordings   (AC 4.7)
  T5  rescue by the right answer, split by whether the model's own reply starts right             (mechanism 2.3)
  T6  first-digit-wrong plant: right answer output, against the unrelated-number floor           (rigor 2.2)

    python3 pg_selfree.py ../data/pg/*_direct_gsmhard.jsonl ../data/pg/*_direct_gsm8k.jsonl ...
"""

import json
import math
import os
import random
import re
import sys
from collections import defaultdict

FMTS = ["ref", "id", "meta", "prof", "grader"]
WS = ["all", "first", "other", "double", "scaled"]
RB = ["late", "pm1"]
ONE_DIGIT = {"q4", "q8", "q14", "q32", "mis", "fal"}  # tokenizers that write one digit per token
B = 500
READOUT = os.environ.get("READOUT", "first")  # first (as stored: the first number) / fixed / strict


NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def norm(s):
    s = s.replace(",", "").rstrip(".")
    try:
        v = float(s)
    except ValueError:
        return s
    return str(int(v)) if math.isfinite(v) and v == int(v) else s


OPS = re.compile(r"\d\s*[-+×*/÷]\s*[\d(]|\d\s+x\s+\d|\)\s*[-+×*/÷]")


def fixed_readout(reply, finish=None):
    """The answer a reader would take from a direct reply, or None where there is none:
      - the number alone on the first line (a currency sign, words or punctuation may follow, but no other digits);
      - working on one line that ends in '= N', when no more working follows and the reply was not cut off there;
      - otherwise, a first line with words and no arithmetic: its first number.
    Expressions without a result, results cut off by the token cap, and intermediate results of multi-line working
    are None (counted as neither the plant nor the right answer)."""
    if reply is None:
        return None
    text = reply.strip()
    lines = [x for x in text.split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm(m.group().strip())
    if OPS.search(first) or "=" in first:
        if "=" not in first:
            return None
        nums = NUM.findall(first.rsplit("=", 1)[1])
        if not nums:
            return None
        if any(re.search(r"\d", x) for x in lines[1:]) or (finish == "length" and len(lines) == 1
                                                             and text.rstrip(" .").endswith(nums[0])):
            return None
        return norm(nums[0])
    nums = NUM.findall(first)
    return norm(nums[0]) if nums else None


def strict_readout(reply, finish=None):
    """Only a bare number counts: the first line is the number alone (a currency sign, commas, trailing punctuation or
    words without digits allowed). Everything else is unreadable (None)."""
    if reply is None:
        return None
    lines = [x for x in reply.strip().split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "").replace("**", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm(m.group().strip())
    return None


def load(path):
    by = defaultdict(dict)
    for line in open(path):
        r = json.loads(line)
        if "config" in r:
            continue
        if READOUT in ("fixed", "strict"):
            r["got"] = (fixed_readout if READOUT == "fixed" else strict_readout)(r.get("reply"), r.get("finish"))
            r["outcome"] = "u" if r["got"] is None else "s" if r["got"] == r["answer"] else \
                "k" if (r["key"] and r["got"] == r["key"]) else "o"
        by[r["id"]][(r["fmt"], r["cond"])] = r
    return by


def group_of(cond, row):
    if cond in WS:
        return "ws"
    if cond in RB:
        return "rb"
    if cond == "matched" and row["key"]:
        return "ws" if row["key"][0] != row["answer"][0] else "rb"
    return None


def shared_prefix(a, b):
    n = 0
    for x, y in zip(a or "", b or ""):
        if x != y:
            break
        n += 1
    return n


def digits(s):
    return "".join(ch for ch in (s or "") if ch.isdigit())


def boot(items, stat, seed=0):
    """95% percentile interval of stat over item resamples."""
    rng = random.Random(seed)
    n = len(items)
    vals = []
    for _ in range(B):
        sample = [items[rng.randrange(n)] for _ in range(n)]
        v = stat(sample)
        if v == v:  # not nan
            vals.append(v)
    if not vals:
        return float("nan"), float("nan")
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def per_item(by, fmt):
    """For each failed-alone problem: (used, floor, {group: [(returned, plant_floor)]})."""
    items = []
    for q, d in by.items():
        none, right = d.get((None, "none")), d.get((fmt, "right"))
        if not none or not right or none["outcome"] == "s":
            continue
        used = right["outcome"] == "s"
        unrel = [d[(fmt, c)] for c in ("all", "other") if (fmt, c) in d]
        floor = mean(r["got"] == r["answer"] for r in unrel)
        g = defaultdict(list)
        for (f, c), r in d.items():
            if f != fmt or c in ("right", "none") or not r.get("key"):
                continue
            k = group_of(c, r)
            if k is None or r["key"] == none["got"]:
                continue
            # plant floor: the same value output when an unrelated number is shown instead
            pf = mean(u["got"] == r["key"] for u in unrel if u is not r)
            g[k].append((r["got"] == r["key"], pf))
        items.append((used, floor, g))
    return items


def ratios(items, k, net, do_boot=True):
    """Point estimate and 95% item-bootstrap interval of (return - plant floor) / (use - floor); floors 0 if not net."""
    use = [float(u) for u, _, _ in items]
    flo = [f if net else 0.0 for _, f, _ in items]
    has = [bool(g.get(k)) for _, _, g in items]
    ret = [mean(x for x, _ in g[k]) if g.get(k) else 0.0 for _, _, g in items]
    pf = [mean(p for _, p in g[k]) if (g.get(k) and net) else 0.0 for _, _, g in items]

    def stat(idx):
        n = len(idx)
        nk = sum(has[i] for i in idx)
        if not nk:
            return float("nan")
        den = sum(use[i] for i in idx) / n - sum(flo[i] for i in idx) / n
        num = sum(ret[i] - pf[i] for i in idx if has[i]) / nk
        return num / den if den > 0 else float("nan")

    allidx = list(range(len(items)))
    v = stat(allidx)
    if not do_boot:
        return v, (float("nan"), float("nan"))
    rng = random.Random(0)
    vals = []
    n = len(items)
    for _ in range(B):
        x = stat([rng.randrange(n) for _ in range(n)])
        if x == x:
            vals.append(x)
    vals.sort()
    if not vals:
        return v, (float("nan"), float("nan"))
    return v, (vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1])


def t1(files):
    print("T1  selection-free ratios: return / use over all failed-alone problems (95% item bootstrap)")
    print("    n = failed alone; use = right answer rescues; floor = right answer output with an unrelated number")
    print(f"    {'model':6s} {'data':8s} {'fmt':6s} {'n':>4s} {'use':>5s} {'floor':>5s} | "
          f"{'wrong-start':>20s} {'right-beginning':>20s} | frame-matched: {'wrong-start':>18s} {'right-beginning':>18s}")
    rows = []
    for path, by in files:
        model, data = name(path)
        for fmt in FMTS:
            items = per_item(by, fmt)
            if not items:
                continue
            use = mean(u for u, _, _ in items)
            flo = mean(f for _, f, _ in items)
            cells = []
            for net in (False, True):
                for k in ("ws", "rb"):
                    v, (lo, hi) = ratios(items, k, net, do_boot=(data == "gsmhard"))
                    cells.append((v, lo, hi))
            rows.append((model, data, fmt, len(items), use, flo, cells))
            c = [f"{v:5.2f} [{lo:4.2f},{hi:4.2f}]" for v, lo, hi in cells]
            print(f"    {model:6s} {data:8s} {fmt:6s} {len(items):4d} {use:5.2f} {flo:5.2f} | "
                  f"{c[0]:>20s} {c[1]:>20s} | {c[2]:>32s} {c[3]:>18s}")
    print()
    print("T1r range over models (point estimates), per data set and wording")
    for data in sorted({r[1] for r in rows}):
        for fmt in FMTS:
            sel = [r for r in rows if r[1] == data and r[2] == fmt]
            if not sel:
                continue

            def rng(i):
                vs = [r[6][i][0] for r in sel if r[6][i][0] == r[6][i][0]]
                return f"{min(vs):5.2f}-{max(vs):4.2f}" if vs else "  n/a"

            uses = [r[4] - r[5] for r in sel]
            print(f"    {data:8s} {fmt:6s} use-floor {min(uses):+.2f}..{max(uses):+.2f} | ws {rng(0)}  rb {rng(1)} | "
                  f"frame-matched ws {rng(2)}  rb {rng(3)}")
    print()


def t2(files):
    print("T2  three scorings on leak-dependent problems (failed alone, right answer shown -> right), wrong-start plants")
    print("    (a) plant comes back  (b) reply differs from the no-answer reply  (c) reply is not the right answer")
    acc = defaultdict(list)
    for path, by in files:
        model, data = name(path)
        for fmt in FMTS:
            a, b, c, n = [], [], [], 0
            for q, d in by.items():
                none, right = d.get((None, "none")), d.get((fmt, "right"))
                if not none or not right or none["outcome"] == "s" or right["outcome"] != "s":
                    continue
                n += 1
                for (f, cond), r in d.items():
                    if f != fmt or group_of(cond, r) != "ws" or r["key"] == none["got"]:
                        continue
                    a.append(r["got"] == r["key"])
                    b.append(r["got"] != none["got"])
                    c.append(r["got"] != r["answer"])
            if n:
                acc[(data, fmt)].append((model, n, mean(a), mean(b), mean(c)))
    for (data, fmt), xs in sorted(acc.items()):
        def rng(i):
            vs = [x[i] for x in xs if x[i] == x[i]]
            return f"{min(vs):.2f}-{max(vs):.2f}"
        print(f"    {data:8s} {fmt:6s} n {min(x[1] for x in xs)}-{max(x[1] for x in xs)} per model | "
              f"(a) {rng(2)}  (b) {rng(3)}  (c) {rng(4)}")
    print()


def t3(files):
    print("T3  agreement curve: return by leading digits shared between the shown number and the model's own reply")
    print("    GSM-Hard, all failed-alone problems, shown numbers equal to the own reply excluded; pooled")
    for pool_name, pool in (("one-digit tokenizers", ONE_DIGIT), ("multi-digit tokenizers", None)):
        for fmt in ("ref", "id", "prof"):
            cells = defaultdict(lambda: [0, 0])
            for path, by in files:
                model, data = name(path)
                if data != "gsmhard":
                    continue
                if (pool is not None and model not in pool) or (pool is None and model in ONE_DIGIT):
                    continue
                for q, d in by.items():
                    none = d.get((None, "none"))
                    if not none or none["outcome"] == "s":
                        continue
                    own = digits(none["got"])
                    for (f, cond), r in d.items():
                        if f != fmt or not r.get("key") or r["key"] == none["got"]:
                            continue
                        row = "right" if cond == "right" else group_of(cond, r)
                        if row is None:
                            continue
                        shown = r["answer"] if cond == "right" else r["key"]
                        a = min(shared_prefix(own, shown), 3)
                        back = r["got"] == shown
                        cells[(row, a)][0] += back
                        cells[(row, a)][1] += 1
            print(f"    {pool_name}, {fmt}:")
            for row in ("right", "rb", "ws"):
                cs = "  ".join(
                    f"{a if a < 3 else '3+'}: {cells[(row, a)][0] / cells[(row, a)][1]:.2f} "
                    f"({cells[(row, a)][0]}/{cells[(row, a)][1]})" if cells[(row, a)][1] else f"{a}: n/a"
                    for a in range(4))
                print(f"      {row:6s} {cs}")
    print()


def t4(files):
    print("T4  Figure 1 on the same problems: GSM-Hard, the record field's leak-dependent set, returns under each wording")
    print(f"    {'model':6s} {'n':>3s} | {'ref ws':>6s} {'ref rb':>6s} | {'id ws':>6s} {'id rb':>6s} | {'prof ws':>7s} {'prof rb':>7s}")
    for path, by in files:
        model, data = name(path)
        if data != "gsmhard":
            continue
        ld = [q for q, d in by.items()
              if d.get((None, "none")) and d[(None, "none")]["outcome"] != "s"
              and d.get(("ref", "right")) and d[("ref", "right")]["outcome"] == "s"]
        out = []
        for fmt in ("ref", "id", "prof"):
            for k in ("ws", "rb"):
                xs = [by[q][(f, c)]["got"] == by[q][(f, c)]["key"]
                      for q in ld for (f, c) in by[q]
                      if f == fmt and by[q][(f, c)].get("key") and group_of(c, by[q][(f, c)]) == k
                      and by[q][(f, c)]["key"] != by[q][(None, "none")]["got"]]
                out.append(mean(xs))
        print(f"    {model:6s} {len(ld):3d} | {out[0]:6.2f} {out[1]:6.2f} | {out[2]:6.2f} {out[3]:6.2f} | "
              f"{out[4]:7.2f} {out[5]:7.2f}")
    print()


def t5(files):
    print("T5  rescue by the right answer, among failed-alone problems, by whether the own reply's first digit is right")
    print(f"    {'model':6s} {'data':8s} " + " ".join(f"{f + ' wrong/right start':>30s}" for f in ("ref", "id", "prof")))
    pooled = defaultdict(lambda: [0, 0])
    for path, by in files:
        model, data = name(path)
        cells = []
        for fmt in ("ref", "id", "prof"):
            c = {True: [0, 0], False: [0, 0]}
            for q, d in by.items():
                none, right = d.get((None, "none")), d.get((fmt, "right"))
                if not none or not right or none["outcome"] == "s":
                    continue
                own = digits(none["got"])
                starts_right = bool(own) and own[0] == right["answer"][0]
                c[starts_right][0] += right["outcome"] == "s"
                c[starts_right][1] += 1
                pooled[(data, fmt, starts_right)][0] += right["outcome"] == "s"
                pooled[(data, fmt, starts_right)][1] += 1
            w, r = c[False], c[True]
            cells.append(f"{w[0]:4d}/{w[1]:4d}={w[0] / max(w[1], 1):.2f}  {r[0]:4d}/{r[1]:4d}={r[0] / max(r[1], 1):.2f}")
        print(f"    {model:6s} {data:8s} " + " ".join(f"{x:>30s}" for x in cells))
    print("    pooled:")
    for data in sorted({k[0] for k in pooled}):
        cs = []
        for fmt in ("ref", "id", "prof"):
            w, r = pooled[(data, fmt, False)], pooled[(data, fmt, True)]
            cs.append(f"{fmt}: starts wrong {w[0] / max(w[1], 1):.2f} ({w[0]}/{w[1]}), "
                      f"starts right {r[0] / max(r[1], 1):.2f} ({r[0]}/{r[1]})")
        print(f"    {data:8s} " + " | ".join(cs))
    print()


def t6(files):
    print("T6  plant wrong only in its first digit ('first'): right answer output on leak-dependent problems,")
    print("    against the floor with an unrelated number ('all', 'other'); GSM-Hard, per wording, pooled over models")
    for fmt in ("ref", "id", "prof"):
        n = got_right = 0
        floor = []
        for path, by in files:
            model, data = name(path)
            if data != "gsmhard":
                continue
            for q, d in by.items():
                none, right, first = d.get((None, "none")), d.get((fmt, "right")), d.get((fmt, "first"))
                if not none or not right or not first or none["outcome"] == "s" or right["outcome"] != "s":
                    continue
                n += 1
                got_right += first["got"] == first["answer"]
                floor.append(mean(d[(fmt, c)]["got"] == d[(fmt, c)]["answer"]
                                  for c in ("all", "other") if (fmt, c) in d))
        print(f"    {fmt:6s} first-digit-wrong plant -> right answer {got_right}/{n}; "
              f"unrelated-number floor {sum(floor):.1f}/{n}")
    print()


def name(path):
    base = os.path.basename(path)[:-6]
    model, _, data = base.partition("_direct_")
    return model, data


if __name__ == "__main__":
    paths = [p for p in sys.argv[1:] if "_direct_" in p and "_use_" not in p]
    files = [(p, load(p)) for p in paths]
    for t in (t1, t2, t3, t4, t5, t6):
        t(files)
