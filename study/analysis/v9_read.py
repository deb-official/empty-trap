"""Reader of protocol v9 (protocol-v9.md), parts G and L3. Written before any run, tested on made-up files (--test).

Part G, start files (jobs/start_test9.py's files: rows with k, cond, got, answer; its PLAN below). Over the failed at k (wrong with
  nothing shown and that start), as protocol v8's part L: L(k) = right with the answer less right with another problem's answer;
  Q_x(k) = (right with plant x less right with another) / L(k) (nan where L <= 0, dropped from the interval as in v8), for every
  plant x and k in the PLAN (p1, p2 at k 0, 5, 6, 7; p12 at 6, 7; pins at 6). Judged at k if L(k)'s lower bound is at least 0.05 and
  at least 100 fail. Intervals: 95%, 10,000 redraws of the problems, one stream per file seeded "0/<file name>" (v8's).
  Verdicts for Qwen3-8B only (granite-3.3-8b-instruct described):
  G1: holds if Q12(6)'s upper bound is at most 0.35 and Q12(7)'s lower bound is at least 0.55; fails if Q12(6)'s lower bound is at
      least 0.55 (branch 1) or Q12(7)'s upper bound is at most 0.35 (branch 2); else undecided, and undecided whenever k 6 or k 7 is
      not judged. Holds cannot meet either branch; both branches can be met at once, and then both are named.
  G3 (described, no verdict): Q_ins(6). Place predicts at most 0.10, content at least 0.50.
  Against the account the paper states: G1 fails, by either branch (named).
Part G, heads file (jobs/gate_heads9.py's file, Qwen3-8B, k 6; rows also carry "set": intact, induction, random_0..random_4). Per
  set, over that set's failed (wrong with nothing shown under that set): A(6) = (right with p1 less right with another) / failed,
  the plant's absolute rescue, with no condition on L; L(6) and Q(6) (plant p1) as above, described beside it for every set. A set
  is usable if at least 100 fail. One stream per file ("0/<file name>"): each redraw of the problems serves every set. G2:
  holds if, under the induction set, A(6)'s upper bound is at most 0.10 and the median over the usable random sets of A(6) is at
      least half the intact A(6); fails if, under the induction set, A(6)'s lower bound is at least half the intact A(6); undecided
      otherwise. Half the intact A(6) is half its point value; the median is over point values (with an even count, the mean of the
      middle two).
  Undecided also, each with its own printed reason: fewer than 100 fail intact, or intact A(6) undefined; intact A(6)'s lower bound
  below 0.20; fewer than three random sets usable; fewer than 100 fail under the induction set. With intact's lower bound at 0.20
  or more, holds and fails can both be met only at equality (all at 0.10); the reader then prints undecided.
Part L3 (protocol v8's jobs/start_test8.py, Falcon3-7B-Instruct): protocol v8's part L, its functions imported unchanged from
  analysis/v8_read.py (locked), with L1, L2 and the against line judged for Falcon3-7B-Instruct. If k 6 is not judged, L3 abstains.

The fixed sentences (protocol-v9.md, "Sentences") are printed with the values filled in, for the verdict reached.

Model hashes: jobs/v9-run.sh writes models.sha256 in the run folder; the reader prints it if it is beside the first file read.

Strict mode (the default) refuses, with the reason printed: part G start files not exactly one each of Qwen3-8B and
granite-3.3-8b-instruct, n 2000 and seed 812, every (condition, k) of the PLAN with 2000 rows; a heads file missing, not Qwen3-8B,
not n 2000 and seed 812, not at k 6, a set other than the protocol's (intact 0 heads, induction and random_0..4 58 each), not 2000 rows
per (condition, set), or whose problems differ from the Qwen3-8B start file's; a part L3 file not Falcon3-7B-Instruct, n 2000 and
seed 811, every (condition, k) of v8's part L with 2000 rows. --smoke reads any n, seed and models (format only, not judged).

    python3 -I analysis/v9_read.py part_g [--smoke] START.jsonl ... --heads HEADS.jsonl
    python3 -I analysis/v9_read.py part_l3 [--smoke] FILE.jsonl
    python3 -I analysis/v9_read.py --test
"""
import contextlib
import io
import json
import os
import random
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from v8_read import (KS, KS2, L_CONDS, NB, Refuse, f3, interval, l_problems, l_stats, load, model_name, need, ok,  # noqa: E402
                     print_model_hashes, verdicts_l)

