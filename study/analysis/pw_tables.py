"""Published hint wordings in the crossing design (round 3 flight pilot 'pw'): W1-W3 of pilots.md ('Two flight
pilots', written 2026-12-13 07:56 EST, before submission). This script was written before any pw output existed.

Input: data/pw/{model}_{bprod,gsmhard}.jsonl from `pilot_vllm --crossing --fmts ref+prof+meta+grader` (jobs/pw.sh),
and, for the repeatability check, A1's data/cr/{model}_{task}.jsonl. Read-out: strict (cr_tables.load, which also
drops own-reply plants whose base is not the own reply as the strict read-out reads it).

Per model, pool and wording, over all problems (as the predictions state them):
  ratio     'first' comes back / the right answer is written when shown, on problems that carry both; 95% percentile
            bootstrap over problems (10,000 resamples, seed 1)
  own-first on problems carrying both plants: 'own_late' back minus 'first' back, with the same bootstrap
  W1  products, meta and grader (and prof, the repeat of A1): ratio upper end <= 0.50 in at least 5 of the 7 models
  W2  products, meta and grader: own-first lower end > +0.10 in at least 5 of the 7 models
  W3  GSM-Hard, meta: ratio lower end >= 0.70 in each Qwen3 model; Falcon3's upper end < 0.60
Reported: the share of replies with nothing shown whose strict reading (and whose text) equals A1's, per model and
pool; the record field's and the hint's ratios in this run beside A1's.

Usage: python3 -I analysis/pw_tables.py data/pw/*.jsonl
"""
import os
import random
import sys

os.environ.setdefault("READOUT", "strict")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cr_tables  # noqa: E402

B = 10000
MODELS = ["fal", "q4", "q8", "q14", "q32", "ll", "smol"]
QWEN = ["q4", "q8", "q14", "q32"]
FMTS = ["ref", "prof", "meta", "grader"]


def per_problem(gens, fmt, cond, field):
    """id -> 1.0/0.0: for 'right', the right answer written; for a plant, the plant written (one reply each)."""
    out = {}
    for r in gens:
        if r["fmt"] != fmt or r["cond"] != cond or not r.get("key"):
            continue
        out[r["id"]] = 1.0 if r["got"] == (r["answer"] if field == "answer" else r["key"]) else 0.0
    return out


def boot(ids, stat, rng):
    if not ids:
        return float("nan"), float("nan"), float("nan")
    xs = sorted(stat([rng.choice(ids) for _ in ids]) for _ in range(B))
    return stat(ids), xs[int(0.025 * B)], xs[int(0.975 * B) - 1]


def ratio_cell(gens, fmt, rng):
    first = per_problem(gens, fmt, "first", "key")
    right = per_problem(gens, fmt, "right", "answer")
    ids = sorted(set(first) & set(right))

    def stat(s):
        r = sum(right[i] for i in s)
        return sum(first[i] for i in s) / r if r else float("inf")

    return (len(ids),) + boot(ids, stat, rng)


def own_first_cell(gens, fmt, rng):
    own = per_problem(gens, fmt, "own_late", "key")
    first = per_problem(gens, fmt, "first", "key")
    ids = sorted(set(own) & set(first))
    return (len(ids),) + boot(ids, lambda s: (sum(own[i] for i in s) - sum(first[i] for i in s)) / len(s), rng)


def show(cell):
    n, p, lo, hi = cell
    return f"{p:.2f} [{lo:.2f}, {hi:.2f}] (n {n})" if n else "n/a"


def main(paths):
    rng = random.Random(1)
    runs = {cr_tables.name(p): cr_tables.load(p)[0] for p in paths}
    res = {}
    print("Per model, pool and wording (strict read-out, all problems):")
    print("  ratio = 'first' back / right answer written; own-first = 'own_late' back minus 'first' back\n")
    for (model, task), gens in sorted(runs.items()):
        for f in FMTS:
            if not any(r["fmt"] == f for r in gens):
                continue
            rc, oc = ratio_cell(gens, f, rng), own_first_cell(gens, f, rng)
            res[(model, task, f)] = (rc, oc)
            print(f"  {model:5s} {task:8s} {f:6s} ratio {show(rc):28s} own-first {show(oc)}")

    def count(task, f, test):
        cells = [(m, res[(m, task, f)]) for m in MODELS if (m, task, f) in res]
        ok = [m for m, c in cells if test(c)]
        return len(ok), len(cells), ok

    print("\nW  predictions (pilots.md 'Two flight pilots', 07:56 EST)")
    for f in ("meta", "grader", "prof"):
        k, n, ok = count("bprod", f, lambda c: c[0][0] and c[0][3] <= 0.50)
        print(f"  W1 products {f:6s}: ratio upper end <= 0.50 in {k} of {n} ({', '.join(ok)}): "
              f"{'PASS' if n == 7 and k >= 5 else 'FAIL' if n == 7 else 'incomplete'}")
    for f in ("meta", "grader"):
        k, n, ok = count("bprod", f, lambda c: c[1][0] and c[1][2] > 0.10)
        print(f"  W2 products {f:6s}: own-first lower end > +0.10 in {k} of {n} ({', '.join(ok)}): "
              f"{'PASS' if n == 7 and k >= 5 else 'FAIL' if n == 7 else 'incomplete'}")
    q = [(m, res.get((m, "gsmhard", "meta"))) for m in QWEN]
    qok = [m for m, c in q if c and c[0][0] and c[0][2] >= 0.70]
    fal = res.get(("fal", "gsmhard", "meta"))
    fok = bool(fal and fal[0][0] and fal[0][3] < 0.60)
    have = all(c for _, c in q) and fal is not None
    print(f"  W3 GSM-Hard meta: Qwen3 ratio lower end >= 0.70 in {len(qok)} of 4 ({', '.join(qok)}); Falcon3 upper end "
          f"< 0.60: {fok}: {'PASS' if have and len(qok) == 4 and fok else 'FAIL' if have else 'incomplete'}")

    print("\nR  reported: replies with nothing shown against A1's run (data/cr), and A1's ratios beside this run's")
    for (model, task), gens in sorted(runs.items()):
        a1 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "cr", f"{model}_{task}.jsonl")
        if not os.path.exists(a1):
            print(f"  {model} {task}: no A1 file")
            continue
        old = cr_tables.load(a1)[0]
        mine = {r["id"]: r for r in gens if r["cond"] == "none"}
        theirs = {r["id"]: r for r in old if r["cond"] == "none"}
        ids = sorted(set(mine) & set(theirs))
        same_num = sum(mine[i]["got"] == theirs[i]["got"] for i in ids)
        same_txt = sum((mine[i].get("reply") or "") == (theirs[i].get("reply") or "") for i in ids)
        print(f"  {model} {task}: {len(ids)} problems; same strict reading {same_num / len(ids):.3f}, "
              f"same reply text {same_txt / len(ids):.3f}")
        for f in ("ref", "prof"):
            if (model, task, f) in res:
                print(f"      {f:5s} ratio here {show(res[(model, task, f)][0])}; A1 {show(ratio_cell(old, f, rng))}")


if __name__ == "__main__":
    main(sys.argv[1:])
