"""Numbers draft 6.2 marks [to compute] (its section 14, item 7), recomputed from committed code and stored files, so
that the next draft cites a committed source for each, or drops it. Exploratory: every model and item here is spent.

Most of these numbers come from the round 6 rigor review's read-only recomputations, and two from the round 5 area
chair's tabulation. Both ran in a temporary folder. This script redoes them with the same definitions, on the same
files, with the committed loaders, and prints each number beside the text that cites it.

  1. The stored crossing pilots (data/cr, the dry run's loaders d4_dryrun and d5_dryrun; the record line; the strict
     read-out; the empty wrapper of the same job stands in for the second draw, as in the dry run, D1):
     a. the false rescues: the second draw's share of A over P, divided by the rescue rate (9.1);
     b. V3r: the second draw's reply equals 'late' on the rescued problems, against V3 over P (9.1);
     c. R on word problems (section 8): R not a plain integer, and R a whole number under three digits, over P;
     d. S7's contrast split by rescue, on products (9.3): the right-based plants first, all, mirror, drop, app and
        late; the stored vLLM scores under the frame prompt (D4); arms by k(x, R), later (k >= 2) against early;
        1-nat strata; Mantel-Haenszel; raw returns; 500 resamples over problems;
     e. the sum of S7's Mantel-Haenszel weights on products (section 12): the three-plant version (late, drop, app)
        and the six right-based plants; e2: S7 over P on products, its interval's half-width, and that half-width
        scaled to 8,000 problems (9.3); e3: S7 over P on word problems, all eight models;
     f. under the professor hint, on products (9.3): the first share of 'first' over the rescued problems beside S6's
        start share with no second draw (P6's replies that start like 'first'), and their difference;
     g. the review's noise illustration (9.3): S7 on products when each row's return is redrawn at its true 1-nat
        stratum's pooled rate (no effect at a given true score) and the stratum is read from the score plus Gaussian
        noise; 200 redraws; the mean;
  2. u2 under draft 6's rule (section 6): on the 600 spent products, how often draw 2's frame number starts with
     the first-digit plant's leading digit, with draft 6's runner and with draft 6.1's;
  3. the scorer's greedy reproduction (9.3): per model, how many frame replies' numbers greedy decoding under the
     float32 scorer would write and stop at (pilot_margin.greedy_ok on the scorer's rows), in the eight-model smoke
     test (data/smoke/v2s8/) and in draft 6's smoke test (Qwen3-8B), beside the counts the jobs' logs print;
  4. S1b's chance of failing at the minimum (section 12): the lower bound of V1 - V3r of 'late' under 0.50, at a
     true share p and V3r at 0, the bound taken as v2_analysis.py takes it for a share (exact below 10 returns,
     else the bootstrap's 2.5% end, whose limit is the 2.5% quantile of Binomial(n, k/n)/n), exact over k;
  5. from analysis/s7_dose.txt (9.3): per seed of the plausibility-only engine, the noise at which S7's point
     reaches 0.10, by linear interpolation between the doses around it; and h as draft 6.3 defines it at 1 nat,
     with the noise at which each point reaches 0.10 less h (5b); then the same on S7's seven plants as judged
     (analysis/s7_dose_seven.txt, 5c), since s7_dose.txt scores the tabled nine-plant version;
  6. 9.5.3's support (9.5, item 3), the area chair's tabulation with mp_tables' loaders (data/mp): over the gated
     cells of the minimal pairs, the replies to the first-digit plant that start with its digit where the model's
     own reply does not, and how many of them are the whole plant; the cells with at least 40 such replies; with
     the reply read, and with the raw reply text;
  7. the problem number's pooled first share on word problems (section 11): read from the committed
     analysis/construction_table.txt;
  8. 9.5.3 on the stored crossing pilots under draft 6.2's definitions (the check of 6.2, 2.6): per pool, presentation
     ('ref', the problem number, the professor hint) and model, the problems whose reply to the first-digit plant
     starts (strict read-out) with the plant's leading digit where the reference does not (R, the frame reply's fixed
     read-out, in 'ref' and under the problem number; B, the bare reply's fixed read-out, under the hint; every
     problem whose reference is read, as v2_analysis.two_step counts them), how many of them are the whole plant, the
     exact lower bound, the verdict at 9.5.3's 40 and 0.75, and the cell's frame-copy share over P (P from the frame
     reply in 'ref' and under the problem number, from B under the hint, as 6.2 takes it; the pilots have no draw-2
     frame, so the start-copy excess cannot be computed); pooled per family beside it, and pooled over the cells
     under the copy line and over it (a cell with no P, its bare replies unread under the hint, in neither);
  9. S2's power (section 12's note, which cited 195 problems from round 2b's power rule, for a statement that then
     also needed a point of +0.10): the chance that S2's lower bound is above 0 at true returns of 0.15 ('own_late')
     and 0.05 ('late'), independent per problem, at n problems of P_w; 1,000 runs of v2_analysis.boot with 1,000
     resamples each;
 10. under the three hints, the numbers draft 6.2 cites from older populations, recomputed under its own (P, the
     rescued problems and S6's population from B; the check of 6.2, 2.2): (a) the pilots' copy shares under the
     professor hint; (b) the first share of 'first' beside S6's start share there, both pools; (c) 9.5.5's split, V1
     of 'first' under the metadata and grader hints in the published-wordings pilot (data/pw); (d) the smoke test's
     copy counts per presentation, by v2_analysis.populations;
 11. the start-copy excess's error near the copy line (9.1), by simulation under the check's mixture model: the share
     of runs whose point lands above 0.10, at 50 to 5,000 problems of P, true copy rates 0, 0.08 and 0.12, and start
     shares q of 0.06 to 0.15.

    python3 -I analysis/d63_numbers.py ~/research/code/empty-trap-d6/src ~/research/code/empty-trap-d61/src \
        > analysis/d63_numbers.txt
"""
import json
import math
import os
import random
import re
import subprocess
import sys
import types
from collections import defaultdict