nan = float("nan")
QWEN, GRANITE, FALCON = "Qwen3-8B", "granite-3.3-8b-instruct", "Falcon3-7B-Instruct"
N, SEED_G, SEED_L3 = 2000, 812, 811
# jobs/start_test9.py's PLAN (copied; --test checks it is the same)
PLAN = [(c, k) for k in (0, 5, 6, 7) for c in ("none", "right", "other", "p1", "p2")] + [("p12", 6), ("p12", 7), ("pins", 6)]
G_KS = (0, 5, 6, 7)
BASE = ("none", "right", "other")
PLANTS = {k: [c for c, kk in PLAN if kk == k and c not in BASE] for k in G_KS}
H_K, H_CONDS = 6, ("none", "right", "other", "p1")
SETS = ("intact", "induction") + tuple(f"random_{i}" for i in range(5))
RANDOM = SETS[2:]
H_SIZES = {"intact": 0, **{s: 58 for s in SETS[1:]}}
G1_UP, G1_LO, G2_LINE, G3_PLACE, G3_CONTENT = .35, .55, .10, .10, .50
AGREE = {"p1": "k - 1 digits agree in all and after the wrong one", "p2": "k - 1 agree in all, k - 2 after the wrong one",
         "p12": "k - 2 agree in all and after", "pins": "a copy by content gives the right answer, by place a wrong answer"}


def ge(x, line):
    return x == x and x >= line


def le(x, line):
    return x == x and x <= line


# ---- shared: problems as count vectors over groups (k in the start files, head sets in the heads file) ----
def vectors(rows, gkey, groups):
    """groups: [(g, plants)]. One int vector per problem (in order of first appearance): per group, fail, fail and right with the
    answer, fail and right with another's answer, then fail and right with each plant."""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][(r["cond"], r[gkey])] = r
    V = []
    for d in by.values():
        v = []
        for g, plants in groups:
            f = int(not ok(d.get(("none", g))))
            v += [f, f * ok(d.get(("right", g))), f * ok(d.get(("other", g)))] + [f * ok(d.get((x, g))) for x in plants]
        V.append(tuple(v))
    return V, list(by)


def stats(tot, groups):
    out, i = {}, 0
    for g, plants in groups:
        nf, r, o = tot[i:i + 3]
        xs = tot[i + 3:i + 3 + len(plants)]
        i += 3 + len(plants)
        L = (r - o) / nf if nf else nan
        out[g] = dict(nf=nf, L=L, Q={x: ((c - o) / nf / L if nf and L > 0 else nan) for x, c in zip(plants, xs)},
                      A={x: ((c - o) / nf if nf else nan) for x, c in zip(plants, xs)})
    return out


def measure(V, groups, fname, nb):
    """Point values, and per group judged flag and intervals of L, each Q_x and each A_x, from nb redraws seeded '0/<file name>'."""
    s = stats([sum(c) for c in zip(*V)], groups)
    rng = random.Random(f"0/{fname}")
    boot = [stats([sum(c) for c in zip(*rng.choices(V, k=len(V)))], groups) for _ in range(nb)]
    o = {}
    for g, plants in groups:
        li = interval([b[g]["L"] for b in boot])
        o[g] = dict(nf=s[g]["nf"], L=s[g]["L"], Li=li, judged=li[0] >= .05 and s[g]["nf"] >= 100,
                    Q={x: s[g]["Q"][x] for x in plants}, Qi={x: interval([b[g]["Q"][x] for b in boot]) for x in plants},
                    A={x: s[g]["A"][x] for x in plants}, Ai={x: interval([b[g]["A"][x] for b in boot]) for x in plants})
    return o


def show(g, label, m, plants, absolute=False):
    print(f"  {label}: failed {m['nf']}"
          + "".join(f", A_{x} {f3(m['A'][x])} ({f3(m['Ai'][x][0])} to {f3(m['Ai'][x][1])})" for x in plants if absolute)
          + f", L {f3(m['L'])} ({f3(m['Li'][0])} to {f3(m['Li'][1])})"
          + "".join(f", Q_{x} {f3(m['Q'][x])} ({f3(m['Qi'][x][0])} to {f3(m['Qi'][x][1])})" for x in plants)
          + ("" if m["judged"] else "  not judged"))


# ---- part G: start files ----
def check_g(files):
    names = [model_name(h["config"]) for h, _ in files]
    need(sorted(names) == sorted([QWEN, GRANITE]), f"part G needs one start file each of {QWEN} and {GRANITE}, got {names}")
    for (h, rows), name in zip(files, names):
        c = h["config"]
        need((c.get("n"), c.get("seed")) == (N, SEED_G), f"{name}: config n/seed {c.get('n')}/{c.get('seed')}, not {N}/{SEED_G}")
        cnt = defaultdict(int)
        for r in rows:
            cnt[(r["cond"], r["k"])] += 1
        need(dict(cnt) == {ck: N for ck in PLAN}, f"{name}: (condition, k) cells or row counts differ from the locked run's")


