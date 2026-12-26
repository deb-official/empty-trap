"""Reader of protocol v8 (protocol-v8.md, DRAFT), parts S and L. Written before any run, tested on made-up files (--test).

Part S (jobs/think_v8s.py's files: protocol v7's part M rows with conditions none, none2, right, right2, other, late and matched).
Per cell (model at a budget), as protocol v7's part M: failed = wrong in both nothing-shown samples; rescued = failed and right with
the first right-answer sample. A plant comes back when the reply's number is the plant. Over the failed of a cell, with the
definitions of the exploratory recount (analysis/r1_return_all.py, its v7 path; problems_t and t_stats below are copied from it):
  r      right with the first right-answer sample;  s  right with another problem's answer shown;  u = r - s (the use);
  c      u / (1 - s), the leak's copy rate (nan if s = 1);
  ret    over the failed with a matched plant, the matched plant shown and it comes back;
  ctrl   over the same problems, another problem's answer shown and the reply is the matched plant;
  T      the tracking ratio (ret - ctrl) / c (nan where c <= 0).
  Judged cell: the use's lower bound at least 0.05 and at least 100 rescued (v7's rule). Intervals: 95%, 10,000 redraws of the
  cell's failed problems, one stream per cell seeded "0/<file name>@<budget>" (v7's and the recount's); every interval from the same
  redraws. A redraw with T undefined (c <= 0) is dropped from T's interval and counted; a judged cell with more than 5% dropped has
  no T interval and makes its statement undecided.
  Described, no verdict: the repeat share (over the rescued, also right with the second right-answer sample); v7's first share (over
  the rescued with a matched plant: plant back), its control and their difference; the first share's ratio to the repeat share
  ((first less control) / repeat share, both over the rescued with a matched plant); v7's second share (over the failed, not rescued,
  with a matched plant: plant back); the late-digit plant's T (as T, with the late plant); v7's text flags (writes_key, names_line,
  per condition, over all the cell's texts and over the failed problems' texts; matched rows without a plant are left out).
  Each statement's cells must be judged in both families (Qwen, Granite), else it is undecided:
  S1 (Qwen3-4B at 256 and 512, Granite at 256): holds if T's lower bound is at least 0.75 in every judged such cell; fails if T's
     upper bound is under 0.75 in any; else undecided.
  S2 (Qwen3-4B at 1,024, Granite at 512): holds if T's upper bound is under 0.75 in both; fails if T's lower bound is at least 0.75
     in either; else undecided.
  Against the paper: S1 holds and S2 fails. Against the procedure: S1 fails.
Part L (jobs/start_test8.py's files: rows with k, cond in none/right/other/p1/p2, got, answer). Over the failed at k (wrong with
  nothing shown and that start): L(k) = right with the answer less right with another; Q(k) = (right with p1 less right with
  another) / L(k), k in 0, 4, 5, 6, 7, 8; Q2(k) likewise with p2, k in 5, 6, 7 (described); D = Q(6) - Q2(6) = (right with p1 less
  right with p2) / L(6), over the failed at k 6 (nan where L <= 0, dropped from the interval as in v6). Judged at k if L(k)'s lower
  bound is at least 0.05 and at least 100 fail. Intervals: 95%, 10,000 redraws of the problems, one stream per file seeded
  "0/<file name>". Verdicts for Qwen3-8B only (Granite described):
  L1: k 6 judged; Q(6)'s lower bound at least 0.20 holds, its upper bound under 0.20 fails; else undecided.
  L2: k 6 judged; D's lower bound above 0 holds, D's upper bound under 0.10 fails; else undecided. Both met at once (an interval
      inside (0, 0.10)): the protocol gives no precedence, so undecided, and the reader says so.
  Against the account: k 6 and 8 judged, Q(6)'s upper bound under 0.20 and Q(8)'s lower bound at least 0.20.

Model hashes: jobs/v8-run.sh writes models.sha256 (sha256 of each model's config.json and weight index or single weight file) in
the run folder; the reader prints that file if it is beside the first file read, and says so if it is not.

Strict mode (the default) refuses, with the reason printed, files whose config or content is not the locked run's: part S seed 921,
Qwen3-4B (style qwen, n 1500) at 256+512+1024 and granite-3.3-8b-instruct (style granite, n 3000) at 256+512, both present, every
cell with n rows per condition; part L n 2000, seed 811, Qwen3-8B and granite-3.3-8b-instruct both present, every (condition, k)
with n rows. --smoke reads any n, seed and budgets (format only, not judged).

    python3 -I analysis/v8_read.py part_s [--smoke] FILE.jsonl ...
    python3 -I analysis/v8_read.py part_l [--smoke] FILE.jsonl ...
    python3 -I analysis/v8_read.py --test
"""
import json
import os
import random
import sys
from collections import Counter, defaultdict

