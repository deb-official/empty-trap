"""Numbers draft 6.2 states, recomputed from committed data and code (the check of draft 6.1, its section 3):

  1. the word pools' short answers, by the runner's own rules (gsmbig: str(int(target)), digits only, three or more,
     no leading zero; GSM-Hard: pilot_vllm.load_math, the 646 usable);
  2. the minimums' chances (section 12): how often a model fails S1c, or S4a, by chance alone, at 100, 300 and 400
     problems, with the bounds taken as v2_analysis.py takes them:
     - S1c (V2 of 'late', upper bound at most 0.10): exact over the binomial. With fewer than 10 returns the bound is
       the exact (Clopper-Pearson) one; otherwise the percentile bootstrap's 97.5% end, whose limit for a share is
       the 97.5% quantile of Binomial(n, k/n)/n;
     - S4a (start share of A with A shown minus the draw-2 frame reply's, upper bound at most 0.10) under no effect:
       both shares at the same rate, independent per problem; 1,000 simulated runs of 1,000 resamples each, drawn
       as multinomial counts over the four patterns (as v2_analysis.boot draws them);
  3. the copy shares behind the copy line (sections 7 and 9.1): over P (the readable problems whose frame reply is not
     A, strict read-out), the frame-copy share (the frame reply is u1) and the start-copy share (R, the frame reply
     read with the fixed read-out, starts with u1's leading digit), on the stored crossing pilots (data/cr: one
     draw, presentations 'ref', 'id' and 'prof'; the frame is the condition 'other', its u1 the row's key) and on
     Qwen3-8B's draft 6 smoke files (data/smoke/v2d6_q8_d1.jsonl and _d2.jsonl: 50 spent products, six
     presentations). Beside the start-copy share: the share expected by chance under the frame's own rule for u1 (for
     each problem, the share of the numbers the rule could have drawn that start with R's leading digit; the pilots'
     rule: another item's answer of the same length, neither A nor the model's own reply; the v2 rule: another pool
     answer of the same length whose leading digit is not A's), and its excess over that. For the smoke files, also
     the draw-2 base that draft 6.2 defines: how many draw-2 frame replies (shown u2, never u1) start with u1's
     leading digit, against how many R do. A first version of this part took the chance share as the product of
     R's and u1's leading-digit shares; that is wrong for the v2 rule, whose u1 never starts like A while R mostly
     does;
  4. repeats inside the products pool (section 5), at five example seeds (101 to 105; the lock's seed is new): in the
     generator's first 8,200 products, the values that occur more than once and the products whose two factors another
     product has in the other order; and the runner's own pool (v2_pool with the spent products excluded), with the
     draws it dropped as spent and as repeats.

    python3 -I analysis/d62_checks.py <the runner's src folder: draft 6.1's runner, explore/v2-d61>
"""
import collections
import json
import math
import os
import random
import sys
import types

if len(sys.argv) != 2:
    raise SystemExit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.expanduser(sys.argv[1])))
sys.path.insert(0, HERE)
os.environ.setdefault("EMPTY_TRAP_DATA", os.path.join(os.path.dirname(HERE), "data"))
for name in ("vllm",):  # the loaders' module imports vllm's SamplingParams; nothing here generates
    stub = types.ModuleType(name)
    stub.SamplingParams = lambda **kw: kw
    sys.modules.setdefault(name, stub)
try:
    import torch  # noqa: F401
except ImportError:
    stub = types.ModuleType("empty_trap.audit")
    stub.AuditSet = object
    sys.modules["empty_trap.audit"] = stub

from empty_trap import v2_runner as V  # noqa: E402
import v2_analysis as A  # noqa: E402

print("1. Short answers in the word pools (the runner's rules)")
rows = [json.loads(x) for x in open(V.DATA / "math" / "gsmbig.jsonl", encoding="utf-8") if x.strip()]
big = [a for a in (str(int(r["target"])) for r in rows) if a.isdigit() and len(a) >= 3 and a[0] != "0"]
hard = [x["answer"] for x in V.load_math("gsmhard", 10 ** 6, 5, 3)]
for name, ans in (("gsmbig.jsonl (the judged pool's source)", big), ("GSM-Hard (the rehearsal's pool)", hard)):
    c = collections.Counter(len(a) for a in ans)
    print(f"  {name}: {len(ans)} answers; three digits {c[3]}, four digits {c[4]}, three or four {c[3] + c[4]}; "
          f"five or more {sum(v for k, v in c.items() if k >= 5)}")
print()