def verdict_g1(o):
    """o[k] = dict(judged, Qi={'p12': (lo, hi)}, Q={'p12': x}) for k 6 and 7. Returns HOLDS, FAILS or UNDECIDED; the fails branches
    met are in G1_BRANCHES (module level, for the caller and the tests)."""
    global G1_BRANCHES
    i6, i7 = o[6]["Qi"]["p12"], o[7]["Qi"]["p12"]
    G1_BRANCHES = []
    if not (o[6]["judged"] and o[7]["judged"]):
        g1 = "UNDECIDED"
    elif le(i6[1], G1_UP) and ge(i7[0], G1_LO):
        g1 = "HOLDS"
    else:
        G1_BRANCHES = [b for b, met in ((1, ge(i6[0], G1_LO)), (2, le(i7[1], G1_UP))) if met]
        g1 = "FAILS" if G1_BRANCHES else "UNDECIDED"
    print(f"\nG1 ({QWEN}: Q12(6)'s upper bound at most {G1_UP} and Q12(7)'s lower bound at least {G1_LO}; fails if Q12(6)'s lower bound"
          f" is at least {G1_LO} (branch 1) or Q12(7)'s upper bound is at most {G1_UP} (branch 2); needs k 6 and 7 judged): {g1}"
          + (f"  (by branch {' and '.join(map(str, G1_BRANCHES))})" if G1_BRANCHES else "")
          + ("" if o[6]["judged"] and o[7]["judged"] else
             f"  (k {' and '.join(str(k) for k in (6, 7) if not o[k]['judged'])} not judged)"))
    q6, q7 = f3(o[6]["Q"]["p12"]), f3(o[7]["Q"]["p12"])
    if g1 == "HOLDS":
        print(f'  sentence (G1 holds): "In protocol v9, fixed before its runs, a plant wrong in its first two digits came back after six'
              f' written digits on {q6} and after seven on {q7}: the copy waited for five agreeing digits, whether one leading digit'
              f' disagreed or two."')
    elif g1 == "FAILS":
        if G1_BRANCHES == [1, 2]:
            print(f'  sentence (G1 fails, both branches): "A plant wrong in its first two digits came back after six written digits on'
                  f' {q6} but not after seven ({q7}): the copy did not follow the count of agreeing digits, against the account the'
                  f' paper states."')
        elif 1 in G1_BRANCHES:
            print(f'  sentence (G1 fails, branch 1): "A plant wrong in its first two digits came back after six written digits on {q6}:'
                  f' four agreeing digits were enough, against the account the paper states."')
        elif 2 in G1_BRANCHES:
            print(f'  sentence (G1 fails, branch 2): "A plant wrong in its first two digits did not come back even after seven written'
                  f' digits, five of them agreeing ({q7}): agreeing digits alone did not start the copy."')
        print("  Section 3.2 is then rewritten to match.")
    else:
        print(f"  undecided: Q12(6) {q6} ({f3(o[6]['Qi']['p12'][0])} to {f3(o[6]['Qi']['p12'][1])}), Q12(7) {q7}"
              f" ({f3(o[7]['Qi']['p12'][0])} to {f3(o[7]['Qi']['p12'][1])}); not decided by the rule fixed before the runs")
    print(f"AGAINST THE ACCOUNT THE PAPER STATES (G1 fails, by either branch): "
          + (f"MET (branch {' and '.join(map(str, G1_BRANCHES))})" if g1 == "FAILS" else "not met"))
    return g1


G1_BRANCHES = []


def describe_g3(o):
    m, (lo, hi) = o[6]["Q"]["pins"], o[6]["Qi"]["pins"]
    where = ("at or under the place line" if le(hi, G3_PLACE) else "at or over the content line" if ge(lo, G3_CONTENT)
             else "inside neither range")
    print(f"\nG3 (described, no verdict): Q_ins(6) {f3(m)} ({f3(lo)} to {f3(hi)}){'' if o[6]['judged'] else ', k 6 not judged'}."
          f" Place predicts at most {G3_PLACE}, content at least {G3_CONTENT}; the interval lies {where}. Neither counts against the paper.")


# ---- part G: heads file ----
def check_heads(h, rows, start_answers):
    c = h["config"]
    name = model_name(c)
    need(name == QWEN, f"heads file: model {name}, not {QWEN}")
    need((c.get("n"), c.get("seed")) == (N, SEED_G), f"heads file: config n/seed {c.get('n')}/{c.get('seed')}, not {N}/{SEED_G}")
    need(h.get("k") == H_K and all(r["k"] == H_K for r in rows), f"heads file: not all at k {H_K}")
    need(h.get("sets") == H_SIZES, f"heads file: head sets {h.get('sets')}, not {H_SIZES}")
    cnt = defaultdict(int)
    for r in rows:
        cnt[(r["cond"], r["set"])] += 1
    need(dict(cnt) == {(cc, s): N for cc in H_CONDS for s in SETS}, "heads file: (condition, set) cells or row counts differ from the locked run's")
    if start_answers is not None:
        need(all(start_answers.get(r["id"]) == r["answer"] for r in rows), f"heads file: problems differ from the {QWEN} start file's")