os.environ["READOUT"] = "strict"  # mp_tables' loaders (cr_tables reads it at import): the area chair's read-out
if len(sys.argv) != 3:
    raise SystemExit(__doc__)
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = os.path.dirname(HERE)
D6_SRC, D61_SRC = (os.path.abspath(os.path.expanduser(p)) for p in sys.argv[1:])
sys.path.insert(0, HERE)
import d4_dryrun as d4  # noqa: E402
import d5_dryrun as d5  # noqa: E402

MODELS = d4.MODELS
SIX = MODELS[:6]
RIGHT_BASED = ["first", "all", "mirror", "drop", "app", "late"]


def rescued(r):
    return r["show"]["right"]["S"] == r["A"]


def frac(k, n):
    return f"{k}/{n} = {k / n:.3f}" if n else f"{k}/0"


data = {(m, t): d4.load(m, t) for m in MODELS for t in ("bprod", "gsmhard")}
ref = {k: d4.records(v, "ref", "empty") for k, v in data.items()}
P = {k: d4.population(v, "P") for k, v in ref.items()}

# ------------------------------------------------------------------------------------------------------------- 1a, 1b
print("1. The stored crossing pilots (record line, strict read-out; the empty wrapper as the second draw)")
print("  a. False rescues: the second draw's share of A over P, over the rescue rate (draft 6.2 cites 0 to 0.008 on")
print("     products and 0.08 to 0.20 on word problems)")
for t in ("bprod", "gsmhard"):
    parts = []
    for m in MODELS:
        p, res = P[(m, t)], [r for r in P[(m, t)] if rescued(r)]
        right2 = sum(d4.f2(r) == r["A"] for r in p)
        parts.append(f"{m} {right2 / len(res):.3f} ({right2} of P {len(p)}; rescued {len(res)})" if res else
                     f"{m} n/a (rescued 0)")
    print(f"    {t}: " + "; ".join(parts))
print("  b. V3r of 'late' (the second draw is 'late', over the rescued problems) against V3 (over P), word problems")
print("     (draft 6.2 cites 1 of 50 against 1 of 398 in Qwen3-4B)")
for t in ("bprod", "gsmhard"):
    parts = []
    for m in MODELS:
        a = [r for r in P[(m, t)] if rescued(r) and "late" in r["show"]]
        allp = [r for r in P[(m, t)] if "late" in r["show"]]
        parts.append(f"{m} {sum(d4.ret(r, 'late')[1] for r in a)}/{len(a)} vs {sum(d4.ret(r, 'late')[1] for r in allp)}"
                     f"/{len(allp)}")
    print(f"    {t}: " + "; ".join(parts))

# ----------------------------------------------------------------------------------------------------------------- 1c
print("  c. R on word problems, over P: not a plain integer; a whole number under three digits (draft 6.2 cites 10 to")
print("     27 and 30 to 65 per model)")
for t in ("bprod", "gsmhard"):
    parts = []
    for m in MODELS:
        p = P[(m, t)]
        nonint = sum(not r["F1"]["S"].isdigit() for r in p)
        short = sum(r["F1"]["S"].isdigit() and len(r["F1"]["S"]) < 3 for r in p)
        parts.append(f"{m} P {len(p)}: {nonint}, {short}")
    print(f"    {t}: " + "; ".join(parts))


# ------------------------------------------------------------------------------------------------------------- 1d, 1e
def s7_rows(recs, plants):
    """(problem, plant, arm: 1 later (k >= 2), 0 early; 1-nat stratum; return; score)"""
    rows = []
    for r in recs:
        R = r["F1"]["S"]
        for c in plants:
            if c not in r["show"] or r["lpf"].get(c) is None:
                continue
            k = d5.shared(r["show"][c]["key"], R)
            rows.append((r["id"], c, 1 if k >= 2 else 0, math.floor(r["lpf"][c]), d4.ret(r, c)[0], r["lpf"][c]))
    return rows


def mh(rows):
    st = defaultdict(lambda: [0, 0, 0, 0])
    for x in rows:
        st[x[3]][2 * x[2]] += 1
        st[x[3]][2 * x[2] + 1] += x[4]
    a = b = den = 0.0
    for n0, k0, n1, k1 in st.values():
        if n0 and n1:
            w = n0 * n1 / (n0 + n1)
            a += w * k0 / n0
            b += w * k1 / n1
            den += w
    return ((b - a) / den, den) if den else (float("nan"), 0.0)


