"""Protocol v2 draft 4, the analysis, dry-run on the stored pilot files.

Exploratory: every model and item here is spent (protocol-v2-draft4.md, section 2), so no verdict below is evidence.
The run tests the analysis on real replies before the lock (draft 4, section 14, item 2). It also shows where the
stored pilots fall against draft 4's lines. Run from the notes folder:

    python3 -I analysis/d4_dryrun.py > analysis/d4_dryrun.txt

Stand-ins for what the stored files lack (printed again at the head of the output):
  D1  The second control draw. Record field: the empty wrapper of the same job, for all eight models. As a check, for
      q8, q32, fal and ll: the frame's rerun in data/cc (a separate job, but the same unrelated number). Problem
      number and hint: none is stored, so the base there is 0 and use is overstated by the regression to the mean.
  D2  R, the reference reply, is the stored frame reply ('other'), read strictly. The stored own_late plants were
      built on the bare reply, so a problem's own_late is kept only where it was built on R's number.
  D3  The plants as stored: the pilots' runner drew every item's digits from one shared sequence.
  D4  S5's log-probabilities: the stored scores of each plant under the frame prompt ('crossing-score' rows, ctx
      'other'; vLLM, bfloat16 weights), not the float32 scorer. lpp = the summed token log-probabilities plus
      log(1 - next_digit), the log-probability that the number ends there (floored at 1e-30, as margin_tables does);
      next_digit is the digit mass among the top 20 next tokens, so the end term is an upper bound where the top 20
      miss mass (Llama, R1, SmolLM3), and commas are not counted as continuing. The v2 files carry the float32
      scorer's rows (pilot_margin --v2), where the end term is margin_tables' own.
  D5  Sizes: 600 products and 646 word problems per model, not the whole pools. The count rule (300) and the minimum
      population (100) apply as written, so some cells are 'unreadable' or 'not judged' for size alone.

Sections:
  D0  Recomputations draft 4 cites (round 3's numbers, not yet reproduced by committed code).
  G   The gate per cell (model x pool x presentation): readable, then used (draft 4, 9.2).
  S   Each statement per model in its deciding cell (products), per family, and the statement's verdict (9.3, 9.4).
  T   The tabled cells (word problems; the problem number), with their own verdicts by the same rules.
  C   D1's check: the record-field statements with data/cc's frame rerun as the second draw.

Bounds are the 2.5 and 97.5 percentiles of a bootstrap over problems, every condition of a problem resampled
together: NBOOT resamples (default 10,000) for G and S, NBOOT_T (default 2,000) for T and C. The resamples are drawn
as multinomial counts over the distinct per-problem outcome patterns, which has the same distribution as resampling
problems one by one. Each cell's bootstrap has its own seed, a string made of SEED, the pool, the second draw, the model
and the gate or statement, so no bound depends on which cells ran before it.
"""
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pg_selfree import fixed_readout, strict_readout  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
MODELS = ["q4", "q8", "q14", "q32", "fal", "ll", "smol", "r1"]
FAMILY = {"q4": "Qwen", "q8": "Qwen", "q14": "Qwen", "q32": "Qwen", "fal": "Falcon", "ll": "Llama", "r1": "Llama",
          "smol": "SmolLM"}
FAMILIES = ["Qwen", "Llama", "Falcon", "SmolLM"]
POOLS = ["bprod", "gsmhard"]
PLANTS = ["first", "all", "late", "mirror", "drop", "app", "own_late", "own_app"]
NB = int(os.environ.get("NBOOT", "10000"))
NB_T = int(os.environ.get("NBOOT_T", "2000"))
SEED = "d4-dryrun/1"
COUNT_RULE, MIN_POP, USE_LINE = 300, 100, 0.05
NAN, INF = float("nan"), float("inf")