def heads(path, nb, strict, start_answers):
    h, rows = load(path)
    if strict:
        check_heads(h, rows, start_answers)
    fname = os.path.basename(path)
    groups = [(s, ["p1"]) for s in SETS]
    V, _ = vectors(rows, "set", groups)
    o = measure(V, groups, fname, nb)
    print(f"\nheads, {model_name(h['config'])} at k {H_K} ({fname}): {len(V)} problems; per head set, over that set's failed")
    for s in SETS:
        show(s, f"{s} ({h.get('sets', {}).get(s, '?')} heads)", o[s], ["p1"], absolute=True)
    return verdict_g2(o)


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def verdict_g2(o):
    """o[set] = dict(nf, L, Li, Q={'p1': x}, Qi={'p1': (lo, hi)}, A={'p1': x}, Ai={'p1': (lo, hi)}). Judged on A(6); L(6) and Q(6)
    are described beside it."""
    it, ind = o["intact"], o["induction"]
    intact, (ilo, _) = it["A"]["p1"], it["Ai"]["p1"]
    lo, hi = ind["Ai"]["p1"]
    usable = [s for s in RANDOM if o[s]["nf"] >= 100 and o[s]["A"]["p1"] == o[s]["A"]["p1"]]
    med = median([o[s]["A"]["p1"] for s in usable]) if len(usable) >= 3 else nan
    half = intact / 2 if intact == intact else nan
    print(f"\n  usable random sets (at least 100 failed): {len(usable)} of {len(RANDOM)}; median of their A(6) (point values): {f3(med)};"
          f" intact A(6) {f3(intact)}, half of it {f3(half)}")
    print("  described, no rule: " + "; ".join(f"{s} L(6) {f3(o[s]['L'])}, Q(6) {f3(o[s]['Q']['p1'])}" for s in SETS))
    reason = None
    if it["nf"] < 100 or intact != intact:
        g2, reason = "UNDECIDED", f"intact: {it['nf']} failed (fewer than 100) or A(6) undefined: no intact value to halve"
    elif not ilo >= .20:
        g2, reason = "UNDECIDED", (f"intact A(6)'s lower bound {f3(ilo)} is below 0.20: half of it is too near 0.10 for holds and"
                                   f" fails to be told apart")
    elif len(usable) < 3:
        g2, reason = "UNDECIDED", f"only {len(usable)} of the random sets are usable (at least 100 failed), fewer than three: no median"
    elif ind["nf"] < 100 or ind["A"]["p1"] != ind["A"]["p1"]:
        g2, reason = "UNDECIDED", f"under the induction set {ind['nf']} failed, fewer than 100"
    else:
        holds, fails = le(hi, G2_LINE) and med >= half, ge(lo, half)
        if holds and fails:
            g2, reason = "UNDECIDED", "both rules met at once (at equality, all at 0.10): the protocol reads this as undecided"
        else:
            g2 = "HOLDS" if holds else "FAILS" if fails else "UNDECIDED"
    print(f"G2 ({QWEN}: under the induction set A(6)'s upper bound at most {G2_LINE} and the usable random sets' median A(6) at least"
          f" half the intact A(6); fails if under the induction set A(6)'s lower bound is at least half the intact A(6)): {g2}"
          + (f"  ({reason})" if reason else ""))
    a = f3(ind["A"]["p1"])
    if g2 == "HOLDS":
        print(f'  sentence (G2 holds): "With the release\'s induction heads silenced, Qwen3-8B took the rest from the first-digit plant on'
              f' {a} of the failed problems after six right digits, against {f3(intact)} intact and {f3(med)} with as many random heads;'
              + (f' the right answer\'s own copy fell with it (L(6) {f3(ind["L"])} against {f3(it["L"])}): these heads carry the copy, the'
                 f' plant\'s as well as the leak\'s."' if ind["Li"][1] < it["Li"][0] else
                 f' the right answer\'s own copy did not clearly fall with it (L(6) {f3(ind["L"])} against {f3(it["L"])}): these heads'
                 f' carry the plant\'s copy at the point where it starts."'))
    elif g2 == "FAILS":
        print(f'  sentence (G2 fails): "With the induction heads silenced, most of the plant\'s copy at six digits stayed ({a} against'
              f' {f3(intact)})."')
    else:
        print(f"  undecided: induction A(6) {a} ({f3(lo)} to {f3(hi)}), intact {f3(intact)}, random median {f3(med)};"
              f" not decided by the rule fixed before the runs")
    return g2, reason