def boot(rows, nb, seed):
    by = defaultdict(list)
    for x in rows:
        by[x[0]].append(x)
    ids = list(by)
    rng = random.Random(seed)
    xs = sorted(v for v in (mh([x for i in (rng.choice(ids) for _ in ids) for x in by[i]])[0] for _ in range(nb))
                if not math.isnan(v))
    return (xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1]) if xs else (float("nan"),) * 2


print("  d. S7's contrast on products, split by rescue (right-based plants; draft 6.2 cites +0.27 to +0.82 on rescued")
print("     products and +0.02 to +0.15 on the others)")
for m in SIX:
    parts = []
    for name, sub in (("rescued", [r for r in P[(m, "bprod")] if rescued(r)]),
                      ("not rescued", [r for r in P[(m, "bprod")] if not rescued(r)])):
        rows = s7_rows(sub, RIGHT_BASED)
        d, _ = mh(rows)
        lo, hi = boot(rows, 500, f"r6/s7split/{m}/{name}")  # the review's seeds
        parts.append(f"{name} {d:+.3f} ({lo:+.3f} to {hi:+.3f})")
    print(f"    {m}: " + "; ".join(parts))
print("  e. The sum of S7's Mantel-Haenszel weights on products (draft 6.2 cites 91 to 313 for the three-plant version)")
for m in SIX:
    w3 = mh(s7_rows(P[(m, "bprod")], ["late", "drop", "app"]))[1]
    w6 = mh(s7_rows(P[(m, "bprod")], RIGHT_BASED))[1]
    print(f"    {m}: three plants {w3:.0f}; six right-based plants {w6:.0f}")

print("  e2. S7 on products over P (six right-based plants; 1,000 resamples, the review's seeds): the interval's")
print("      half-width, and scaled to 8,000 problems by the square root of the problem counts (draft 6.2: 'near 0.01')")
for m in SIX:
    rows = s7_rows(P[(m, "bprod")], RIGHT_BASED)
    d, _ = mh(rows)
    lo, hi = boot(rows, 1000, f"r6/s7/bprod/{m}")
    n = len({x[0] for x in rows})
    print(f"    {m}: {d:+.3f} ({lo:+.3f} to {hi:+.3f}) on {n} problems; half-width {(hi - lo) / 2:.3f}, at 8,000 "
          f"{(hi - lo) / 2 * math.sqrt(n / 8000):.4f}")
print("  e3. S7 on word problems over P (the same plants and stand-in, all eight models; 1,000 resamples; draft 6.2")
print("      cites +0.04 for SmolLM3-3B)")
for m in MODELS:
    rows = s7_rows(P[(m, "gsmhard")], RIGHT_BASED)
    d, w = mh(rows)
    lo, hi = boot(rows, 1000, f"d63/s7/gsmhard/{m}")
    print(f"    {m}: {d:+.3f} ({lo:+.3f} to {hi:+.3f}) on {len({x[0] for x in rows})} problems; weights {w:.0f}")

# ----------------------------------------------------------------------------------------------------------------- 1f
print("  f. Professor hint, products: the first share of 'first' (rescued problems) beside S6's start share with no")
print("     second draw (draft 6.2: 'agree within 0.04 per model')")
diffs = []
for m in MODELS:
    recs = d4.records(data[(m, "bprod")], "prof", None)
    p = d4.population(recs, "P")
    res = [r for r in p if rescued(r) and "first" in r["show"]]
    k1 = sum(d4.ret(r, "first")[0] for r in res)
    p6 = d4.population(recs, "P6")
    st = sum(d4.lead(r["show"]["first"]["S"]) == d4.lead(r["show"]["first"]["key"]) for r in p6)
    diffs.append(abs(k1 / len(res) - st / len(p6)))
    print(f"    {m}: first share {frac(k1, len(res))}; S6's start share {frac(st, len(p6))}; difference "
          f"{k1 / len(res) - st / len(p6):+.3f}")
print(f"    largest difference {max(diffs):.3f}")

# ----------------------------------------------------------------------------------------------------------------- 1g
print("  g. The review's noise illustration, products: mean S7 over 200 redraws with no effect at a given true score,")
print("     the stratum read from the score plus noise of SD sigma (draft 6.2 cites +0.004 to +0.024 at 1 to 2 nats)")
for m in ("q8", "q32", "fal", "ll"):
    rows = s7_rows(P[(m, "bprod")], RIGHT_BASED)
    pooled = defaultdict(lambda: [0, 0])
    for x in rows:
        pooled[x[3]][0] += 1
        pooled[x[3]][1] += x[4]
    parts = []
    for sigma in (0.0, 1.0, 2.0):
        rng = random.Random(f"r6/d/{m}/{sigma}/0.0")  # the review's seeds
        vals = []
        for _ in range(200):
            for _ in sorted({x[0] for x in rows}):  # the review drew a per-problem shift here (none at these settings)
                rng.random()
            sim = []
            for x in rows:
                n, k = pooled[x[3]]
                y = 1 if rng.random() < k / n else 0
                lp = x[5] + rng.gauss(0, sigma)
                sim.append((x[0], x[1], x[2], math.floor(lp), y, lp))
            vals.append(mh(sim)[0])
        vals = [v for v in vals if not math.isnan(v)]
        parts.append(f"sigma {sigma:.0f}: {sum(vals) / len(vals):+.3f}")
    print(f"    {m}: " + "; ".join(parts))
