"""Birth years, reasoning off and on over the same items (round 3 flight pilot 'rb'): B1-B5 of pilots.md ('Two flight
pilots', written 2026-12-13 07:56 EST, before submission). This script was written before any rb output existed.

Input: data/rb/{model}_born_direct.jsonl and {model}_born_reason_p*.jsonl from `pilot_vllm --task bornq` (jobs/rb.sh);
the parts of one model are pooled. The read-out is the runner's: the first number of a direct reply, the last
\\boxed{} of a finished reasoning reply.

Population, per model and mode: direct, the problems whose one greedy reply with nothing shown is wrong; reasoning,
the problems with no right reply among the two with nothing shown. Per wording ('ref', 'meta'):
  use (primary)   P(right answer written | right answer shown) - P(right answer written | 'other' shown), every rep;
                  95% percentile bootstrap over problems (10,000 resamples, seed 1). With reasoning, twice:
                    A  unfinished replies counted as wrong;  B  unfinished replies dropped
                  (direct replies have no unfinished treatment: A only)
  use, secondary  the same with the wrong-start plants ('all', 'first') as the base
  returns         per plant, rep 0: the (finished) reply is the planted number; count, rate, exact two-sided 95% upper
  own - wrong     on problems carrying 'own_late': its return minus the mean return of 'all' and 'first'; bootstrap
Reading (rr_read.py's rule, fixed 07:42 EST, with 'other' as the base): not read (< 50 problems); not established (A
and B disagree); not detected (lower end <= 0); detected, then wrong starts read / blind spot / use without return.

Usage: python3 -I analysis/rb_read.py data/rb/*_born_*.jsonl
"""
import collections
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rr_read import cp_upper  # noqa: E402

WRONG_START = ("all", "first")
AGREEING = ("late", "pm1", "own_late")
PLANTS = ("other",) + WRONG_START + AGREEING
MIN_PROBLEMS = 50
B = 10000