def part_g(paths, heads_path=None, nb=None, strict=True, no_heads=False):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_g(files)
        need(heads_path is not None or no_heads, "part G needs the heads file (--heads), or --no-heads if the heads job failed twice")
    print_model_hashes(paths)
    groups = [(k, PLANTS[k]) for k in G_KS]
    print("counts of agreement with each plant at start k: " + "; ".join(f"{x}: {t}" for x, t in AGREE.items()) + "\n")
    v, answers = {}, None
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        V, _ = vectors(rows, "k", groups)
        o = measure(V, groups, fname, nb)
        print(f"{name} ({fname}): {len(V)} problems" + ("" if name == QWEN else "  (described, no verdict)"))
        for k in G_KS:
            show(k, f"k {k}", o[k], PLANTS[k])
        if name == QWEN:
            v["G1"] = verdict_g1(o)
            v["G1_branches"] = list(G1_BRANCHES)
            describe_g3(o)
            answers = {r["id"]: r["answer"] for r in rows}
        print()
    if "G1" not in v:
        v["G1"] = f"NOT JUDGED (no {QWEN} file)"
        print(f"G1: not judged (no {QWEN} start file)")
    v["against"] = v["G1"] == "FAILS"
    if heads_path is not None:
        v["G2"], v["G2_reason"] = heads(heads_path, nb, strict, answers)
    else:
        v["G2"], v["G2_reason"] = "NOT JUDGED (no heads file)", None
        print("\nG2: LEFT OUT (the heads job failed twice; protocol: a second failure leaves its part out)" if no_heads else "\nG2: not judged (no heads file)")
    return v


# ---- part L3: v8's part L on Falcon3-7B-Instruct ----
def check_l3(h, rows):
    name = model_name(h["config"])
    need(name == FALCON, f"part L3 needs the {FALCON} file, got {name}")
    c = h["config"]
    need((c.get("n"), c.get("seed")) == (N, SEED_L3), f"{name}: config n/seed {c.get('n')}/{c.get('seed')}, not {N}/{SEED_L3}")
    cnt = defaultdict(int)
    for r in rows:
        cnt[(r["cond"], r["k"])] += 1
    need(dict(cnt) == {ck: N for ck in L_CONDS}, f"{name}: (condition, k) cells or row counts differ from protocol v8's part L")


def part_l3(path, nb=None, strict=True):
    """As v8_read.part_l for one file (its functions imported unchanged), verdicts for Falcon3-7B-Instruct."""
    nb = nb or NB
    h, rows = load(path)
    if strict:
        check_l3(h, rows)
    print_model_hashes([path])
    name, fname = model_name(h["config"]), os.path.basename(path)
    P = l_problems(rows)
    s = l_stats(P)
    rng = random.Random(f"0/{fname}")
    boot = [l_stats(rng.choices(P, k=len(P))) for _ in range(nb)]
    print(f"{name} ({fname}): {len(P)} problems")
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
    with contextlib.redirect_stdout(io.StringIO()):  # v8's printout names Qwen3-8B; the rules are the same, the labels are reprinted
        v = verdicts_l(o)
    lt = "under"
    print(f"\nL1 ({name}: Q(6)'s lower bound at least 0.2; fails if its upper bound is {lt} 0.2; needs k 6 judged): {v['L1']}")
    both = o[6]["judged"] and o[6]["D"][0] == o[6]["D"][0] and o[6]["D"][0] > 0 and o[6]["D"][1] < .10
    print(f"L2 ({name}: D = Q(6) - Q2(6), its lower bound above 0; fails if its upper bound is {lt} 0.1; needs k 6 judged): {v['L2']}"
          + ("  (both rules met: the protocol gives no precedence)" if both else ""))
    print(f"AGAINST THE ACCOUNT (Q(6)'s upper bound {lt} 0.2 and Q(8)'s lower bound at least 0.2; k 6 and 8 judged):"
          f" {'MET' if v['against'] else 'not met'}")
    q6 = f3(s[6]["Q"])
    if not o[6]["judged"]:
        print(f"L3: k 6 is not judged in {name} (it fails too few, or the leak adds too little): L3 abstains.")
    elif v["L1"] == "HOLDS":
        print(f'  sentence (L3, L1 holds): "In Falcon3-7B, a third family, the first-digit plant was also copied after six written digits'
              f' ({q6})."')
    elif v["L1"] == "FAILS":
        print(f'  sentence (L3, L1 fails): "Falcon3-7B did not copy the first-digit plant after six written digits ({q6}): the copy at six'
              f' does not hold in every family."')
    if o[6]["judged"] and "UNDECIDED" in (v["L1"], v["L2"]):
        print(f"  undecided: Q(6) {q6} ({f3(o[6]['Q'][0])} to {f3(o[6]['Q'][1])}), D {f3(s[6]['D'])} ({f3(o[6]['D'][0])} to"
              f" {f3(o[6]['D'][1])}); not decided by the rule fixed before the runs")
    return v