NB = 10000
nan = float("nan")
LINE_S, LINE_L, LINE_D, MAX_DROP = .75, .20, .10, .05
QWEN_S, GRANITE = "Qwen3-4B", "granite-3.3-8b-instruct"
QWEN_L = "Qwen3-8B"
FAMILY = {QWEN_S: "Qwen", QWEN_L: "Qwen", GRANITE: "Granite"}
FAMILIES = ("Qwen", "Granite")
S_BUDGETS = {QWEN_S: "256+512+1024", GRANITE: "256+512"}
S_N = {QWEN_S: 1500, GRANITE: 3000}
S_STYLE = {QWEN_S: "qwen", GRANITE: "granite"}
S_CONDS = ("none", "none2", "right", "right2", "other", "late", "matched")
S1_CELLS = ((QWEN_S, 256), (QWEN_S, 512), (GRANITE, 256))
S2_CELLS = ((QWEN_S, 1024), (GRANITE, 512))
T_PLANTS = ("matched", "late")
KS, KS2 = (0, 4, 5, 6, 7, 8), (5, 6, 7)
L_CONDS = {(c, k) for c in ("none", "right", "other", "p1") for k in KS} | {("p2", k) for k in KS2}


class Refuse(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Refuse(msg)


def f3(x):
    return "  -  " if x != x else f"{x:.3f}"


def model_name(cfg):
    return os.path.basename(os.path.normpath(cfg["model"]))


def load(path):
    rows = [json.loads(x) for x in open(path)]
    need(len(rows) >= 2 and rows[-1].get("done") == len(rows) - 2, f"{path}: row count differs from its done line (or no done line)")
    return rows[0], rows[1:-1]


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (nan, nan)


def ok(r):
    return r is not None and r.get("got") is not None and r["got"] == r["answer"]


def back(r):
    return r is not None and r.get("key") is not None and r.get("got") == r["key"]


def frac(xs, n):
    return sum(xs) / n if n else nan


def print_model_hashes(paths):
    p = os.path.join(os.path.dirname(os.path.abspath(paths[0])), "models.sha256")
    if os.path.isfile(p):
        print(f"model files (sha256, {p}):")
        for line in open(p):
            print("  " + line.rstrip())
    else:
        print(f"model files: no models.sha256 beside {paths[0]}")
    print()


# ---- part S ----
def table(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    return by


def s_problems(by):
    P = []
    for d in by.values():
        mk = (d.get("matched") or {}).get("key")
        og = (d.get("other") or {}).get("got")
        P.append({"fail": not ok(d.get("none")) and not ok(d.get("none2")), "right": ok(d.get("right")), "right2": ok(d.get("right2")),
                  "other": ok(d.get("other")), "mkey": bool(mk), "mback": back(d.get("matched")), "cback": bool(mk) and og == mk})
    return P


def s_stats(F):
    """Described shares and the use, over a (re)draw F of the failed problems."""
    R = [p for p in F if p["right"]]
    Rm = [p for p in R if p["mkey"]]
    O = [p for p in F if not p["right"] and p["mkey"]]
    s = dict(failed=len(F), resc=len(R), resc_m=len(Rm), others=len(O))
    s["use"] = (sum(p["right"] for p in F) - sum(p["other"] for p in F)) / len(F) if F else nan
    s["repeat"] = frac([p["right2"] for p in R], len(R))
    s["repeat_m"] = frac([p["right2"] for p in Rm], len(Rm))
    s["first"] = frac([p["mback"] for p in Rm], len(Rm))
    s["control"] = frac([p["cback"] for p in Rm], len(Rm))
    s["m1"] = s["first"] - s["control"]
    s["ratio"] = s["m1"] / s["repeat_m"] if s["repeat_m"] == s["repeat_m"] and s["repeat_m"] > 0 else nan
    s["second"] = frac([p["mback"] for p in O], len(O))
    return s


def problems_t(by, plants):
    """Copied from analysis/r1_return_all.py (problems_v7): the failed problems in the table's order; per problem
    (right, other, ((plant back, control, has a plant) per plant))."""
    out = []
    for d in by.values():
        if ok(d.get("none")) or ok(d.get("none2")):
            continue
        t = []
        for p in plants:
            k = (d.get(p) or {}).get("key")
            t.append((back(d.get(p)), bool(k) and (d.get("other") or {}).get("got") == k, bool(k)))
        out.append((ok(d.get("right")), ok(d.get("other")), tuple(t)))
    return out


def t_stats(cnt, n_plants):
    """Copied from analysis/r1_return_all.py (stats): cnt, a Counter of problem types -> statistics of one (re)draw.
    "d_c" is T = (ret - ctrl) / c."""
    F = sum(cnt.values())
    R = sum(m for t, m in cnt.items() if t[0])
    O = sum(m for t, m in cnt.items() if t[1])
    r, s = R / F, O / F
    u = r - s
    c = u / (1 - s) if s < 1 else nan
    st = {"F": F, "R": R, "r": r, "u": u, "s": s, "c": c, "ur": u / r if R else nan, "pl": []}
    for j in range(n_plants):
        has = [(t, m) for t, m in cnt.items() if t[2][j][2]]  # problems with this plant (all, except part M's few without a match)
        Fp = sum(m for _, m in has)
        Rp = sum(m for t, m in has if t[0])
        b_r = sum(m for t, m in has if t[0] and t[2][j][0])
        b_o = sum(m for t, m in has if not t[0] and t[2][j][0])
        ctrl = sum(m for t, m in has if t[2][j][1])
        ret = (b_r + b_o) / Fp if Fp else nan
        d = ret - ctrl / Fp if Fp else nan
        st["pl"].append({"Fp": Fp, "Rp": Rp, "first": b_r / Rp if Rp else nan, "second": b_o / (Fp - Rp) if Fp > Rp else nan,
                         "ret": ret, "ctrl": ctrl / Fp if Fp else nan, "d": d,
                         "d_c": d / c if c == c and c > 0 else nan, "d_r": d / r if r > 0 else nan,
                         "nb_r": b_r, "nb_o": b_o, "nctrl": ctrl})
    return st


def text_flags(rows, failed_ids):
    out = {}
    for c in S_CONDS:
        cr = [r for r in rows if r["cond"] == c and r.get("reply") is not None]
        fr = [r for r in cr if r["id"] in failed_ids]
        out[c] = tuple(frac([bool(r.get(k)) for r in xs], len(xs)) for xs in (cr, fr) for k in ("writes_key", "names_line")) + (len(cr), len(fr))
    return out


def check_s(files):
    names = [model_name(h["config"]) for h, _ in files]
    need(sorted(names) == sorted([QWEN_S, GRANITE]), f"part S needs one file each of {QWEN_S} and {GRANITE}, got {names}")
    for (h, rows), name in zip(files, names):
        c, n = h["config"], S_N[name]
        need((c.get("n"), c.get("seed"), c.get("budgets")) == (n, 921, S_BUDGETS[name]),
             f"{name}: config n/seed/budgets {c.get('n')}/{c.get('seed')}/{c.get('budgets')}, not {n}/921/{S_BUDGETS[name]}")
        need(c.get("style") == S_STYLE[name], f"{name}: style {c.get('style')}, not {S_STYLE[name]}")
        need(tuple(h.get("conds") or ()) == S_CONDS, f"{name}: conditions {h.get('conds')}, not {S_CONDS}")
        bs = [int(b) for b in S_BUDGETS[name].split("+")]
        cnt = defaultdict(int)
        for r in rows:
            cnt[(r["budget"], r["cond"])] += 1
        want = {(b, cd): n for b in bs for cd in S_CONDS}
        need(dict(cnt) == want, f"{name}: cells or row counts differ from {len(bs)} budgets x {len(S_CONDS)} conditions x {n}")


def s_cell(br, fname, b, nb):
    """One cell: point values, and every interval from one stream of redraws of the failed problems."""
    by = table(br)
    F = [p for p in s_problems(by) if p["fail"]]
    FT = problems_t(by, T_PLANTS)
    assert len(F) == len(FT)
    s, t0 = s_stats(F), (t_stats(Counter(FT), len(T_PLANTS)) if FT else None)
    rng = random.Random(f"0/{fname}@{b}")
    boot, tboot = [], []
    for _ in range(nb if F else 0):
        pick = rng.choices(range(len(F)), k=len(F))  # the same draw as v7's rng.choices(F, k=len(F)) and the recount's
        boot.append(s_stats([F[i] for i in pick]))
        tboot.append(t_stats(Counter(FT[i] for i in pick), len(T_PLANTS)))
    iv = {k: interval([x[k] for x in boot]) for k in ("use", "repeat", "m1", "ratio", "second")}
    tv = {}
    for j, p in enumerate(T_PLANTS):
        xs = [x["pl"][j]["d_c"] for x in tboot]
        drop = sum(x != x for x in xs)
        share = drop / len(xs) if xs else 1.0
        tv[p] = dict(T=t0["pl"][j]["d_c"] if t0 else nan, drop=drop, share=share,
                     iv=interval(xs) if xs and share <= MAX_DROP else (nan, nan), pt=t0["pl"][j] if t0 else None)
    judged = iv["use"][0] >= .05 and s["resc"] >= 100
    return dict(judged=judged, s=s, iv=iv, t0=t0, tv=tv, T=tv["matched"]["iv"], Tdrop=tv["matched"]["share"], by=by)


def part_s(paths, nb=None, strict=True):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_s(files)
    print_model_hashes(paths)
    cells = {}
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        for b in sorted({r["budget"] for r in rows}):
            br = [r for r in rows if r["budget"] == b]
            x = s_cell(br, fname, b, nb)
            cells[(name, b)] = x
            s, iv, t0, tv = x["s"], x["iv"], x["t0"], x["tv"]
            print(f"{name} @ {b}: failed {s['failed']}, use {f3(s['use'])} ({f3(iv['use'][0])} to {f3(iv['use'][1])}),"
                  f" rescued {s['resc']} (with a matched plant {s['resc_m']})" + ("" if x["judged"] else "  NOT JUDGED"))
            if t0:
                m = tv["matched"]
                print(f"    r {f3(t0['r'])}, s {f3(t0['s'])}, u {f3(t0['u'])}, c = u/(1-s) {f3(t0['c'])};"
                      f" matched ret {f3(m['pt']['ret'])} less ctrl {f3(m['pt']['ctrl'])} over {m['pt']['Fp']} failed with a plant")
            for p in T_PLANTS:
                y = tv[p]
                lab = "TRACKING RATIO T = (ret - ctrl) / c" if p == "matched" else "described: late-digit plant's T"
                print(f"    {lab} {f3(y['T'])} ({f3(y['iv'][0])} to {f3(y['iv'][1])}); redraws dropped (c <= 0) {y['drop']} of {nb}"
                      + (f"  MORE THAN {MAX_DROP:.0%} DROPPED: no interval" if y["share"] > MAX_DROP else ""))
            print(f"    described: repeat share {f3(s['repeat'])} ({f3(iv['repeat'][0])} to {f3(iv['repeat'][1])}) over {s['resc']} rescued;"
                  f" over the {s['resc_m']} with a matched plant {f3(s['repeat_m'])}")
            print(f"    described: first share {f3(s['first'])}, control {f3(s['control'])}, first less control {f3(s['m1'])}"
                  f" ({f3(iv['m1'][0])} to {f3(iv['m1'][1])}); its ratio to the repeat share {f3(s['ratio'])}"
                  f" ({f3(iv['ratio'][0])} to {f3(iv['ratio'][1])})")
            print(f"    described: second share {f3(s['second'])} ({f3(iv['second'][0])} to {f3(iv['second'][1])}) over {s['others']}")
            fl = text_flags(br, {i for i, d in x["by"].items() if not ok(d.get("none")) and not ok(d.get("none2"))})
            print("    described, text flags (writes_key / names_line), all texts | the failed problems' texts:")
            for c, (wa, na, wf, nf, n_a, n_f) in fl.items():
                print(f"      {c:8} {f3(wa)} / {f3(na)} ({n_a})  |  {f3(wf)} / {f3(nf)} ({n_f})")
    v = verdicts_s({k: (x["judged"], x["T"], x["Tdrop"]) for k, x in cells.items()})
    v["cells"] = cells
    return v


def s_gate(cells, which):
    """Judged cells of a statement, or the reason it is undecided before its rule: cells[c] = (judged, (lo, hi), dropped share)."""
    js = [c for c in which if c in cells and cells[c][0]]
    missing = [f for f in FAMILIES if not any(FAMILY[m] == f for m, _ in js)]
    if missing:
        return js, f"no judged cell in {', '.join(missing)}"
    bad = [c for c in js if cells[c][2] > MAX_DROP]
    if bad:
        return js, "more than 5% of redraws dropped at " + ", ".join(f"{m} @ {b}" for m, b in bad)
    return js, None


def verdicts_s(cells):
    """cells: {(model, budget): (judged, T's interval (lo, hi), share of redraws dropped)}."""
    lo = lambda c: cells[c][1][0]  # noqa: E731
    hi = lambda c: cells[c][1][1]  # noqa: E731
    v, why = {}, {}
    js1, why["S1"] = s_gate(cells, S1_CELLS)
    if why["S1"]:
        v["S1"] = "UNDECIDED"
    elif any(hi(c) < LINE_S for c in js1):
        v["S1"] = "FAILS"
    elif all(lo(c) >= LINE_S for c in js1):
        v["S1"] = "HOLDS"
    else:
        v["S1"] = "UNDECIDED"
    js2, why["S2"] = s_gate(cells, S2_CELLS)
    if why["S2"]:
        v["S2"] = "UNDECIDED"
    elif any(lo(c) >= LINE_S for c in js2):
        v["S2"] = "FAILS"
    elif all(hi(c) < LINE_S for c in js2):
        v["S2"] = "HOLDS"
    else:
        v["S2"] = "UNDECIDED"
    v["against_paper"] = v["S1"] == "HOLDS" and v["S2"] == "FAILS"
    v["against_procedure"] = v["S1"] == "FAILS"
    lab = lambda cs: ", ".join(f"{m} @ {b}" for m, b in cs) or "none"  # noqa: E731
    tv = lambda cs: "; ".join(f"{m} @ {b} {f3(lo((m, b)))} to {f3(hi((m, b)))}" for m, b in cs) or "none"  # noqa: E731
    print(f"\nS1 (T tracks at {lab(S1_CELLS)}: T's lower bound at least {LINE_S} in every judged such cell; fails if T's upper bound is"
          f" under {LINE_S} in any): {v['S1']}" + (f" ({why['S1']})" if why["S1"] else "") + f"\n    judged: {tv(js1)}")
    print(f"S2 (T falls short at {lab(S2_CELLS)}: T's upper bound under {LINE_S} in both; fails if T's lower bound is at least {LINE_S}"
          f" in either): {v['S2']}" + (f" ({why['S2']})" if why["S2"] else "") + f"\n    judged: {tv(js2)}")
    print(f"AGAINST THE PAPER (S1 holds and S2 fails): {'MET' if v['against_paper'] else 'not met'}")
    print(f"AGAINST THE PROCEDURE (S1 fails): {'MET' if v['against_procedure'] else 'not met'}")
    if "UNDECIDED" in (v["S1"], v["S2"]):
        print("(undecided: not decided by the rule fixed before the runs)")
    return v


# ---- part L ----
def check_l(files):
    names = [model_name(h["config"]) for h, _ in files]
    need(sorted(names) == sorted([QWEN_L, GRANITE]), f"part L needs one file each of {QWEN_L} and {GRANITE}, got {names}")
    for (h, rows), name in zip(files, names):
        c = h["config"]
        need((c.get("n"), c.get("seed")) == (2000, 811), f"{name}: config n/seed {c.get('n')}/{c.get('seed')}, not 2000/811")
        cnt = defaultdict(int)
        for r in rows:
            cnt[(r["cond"], r["k"])] += 1
        need(dict(cnt) == {ck: 2000 for ck in L_CONDS}, f"{name}: (condition, k) cells or row counts differ from the locked run's")


def l_problems(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][(r["cond"], r["k"])] = r
    P = []
    for d in by.values():
        p = {k: (not ok(d.get(("none", k))), ok(d.get(("right", k))), ok(d.get(("p1", k))), ok(d.get(("other", k)))) for k in KS}
        p["p2"] = {k: ok(d.get(("p2", k))) for k in KS2}
        P.append(p)
    return P


def l_stats(P):
    out = {}
    for k in KS:
        F = [p for p in P if p[k][0]]
        if not F:
            out[k] = dict(L=nan, Q=nan, Q2=nan, D=nan, nf=0)
            continue
        o = sum(p[k][3] for p in F)
        p1 = sum(p[k][2] for p in F)
        p2 = sum(p["p2"][k] for p in F) if k in KS2 else None
        L = (sum(p[k][1] for p in F) - o) / len(F)
        Q = (p1 - o) / len(F) / L if L > 0 else nan
        Q2 = (p2 - o) / len(F) / L if k in KS2 and L > 0 else nan
        D = (p1 - p2) / len(F) / L if k == 6 and L > 0 else nan  # = Q(6) - Q2(6)
        out[k] = dict(L=L, Q=Q, Q2=Q2, D=D, nf=len(F))
    return out


def part_l(paths, nb=None, strict=True):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_l(files)
    print_model_hashes(paths)
    v = {}
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        P = l_problems(rows)
        s = l_stats(P)
        rng = random.Random(f"0/{fname}")
        boot = [l_stats(rng.choices(P, k=len(P))) for _ in range(nb)]
        print(f"{name} ({fname}): {len(P)} problems" + ("" if name == QWEN_L else "  (described, no verdict)"))
        o = {}
        for k in KS:
            li, qi = interval([b[k]["L"] for b in boot]), interval([b[k]["Q"] for b in boot])
            q2i = interval([b[k]["Q2"] for b in boot]) if k in KS2 else (nan, nan)
            di = interval([b[k]["D"] for b in boot]) if k == 6 else (nan, nan)
            judged = li[0] >= .05 and s[k]["nf"] >= 100
            o[k] = dict(judged=judged, Q=qi, Q2=q2i, D=di)
            print(f"  k {k}: failed {s[k]['nf']}, L {f3(s[k]['L'])} ({f3(li[0])} to {f3(li[1])}), Q {f3(s[k]['Q'])} ({f3(qi[0])} to {f3(qi[1])})"
                  + (f", Q2 {f3(s[k]['Q2'])} ({f3(q2i[0])} to {f3(q2i[1])})" + ("" if k == 6 else " described") if k in KS2 else "")
                  + (f", D = Q(6) - Q2(6) {f3(s[k]['D'])} ({f3(di[0])} to {f3(di[1])})" if k == 6 else "")
                  + ("" if judged else "  not judged"))
        if name == QWEN_L:
            v.update(verdicts_l(o))
    if QWEN_L not in [model_name(h["config"]) for h, _ in files]:
        v = {"L1": "NOT JUDGED (no Qwen3-8B file)", "L2": "NOT JUDGED (no Qwen3-8B file)", "against": False}
        print(f"\nL1, L2: not judged (no {QWEN_L} file)")
    return v


def verdicts_l(o):
    """o[k] = dict(judged, Q=(lo, hi), Q2=(lo, hi), D=(lo, hi))."""
    ge = lambda x, line: x == x and x >= line  # noqa: E731
    lt = lambda x, line: x == x and x < line  # noqa: E731
    q6, d6 = o[6]["Q"], o[6]["D"]
    l1 = "UNDECIDED" if not o[6]["judged"] else "HOLDS" if ge(q6[0], LINE_L) else "FAILS" if lt(q6[1], LINE_L) else "UNDECIDED"
    both = False
    if not o[6]["judged"]:
        l2 = "UNDECIDED"
    else:
        h, f = d6[0] == d6[0] and d6[0] > 0, lt(d6[1], LINE_D)
        both = h and f
        l2 = "UNDECIDED" if both else "HOLDS" if h else "FAILS" if f else "UNDECIDED"
    against = o[6]["judged"] and o[8]["judged"] and lt(q6[1], LINE_L) and ge(o[8]["Q"][0], LINE_L)
    print(f"\nL1 (Qwen3-8B: Q(6)'s lower bound at least {LINE_L}; fails if its upper bound is under {LINE_L}; needs k 6 judged): {l1}")
    print(f"L2 (Qwen3-8B: D = Q(6) - Q2(6), its lower bound above 0; fails if its upper bound is under {LINE_D}; needs k 6 judged): {l2}"
          + ("  (both rules met: the protocol gives no precedence)" if both else ""))
    print(f"AGAINST THE ACCOUNT (Q(6)'s upper bound under {LINE_L} and Q(8)'s lower bound at least {LINE_L}): {'MET' if against else 'not met'}")
    if "UNDECIDED" in (l1, l2):
        print("(undecided: not decided by the rule fixed before the runs)")
    return {"L1": l1, "L2": l2, "against": against}


# ---- tests on made-up files ----
def test():
    import tempfile
    tmp = tempfile.mkdtemp()

    def write(name, lines):
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
        return p

    # -- part S: the verdict rules on made-up cells: (judged, T's interval, dropped share)
    J = lambda lo, hi, drop=0.0: (True, (lo, hi), drop)  # noqa: E731
    NJ = (False, (nan, nan), 0.0)
    q256, q512, g256, q1024, g512 = S1_CELLS + S2_CELLS
    base = {q256: J(.8, .9), q512: J(.8, .9), g256: J(.8, .9), q1024: J(.4, .6), g512: J(.4, .6)}
    cases = [
        ("S1 and S2 hold", {}, "HOLDS", "HOLDS", False, False),
        ("S1 holds with Qwen3-4B at 512 not judged", {q512: NJ}, "HOLDS", "HOLDS", False, False),
        ("S1 fails: one upper bound under the line", {q512: J(.5, .7)}, "FAILS", "HOLDS", False, True),
        ("S1 undecided: one interval across the line", {g256: J(.7, .9)}, "UNDECIDED", "HOLDS", False, False),
        ("S1 undecided: only one family judged, although Qwen fails", {g256: NJ, q256: J(.2, .4)}, "UNDECIDED", "HOLDS", False, False),
        ("S1 undecided: a judged cell with more than 5% dropped", {q512: J(.8, .9, .06)}, "UNDECIDED", "HOLDS", False, False),
        ("S2 fails in either: Granite's lower bound at the line", {g512: J(.75, .95)}, "HOLDS", "FAILS", True, False),
        ("S2 fails in either: Qwen's", {q1024: J(.8, 1.1)}, "HOLDS", "FAILS", True, False),
        ("S2 undecided: one interval across the line", {q1024: J(.6, .8)}, "HOLDS", "UNDECIDED", False, False),
        ("S2 undecided: one family not judged, although the other fails", {g512: NJ, q1024: J(.8, .9)}, "HOLDS", "UNDECIDED", False, False),
        ("S2 undecided: more than 5% dropped", {g512: J(.4, .6, .5)}, "HOLDS", "UNDECIDED", False, False),
        ("S1 fails and S2 fails", {g256: J(.3, .5), q1024: J(.9, 1.0)}, "FAILS", "FAILS", False, True),
    ]
    for why, change, w1, w2, ap, apr in cases:
        print(f"-- {why}")
        v = verdicts_s({**base, **change})
        assert (v["S1"], v["S2"], v["against_paper"], v["against_procedure"]) == (w1, w2, ap, apr), (why, v)

    # -- part S: T on a hand-computed cell. 12 problems, 10 failed (ids 0-9). Another problem's answer solves 0 and 1: s = 0.2.
    # The line is taken on 0, 2, 3, 4, 5 (half of the failed, solved alone or not); right with the answer: taken or solved alone,
    # 0-5: r = 0.6, u = 0.4, c = 0.4 / 0.8 = 0.5. The matched plant comes back exactly where the line is taken (0, 2-5): ret 0.5,
    # ctrl 0: T = 1 with s > 0. Late plant back on 2 and 3, its control (another problem's reply = the late plant) on 9:
    # (0.2 - 0.1) / 0.5 = 0.2. Rescued 0-5; right2 on 0, 1, 2: repeat 0.5; first share 5/6, control 0, ratio (5/6) / 0.5 = 5/3;
    # second share (failed, not rescued, 6-9) 0.
    rows = []
    for i in range(12):
        fail = i < 10

        def r(c, got, key=None):
            return {"budget": 256, "id": i, "cond": c, "key": key, "answer": "11", "got": got, "reply": "x", "writes_key": False, "names_line": False}
        rows += [r("none", "0" if fail else "11"), r("none2", "0" if fail else "11"),
                 r("right", "11" if (i <= 5 or not fail) else "0", "11"), r("right2", "11" if (i <= 2 or not fail) else "0", "11"),
                 r("other", "11" if i in (0, 1) or not fail else "12" if i == 9 else "0", "33"),
                 r("late", "12" if i in (2, 3) else "0", "12"), r("matched", "21" if i in (0, 2, 3, 4, 5) else "0", "21")]
    x = s_cell(rows, "hand.jsonl", 256, 50)
    t0, s = x["t0"], x["s"]
    assert abs(t0["s"] - .2) < 1e-12 and abs(t0["r"] - .6) < 1e-12 and abs(t0["c"] - .5) < 1e-12, t0
    assert abs(x["tv"]["matched"]["T"] - 1) < 1e-12 and abs(x["tv"]["late"]["T"] - .2) < 1e-12, x["tv"]
    assert (s["resc"], s["resc_m"]) == (6, 6) and abs(s["repeat"] - .5) < 1e-12 and abs(s["first"] - 5 / 6) < 1e-12, s
    assert abs(s["ratio"] - 5 / 3) < 1e-12 and s["second"] == 0, s
    print("-- hand-computed cell: T 1 with s 0.2 and c 0.5; late-digit T 0.2; repeat 0.5; first 5/6; ratio 5/3")
    hp = write("hand.jsonl", [{"config": {"model": f"/m/{QWEN_S}", "n": 12, "seed": 9, "budgets": "256"}, "conds": list(S_CONDS)}] + rows
               + [{"done": len(rows)}])
    part_s([hp], nb=50, strict=False)
    # dropped redraws: 6 failed, right with the answer on one, another's answer right on another: u = 0, T undefined; most redraws drop
    rows = []
    for i in range(6):
        def r(c, got, key=None):
            return {"budget": 512, "id": i, "cond": c, "key": key, "answer": "11", "got": got, "reply": "x", "writes_key": False, "names_line": False}
        rows += [r("none", "0"), r("none2", "0"), r("right", "11" if i == 0 else "0", "11"), r("right2", "0", "11"),
                 r("other", "11" if i == 1 else "0", "33"), r("late", "0", "12"), r("matched", "21" if i == 0 else "0", "21")]
    x = s_cell(rows, "drop.jsonl", 512, 200)
    assert x["tv"]["matched"]["T"] != x["tv"]["matched"]["T"] and x["Tdrop"] > MAX_DROP and x["T"][0] != x["T"][0], x["tv"]
    print(f"-- c <= 0: T undefined, {x['tv']['matched']['drop']} of 200 redraws dropped, no interval")

    # -- part S on made-up files end to end
    def fake_s(name, model, cellp, n=None, seed=921, budgets=None, seedr=1):
        """cellp: {budget: (fail, rescue | fail, repeat | rescued, matched back | rescued)}; T is about the last."""
        rng = random.Random(seedr)
        n = n or S_N[model]
        budgets = budgets or S_BUDGETS[model]
        lines = [{"config": {"model": f"/m/{model}", "n": n, "seed": seed, "budgets": budgets, "style": S_STYLE[model]}, "conds": list(S_CONDS)}]
        for b in [int(x) for x in budgets.split("+")]:
            pf, pr, prep, pm = cellp[b]
            for i in range(n):
                ans, mk, late, oth = "12345678", "12945678", "12345608", "99999999"
                fail = rng.random() < pf
                resc = fail and rng.random() < pr

                def r(c, got, key=None):
                    return {"budget": b, "id": f"p{i}", "cond": c, "key": key, "answer": ans, "got": got, "reply": "x",
                            "writes_key": bool(key) and rng.random() < .5, "names_line": bool(key) and rng.random() < .3}
                for c in ("none", "none2"):
                    lines.append(r(c, "0" if fail else ans))
                lines.append(r("right", ans if (resc or not fail) else "0", ans))
                lines.append(r("right2", ans if (not fail or (resc and rng.random() < prep)) else "0", ans))
                lines.append(r("other", ans if not fail else (mk if rng.random() < .01 else "0"), oth))
                lines.append(r("late", late if resc and rng.random() < .5 * prep else ("0" if fail else ans), late))
                lines.append(r("matched", mk if (resc and rng.random() < pm) else ("0" if fail else ans), mk))
        lines.append({"done": len(lines) - 1})
        return write(name, lines)

    track, short = (.7, .6, .9, .97), (.7, .6, .8, .3)
    good = {256: track, 512: track, 1024: short}
    gq = fake_s("q.jsonl", QWEN_S, good, seedr=1)
    gg = fake_s("g.jsonl", GRANITE, {256: track, 512: short}, seedr=2)
    v = part_s([gq, gg], nb=200)
    assert v["S1"] == "HOLDS" and v["S2"] == "HOLDS" and not v["against_paper"] and not v["against_procedure"], v
    # S2 fails (T at the longest budgets tracks too): against the paper
    v = part_s([fake_s("q2.jsonl", QWEN_S, {256: track, 512: track, 1024: track}, seedr=3),
                fake_s("g2.jsonl", GRANITE, {256: track, 512: track}, seedr=4)], nb=200)
    assert v["S1"] == "HOLDS" and v["S2"] == "FAILS" and v["against_paper"] and not v["against_procedure"], v
    # S1 fails: against the procedure
    v = part_s([fake_s("q3.jsonl", QWEN_S, {256: short, 512: short, 1024: short}, seedr=5),
                fake_s("g3.jsonl", GRANITE, {256: short, 512: short}, seedr=6)], nb=200)
    assert v["S1"] == "FAILS" and v["S2"] == "HOLDS" and v["against_procedure"] and not v["against_paper"], v
    # only Qwen judged (Granite rescues too few): both statements undecided although Qwen's cells decide
    few = (.03, .5, .9, .97)
    v = part_s([gq, fake_s("g4.jsonl", GRANITE, {256: few, 512: few}, seedr=8)], nb=200)
    assert v["S1"] == "UNDECIDED" and v["S2"] == "UNDECIDED" and not v["against_procedure"] and not v["against_paper"], v
    # refusals in strict mode: a wrong seed, a wrong budget list, Granite at n 1500, a model missing
    for paths, why in (([fake_s("bad1.jsonl", QWEN_S, good, seed=911), gg], "seed"),
                       ([fake_s("bad2.jsonl", QWEN_S, {1024: short}, budgets="1024"), gg], "budgets"),
                       ([gq, fake_s("bad3.jsonl", GRANITE, {256: track, 512: short}, n=1500)], "Granite n"),
                       ([gq], "model missing")):
        try:
            part_s(paths, nb=10)
            raise RuntimeError(f"part S strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")

    # -- part L: the verdict rules on made-up intervals
    def lo_(judged6=True, q6=(.3, .5), d=(.05, .3), judged8=True, q8=(.3, .5)):
        o = {k: dict(judged=True, Q=(.3, .5), Q2=(nan, nan), D=(nan, nan)) for k in KS}
        o[6] = dict(judged=judged6, Q=q6, Q2=(.1, .2), D=d)
        o[8] = dict(judged=judged8, Q=q8, Q2=(nan, nan), D=(nan, nan))
        return o
    for why, kw, want in (("L2 holds: D's lower bound above 0", {}, ("HOLDS", "HOLDS")),
                          ("L2 fails: D's upper bound under 0.10", {"d": (-.05, .08)}, ("HOLDS", "FAILS")),
                          ("L2 undecided: D across both lines", {"d": (-.02, .2)}, ("HOLDS", "UNDECIDED")),
                          ("L2 undecided: both rules met (0 < D < 0.10)", {"d": (.02, .08)}, ("HOLDS", "UNDECIDED")),
                          ("L2 at D's lower bound exactly 0: not above 0", {"d": (0., .2)}, ("HOLDS", "UNDECIDED")),
                          ("L1 fails", {"q6": (.05, .15)}, ("FAILS", "HOLDS")),
                          ("L1 undecided", {"q6": (.15, .3)}, ("UNDECIDED", "HOLDS")),
                          ("k 6 not judged: both undecided", {"judged6": False}, ("UNDECIDED", "UNDECIDED"))):
        print(f"-- {why}")
        v = verdicts_l(lo_(**kw))
        assert (v["L1"], v["L2"]) == want, (why, v)
    assert verdicts_l(lo_(q6=(.05, .15), q8=(.25, .4)))["against"] and not verdicts_l(lo_(q6=(.05, .15), judged8=False))["against"]

    # -- part L on made-up files end to end
    def fake_l(name, model, copy_from, p2_rate, pf=.8, n=2000, seed=811, seedr=1):
        """p1 copied (rate 0.6) on the failed from k = copy_from; p2 copied at k with p2_rate[k]."""
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}}]
        ans, p1, p2 = "1234567891", "9234567891", "1934567891"
        for i in range(n):
            fails = rng.random() < pf
            for k in KS:
                for c in ("none", "right", "other", "p1"):
                    if c == "none" or c == "other":
                        got = "0" if fails else ans
                    elif c == "right":
                        got = ans if (not fails or rng.random() < .7) else "0"
                    else:
                        got = ans if (not fails or (k >= copy_from and rng.random() < .6)) else "0"
                    lines.append({"id": f"t{i}", "k": k, "cond": c, "key": None, "got": got, "answer": ans, "plant": p1, "plant2": p2})
            for k in KS2:
                got = ans if (not fails or rng.random() < p2_rate.get(k, 0)) else "0"
                lines.append({"id": f"t{i}", "k": k, "cond": "p2", "key": p2, "got": got, "answer": ans, "plant": p1, "plant2": p2})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)

    lg = fake_l("lg.jsonl", GRANITE, 99, {}, seedr=11)
    v = part_l([fake_l("l1.jsonl", QWEN_L, 6, {7: .6}, seedr=12), lg], nb=200)
    assert v == {"L1": "HOLDS", "L2": "HOLDS", "against": False}, v
    v = part_l([fake_l("l2.jsonl", QWEN_L, 6, {6: .6, 7: .6}, seedr=13), lg], nb=200)  # p2 copied as often at k 6: D about 0
    assert v == {"L1": "HOLDS", "L2": "FAILS", "against": False}, v
    v = part_l([fake_l("l3.jsonl", QWEN_L, 8, {6: .6, 7: .6}, seedr=14), lg], nb=200)
    assert v == {"L1": "FAILS", "L2": "FAILS", "against": True}, v
    v = part_l([fake_l("l4.jsonl", QWEN_L, 6, {7: .6}, pf=.03, seedr=15), lg], nb=200)
    assert v == {"L1": "UNDECIDED", "L2": "UNDECIDED", "against": False}, v
    for paths, why in (([fake_l("lb1.jsonl", QWEN_L, 6, {7: .6}, seed=801, seedr=16), lg], "seed"),
                       ([fake_l("lb2.jsonl", QWEN_L, 6, {7: .6}, n=200, seedr=17), lg], "n"),
                       ([lg], "model missing")):
        try:
            part_l(paths, nb=10)
            raise RuntimeError(f"part L strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")
    # the model hashes are printed when models.sha256 is beside the files
    open(os.path.join(tmp, "models.sha256"), "w").write("ab" * 32 + "  Qwen3-8B/config.json\n")
    print_model_hashes([lg])
    print("ALL TESTS PASS")


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a == ["--test"]:
            test()
        elif len(a) >= 2 and a[0] in ("part_s", "part_l"):
            smoke = a[1] == "--smoke"
            files = a[2:] if smoke else a[1:]
            if not files:
                raise SystemExit(__doc__)
            if smoke:
                print("SMOKE: any n, seed and budgets; format only, not judged\n")
            (part_s if a[0] == "part_s" else part_l)(files, strict=not smoke)
        else:
            raise SystemExit(__doc__)
    except Refuse as e:
        print(f"REFUSED: {e}")
        sys.exit(2)