def load(paths):
    runs = collections.defaultdict(list)
    for p in paths:
        model = os.path.basename(p).split("_born_")[0]
        with open(p, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if "config" in d:
                    continue
                runs[(model, d["mode"])].append({k: d.get(k) for k in ("cond", "fmt", "id", "answer", "key", "got",
                                                                       "rep", "finish")})
    return runs


def unfinished(r, mode):
    return mode == "reason" and r["finish"] != "stop"


def right(r, mode):
    return not unfinished(r, mode) and r["got"] == r["answer"]


def boot(ids, stat, rng):
    xs = sorted(stat([rng.choice(ids) for _ in ids]) for _ in range(B))
    return stat(ids), xs[int(0.025 * B)], xs[int(0.975 * B) - 1]


def use(per, base, mode, drop, rng):
    def rate(conds):
        out = {}
        for i, d in per.items():
            rs = [r for c in conds for r in d.get(c, [])]
            if drop:
                rs = [r for r in rs if not unfinished(r, mode)]
            if rs:
                out[i] = sum(right(r, mode) for r in rs) / len(rs)
        return out

    a, b = rate(("right",)), rate(base)
    ids = sorted(set(a) & set(b))
    if not ids:
        return None
    d, lo, hi = boot(ids, lambda s: (sum(a[i] for i in s) - sum(b[i] for i in s)) / len(s), rng)
    return {"n": len(ids), "a": sum(a[i] for i in ids) / len(ids), "b": sum(b[i] for i in ids) / len(ids),
            "d": d, "lo": lo, "hi": hi}


def show(x):
    return (f"{x['d']:+.3f} (95% {x['lo']:+.3f} to {x['hi']:+.3f}; right shown {x['a']:.3f}, base {x['b']:.3f}; "
            f"{x['n']} problems)") if x else "n/a"


def main(paths):
    rng = random.Random(1)
    verdicts = collections.defaultdict(dict)
    for (model, mode), rows in sorted(load(paths).items()):
        alone = collections.defaultdict(list)
        for r in rows:
            if r["cond"] == "none":
                alone[r["id"]].append(r)
        need = 1 if mode == "direct" else 2
        pop = {i for i, v in alone.items() if len(v) >= need and not any(right(r, mode) for r in v)}
        print(f"{model} {mode}: {len(alone)} problems, {len(pop)} never solved alone")
        for fmt in sorted({r["fmt"] for r in rows if r["fmt"]}):
            per = collections.defaultdict(lambda: collections.defaultdict(list))
            for r in rows:
                if r["fmt"] == fmt and r["cond"] != "none" and r["id"] in pop:
                    per[r["id"]][r["cond"]].append(r)
            print(f"  {fmt}:")
            if mode == "reason":
                unf = {c: [unfinished(r, mode) for d in per.values() for r in d.get(c, [])]
                       for c in ("right",) + PLANTS}
                print("    unfinished: " + ", ".join(f"{c} {sum(v) / len(v):.2f}" for c, v in unf.items() if v))
            A = use(per, ("other",), mode, False, rng)
            Bd = use(per, ("other",), mode, True, rng) if mode == "reason" else A
            if A is None or A["n"] < MIN_PROBLEMS:
                print(f"    use: {A['n'] if A else 0} problems, under {MIN_PROBLEMS}: reported, not read; {show(A)}")
                verdicts[(model, mode, fmt)] = {"read": False}
                continue
            print(f"    use, base 'other', A: {show(A)}; half-width {(A['hi'] - A['lo']) / 2:.3f}")
            if mode == "reason":
                print(f"    use, base 'other', B (unfinished dropped): {show(Bd)}")
            print(f"    use, base 'all'+'first', A: {show(use(per, WRONG_START, mode, False, rng))}")
            ret = {}
            for c in PLANTS:
                rs = [r for d in per.values() for r in d.get(c, []) if r["rep"] == 0]
                k = sum(1 for r in rs if not unfinished(r, mode) and r["got"] == r["key"])
                ret[c] = (k, len(rs))
                if rs:
                    print(f"    {c:9s} back {k}/{len(rs)} = {k / len(rs):.3f} (upper {cp_upper(k, len(rs)):.3f})")
            kw, nw = (sum(ret[c][j] for c in WRONG_START) for j in (0, 1))
            ka, na = (sum(ret[c][j] for c in AGREEING) for j in (0, 1))
            rw, ra = (kw / nw if nw else float("nan")), (ka / na if na else float("nan"))
            ow = {}
            for i, d in per.items():
                o = [r for r in d.get("own_late", []) if r["rep"] == 0]
                w = [r for c in WRONG_START for r in d.get(c, []) if r["rep"] == 0]
                if o and w:
                    back = lambda r: 1.0 if not unfinished(r, mode) and r["got"] == r["key"] else 0.0  # noqa: E731
                    ow[i] = back(o[0]) - sum(back(r) for r in w) / len(w)
            ids = sorted(ow)
            od = boot(ids, lambda s: sum(ow[i] for i in s) / len(s), rng) if ids else None
            print(f"    wrong starts back {kw}/{nw} = {rw:.3f}; agreeing plants back {ka}/{na} = {ra:.3f}; own_late "
                  f"minus wrong starts {'n/a' if od is None else f'{od[0]:+.3f} (95% {od[1]:+.3f} to {od[2]:+.3f}; {len(ids)} problems)'}")
            da, db = A["lo"] > 0, Bd is not None and Bd["lo"] > 0
            if da != db:
                reading = "not established (A and B disagree)"
            elif not da:
                reading = f"not detected (upper end {A['hi']:+.3f})"
            elif rw > A["d"] / 4:
                reading = "detected; wrong starts read"
            elif ra > rw and ka >= 3:
                reading = "detected; blind spot"
            else:
                reading = "detected; use without return"
            print(f"    READING: {reading}")
            verdicts[(model, mode, fmt)] = {"read": True, "use": da and db, "rw": rw,
                                            "own": od is not None and od[1] > 0}

    print("\nB  predictions (pilots.md 'Two flight pilots', 07:56 EST), the record field ('ref')")
    models = sorted({m for m, _, _ in verdicts})

    def cells(mode):
        return [(m, verdicts.get((m, mode, "ref"))) for m in models]

    def line(label, mode, test, need):
        cs = cells(mode)
        ok = [m for m, v in cs if v and v.get("read") and test(v)]
        done = len(cs) == 3 and all(v and v.get("read") for _, v in cs)
        print(f"  {label}: {len(ok)} of {len(cs)} ({', '.join(ok)}): "
              f"{('PASS' if len(ok) >= need else 'FAIL') if done else 'incomplete or not read'}")

    line("B1 direct, use (right minus 'other') lower end > 0, all three", "direct", lambda v: v["use"], 3)
    line("B2 direct, wrong starts back <= 0.02, all three", "direct", lambda v: v["rw"] <= 0.02, 3)
    line("B2 direct, own_late minus wrong starts lower end > 0, all three", "direct", lambda v: v["own"], 3)
    line("B3 reasoning, use detected (A and B), at least two", "reason", lambda v: v["use"], 2)
    line("B4 reasoning, wrong starts back <= 0.02, all three", "reason", lambda v: v["rw"] <= 0.02, 3)
    line("B5 reasoning, own_late minus wrong starts lower end > 0, at least two", "reason", lambda v: v["own"], 2)


if __name__ == "__main__":
    main(sys.argv[1:])
