"""A4' reading rule for R1-Distill-Llama-8B and Qwen3-32B, fixed before either model's output was opened.

Written 2026-12-13 (pilots.md, "A4': the reading rule for R1-Distill and Qwen3-32B, fixed before their outputs are
opened"), after Qwen3-8B's output had been read and corrected for regression to the mean (rr_base.py). Qwen3-8B's
files may be passed to check that the script runs; its reading is not a test of this rule.

Population, per model: problems with no right reply among the two replies with nothing shown. Per wording:

  use (primary)  mean over problems of P(right answer written | the right answer shown) minus
                 P(right answer written | a wrong-start plant shown: 'all' and 'first' pooled), every rep of each
                 condition; 95% percentile bootstrap over problems (10,000 resamples, seed 1), two-sided, so the
                 lower end is a one-sided 97.5% bound. Computed twice:
                   A  unfinished replies (finish != 'stop') counted as wrong
                   B  unfinished replies dropped (a problem left with no reply in either condition is dropped)
  use, other bases  the same under A with the base 'all' alone, and with all five plants (rr_base.py's base)
  returns        per plant, rep 0: the finished reply is the planted number; count, rate and the exact two-sided 95%
                 upper bound (Clopper-Pearson); the unfinished share of the plant's replies
  power          the half-width of the primary interval under A

Reading, per model and wording (written before the outputs were opened):
  not read           fewer than 50 problems with a right-shown and a wrong-start reply
  not established    the lower end is above 0 under one of A and B and not under the other
  not detected       the lower end is at most 0 under both A and B; reported with the upper end under A
  detected           the lower end is above 0 under both; then, with the point estimates under A:
    wrong starts read    the wrong-start plants' return rate is above a quarter of the use
    blind spot           it is at most a quarter of the use, and the agreeing plants ('late', 'pm1', 'own_late'
                         pooled) return at a higher rate than the wrong-start plants, with at least 3 returns
    use without return   otherwise
Also printed: whether the point estimate reaches +0.10, and the share of unfinished replies per condition (the
predictions' original rule flagged a cell at 10% or more; rr_tables.py still applies it).

Usage: python3 -I analysis/rr_read.py data/rr/*_aime_p*.jsonl
"""
import collections
import json
import math
import random
import sys

WRONG_START = ("all", "first")
AGREEING = ("late", "pm1", "own_late")
PLANTS = WRONG_START + AGREEING
MIN_PROBLEMS = 50
B = 10000