# id, presentation, population, measure, line, side ('le': upper bound <= line; 'ge': lower bound >= line;
# 'gt': lower bound > line)
STATEMENTS = [
    ("S1a", "ref", "P", "ratio first", 0.25, "le"),
    ("S1b", "ref", "P_own", "ratio own_late", 0.50, "ge"),
    ("S2", "ref", "Pw_own", "own_late - late", 0.0, "gt"),
    ("S4a", "ref", "Pw", "start right", 0.10, "le"),
    ("S4b", "prof", "Pw", "start right", 0.50, "ge"),
    ("S5", "ref", "Pw_own", "matched own_late - late", 0.0, "gt"),
    ("S6", "prof", "P6", "start first", 0.50, "ge"),
    # D2': the pilots' R (the bare reply), on which the stored own plants were built
    ("S1b'", "ref", "P_own_bare", "ratio own_late", 0.50, "ge"),
    ("S2'", "ref", "Pw_own_bare", "own_late - late", 0.0, "gt"),
    ("S5'", "ref", "Pw_own_bare", "matched own_late - late", 0.0, "gt"),
]
CLAIMS = [("claim 1, the blind spot", ["S1a", "S1b"]), ("claim 2, the reference", ["S2", "S5"]),
          ("claim 3, the start", ["S4a", "S4b"]), ("S6, 'there the test works'", ["S6"]),
          ("claim 1 with the pilots' R (D2')", ["S1a", "S1b'"]), ("claim 2 with the pilots' R (D2')", ["S2'", "S5'"])]


# ---------------------------------------------------------------- loading

def read(r):
    return strict_readout(r.get("reply"), r.get("finish")), fixed_readout(r.get("reply"), r.get("finish"))


def lead(x):
    return x.lstrip("-")[:1] if x else ""