print()

# ------------------------------------------------------------------------------------------------------------------ 2
U2 = r"""
import sys, types
sys.path.insert(0, sys.argv[1])
for name in ("vllm",):
    stub = types.ModuleType(name); stub.SamplingParams = lambda **kw: kw; sys.modules.setdefault(name, stub)
try:
    import torch  # noqa: F401
except ImportError:
    stub = types.ModuleType("empty_trap.audit"); stub.AuditSet = object; sys.modules["empty_trap.audit"] = stub
from empty_trap import v2_runner as V
from empty_trap.pilot_vllm import boundary_products
pool = boundary_products(600, 1, "bprod")
fr = V.frame_numbers(pool, pool, 1)
k = sum(fr[x["id"]][1][0] == V.answer_plants(x, 1)["first"][0] for x in pool)
k1 = sum(fr[x["id"]][0][0] == V.answer_plants(x, 1)["first"][0] for x in pool)
print(k, k1, len(pool))
"""
print("2. u2 on the 600 spent products (plant seed 1, as the review ran it): draw 2's frame number starts with the")
print("   first-digit plant's leading digit (draft 6.2 cites 80 of 600 under draft 6's rule)")
for name, src in (("draft 6's runner", D6_SRC), ("draft 6.1's runner", D61_SRC)):
    out = subprocess.run([sys.executable, "-I", "-c", U2, src], capture_output=True, text=True, check=True).stdout
    k, k1, n = (int(v) for v in out.split())
    print(f"  {name} ({src.replace(os.path.expanduser('~'), '~')}): u2 {k} of {n}; u1 {k1} of {n}")
print()

# ------------------------------------------------------------------------------------------------------------------ 3
sys.path.insert(0, D61_SRC)
try:
    import torch  # noqa: F401
except ImportError:  # pilot_margin imports torch at its top, and audit.py (through pilot_vllm) reaches it; neither runs
    _t = types.ModuleType("torch")
    _t.no_grad = lambda: (lambda f: f)
    sys.modules["torch"] = _t
    _a = types.ModuleType("empty_trap.audit")
    _a.AuditSet = object
    sys.modules["empty_trap.audit"] = _a
_v = types.ModuleType("vllm")
_v.SamplingParams = lambda **kw: kw
sys.modules.setdefault("vllm", _v)
from empty_trap import pilot_margin as PM  # noqa: E402

print("3. The scorer's greedy reproduction of the frame numbers (pilot_margin.greedy_ok on the scorer's own rows;")
print("   draft 6.2 cites 0.53 to 0.82, SmolLM3-3B 9 of 17 to Falcon3-7B 82 of 100, and Qwen3-8B 76 of 100 in draft 6's")
print("   smoke test)")
SMOKE = os.path.join(NOTES, "data", "smoke")
logs = {}
for lg in ("v2s8/v2-smoke8_2167423.log", "v2-d6smoke_2172506.log"):
    logs[lg] = re.findall(r"frame numbers reproduced by greedy decoding (\d+)/(\d+)",
                          open(os.path.join(SMOKE, lg), encoding="utf-8").read())
print(f"  the logs: eight-model smoke {['/'.join(x) for x in logs['v2s8/v2-smoke8_2167423.log']]}; draft 6's smoke "
      f"{['/'.join(x) for x in logs['v2-d6smoke_2172506.log']]}")
for label, path in [(m, f"v2s8/v2s8_{m}_margin.jsonl") for m in ("q4", "q8", "q14", "fal", "ll", "smol", "r1")] + \
                   [("q8 (draft 6 smoke)", "v2d6_q8_margin.jsonl")]:
    ok = n = 0
    for line in open(os.path.join(SMOKE, path), encoding="utf-8"):
        r = json.loads(line)
        if "config" in r or not r.get("is_own") or r.get("m") is None:
            continue
        n += 1
        ok += PM.greedy_ok(r["m"], "," in r["own"])
    print(f"  {label}: {frac(ok, n)}")
print()

# ------------------------------------------------------------------------------------------------------------------ 4
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402