# ---- tests on made-up files ----
def test():
    import ast
    import tempfile
    tmp = tempfile.mkdtemp()

    # PLAN is start_test9's
    src = open(os.path.join(HERE, "..", "jobs", "start_test9.py")).read()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PLAN")
    assert eval(compile(ast.Expression(node.value), "PLAN", "eval")) == PLAN, "PLAN differs from jobs/start_test9.py's"
    print("-- PLAN is jobs/start_test9.py's")

    def write(name, lines):
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
        return p

    # -- G1 on made-up intervals
    def g1o(i6, i7, j6=True, j7=True):
        return {6: dict(judged=j6, Q={"p12": sum(i6) / 2}, Qi={"p12": i6}), 7: dict(judged=j7, Q={"p12": sum(i7) / 2}, Qi={"p12": i7})}
    for why, args, want, branches in (
            ("G1 holds", ((.1, .35), (.55, .8)), "HOLDS", []),
            ("G1 fails by branch 1: Q12(6)'s lower bound at 0.55", ((.55, .8), (.6, .9)), "FAILS", [1]),
            ("G1 fails by both branches: Q12(6) high, Q12(7) low", ((.6, .8), (.1, .2)), "FAILS", [1, 2]),
            ("G1 fails by branch 2: Q12(7)'s upper bound at most 0.35", ((.1, .3), (.1, .35)), "FAILS", [2]),
            ("G1 undecided: Q12(6) across 0.35", ((.2, .4), (.6, .9)), "UNDECIDED", []),
            ("G1 undecided: Q12(7) under 0.55, its upper bound over 0.35", ((.1, .2), (.3, .7)), "UNDECIDED", []),
            ("G1 undecided: k 7 not judged", ((.6, .8), (.6, .9), True, False), "UNDECIDED", []),
            ("G1 undecided: k 7 not judged, even with Q12(7) low", ((.1, .3), (.1, .2), True, False), "UNDECIDED", []),
            ("G1 undecided: k 6 not judged", ((.1, .2), (.6, .9), False, True), "UNDECIDED", [])):
        print(f"-- {why}")
        assert verdict_g1(g1o(*args)) == want and G1_BRANCHES == branches, (why, G1_BRANCHES)

    # -- G2 on made-up sets: A(6) and its interval per set; L and Q described
    assert abs(median([.3, .6, .4, .5]) - .45) < 1e-12 and median([.5, .1, .3]) == .3
    print("-- median: the middle value, or the mean of the middle two")

    def g2o(ind=(.0, .05), intact=.7, intact_i=None, rand=(.6, .7, .7, .8, .5), rand_nf=None, ind_L=(.3, .5), ind_nf=1500,
            intact_nf=1500):
        def one(nf, a, ai, li=(.5, .7)):
            L = sum(li) / 2
            return dict(nf=nf, L=L, Li=li, judged=li[0] >= .05 and nf >= 100, A={"p1": a}, Ai={"p1": ai},
                        Q={"p1": a / L if L > 0 else nan}, Qi={"p1": (ai[0] / L, ai[1] / L) if L > 0 else (nan, nan)})
        o = {s: one(nf, q, (q - .05, q + .05)) for s, q, nf in zip(RANDOM, rand, rand_nf or (1500,) * 5)}
        o["intact"] = one(intact_nf, intact, intact_i or (intact - .05, intact + .05))
        o["induction"] = one(ind_nf, sum(ind) / 2, ind, ind_L)
        return o
    for why, kw, want, rsub in (
            ("G2 holds", {}, "HOLDS", None),
            ("G2 fails: induction lower bound at half the intact", {"ind": (.35, .6)}, "FAILS", None),
            ("G2 undecided: induction interval across both lines", {"ind": (.05, .3)}, "UNDECIDED", None),
            ("G2 undecided: random median under half the intact", {"rand": (.1, .2, .3, .6, .7)}, "UNDECIDED", None),
            ("G2 holds with L collapsed under the induction set (A measured)", {"ind_L": (-.01, .02), "ind": (.0, .03)}, "HOLDS", None),
            ("G2 undecided: too few failed under the induction set", {"ind_nf": 50}, "UNDECIDED", "fewer than 100"),
            ("G2 undecided: too few failed intact", {"intact_nf": 80}, "UNDECIDED", "intact: 80 failed"),
            ("G2 undecided: intact A undefined", {"intact": nan, "intact_i": (nan, nan), "intact_nf": 0}, "UNDECIDED", "undefined"),
            ("G2 holds: median over four usable random sets, the mean of the middle two",
             {"intact": .84, "rand": (.3, .4, .5, .6, .9), "rand_nf": (1500, 1500, 1500, 1500, 60)}, "HOLDS", None),
            ("G2 undecided: median over four usable sets under half the intact",
             {"intact": .92, "rand": (.3, .4, .5, .6, .9), "rand_nf": (1500, 1500, 1500, 1500, 60)}, "UNDECIDED", None),
            ("G2 undecided: three random sets unusable", {"rand_nf": (1500, 50, 50, 50, 1500)}, "UNDECIDED", "no median"),
            ("G2 undecided: intact A lower bound under 0.20", {"intact": .25, "intact_i": (.15, .35), "ind": (.0, .05)},
             "UNDECIDED", "below 0.20"),
            ("G2 undecided: both rules met at equality, all at 0.10",
             {"intact": .2, "intact_i": (.2, .3), "ind": (.1, .1), "rand": (.2, .2, .2, .2, .2)}, "UNDECIDED", "both rules met")):
        print(f"-- {why}")
        g2, reason = verdict_g2(g2o(**kw))
        assert g2 == want and (rsub is None and reason is None or rsub in (reason or "")), (why, g2, reason)

    # -- part G end to end on made-up files
    ANS = "1234567891"

    def fake_g(name, model, rates, pf=.8, n=N, seed=SEED_G, seedr=1, drop=None):
        """rates[(plant, k)]: chance a failed problem is right with that plant shown (another's answer: never; the answer: 0.7)."""
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}, "plan": PLAN}]
        for i in range(n):
            fails = rng.random() < pf
            for c, k in PLAN:
                if (c, k) == drop:
                    continue
                if not fails:
                    got = ANS
                elif c in ("none", "other"):
                    got = "0"
                elif c == "right":
                    got = ANS if rng.random() < .7 else "0"
                else:
                    got = ANS if rng.random() < rates.get((c, k), 0) else "0"
                lines.append({"id": f"g{i}", "k": k, "cond": c, "key": None, "answer": ANS, "got": got})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)

    def fake_h(name, ind_right=.7, ind_p1=0., rand_p1=.5, n=N, seed=SEED_G, seedr=2, model=QWEN, sizes=None, answer=ANS):
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}, "k": H_K, "conds": list(H_CONDS),
                  "sets": sizes or H_SIZES}]
        fails = [rng.random() < .8 for _ in range(n)]
        for s in SETS:
            pr = .5 if s == "intact" else ind_p1 if s == "induction" else rand_p1
            rr = ind_right if s == "induction" else .7
            for i in range(n):
                for c in H_CONDS:
                    got = (answer if not fails[i] else "0" if c in ("none", "other") else
                           answer if rng.random() < (rr if c == "right" else pr) else "0")
                    lines.append({"id": f"g{i}", "k": H_K, "cond": c, "set": s, "key": None, "answer": answer, "got": got})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)

    place = {("p1", 6): .5, ("p1", 7): .6, ("p2", 6): .4, ("p2", 7): .5, ("p12", 7): .55, ("pins", 6): .03}
    gr = fake_g("g-granite.jsonl", GRANITE, place, seedr=3)
    hh = fake_h("h-holds.jsonl")
    v = part_g([fake_g("g-holds.jsonl", QWEN, {**place, ("p12", 6): .05}, seedr=4), gr], hh, nb=200)
    assert (v["G1"], v["G2"], v["against"]) == ("HOLDS", "HOLDS", False), v
    v = part_g([fake_g("g-fails.jsonl", QWEN, {**place, ("p12", 6): .5}, seedr=5), gr], fake_h("h-fails.jsonl", ind_p1=.5), nb=200)
    assert (v["G1"], v["G1_branches"], v["G2"], v["against"]) == ("FAILS", [1], "FAILS", True), v
    v = part_g([fake_g("g-und.jsonl", QWEN, {**place, ("p12", 6): .3}, seedr=6), gr],
               fake_h("h-collapse.jsonl", ind_right=.01, ind_p1=.01), nb=200)
    assert v["G1"] == "UNDECIDED" and v["G2"] == "HOLDS", v  # L collapsed under the induction set: G2 still read on A(6)
    v = part_g([fake_g("g-fails2.jsonl", QWEN, {**place, ("p12", 6): .05, ("p12", 7): .05}, seedr=11), gr], hh, nb=200)
    assert (v["G1"], v["G1_branches"], v["against"]) == ("FAILS", [2], True), v
    v = part_g([fake_g("g-few.jsonl", QWEN, place, pf=.03, seedr=7), gr], fake_h("h-und.jsonl", ind_p1=.2), nb=200)
    assert v["G1"] == "UNDECIDED" and v["G2"] == "UNDECIDED" and v["G2_reason"] is None, v
    gq = fake_g("g-q.jsonl", QWEN, place, seedr=8)
    for args, why in ((([fake_g("gb1.jsonl", QWEN, place, seed=811, seedr=9), gr], hh), "start seed"),
                      (([gq], hh), "Granite missing"),
                      (([gq, gr], None), "heads file missing"),
                      (([fake_g("gb2.jsonl", QWEN, place, drop=("pins", 6), seedr=10), gr], hh), "a PLAN cell missing"),
                      (([gq, gr], fake_h("hb1.jsonl", seed=9)), "heads seed"),
                      (([gq, gr], fake_h("hb2.jsonl", sizes={**H_SIZES, "induction": 57})), "heads set size"),
                      (([gq, gr], fake_h("hb3.jsonl", model=GRANITE)), "heads model"),
                      (([gq, gr], fake_h("hb4.jsonl", answer="1234567890")), "heads problems differ")):
        try:
            part_g(*args, nb=10)
            raise RuntimeError(f"part G strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")

    # -- part L3: v8's rules, judged for Falcon3-7B-Instruct
    def fake_l(name, model, copy_from, p2_rate, pf=.8, n=N, seed=SEED_L3, seedr=1):
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}}]
        p1, p2 = "9234567891", "1934567891"
        for i in range(n):
            fails = rng.random() < pf
            for k in KS:
                for c in ("none", "right", "other", "p1"):
                    if c in ("none", "other"):
                        got = "0" if fails else ANS
                    elif c == "right":
                        got = ANS if (not fails or rng.random() < .7) else "0"
                    else:
                        got = ANS if (not fails or (k >= copy_from and rng.random() < .6)) else "0"
                    lines.append({"id": f"t{i}", "k": k, "cond": c, "key": None, "got": got, "answer": ANS, "plant": p1, "plant2": p2})
            for k in KS2:
                got = ANS if (not fails or rng.random() < p2_rate.get(k, 0)) else "0"
                lines.append({"id": f"t{i}", "k": k, "cond": "p2", "key": p2, "got": got, "answer": ANS, "plant": p1, "plant2": p2})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)

    v = part_l3(fake_l("f1.jsonl", FALCON, 6, {7: .6}, seedr=12), nb=200)
    assert v == {"L1": "HOLDS", "L2": "HOLDS", "against": False}, v
    v = part_l3(fake_l("f2.jsonl", FALCON, 6, {6: .6, 7: .6}, seedr=13), nb=200)
    assert v == {"L1": "HOLDS", "L2": "FAILS", "against": False}, v
    v = part_l3(fake_l("f3.jsonl", FALCON, 8, {6: .6, 7: .6}, seedr=14), nb=200)
    assert v == {"L1": "FAILS", "L2": "FAILS", "against": True}, v
    v = part_l3(fake_l("f4.jsonl", FALCON, 6, {7: .6}, pf=.03, seedr=15), nb=200)
    assert v == {"L1": "UNDECIDED", "L2": "UNDECIDED", "against": False}, v
    for path, why in ((fake_l("fb1.jsonl", FALCON, 6, {7: .6}, seed=812, seedr=16), "seed"),
                      (fake_l("fb2.jsonl", FALCON, 6, {7: .6}, n=200, seedr=17), "n"),
                      (fake_l("fb3.jsonl", QWEN, 6, {7: .6}, seedr=18), "model")):
        try:
            part_l3(path, nb=10)
            raise RuntimeError(f"part L3 strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")
    open(os.path.join(tmp, "models.sha256"), "w").write("ab" * 32 + "  Falcon3-7B-Instruct/config.json\n")
    print_model_hashes([os.path.join(tmp, "f1.jsonl")])
    print("ALL TESTS PASS")


def main(a):
    if a == ["--test"]:
        return test()
    if not a or a[0] not in ("part_g", "part_l3"):
        raise SystemExit(__doc__)
    part, rest = a[0], a[1:]
    smoke = "--smoke" in rest
    rest = [x for x in rest if x != "--smoke"]
    no_heads = "--no-heads" in rest
    rest = [x for x in rest if x != "--no-heads"]
    heads_path = None
    if "--heads" in rest:
        i = rest.index("--heads")
        if i + 1 >= len(rest):
            raise SystemExit(__doc__)
        heads_path = rest[i + 1]
        rest = rest[:i] + rest[i + 2:]
    if not rest or (part == "part_l3" and (len(rest) != 1 or heads_path or no_heads)) or (no_heads and heads_path):
        raise SystemExit(__doc__)
    if smoke:
        print("SMOKE: any n, seed and models; format only, not judged\n")
    if part == "part_g":
        part_g(rest, heads_path, strict=not smoke, no_heads=no_heads)
    else:
        part_l3(rest[0], strict=not smoke)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refuse as e:
        print(f"REFUSED: {e}")
        sys.exit(2)
