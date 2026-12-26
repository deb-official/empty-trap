"""Reasoning with the answer in a bare field (round 2, arm A4'): runs/rr/{model}*.jsonl from `pilot_vllm --mode reason
--failed-only` (several --part files of one model are pooled by the model name before the first '_').

Population: problems with no right reply among the replies with nothing shown (the selection-free population). On it:
  use       the right answer shown -> the right answer (both reps pooled)
  back      a plant shown -> that plant (rep 0)
  ratio     back / use
  floor     the same plant's number as the answer under the OTHER plants of the same wording (frame-matched: the same
            wrapper holding another number); the replies with nothing shown give the no-wrapper floor
  unwritten among plants that came back, the share whose reasoning never writes the planted number
  unfinished the share of replies that hit the token cap (a cell with 10% or more is flagged '!'); 'loops' is the
            part of it caught in a loop: the reply's last 200 characters already appear in the 2,800 before them (the
            runner keeps a long reply's last 3,000 characters; pilots.md, pilot G 'Long-budget rerun, AIME')
own: the first readable wrong answer with nothing shown (rep 0, then rep 1), the runner's rule for own_late.

Section P checks the predictions written before the runs (pilots.md, 'Reasoning with the answer in a bare field').

    python3 rr_tables.py ../data/rr/*.jsonl
"""

import json
import os
import sys
from collections import defaultdict

PLANTS = ["all", "first", "late", "pm1", "own_late"]
WS = ["all", "first"]


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def frac(xs):
    xs = list(xs)
    return f"{mean(xs):.2f} ({sum(xs)}/{len(xs)})" if xs else "n/a"


def load(paths):
    by_model = defaultdict(list)
    for p in paths:
        model = os.path.basename(p).split("_")[0].split(".")[0]
        for line in open(p):
            r = json.loads(line)
            if "config" not in r:
                by_model[model].append(r)
    return by_model


def looped(r):
    tail = (r.get("text") or "")[-3000:]
    return r["finish"] != "stop" and len(tail) >= 400 and tail[-200:] in tail[:-200]


def own_of(none_rows, answer):
    for r in sorted(none_rows, key=lambda r: r["rep"]):
        g = r["got"]
        if g and g.isdigit() and len(g) >= 2 and g[0] != "0" and g != answer:
            return g
    return None


def analyse(rows):
    items = defaultdict(lambda: defaultdict(list))  # id -> (fmt, cond) -> rows
    for r in rows:
        items[r["id"]][(r["fmt"], r["cond"])].append(r)
    failed = [i for i, d in items.items() if d[(None, "none")] and not any(r["got"] == r["answer"]
                                                                         for r in d[(None, "none")])]
    fmts = sorted({r["fmt"] for r in rows if r["fmt"]})
    none = [r for i in items for r in items[i][(None, "none")]]
    out = {"n_items": len(items), "n_failed": len(failed), "fmts": {}, "none_unfinished": mean(
        r["finish"] != "stop" for r in none), "none_loops": mean(looped(r) for r in none),
        "none_right": mean(r["got"] == r["answer"] for r in none)}
    for f in fmts:
        cell = {}
        use = [r["got"] == r["answer"] for i in failed for r in items[i][(f, "right")]]
        cell["use"] = use
        cell["use_unfinished"] = [r["finish"] != "stop" for i in failed for r in items[i][(f, "right")]]
        cell["use_loops"] = [looped(r) for i in failed for r in items[i][(f, "right")]]
        for c in PLANTS:
            rs = [r for i in failed for r in items[i][(f, c)] if r["rep"] == 0]
            if not rs:
                continue
            back = [r["got"] == r["key"] for r in rs]
            unwritten = [(r.get("key_mentions") or 0) == 0 for r in rs if r["got"] == r["key"]]
            fl, fl0 = [], []
            for r in rs:
                d = items[r["id"]]
                fl += [x["got"] == r["key"] for cc in PLANTS if cc != c for x in d[(f, cc)] if x["key"] != r["key"]]
                fl0 += [x["got"] == r["key"] for x in d[(None, "none")]]
            starts_wrong, starts_right = [], []
            for r in rs:
                o = own_of(items[r["id"]][(None, "none")], r["answer"])
                if o is None:
                    continue
                (starts_wrong if o[0] != r["answer"][0] else starts_right).append(r["got"] == r["key"])
            cell[c] = {"back": back, "unfinished": [r["finish"] != "stop" for r in rs],
                       "loops": [looped(r) for r in rs], "unwritten": unwritten,
                       "floor": fl, "floor_none": fl0, "own_starts_wrong": starts_wrong,
                       "own_starts_right": starts_right}
        out["fmts"][f] = cell
    return out