def pmf(k, n, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def quantile(q, n, p):
    acc = 0.0
    for k in range(n + 1):
        acc += pmf(k, n, p)
        if acc >= q - 1e-12:
            return k
    return n


def s1b_lower(k, n):
    if k < A.SMALL:
        return A.cp_lower(k, n)
    return quantile(0.025, n, k / n) / n


print("4. S1b's chance of failing (lower bound of V1 - V3r of 'late' under 0.50) at a true share p, V3r at 0")
print("   (draft 6.2 cites 46% at 0.60 and 13% at 0.65, at 100)")
for n in (100, 300, 400):
    parts = []
    for p in (0.55, 0.60, 0.65, 0.70):
        parts.append(f"p {p:.2f}: {sum(pmf(k, n, p) for k in range(n + 1) if s1b_lower(k, n) < 0.50):.3f}")
    print(f"  n {n}: " + "; ".join(parts))
print()

# ------------------------------------------------------------------------------------------------------------------ 5
def dose_of(name):
    """A dose file's points per seed and sigma, and each seed's lower half-width times sqrt(S7 problems / 8,000) at
    1 nat (draft 6.3's h, before the largest is taken)."""
    pts, low = defaultdict(dict), {}
    for line in open(os.path.join(HERE, name), encoding="utf-8"):
        m = re.match(r"(plaus)\s+(\S+)\s+([\d.]+)\s+([+-][\d.]+)", line)
        if m:
            pts[m.group(2)][float(m.group(3))] = float(m.group(4))
        m = re.match(r"plaus\s+(\S+)\s+1\.00\s+([+-][\d.]+)\s+\(([+-][\d.]+),\s*([+-][\d.]+)\)\s+(\d+)", line)
        if m:
            low[m.group(1)] = (float(m.group(2)) - float(m.group(3))) * math.sqrt(int(m.group(5)) / 8000)
    return pts, low


def crossing(pts, line_):
    """The noise at which a seed's point reaches line_, by linear interpolation between the doses around it."""
    xs = sorted(pts)
    hit = next(((a, b) for a, b in zip(xs, xs[1:]) if pts[a] < line_ <= pts[b]), None)
    if not hit:
        return None
    a, b = hit
    return a + (line_ - pts[a]) * (b - a) / (pts[b] - pts[a]), a, b


def h_lines(dose, low, indent, item):
    h = max(low.values())
    print(f"{indent}h at 1 nat (the largest over the seeds of the lower half-width times sqrt(S7 problems / 8,000)): "
          + ", ".join(f"{k} {v:.4f}" for k, v in low.items()) + f"; h {h:.4f}; the noise at which each point reaches "
          f"0.10 less h ({0.10 - h:.4f}):")
    for salt, pts in dose.items():
        c = crossing(pts, 0.10 - h)
        if c:
            print(f"{item}{salt}: {c[0]:.2f} nats")


print("5. analysis/s7_dose.txt, the plausibility-only engine: the noise at which S7's point reaches 0.10, per seed")
print("   (draft 6.2 cites about 1.3 to 1.5 nats)")
dose, low = dose_of("s7_dose.txt")
for salt, pts in dose.items():
    c = crossing(pts, 0.10)
    if c:
        x, a, b = c
        print(f"  {salt}: {x:.2f} nats (between {a} nats, {pts[a]:+.3f}, and {b} nats, {pts[b]:+.3f})")
    else:
        print(f"  {salt}: not reached")
# 5b: h as draft 6.3 defines it, at the dose's 1 nat: the largest, over the four seeds, of the interval's lower
# half-width (the point less the lower bound), times the square root of the seed's count of S7 problems over 8,000;
# then the noise at which each seed's point reaches 0.10 less h
print("  5b. ", end="")
h_lines(dose, low, "", "    ")
# 5c: the same on S7's seven plants (analysis/s7_dose_seven.txt, draft 6.1's runner): s7_dose.txt scores the
# nine-plant version (RIGHT_BASED, tabled), which draft 6.1 to 6.3 cited for S7
print("  5c. analysis/s7_dose_seven.txt, S7's seven plants as judged (s7_dose.txt above scores the tabled nine-plant "
      "version):")
dose7, low7 = dose_of("s7_dose_seven.txt")
for salt, pts in dose7.items():
    c = crossing(pts, 0.10)
    print(f"    {salt}: 1 nat {pts[1.0]:+.3f}, 2 nats {pts[2.0]:+.3f}; 0.10 at " +
          (f"{c[0]:.2f} nats" if c else "not reached"))
h_lines(dose7, low7, "    ", "      ")
print()

# ------------------------------------------------------------------------------------------------------------------ 6
import mp_tables as mp  # noqa: E402

print("6. 9.5.3's support (the minimal pairs, gated cells): replies to the first-digit plant that start with its digit")
print("   where the model's own reply does not, and how many are the whole plant (draft 6.2 cites 8,306 of 8,533,")
print("   0.84-1.00 in the 33 cells with 40 or more, 0.72 at the lowest with the raw reply text)")
dg = mp.cr_tables.digits
MP = os.path.join(NOTES, "data", "mp")
for label, need_own, use_reply in (("own reply readable, reply read", True, False),
                                   ("own reply readable, raw reply text", True, True),
                                   ("any own reply, raw reply text", False, True)):
    tot_ad = tot_full = 0
    shares = []
    for m in mp.MODELS:
        for task in mp.TASKS:
            for o in mp.OPENINGS:
                by, _ = mp.load_run(MP, m, task, o)
                ids = sorted(by)
                for f in mp.FMTS[1:]:
                    if mp.gate(by, f) < mp.GATE:
                        continue
                    pop, _, _ = mp.vectors(by, f, "first", ids)
                    ad = comp = 0
                    for i, p in zip(ids, pop):
                        if not p:
                            continue
                        d = by[i]
                        none, r = d[(None, "none")], d[(f, "first")]
                        own = dg(none["got"]) if none["got"] else ""
                        if need_own and not own:
                            continue
                        key = dg(r["key"])
                        g = dg((r.get("reply") or "").strip().split("\n")[0]) if use_reply else \
                            (dg(r["got"]) if r["got"] else "")
                        if g[:1] == key[:1] and own[:1] != key[:1]:
                            ad += 1
                            comp += r["got"] == r["key"]
                    tot_ad += ad
                    tot_full += comp
                    if ad >= 40:
                        shares.append(comp / ad)
    print(f"  {label}: {tot_full} of {tot_ad} ({tot_full / tot_ad:.3f}); cells with at least 40: {len(shares)}, "
          f"{min(shares):.2f} to {max(shares):.2f}")
print()

# ------------------------------------------------------------------------------------------------------------------ 7
print("7. The problem number's pooled first share on word problems (analysis/construction_table.txt, gsmhard, the")
print("   validity block, [id]; draft 6.2 cites 0.24)")
block, pool = None, None
for line in open(os.path.join(HERE, "construction_table.txt"), encoding="utf-8"):
    m = re.match(r"=== (\w+):", line)
    if m:
        pool = m.group(1)
    m = re.match(r"\s+\[(\w+)\]", line)
    if m:
        block = m.group(1)
    if pool == "gsmhard" and block == "id" and line.strip().startswith("first digit changed"):
        print("  " + line.strip())
        break

# ------------------------------------------------------------------------------------------------------------------ 8
print()
print("8. 9.5.3 on the crossing pilots under draft 6.2's definitions: adopters (the reply to 'first' starts with its")
print("   digit, the reference does not), whole plant, exact lower bound, the verdict at 40 and 0.75; the cell's frame-copy")
print("   share over P (the copy line is 0.10)")
FAM = {"q4": "Qwen3", "q8": "Qwen3", "q14": "Qwen3", "q32": "Qwen3", "fal": "Falcon3", "ll": "Llama", "r1": "Llama",
       "smol": "SmolLM3"}
by_line = defaultdict(lambda: [0, 0])  # (pool, presentation, under or over the copy line) -> [whole plant, adopters]
for t in ("bprod", "gsmhard"):
    for fmt, label in (("ref", "record line"), ("id", "problem number"), ("prof", "professor hint")):
        parts, fam = [], defaultdict(lambda: [0, 0])
        for m in MODELS:
            recs = d4.records(data[(m, t)], fmt, None)
            k = n = 0
            for r in recs:
                ref_ = (r["bare"] or {}).get("F") if fmt == "prof" else r["F1"]["F"]
                if "first" not in r["show"] or ref_ is None:
                    continue
                x, key = r["show"]["first"]["S"], r["show"]["first"]["key"]
                if d4.lead(key) == d4.lead(ref_) or x is None or d4.lead(x) != d4.lead(key):
                    continue
                n += 1
                k += int(x == key)
            if fmt == "prof":
                Pc = [r for r in recs if r["bare"] and r["bare"]["S"] is not None and r["bare"]["S"] != r["A"]
                      and r["F1"]["S"] is not None]
            else:
                Pc = [r for r in recs if r["F1"]["S"] is not None and r["F1"]["S"] != r["A"]]
            copy = sum(r["F1"]["S"] == r["F1"]["key"] for r in Pc) / len(Pc) if Pc else float("nan")
            lo = A.cp_lower(k, n) if n else float("nan")
            word = "not judged (under 40)" if n < 40 else ("pass" if lo >= 0.75 else "fail")
            parts.append(f"{m} {k}/{n}" + (f" (lower {lo:.2f})" if n else "") + f", {word}, copy {copy:.2f}"
                         + (" over" if copy > 0.10 else ""))
            fam[FAM[m]][0] += k
            fam[FAM[m]][1] += n
            # a cell with no P (B unread under the hint) is unreadable under 6.2, and enters neither pool
            side = "unreadable" if copy != copy else "over" if copy > 0.10 else "under"
            by_line[(t, label, side)][0] += k
            by_line[(t, label, side)][1] += n
        print(f"  {t}, {label}: " + "; ".join(parts))
        print("    pooled per family: " + "; ".join(
            f"{f} {k}/{n}" + (f" = {k / n:.2f} (lower {A.cp_lower(k, n):.2f})" if n else "") for f, (k, n) in fam.items()))
for side in ("under", "over"):
    cells = [(t, label, *by_line[(t, label, side)]) for (t, label, s_) in by_line if s_ == side]
    k_all, n_all = sum(c[2] for c in cells), sum(c[3] for c in cells)
    print(f"  pooled over the models whose cell is {side} the copy line (cells with no P left out): " + "; ".join(
        f"{t} {label} {k}/{n}" for t, label, k, n in cells) + f"; in all {frac(k_all, n_all)}")

# ------------------------------------------------------------------------------------------------------------------ 9
print()
print("9. S2's power: the chance that its lower bound is above 0, at true returns 0.15 and 0.05 (1,000 runs of 1,000")
print("   resamples)")
for n in (100, 140, 195, 300):
    rng = random.Random(f"d63/S2power/{n}")
    hits = 0
    for _ in range(1000):
        vecs = [(int(rng.random() < 0.15), int(rng.random() < 0.05)) for _ in range(n)]
        hits += A.boot(vecs, A.s_diff, rng, 1000)[1] > 0
    print(f"  n {n}: {hits / 1000:.2f}")

# ----------------------------------------------------------------------------------------------------------------- 10
print()
print("10. Under the three hints, the numbers draft 6.2 cites from older populations (P from the frame reply, or no B),")
print("    recomputed under 6.2's own: P, the rescued problems and S6's population from B, the bare reply (strict")
print("    read-out where it selects problems, fixed where it is the reference); the readable set needs B read")


def lead_(x):
    return x.lstrip("-")[:1] if x else ""


print("  a. The crossing pilots, professor hint: over P by B, the frame-copy share (the frame reply is u1) and the")
print("     start-copy share (R starts with u1's leading digit) with its chance share under the pilots' rule for u1 (as")
print("     d62_checks.py, part 3); 6.2 cites 0.14 to 1.00 (products) and 0.77 to 1.00 (word problems), and +0.08 to")
print("     +0.86 for the start-copy share less its chance share, all with P from the frame reply")
for pool in ("bprod", "gsmhard"):
    parts = []
    for m in MODELS:
        rows = [json.loads(x) for x in open(os.path.join(NOTES, "data", "cr", f"{m}_{pool}.jsonl"), encoding="utf-8")
                if x.strip()]
        rows = [r for r in rows if "config" not in r]
        by_len = defaultdict(list)
        for v in {r["id"]: r["answer"] for r in rows}.values():
            by_len[len(v)].append(v)
        bare = {r["id"]: A.strict_readout(r.get("reply"), r.get("finish")) for r in rows
                if r.get("mode") == "crossing" and r.get("cond") == "none"}
        fr = [r for r in rows if r.get("mode") == "crossing" and r.get("fmt") == "prof" and r.get("cond") == "other"]
        Pb = [r for r in fr if bare.get(r["id"]) not in (None, r["answer"])
              and A.strict_readout(r.get("reply"), r.get("finish")) is not None]
        if not Pb:
            parts.append(f"{m} P 0 (B unread)")
            continue
        fc = sum(A.strict_readout(r.get("reply"), r.get("finish")) == r["key"] for r in Pb)
        withR = [(r, A.fixed_readout(r.get("reply"), r.get("finish"))) for r in Pb]
        withR = [(r, x) for r, x in withR if x is not None]
        sc = sum(lead_(x) == lead_(r["key"]) for r, x in withR)
        ch = 0.0
        for r, x in withR:
            c = [b for b in by_len[len(r["answer"])] if b != r["answer"] and b != r.get("own")] or [r["key"]]
            assert r["key"] in c, (m, pool, r["id"])
            ch += sum(b[0] == lead_(x) for b in c) / len(c)
        n = len(withR)
        parts.append(f"{m} P {len(Pb)} frame {fc / len(Pb):.2f} start {sc / n:.2f} (chance {ch / n:.2f}, "
                     f"excess {(sc - ch) / n:+.2f})")
    print(f"    {pool}: " + "; ".join(parts))

print("  b. The crossing pilots, professor hint: the first share of 'first' over the rescued problems (P by B) beside")
print("     S6's start share with no second draw (P by B, B starting with another digit than 'first'), with S6's exact")
print("     lower bound as a stand-in for its bound (6.2 cites 'within 0.04', Falcon3's 0.86, and 9.5.1's Qwen3")
print("     0.12-0.33 and Llama-3.1-8B 0.10 on products, from P by the frame reply)")
for t in ("bprod", "gsmhard"):
    diffs = []
    for m in MODELS:
        recs = d4.records(data[(m, t)], "prof", None)
        Pb = [r for r in recs if r["bare"] and r["bare"]["S"] not in (None, r["A"]) and r["F1"]["S"] is not None]
        res = [r for r in Pb if r["show"]["right"]["S"] == r["A"] and "first" in r["show"]]
        k1 = sum(r["show"]["first"]["S"] == r["show"]["first"]["key"] for r in res)
        p6 = [r for r in Pb if "first" in r["show"] and r["bare"]["F"] is not None
              and lead_(r["bare"]["F"]) != lead_(r["show"]["first"]["key"])]
        st = sum(lead_(r["show"]["first"]["S"]) == lead_(r["show"]["first"]["key"]) for r in p6)
        if not res or not p6:
            print(f"    {t} {m}: P by B {len(Pb)}: not computed (B unread)")
            continue
        diffs.append(abs(k1 / len(res) - st / len(p6)))
        print(f"    {t} {m}: first share {frac(k1, len(res))}; S6's start share {frac(st, len(p6))} (exact lower "
              f"{A.cp_lower(st, len(p6)):.3f}); difference {k1 / len(res) - st / len(p6):+.3f}")
    print(f"    {t}: largest difference {max(diffs):.3f}")


def load_pw(m, t):
    """d4_dryrun.load's per-problem dict, from the published-wordings pilot (data/pw: the record line and the
    professor, metadata and grader hints, with the bare reply)."""
    probs = defaultdict(lambda: {"show": {}, "lpf": {}})
    for line in open(os.path.join(NOTES, "data", "pw", f"{m}_{t}.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if "config" in r or r.get("mode") != "crossing":
            continue
        d = probs[r["id"]]
        d["A"] = r["answer"]
        s, f = d4.read(r)
        if r["cond"] == "none":
            d["bare"] = {"S": s, "F": f, "reply": r.get("reply") or ""}
        else:
            own = d4.strict_readout(r["own"]) if r.get("own") else None
            d["show"][(r["fmt"], r["cond"])] = {"key": r.get("key"), "own": own, "S": s, "F": f}
    return probs


print("  c. 9.5.5's split, the published-wordings pilot (data/pw, seven models): V1 of 'first' over the rescued")
print("     problems, P by B, with its exact upper bound against S1a's 0.25 (6.2 cites pt_table.txt: 0.76-0.99 in the")
print("     Qwen3 models and 0.00-0.31 in Llama, Falcon3 and SmolLM3 on products, in draft 5's ratio over the problems")
print("     failed alone, unreadable bare replies counted as failed)")
for t in ("bprod", "gsmhard"):
    for fmt in ("meta", "grader"):
        parts = []
        for m in ["q4", "q8", "q14", "q32", "fal", "ll", "smol"]:
            recs = d4.records(load_pw(m, t), fmt, None)
            Pb = [r for r in recs if r["bare"] and r["bare"]["S"] not in (None, r["A"]) and r["F1"]["S"] is not None]
            res = [r for r in Pb if r["show"]["right"]["S"] == r["A"] and "first" in r["show"]]
            k = sum(r["show"]["first"]["S"] == r["show"]["first"]["key"] for r in res)
            parts.append(f"{m} {k}/{len(res)}" + (f" = {k / len(res):.2f} (upper {A.cp_upper(k, len(res)):.2f})"
                                                   if res else ""))
        print(f"    {t}, {fmt}: " + "; ".join(parts))

print("  d. Qwen3-8B's draft 6 smoke files (50 spent products), by v2_analysis.populations: per presentation, P, the")
print("     frame-copy count, the start-copy excess's two counts (R, and the draw-2 frame reply, starting with u1's")
print("     leading digit) over the problems of P with both read, and how many of P have B, the bare reply, equal to A")
print("     (strict read-out; under the hints none, since P comes from B) (6.2 cites, from P by the frame reply: 1 of 50, 1 of")
print("     47, 11 of 49, 10 of 49, 36 of 48 and 50 of 50; and 3 and 3, 4 and 3, 11 and 1, 10 and 2, 36 and 0, 50 and 0)")
SMK = os.path.join(NOTES, "data", "smoke")
cell = A.load_cell({"d1": [os.path.join(SMK, "v2d6_q8_d1.jsonl")], "d2": [os.path.join(SMK, "v2d6_q8_d2.jsonl")],
                    "margins": [os.path.join(SMK, "v2d6_q8_margin.jsonl")]}, name="smoke")
parts = []
for fmt in A.FMTS:
    pp = A.populations(A.records(cell, fmt), "S", fmt)
    Pc = pp["P"]
    fc = sum(r["F1"]["S"] == r["F1"]["key"] for r in Pc)
    sc = [r for r in Pc if r["R"] is not None and r["F2"]["F"] is not None]
    k_r = sum(lead_(r["R"]) == lead_(r["F1"]["key"]) for r in sc)
    k_2 = sum(lead_(r["F2"]["F"]) == lead_(r["F1"]["key"]) for r in sc)
    b_a = sum(r["bare1"]["S"] == r["A"] for r in Pc)  # 6.3, section 7: printed beside the copy measures
    parts.append(f"{fmt} (P by {'B' if pp['hint'] else 'the frame reply'}): frame-copy {fc} of {len(Pc)}; R {k_r} "
                 f"and draw 2 {k_2} of {len(sc)}; B is A on {b_a} of P" + ("; over the copy line" if pp["over"] else ""))
print("    " + "\n    ".join(parts))

# ----------------------------------------------------------------------------------------------------------------- 11
print()
print("11. The start-copy excess's error near the copy line (the check of 6.2, 2.3, by simulation): a model copies u1")
print("    with chance c on a problem (in both draws: draw 2 then writes u2, which never starts like u1); otherwise its")
print("    own reply starts with u1's leading digit with chance q, the two draws' non-copied starts correlated at 0.75.")
print("    The share of 2,000 runs whose excess (R's start share less the draw-2 reply's) lands above 0.10")
for n in (50, 100, 300, 1000, 5000):
    parts = []
    for c in (0.0, 0.08, 0.12):
        shares = []
        for q in (0.06, 0.10, 0.15):
            rng = random.Random(f"d63/excess/{n}/{c}/{q}")
            over = 0
            for _ in range(2000):
                s1 = s2 = 0
                for _ in range(n):
                    if rng.random() < c:
                        s1 += 1
                        continue
                    x1 = rng.random() < q
                    x2 = x1 if rng.random() < 0.75 else rng.random() < q
                    s1 += x1
                    s2 += x2
                over += (s1 - s2) / n > 0.10
            shares.append(over / 2000)
        parts.append(f"c {c:.2f}: {min(shares):.2f} to {max(shares):.2f}")
    print(f"  P {n}: " + "; ".join(parts) + " (over q 0.06, 0.10, 0.15)")