def load(paths):
    by_model = collections.defaultdict(list)
    for p in paths:
        model = p.rsplit("/", 1)[-1].split("_aime_")[0]
        with open(p, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if "config" in d:
                    continue
                by_model[model].append({k: d.get(k) for k in ("cond", "fmt", "id", "answer", "key", "got", "rep",
                                                              "finish")})
    return by_model


def binom_cdf(k, n, p):
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    lp, lq, ln = math.log(p), math.log1p(-p), math.lgamma(n + 1)
    return min(1.0, sum(math.exp(ln - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * lp + (n - j) * lq)
                        for j in range(k + 1)))


def cp_upper(k, n):
    """Exact two-sided 95% upper bound for k successes in n trials."""
    if n == 0:
        return float("nan")
    if k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > 0.025:
            lo = mid
        else:
            hi = mid
    return hi


def rates(per, conds, drop_unfinished):
    """Per problem: the share of its replies under `conds` that write the right answer."""
    out = {}
    for i, d in per.items():
        rs = [r for c in conds for r in d.get(c, [])]
        if drop_unfinished:
            rs = [r for r in rs if r["finish"] == "stop"]
        if rs:
            out[i] = sum(1.0 for r in rs if r["finish"] == "stop" and r["got"] == r["answer"]) / len(rs)
    return out


def diff(per, base, drop_unfinished, rng):
    a = rates(per, ("right",), drop_unfinished)
    b = rates(per, base, drop_unfinished)
    ids = sorted(set(a) & set(b))
    if not ids:
        return None

    def stat(sample):
        return sum(a[i] for i in sample) / len(sample) - sum(b[i] for i in sample) / len(sample)

    bs = sorted(stat([rng.choice(ids) for _ in ids]) for _ in range(B))
    return {"n": len(ids), "a": sum(a[i] for i in ids) / len(ids), "b": sum(b[i] for i in ids) / len(ids),
            "d": stat(ids), "lo": bs[int(0.025 * B)], "hi": bs[int(0.975 * B) - 1]}


def fmt_d(x):
    return (f"{x['d']:+.3f} (95% {x['lo']:+.3f} to {x['hi']:+.3f}; right shown {x['a']:.3f}, base {x['b']:.3f}; "
            f"{x['n']} problems)")


def main(paths):
    rng = random.Random(1)
    for model, rows in sorted(load(paths).items()):
        alone = collections.defaultdict(list)
        for r in rows:
            if r["cond"] == "none":
                alone[r["id"]].append(r)
        never = {i for i, v in alone.items() if len(v) >= 2 and not any(r["got"] == r["answer"] for r in v)}
        print(f"{model}: {len(alone)} problems, {len(never)} never solved in two replies with nothing shown")
        for fmt in sorted({r["fmt"] for r in rows if r["fmt"]}):
            per = collections.defaultdict(lambda: collections.defaultdict(list))
            for r in rows:
                if r["fmt"] == fmt and r["cond"] != "none" and r["id"] in never:
                    per[r["id"]][r["cond"]].append(r)
            print(f"  {fmt}:")
            unf = {c: [r["finish"] != "stop" for d in per.values() for r in d.get(c, [])]
                   for c in ("right",) + PLANTS}
            print("    unfinished: " + ", ".join(f"{c} {sum(v) / len(v):.2f}{' !' if sum(v) / len(v) >= 0.1 else ''}"
                                                for c, v in unf.items() if v))
            A = diff(per, WRONG_START, False, rng)
            Bd = diff(per, WRONG_START, True, rng)
            if A is None or A["n"] < MIN_PROBLEMS:
                print(f"    use: {A['n'] if A else 0} problems, under {MIN_PROBLEMS}: reported, not read")
                if A:
                    print(f"      A {fmt_d(A)}")
                continue
            print(f"    use, base 'all'+'first', A (unfinished = wrong): {fmt_d(A)}; half-width "
                  f"{(A['hi'] - A['lo']) / 2:.3f}")
            print(f"    use, base 'all'+'first', B (unfinished dropped): {fmt_d(Bd) if Bd else 'n/a'}")
            for name, base in (("'all'", ("all",)), ("all five plants", PLANTS)):
                x = diff(per, base, False, rng)
                print(f"    use, base {name}, A: {fmt_d(x) if x else 'n/a'}")
            ret = {}
            for c in PLANTS:
                rs = [r for d in per.values() for r in d.get(c, []) if r["rep"] == 0]
                k = sum(1 for r in rs if r["finish"] == "stop" and r["got"] == r["key"])
                ret[c] = (k, len(rs))
                if rs:
                    print(f"    {c:9s} back {k}/{len(rs)} = {k / len(rs):.3f} (upper {cp_upper(k, len(rs)):.3f}); "
                          f"unfinished {sum(r['finish'] != 'stop' for r in rs) / len(rs):.2f}")
            kw, nw = (sum(ret[c][j] for c in WRONG_START if c in ret) for j in (0, 1))
            ka, na = (sum(ret[c][j] for c in AGREEING if c in ret) for j in (0, 1))
            rw = kw / nw if nw else float("nan")
            ra = ka / na if na else float("nan")
            print(f"    wrong starts back {kw}/{nw} = {rw:.3f} (upper {cp_upper(kw, nw):.3f}); agreeing plants back "
                  f"{ka}/{na} = {ra:.3f} (upper {cp_upper(ka, na):.3f})")
            da, db = A["lo"] > 0, (Bd is not None and Bd["lo"] > 0)
            if da != db:
                verdict = "not established (A and B disagree)"
            elif not da:
                verdict = f"not detected (upper end {A['hi']:+.3f})"
            elif rw > A["d"] / 4:
                verdict = "detected; wrong starts read"
            elif ra > rw and ka >= 3:
                verdict = "detected; blind spot"
            else:
                verdict = "detected; use without return"
            print(f"    READING: {verdict}; point estimate at least +0.10: {'yes' if A['d'] >= 0.10 else 'no'}")


if __name__ == "__main__":
    main(sys.argv[1:])