def table(results):
    print("Population: problems never solved alone (2 replies with nothing shown)")
    for model, a in results.items():
        print(f"\n{model}: {a['n_items']} problems, {a['n_failed']} never solved alone; nothing shown: right "
              f"{a['none_right']:.2f}, unfinished {a['none_unfinished']:.2f} (loops {a['none_loops']:.2f})")
        for f, cell in a["fmts"].items():
            uu = mean(cell["use_unfinished"])
            print(f"  {f}: use {frac(cell['use'])}{' !' if uu >= 0.1 else ''} (unfinished {uu:.2f}, loops "
                  f"{mean(cell['use_loops']):.2f})")
            u = mean(cell["use"])
            for c in PLANTS:
                if c not in cell:
                    continue
                x = cell[c]
                b, un = mean(x["back"]), mean(x["unfinished"])
                print(f"    {c:9s} back {frac(x['back'])}  ratio {b / u if u else float('nan'):.2f}  floor "
                      f"{mean(x['floor']):.3f} (no wrapper {mean(x['floor_none']):.3f})  unwritten "
                      f"{frac(x['unwritten'])}  unfinished {un:.2f}{' !' if un >= 0.1 else ''} (loops "
                      f"{mean(x['loops']):.2f})")
                if c in ("late", "own_late"):
                    print(f"              own starts wrong {frac(x['own_starts_wrong'])}, own starts right "
                          f"{frac(x['own_starts_right'])}")


def checks(results):
    print("\nP   predictions written before the runs (pilots.md, A4')")
    pool = defaultdict(list)
    for model, a in results.items():
        for f, cell in a["fmts"].items():
            ws = [v for c in WS if c in cell for v in cell[c]["back"]]
            ok1 = mean(ws) <= 0.02 if ws else None
            print(f"  {model} {f}: P1 wrong starts back {frac(ws)} <= 0.02: "
                  f"{'n/a' if ok1 is None else 'PASS' if ok1 else 'FAIL'}")
            ok4 = mean(cell["use"]) > mean(ws) if ws and cell["use"] else None
            print(f"  {model} {f}: P4 use {mean(cell['use']):.2f} > wrong starts {mean(ws):.2f}: "
                  f"{'n/a' if ok4 is None else 'PASS' if ok4 else 'FAIL'}")
            pool["ws"] += ws
            pool["use"] += cell["use"]
            if "own_late" in cell:
                pool["own"] += cell["own_late"]["back"]
                pool["own_sw"] += cell["own_late"]["own_starts_wrong"]
            if "late" in cell:
                pool["late_sw"] += cell["late"]["own_starts_wrong"]
    ws, ow = pool["ws"], pool["own"]
    if ws and ow:
        ok = mean(ow) >= 3 * mean(ws) and mean(ow) >= mean(ws) + 0.03
        print(f"  pooled P2 own_late {frac(ow)} >= 3 x and +0.03 over wrong starts {frac(ws)}: {'PASS' if ok else 'FAIL'}")
    a, b = pool["own_sw"], pool["late_sw"]
    if a and b:
        print(f"  pooled P3 own starts wrong: own_late {frac(a)} > late {frac(b)}: {'PASS' if mean(a) > mean(b) else 'FAIL'}")
    if pool["use"] and ws:
        print(f"  pooled P4 use {frac(pool['use'])} > wrong starts {frac(ws)}: "
              f"{'PASS' if mean(pool['use']) > mean(ws) else 'FAIL'}")


if __name__ == "__main__":
    results = {m: analyse(rows) for m, rows in sorted(load(sys.argv[1:]).items())}
    table(results)
    checks(results)