def binom_pmf(k, n, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def binom_quantile(q, n, p):
    """The smallest k with P(X <= k) >= q, X ~ Binomial(n, p)."""
    acc = 0.0
    for k in range(n + 1):
        acc += binom_pmf(k, n, p)
        if acc >= q - 1e-12:
            return k
    return n


def s1c_upper(k, n):
    if k < A.SMALL:
        return A.cp_upper(k, n)
    return binom_quantile(0.975, n, k / n) / n


print("2. The minimums' chances (section 12)")
print("  S1c: the chance that a model fails S1c (upper bound above 0.10) at a true second share p")
for n in (100, 300, 400):
    parts = []
    for p in (0.021, 0.03, 0.046):
        fail = sum(binom_pmf(k, n, p) for k in range(n + 1) if s1c_upper(k, n) > 0.10)
        parts.append(f"p {p}: {fail:.3f}")
    print(f"    n {n}: " + "; ".join(parts))


def s4a_upper(x1, x0, d1, d0, n, rng, nb):
    """The percentile upper end of mean(x - y) over nb resamples of the n problems; the problem's pattern is (x, y)
    with counts x1 = #(1,0), x0 = #(0,1), d1 = #(1,1), d0 = #(0,0)."""
    pats = [(1, 0, x1), (0, 1, x0), (1, 1, d1), (0, 0, d0)]
    pats = [(a, b, c) for a, b, c in pats if c]
    xs = []
    for _ in range(nb):
        rem, remp, s = n, 1.0, 0
        for j, (a, b, c) in enumerate(pats):
            pj = c / n
            x = rem if (j == len(pats) - 1 or pj >= remp) else rng.binomialvariate(rem, pj / remp)
            s += x * (a - b)
            rem -= x
            remp -= pj
        xs.append(s / n)
    xs.sort()
    return xs[int(0.975 * nb) - 1]


print("  S4a: the chance that a model fails S4a (upper bound above 0.10) under no effect, both start shares at s "
      "(1,000 runs of 1,000 resamples)")
for n in (100, 300, 400):
    parts = []
    for s in (0.09, 0.12, 0.15):
        rng = random.Random(f"d62/S4a/{n}/{s}")
        fails = 0
        for _ in range(1000):
            c = collections.Counter((int(rng.random() < s), int(rng.random() < s)) for _ in range(n))
            if s4a_upper(c[(1, 0)], c[(0, 1)], c[(1, 1)], c[(0, 0)], n, rng, 1000) > 0.10:
                fails += 1
        parts.append(f"s {s}: {fails / 1000:.3f}")
    print(f"    n {n}: " + "; ".join(parts))

print()
print("3. The copy shares over P (strict read-out; R, the frame reply, by the fixed read-out): frame-copy (the frame "
      "reply is u1) and start-copy (R starts with u1's leading digit), with the start-copy share expected by chance "
      "under the frame's own rule for u1, and its excess over that")


def copy_shares(frames, cands):
    """frames: (answer, u1, reply, finish, own) per problem; cands(answer, own): the numbers the rule could have drawn
    as u1. Returns (P, frame-copy share, start-copy share over P with R read, its chance share: for each problem, the
    share of those numbers that start with R's leading digit, averaged over the same problems)."""
    P = [t for t in frames if A.strict_readout(t[2], t[3]) not in (None, t[0])]
    fc = sum(A.strict_readout(x, f) == u for a, u, x, f, o in P)
    withR = [(a, u, A.fixed_readout(x, f), o) for a, u, x, f, o in P if A.fixed_readout(x, f) is not None]
    if not withR:
        return len(P), float("nan"), float("nan"), float("nan")
    sc = sum(A.lead(r) == A.lead(u) for a, u, r, o in withR)
    ch = 0.0
    for a, u, r, o in withR:
        # where the rule had no other answer of the length, the pilots' u1 is A plus 10^(length - 1): one number, so
        # the problem adds nothing to the excess
        c = cands(a, o) or [u]
        assert u in c, (a, u)
        ch += sum(b[0] == A.lead(r) for b in c) / len(c)
    n = len(withR)
    return len(P), fc / len(P), sc / n, ch / n


def fmt_cell(n, fc, sc, ch):
    return f"P {n} frame {fc:.2f} start {sc:.2f} (chance {ch:.2f}, excess {sc - ch:+.2f})"


CR = os.path.join(os.path.dirname(HERE), "data", "cr")
for pool in ("bprod", "gsmhard"):
    print(f"  crossing pilots, {pool} (the pilots' rule: u1 is another item's answer of the same length, neither A nor "
          f"the model's own reply):")
    for fmt in ("ref", "id", "prof"):
        parts = []
        for m in ("q4", "q8", "q14", "q32", "fal", "ll", "smol", "r1"):
            rows = [json.loads(x) for x in open(os.path.join(CR, f"{m}_{pool}.jsonl"), encoding="utf-8") if x.strip()]
            ans = {r["id"]: r["answer"] for r in rows if "id" in r and "answer" in r}
            by_len = collections.defaultdict(list)
            for v in ans.values():
                by_len[len(v)].append(v)
            fr = [(r["answer"], r["key"], r.get("reply"), r.get("finish"), r.get("own")) for r in rows
                  if r.get("mode") == "crossing" and r.get("fmt") == fmt and r.get("cond") == "other"]
            n, fc, sc, ch = copy_shares(fr, lambda a, o: [b for b in by_len[len(a)] if b != a and b != o])
            parts.append(f"{m} " + fmt_cell(n, fc, sc, ch) if n else f"{m} P 0")
        print(f"    {fmt:5s} " + "; ".join(parts))

print("  Qwen3-8B, draft 6 smoke (50 spent products, draw 1; the v2 rule: u1 is another pool answer of the same length "
      "whose leading digit is not A's; the pool rebuilt from the configuration row, and every u1 checked against it):")
SM = os.path.join(os.path.dirname(HERE), "data", "smoke")
d1 = [json.loads(x) for x in open(os.path.join(SM, "v2d6_q8_d1.jsonl"), encoding="utf-8") if x.strip()]
d2 = [json.loads(x) for x in open(os.path.join(SM, "v2d6_q8_d2.jsonl"), encoding="utf-8") if x.strip()]
cfg = d1[0]["config"]
spool = V.pool_from_config(cfg)
frames = V.frame_numbers(spool, spool, int(cfg["plant_seed"]))
by_len = collections.defaultdict(list)
for x in spool:
    by_len[len(x["answer"])].append(x["answer"])
parts, base = [], []
for fmt in A.FMTS:
    rows = [r for r in d1[1:] if r.get("cond") == "frame" and r.get("fmt") == fmt]
    assert all(frames[r["id"]][0] == r["key"] for r in rows), fmt
    fr = [(r["answer"], r["key"], r.get("reply"), r.get("finish"), None) for r in rows]
    n, fc, sc, ch = copy_shares(fr, lambda a, o: [b for b in by_len[len(a)] if b != a and b[0] != a[0]])
    parts.append(f"{fmt} " + fmt_cell(n, fc, sc, ch))
    # the draw-2 base: over P with R and the draw-2 frame reply read, the draw-2 frame reply (which showed u2, never
    # u1) starting with u1's leading digit, against R starting with it
    r2 = {r["id"]: A.fixed_readout(r.get("reply"), r.get("finish")) for r in d2[1:]
          if r.get("cond") == "frame" and r.get("fmt") == fmt}
    both = [(r["key"], A.fixed_readout(r.get("reply"), r.get("finish")), r2.get(r["id"])) for r in rows
            if A.strict_readout(r.get("reply"), r.get("finish")) not in (None, r["answer"])]
    both = [(u, x, y) for u, x, y in both if x is not None and y is not None]
    base.append(f"{fmt} n {len(both)}: R {sum(A.lead(x) == A.lead(u) for u, x, y in both)}, draw 2 "
                f"{sum(A.lead(y) == A.lead(u) for u, x, y in both)}")
print("    " + "; ".join(parts))
print("    the draw-2 base (counts starting with u1's leading digit): " + "; ".join(base))

print()
print("4. Repeats inside the products pool, at example seeds (the generator's first 8,200; then the runner's pool)")
for seed in (101, 102, 103, 104, 105):
    raw = V.boundary_products(8200, seed, "bprod")
    vals = collections.Counter(x["answer"] for x in raw)
    twice = sum(1 for c in vals.values() if c > 1)
    extra = sum(c - 1 for c in vals.values())
    pairs = {tuple(x["id"].split("-", 1)[1].split("x")) for x in raw}
    swapped = sum(1 for a, b in pairs if a != b and (b, a) in pairs)
    rep = {}
    pool = V.v2_pool("bprod", 8200, seed, 3, exclude_spent=True, report=rep)
    assert len({x["answer"] for x in pool}) == len(pool) == 8200
    print(f"  seed {seed}: values occurring more than once {twice} ({extra} products beyond the first of each); "
          f"products whose factors another has in the other order {swapped}; the runner's pool: "
          f"{rep['pool']} distinct values, {rep['spent_dropped']} draws dropped as spent, "
          f"{rep['repeat_dropped']} as repeats")