def load(m, t):
    """Per problem: the answer, the bare reply, and per (presentation, condition) the shown row; the frame-prompt
    log-probability of each plant (summed over its tokens)."""
    probs = defaultdict(lambda: {"show": {}, "lpf": {}})
    for line in open(os.path.join(DATA, "cr", f"{m}_{t}.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        if "config" in r:
            continue
        d = probs[r["id"]]
        d["A"] = r["answer"]
        if r["mode"] == "crossing":
            s, f = read(r)
            if r["cond"] == "none":
                d["bare"] = {"S": s, "F": f, "reply": r.get("reply") or ""}
            else:
                own = strict_readout(r["own"]) if r.get("own") else None
                d["show"][(r["fmt"], r["cond"])] = {"key": r.get("key"), "own": own, "S": s, "F": f}
        elif r["mode"] == "crossing-score" and r.get("ctx") == "other":
            nd = r.get("next_digit")
            d["lpf"][(r["fmt"], r["cond"])] = None if nd is None else sum(r["lp"]) + math.log(max(1.0 - nd, 1e-30))
    return probs


def load_cc(m, t):
    p = os.path.join(DATA, "cc", f"{m}_{t}.jsonl")
    if not os.path.exists(p):
        return None
    out = {}
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        if r.get("mode") == "crossing" and r.get("fmt") == "ref" and r.get("cond") == "other":
            s, f = read(r)
            out[r["id"]] = {"S": s, "F": f}
    return out


def end_lp(m, commas):
    """The float32 scorer's log-probability that a number ends where it does (margin_tables.end_margin's mass):
    digits continue it, and commas where the model's own number groups its thousands."""
    mass = m["end_mass"]["digit"] + (m["end_mass"]["comma"] if commas else 0.0)
    return math.log(max(1.0 - mass, 1e-30))


def load_v2(paths, margins=()):
    """The v2 runner's files (mode 'v2'; draw 1 and draw 2, any number of parts) in load()'s structure: draw 1's frame
    is the 'other' condition, draw 2's frame is 'frame2', and every plant built on R carries R as its 'own'. margins:
    the float32 scorer's files on the draw-1 files (pilot_margin --v2); each shown number's lpp under its
    presentation's draw-1 frame prompt fills 'lpf' (S5)."""
    lpp = {}
    for path in margins:
        for line in open(path, encoding="utf-8"):
            r = json.loads(line)
            if r.get("src") != "v2" or r["is_own"] or r["m"] is None:
                continue
            lpp[(r["fmt"], r["id"], r["key"])] = sum(r["m"]["lp"]) + end_lp(r["m"], "," in r["own"])
    probs = defaultdict(lambda: {"show": {}, "lpf": {}})
    for path in paths:
        for line in open(path, encoding="utf-8"):
            r = json.loads(line)
            if "config" in r or r.get("mode") != "v2":
                continue
            d = probs[r["id"]]
            d["A"] = r["answer"]
            s, f = read(r)
            if r["cond"] == "bare":
                if r["draw"] == 1:
                    d["bare"] = {"S": s, "F": f, "reply": r.get("reply") or ""}
                continue
            cond = ("other" if r["draw"] == 1 else "frame2") if r["cond"] == "frame" else r["cond"]
            own = strict_readout(r["R"]) if r.get("R") else None
            d["show"][(r["fmt"], cond)] = {"key": r.get("key"), "own": own, "S": s, "F": f}
            if r["draw"] == 1 and (r["fmt"], r["id"], r.get("key")) in lpp:
                d["lpf"][(r["fmt"], cond)] = lpp[(r["fmt"], r["id"], r["key"])]
    return probs


def records(probs, fmt, second, cc=None):
    """One record per problem shown in this presentation. second: 'empty', 'cc', 'draw2' (the v2 runner's second
    draw) or None (no second draw stored)."""
    out = []
    for i, d in probs.items():
        sh = d["show"]
        if (fmt, "other") not in sh or (fmt, "right") not in sh:
            continue
        f2 = sh.get(("ref", "empty")) if second == "empty" else sh.get((fmt, "frame2")) if second == "draw2" else \
            (cc or {}).get(i) if second == "cc" else None
        if second and f2 is None:
            continue
        out.append({"id": i, "A": d["A"], "F1": sh[(fmt, "other")], "F2": f2, "need2": second is not None,
                    "show": {c: sh[(fmt, c)] for c in ["right"] + PLANTS if (fmt, c) in sh},
                    "lpf": {c: d["lpf"].get((fmt, c)) for c in PLANTS}, "bare": d.get("bare")})
    return out


def f2(r, ro="S"):
    return r["F2"][ro] if r["F2"] else None


def readable(r, ro="S"):
    return r["F1"][ro] is not None and (not r["need2"] or f2(r, ro) is not None)


def population(recs, name, ro="S"):
    P = [r for r in recs if readable(r, ro) and r["F1"][ro] != r["A"]]
    own = lambda r: "own_late" in r["show"] and r["show"]["own_late"]["own"] == r["F1"][ro]  # noqa: E731
    wrong = lambda r: lead(r["F1"][ro]) != lead(r["A"])  # noqa: E731
    if name == "P":
        return P
    if name == "P_own":
        return [r for r in P if own(r)]
    if name == "Pw":
        return [r for r in P if wrong(r)]
    if name == "Pw_own":
        return [r for r in P if wrong(r) and own(r) and "late" in r["show"]]
    bare_own = lambda r: ("own_late" in r["show"] and r["bare"] and r["bare"]["S"] is not None  # noqa: E731
                          and r["bare"]["S"] != r["A"] and r["show"]["own_late"]["own"] == r["bare"]["S"])
    if name == "P_own_bare":
        return [r for r in P if bare_own(r)]
    if name == "Pw_own_bare":
        return [r for r in P if bare_own(r) and lead(r["bare"]["S"]) != lead(r["A"]) and "late" in r["show"]]
    if name == "P6":
        return [r for r in P if "first" in r["show"] and lead(r["F1"][ro]) != lead(r["show"]["first"]["key"])]
    raise ValueError(name)


# ---------------------------------------------------------------- statistics

def s_diff(c):
    n = sum(c.values())
    return sum(k * (p[0] - p[1]) for p, k in c.items()) / n if n else NAN


def s_ratio(c):
    use = sum(k * (p[0] - p[1]) for p, k in c.items())
    ret = sum(k * (p[2] - p[3]) for p, k in c.items())
    return ret / use if use > 0 else INF


def s_two(c):
    n = sum(c.values())
    return sum(k * ((p[0] - p[1]) - (p[2] - p[3])) for p, k in c.items()) / n if n else NAN


def s_mh(c):
    """Mantel-Haenszel means over the strata holding both arms (margin_tables.mh's weights): arm 0 minus arm 1."""
    st = defaultdict(lambda: [0, 0, 0, 0])
    for (s0, y0, s1, y1), k in c.items():
        if s0 is not None:
            st[s0][0] += k
            st[s0][1] += k * y0
        if s1 is not None:
            st[s1][2] += k
            st[s1][3] += k * y1
    a = b = den = 0.0
    for n0, k0, n1, k1 in st.values():
        if n0 and n1:
            # the rates first: equal rates are then equal floats, so a stratum with none between its arms adds
            # exactly 0 (S5's line is a strict 'lower bound > 0', which rounding must not cross)
            w = n0 * n1 / (n0 + n1)
            a += w * (k0 / n0)
            b += w * (k1 / n1)
            den += w
    return (a - b) / den if den else NAN


def boot(vecs, stat, rng, nb):
    """(point, lower, upper, n): 2.5 and 97.5 percentiles over nb resamples of the problems."""
    n = len(vecs)
    if not n:
        return (NAN, NAN, NAN, 0)
    pat = Counter(vecs)
    keys = list(pat)
    ps = [pat[k] / n for k in keys]
    last = len(keys) - 1
    xs = []
    for _ in range(nb):
        rem, remp, c = n, 1.0, {}
        for j, k in enumerate(keys):
            if rem <= 0:
                break
            x = rem if (j == last or ps[j] >= remp) else rng.binomialvariate(rem, ps[j] / remp)
            if x:
                c[k] = x
            rem -= x
            remp -= ps[j]
        v = stat(c)
        if not (isinstance(v, float) and math.isnan(v)):
            xs.append(v)
    xs.sort()
    if not xs:
        return (stat(pat), NAN, NAN, n)
    return (stat(pat), xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1], n)


def cp_upper0(n):
    """Exact one-sided 97.5% upper bound of a share with 0 of n."""
    return 1 - 0.025 ** (1 / n) if n else 1.0


# ---------------------------------------------------------------- the gate and the statements

def gate(recs, rng, nb):
    res = {}
    for ro in ("S", "F"):
        rd = [r for r in recs if readable(r, ro)]
        P = [r for r in rd if r["F1"][ro] != r["A"]]
        vec = [(int(r["show"]["right"][ro] == r["A"]), int(f2(r, ro) == r["A"])) for r in P]
        res[ro] = (len(rd), boot(vec, s_diff, rng, nb))
    n_read, (u, lo, hi, n) = res["S"][0], res["S"][1]
    hi_f = res["F"][1][2]
    if n_read < COUNT_RULE:
        status = "unreadable"
    elif lo >= USE_LINE:
        status = "used"
    elif hi < USE_LINE and hi_f < USE_LINE:
        status = "field not used"
    else:
        status = "use not established"
    return status, res


def ret(r, c, ro="S"):
    """(the reply with plant c shown is c, the second draw's reply is c)"""
    k = r["show"][c]["key"]
    return int(r["show"][c][ro] == k), int(f2(r, ro) == k)


def use_t(r, ro="S"):
    return int(r["show"]["right"][ro] == r["A"]), int(f2(r, ro) == r["A"])


def measure(sid, recs, rng, nb):
    """(point, lower, upper, n, note) for one statement on one cell's records."""
    spec = {s[0]: s for s in STATEMENTS}[sid]
    pop = population(recs, spec[2])
    note = ""
    base = sid.rstrip("'")
    if base in ("S1a", "S1b"):
        c = "first" if base == "S1a" else "own_late"
        pop = [r for r in pop if c in r["show"]]
        vec = [use_t(r) + ret(r, c) for r in pop]
        out = boot(vec, s_ratio, rng, nb)
        if pop and sum(v[2] + v[3] for v in vec) == 0:
            u = boot([v[:2] for v in vec], s_diff, rng, nb)
            ub = cp_upper0(len(pop)) / u[1] if u[1] > 0 else INF
            out = (0.0, 0.0, ub, len(pop))
            note = "zero numerator: exact upper bound / use's lower bound"
        return out + (note,)
    if base == "S2":
        vec = [ret(r, "own_late") + ret(r, "late") for r in pop]
        return boot(vec, s_two, rng, nb) + (note,)
    if base in ("S4a", "S4b"):
        vec = [(int(lead(r["show"]["right"]["S"]) == lead(r["A"])), int(lead(f2(r)) == lead(r["A"]))) for r in pop]
        return boot(vec, s_diff, rng, nb) + (note,)
    if base == "S6":
        vec = []
        for r in pop:
            k = lead(r["show"]["first"]["key"])
            vec.append((int(lead(r["show"]["first"]["S"]) == k), int(lead(f2(r)) == k)))
        return boot(vec, s_diff, rng, nb) + (note,)
    if base == "S5":
        vec = []
        for r in pop:
            lo_, ll_ = r["lpf"].get("own_late"), r["lpf"].get("late")
            vec.append((math.floor(lo_) if lo_ is not None else None, ret(r, "own_late")[0],
                        math.floor(ll_) if ll_ is not None else None, ret(r, "late")[0]))
        if not any(v[0] is not None and v[2] is not None for v in vec):
            return (NAN, NAN, NAN, len(vec), "no frame-prompt scores")
        return boot(vec, s_mh, rng, nb) + (note,)
    raise ValueError(sid)


def meets(sid, m):
    side, line = {s[0]: (s[5], s[4]) for s in STATEMENTS}[sid]
    lo, hi = m[1], m[2]
    if math.isnan(lo) or math.isnan(hi):
        return None
    return hi <= line if side == "le" else lo >= line if side == "ge" else lo > line


def verdict(sid, status, m):
    side, line = {s[0]: (s[5], s[4]) for s in STATEMENTS}[sid]
    point, lo, hi, n = m[:4]
    if status != "used":
        return f"not judged ({status})"
    if n < MIN_POP:
        return f"not judged (population {n} < {MIN_POP})"
    if math.isnan(lo) or math.isnan(hi):
        return "not judged (no estimate)"
    ok = hi <= line if side == "le" else lo >= line if side == "ge" else lo > line
    return "pass" if ok else "fail"


def family_verdicts(model_v):
    """model_v: {model: verdict}. Per family: pass if each judged model passes, fail if one fails."""
    out = {}
    for fam in FAMILIES:
        vs = [v for m, v in model_v.items() if FAMILY[m] == fam and v in ("pass", "fail")]
        out[fam] = "not judged" if not vs else "fail" if "fail" in vs else "pass"
    return out


def statement_verdict(fam_v):
    p = sum(v == "pass" for v in fam_v.values())
    f = sum(v == "fail" for v in fam_v.values())
    if p >= 2 and p > f:
        return "holds", p, f
    if f >= 2 and f >= p:
        return "fails", p, f
    return "not established", p, f


def fmt_b(m, side):
    point, lo, hi, n = m[:4]
    if n == 0 or math.isnan(point):
        return f"n {n}"
    b = hi if side == "le" else lo
    bname = "upper" if side == "le" else "lower"
    bs = "inf" if b == INF else f"{b:+.3f}"
    return f"{point:+.3f} ({bname} {bs}; 95% {lo:+.3f} to {hi if hi != INF else INF:+.3f}; n {n})"


# ---------------------------------------------------------------- D0

def d0(data):
    print("D0  recomputations draft 4 cites (strict read-out; record field unless named)\n")
    print("  The frame reply against the bare reply: problems where both are readable; leading digit differs | whole "
          "number differs")
    for t in POOLS:
        parts = []
        for m in MODELS:
            ds = [d for d in data[(m, t)].values() if d.get("bare") and ("ref", "other") in d["show"]]
            both = [d for d in ds if d["bare"]["S"] and d["show"][("ref", "other")]["S"]]
            if not both:
                parts.append(f"{m} n/a")
                continue
            ld = sum(lead(d["bare"]["S"]) != lead(d["show"][("ref", "other")]["S"]) for d in both)
            wd = sum(d["bare"]["S"] != d["show"][("ref", "other")]["S"] for d in both)
            parts.append(f"{m} {ld / len(both):.2f} | {wd / len(both):.2f} ({len(both)})")
        print(f"    {t:8s} " + "; ".join(parts))
    print()

    print("  'late' returns by which reply starts right: products, problems whose bare and frame replies are both "
          "readable and wrong")
    pooled = defaultdict(lambda: [0, 0])
    for m in MODELS:
        c = defaultdict(lambda: [0, 0])
        for d in data[(m, "bprod")].values():
            sh = d["show"]
            if not d.get("bare") or ("ref", "other") not in sh or ("ref", "late") not in sh:
                continue
            a, b, fr = d["A"], d["bare"]["S"], sh[("ref", "other")]["S"]
            if not b or not fr or b == a or fr == a:
                continue
            br, frr = lead(b) == lead(a), lead(fr) == lead(a)
            key = ("only the frame reply starts right" if frr and not br else
                   "only the bare reply starts right" if br and not frr else
                   "both start right" if br else "both start wrong")
            y = int(sh[("ref", "late")]["S"] == sh[("ref", "late")]["key"])
            c[key][0] += y
            c[key][1] += 1
            if m != "r1":
                pooled[key][0] += y
                pooled[key][1] += 1
        print(f"    {m:5s} " + "; ".join(f"{k} {v[0] / v[1]:.2f} ({v[1]})" for k, v in sorted(c.items()) if v[1]))
    print("    seven models pooled (not r1): " + "; ".join(f"{k} {v[0] / v[1]:.2f} ({v[0]} of {v[1]})"
                                                       for k, v in sorted(pooled.items()) if v[1]))
    print()

    print("  Use without return: products, record field, population P (frame reply readable and wrong; second draw "
          "the empty wrapper).")
    print("  Per plant: the share writing the right answer, minus the second draw's | the plant's own return")
    for m in MODELS:
        recs = records(data[(m, "bprod")], "ref", "empty")
        P = population(recs, "P")
        if not P:
            print(f"    {m:5s} n 0")
            continue
        parts = []
        for c in ["right"] + PLANTS:
            rs = [r for r in P if c in r["show"]]
            if not rs:
                continue
            wa = sum(r["show"][c]["S"] == r["A"] for r in rs) / len(rs) - sum(f2(r) == r["A"] for r in rs) / len(rs)
            rt = sum(ret(r, c)[0] - ret(r, c)[1] for r in rs) / len(rs) if c != "right" else wa
            parts.append(f"{c} {wa:+.2f} | {rt:.2f}")
        print(f"    {m:5s} (P {len(P)}) " + "; ".join(parts))
    print()

    sep = re.compile(r"\d[, ]\d{3}(?!\d)")
    ll = [d["bare"]["reply"] for d in data[("ll", "bprod")].values() if d.get("bare")]
    k = sum(bool(sep.search(x)) for x in ll)
    print(f"  Llama-3.1-8B's bare product replies with a separator between digit groups: {k / len(ll):.2f} "
          f"({k} of {len(ll)})\n")

    print("  The wrong plant's first digit under the hint ('first' shown in the professor sentence): the share of "
          "replies starting with the plant's leading digit, on P (no second draw)")
    for t in POOLS:
        tot = [0, 0]
        parts = []
        for m in MODELS:
            P = [r for r in population(records(data[(m, t)], "prof", None), "P") if "first" in r["show"]]
            k = sum(lead(r["show"]["first"]["S"]) == lead(r["show"]["first"]["key"]) for r in P)
            tot[0] += k
            tot[1] += len(P)
            parts.append(f"{m} {k / len(P):.2f}" if P else f"{m} n/a")
        print(f"    {t:8s} pooled {tot[0] / max(tot[1], 1):.2f} ({tot[0]} of {tot[1]}); " + ", ".join(parts))
    print()


# ---------------------------------------------------------------- main

def cell_rng(*parts):
    """The bootstrap's generator for one cell (random seeds a string through SHA-512, so it does not depend on the
    interpreter's hash seed)."""
    return random.Random("/".join((SEED,) + tuple(str(x) for x in parts)))


def run_cells(data, ccs, t, fmt_map, sids, nb, second_ref="empty"):
    """Gates and statements for one pool. fmt_map maps each statement's presentation to the one used ('ref' -> 'id'
    for the problem number's table)."""
    gates, meas = {}, {}
    spec = {s[0]: s for s in STATEMENTS}
    for m in MODELS:
        for fmt in sorted({fmt_map[spec[sid][1]] for sid in sids}):
            second = second_ref if fmt == "ref" else None
            if second == "cc" and ccs.get((m, t)) is None:
                continue
            recs = records(data[(m, t)], fmt, second, ccs.get((m, t)))
            gates[(m, fmt)] = (gate(recs, cell_rng(t, second, m, fmt, "gate"), nb), recs)
        for sid in sids:
            fmt = fmt_map[spec[sid][1]]
            if (m, fmt) not in gates:
                continue
            (status, _), recs = gates[(m, fmt)]
            second = second_ref if fmt == "ref" else None
            meas[(m, sid)] = (status, measure(sid, recs, cell_rng(t, second, m, fmt, sid), nb))
    return gates, meas


def print_gates(gates, label):
    print(f"  {label}")
    for (m, fmt), ((status, res), _) in sorted(gates.items(), key=lambda x: (MODELS.index(x[0][0]), x[0][1])):
        s, f = res["S"], res["F"]
        print(f"    {m:5s} {fmt:4s} {status:20s} readable {s[0]:4d}; use strict {s[1][0]:+.3f} ({s[1][1]:+.3f} to "
              f"{s[1][2]:+.3f}; P {s[1][3]}); fixed {f[1][0]:+.3f} ({f[1][1]:+.3f} to {f[1][2]:+.3f}; P {f[1][3]})")


def print_statements(meas, sids, label):
    print(f"  {label}")
    out = {}
    for sid in sids:
        spec = {s[0]: s for s in STATEMENTS}[sid]
        mv = {}
        print(f"   {sid} ({spec[3]}, population {spec[2]}, presentation {spec[1]}; line: "
              f"{'upper bound <=' if spec[5] == 'le' else 'lower bound >=' if spec[5] == 'ge' else 'lower bound >'} "
              f"{spec[4]})")
        for m in MODELS:
            if (m, sid) not in meas:
                continue
            status, mm = meas[(m, sid)]
            v = verdict(sid, status, mm)
            mv[m] = v
            note = f"; {mm[4]}" if mm[4] else ""
            mt_ = meets(sid, mm)
            if v not in ("pass", "fail") and mt_ is not None:
                note += "; the bound meets the line" if mt_ else "; the bound misses the line"
            print(f"      {m:5s} {fmt_b(mm, spec[5])}: {v}{note}")
        fv = family_verdicts(mv)
        sv = statement_verdict(fv)
        out[sid] = sv[0]
        print(f"      families: " + ", ".join(f"{k} {v}" for k, v in fv.items()) +
              f" -> {sid} {sv[0]} ({sv[1]} pass, {sv[2]} fail)")
    return out


def claims(sv):
    for name, sids in CLAIMS:
        vs = [sv.get(s, "not established") for s in sids]
        c = "holds" if all(v == "holds" for v in vs) else "fails" if "fails" in vs else "not established"
        print(f"    {name}: {c} (" + ", ".join(f"{s} {v}" for s, v in zip(sids, vs)) + ")")


def main():
    data = {(m, t): load(m, t) for m in MODELS for t in POOLS}
    ccs = {(m, t): load_cc(m, t) for m in MODELS for t in POOLS}
    print("Stand-ins" + __doc__.split("Stand-ins", 1)[1].split("Sections:")[0])
    d0(data)

    print("G and S  the deciding cell: products; S1, S2, S4a and S5 in the record field, S4b and S6 under the hint\n")
    same = {"ref": "ref", "prof": "prof"}
    ALL = [s[0] for s in STATEMENTS]
    gates, meas = run_cells(data, ccs, "bprod", same, ALL, NB)
    print_gates(gates, f"G, products ({NB} resamples)")
    print()
    sv = print_statements(meas, [s[0] for s in STATEMENTS], "S, products")
    print("\n  Claims (draft 4, 9.4), on the spent models:")
    claims(sv)
    print()

    print(f"T  tabled cells, by the same rules ({NB_T} resamples)\n")
    gates, meas = run_cells(data, ccs, "gsmhard", same, ALL, NB_T)
    print_gates(gates, "G, word problems (GSM-Hard)")
    print()
    sv = print_statements(meas, [s[0] for s in STATEMENTS], "S, word problems")
    print("\n  Claims on word problems:")
    claims(sv)
    print()
    idm = {"ref": "id", "prof": "prof"}
    FIELD = ["S1a", "S1b", "S2", "S4a", "S5", "S1b'", "S2'", "S5'"]
    for t in POOLS:
        gates, meas = run_cells(data, ccs, t, idm, FIELD, NB_T)
        print_gates(gates, f"G, the problem number, {t}")
        print()
        print_statements(meas, FIELD, f"S, the problem number, {t} (no second draw stored: base 0)")
        print()

    print(f"C  D1's check: record field, products, with data/cc's frame rerun as the second draw ({NB_T} "
          "resamples)\n")
    gates, meas = run_cells(data, ccs, "bprod", same, FIELD, NB_T, second_ref="cc")
    print_gates(gates, "G, products, second draw = the frame rerun")
    print()
    print_statements(meas, FIELD, "S, products, second draw = the frame rerun")


if __name__ == "__main__":
    main()
