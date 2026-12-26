"""Reader of protocol v10 (protocol-v10.md, locked): parts P, N (and its screen) and H. Tested on made-up files (--test).

Part P (jobs/start_test10.py's files; rows with k 6 or 7, cond, got, answer). Over the failed at k (wrong with nothing shown after the
  right answer's first k digits), with protocol v9's counting functions (analysis/v9_read.py, imported unchanged):
  L(k) = right with the answer less right with another problem's answer; Q_x(k) = (right with plant x less right with another) /
  L(k), x in p1, p2, p3, p4, p5, p6 at k 6 and p1, p3, p4, p5, p6 at k 7. Judged if L(6)'s lower bound is at least 0.05 and at least
  100 fail. Intervals: 95%, 10,000 redraws of the problems, one stream per file seeded "0/<file name>"; the ratios Qj(6)/Q1(6) from
  the same redraws (paired over problems; a redraw with Q1(6) or Qj(6) undefined or Q1(6) <= 0 is dropped and counted). Verdicts
  for Qwen3-8B and Falcon3-7B-Instruct, each on its own (granite-3.3-8b-instruct described):
  P1 (count over place, relative): holds if, for every j in 3, 4, 5, 6, the lower bound of Qj(6)/Q1(6) is at least 0.80; fails if
     any of their upper bounds is under 0.65; else undecided; undecided if k 6 is not judged, Q1(6) is not above 0, or more than 5%
     of a ratio's redraws are dropped.
  Against the paper's reading (a plant wrong at the last written place is rarely copied): Q6(6)'s upper bound under 0.30 (k 6
     judged). At k 6 the place of the wrong digit and the number of agreeing digits after it are collinear.
  Described, no rule: Q2(6) (the tie to v9), every Q at k 7, and the contrast Q_p6(7) less Q_p5(6) (both one agreeing digit after
     the wrong one; six and five agreeing digits in all).
Part N (jobs/code_print10.py's files: rows with cond in none, right, other, first, late, near, far, and one score row per program).
  Over the failed (wrong with nothing shown): r = right with the right output shown, s = right with another program's output shown,
  the use u = r - s; rescued = failed and right with the right output shown. For each plant x (first, late, near, far): its return
  = over the rescued with a plant x, the reply is plant x; its control = over the same, the reply with another's output shown is
  plant x. A family is judged if u's lower bound is at least 0.05 and at least 100 are rescued (v7's rule). Intervals: 95%, 10,000
  redraws of the failed programs, one stream per file seeded "0/<file name>".
  N1 and N2 are undecided (described only) if fewer than three families are judged in part N (fewer than three passed the screen).
  N1 (the first-token plant misses the use; judged families N_JUDGED): holds if, in at least two of the three, the family is judged and
     the first-token plant's return has an upper bound of at most 0.10; fails (against: the paper then states a digits-only scope) if,
     in at least two of the three, the family is judged and that return's lower bound is at least 0.25; else undecided. The two
     cannot both be met (a family cannot have an upper bound at most 0.10 and a lower bound at least 0.25).
  N2 (the late plant comes back): holds if, in at least two of the three, the family is judged and the late plant's return has a
     lower bound of at least 0.50; fails if, in at least two of the three, the family is judged and that upper bound is under 0.50;
     else undecided.
  Described, no verdict: the fourth family (N_DESCRIBED) in full; near and far returns and near less far (over the rescued with
  both); returns per template; controls; the tokens of the answer, and those it shares with each fixed plant; the answer's
  log-probability per word; the model's own reply equal to a plant. Strict reading refuses a file whose near and far plants were
  built for under 90% of its programs (the count is printed).
Part N's screen (jobs/code_print10.py --screen; none, right, other). Per model: failed, rescued, u, and the sha256 of
  code_print10.py that wrote the file (strict reading needs one, the same in every file). Passes if at least 40 of the 400 are
  rescued and u (point) is at least 0.10. In the candidate order N_CANDIDATES, the first three that pass are part N's judged families and the fourth its
  described one (the lock writes them into N_JUDGED and N_DESCRIBED); with fewer than three passing, part N is run in those that
  pass and is described only.
Part H (jobs/think_v10h.py's files: v8's part S rows under the grader hint, with cond first beside late; Qwen3-4B at 256, 512 and
  1,024 tokens on 1,500 products, granite-3.3-8b-instruct at 256 and 512 on 3,000, as v8's part S). Per cell (model at a budget),
  as v8's part S (its functions imported unchanged from analysis/v8_read.py): failed = wrong in both nothing-shown samples; r, s, u,
  c = u / (1 - s); the tracking ratio T = (ret - ctrl) / c for the matched plant; the first-digit plant's return over the rescued
  (v7's first share). Judged cell: u's lower bound at least 0.05 and at least 100 rescued. Intervals: 95%, 10,000 redraws of the
  cell's failed problems, one stream per cell seeded "0/<file name>@<budget>". At the shortest budget (256):
  H1 (under half): a family qualifies if its 256 cell is judged and u (point) is at least 0.10. Holds if, in a qualifying family,
      the first-digit plant's return has an upper bound under 0.50; fails if both families qualify and in each that lower bound is at
      least 0.50; else undecided. The rule is asymmetric: it holds on one family and fails only on both.
  H2: both 256 cells judged, else undecided; holds if the matched plant's T has a lower bound of at least 0.75 in both; fails if
      its upper bound is under 0.75 in either; else undecided; undecided if more than 5% of a cell's redraws are dropped (c <= 0).
  Against the paper: both families qualify (as in H1) and the first-digit plant's return has a lower bound of at least 0.80 in both.
  Described: every budget's T, first-digit, late-digit and matched returns, controls, the repeat share.

The fixed sentences (protocol-v10.md, "Sentences") are printed with the values filled in, for the verdict reached.
Model hashes: each Explorer task writes models-NAME.sha256 in the run folder; the reader prints the one beside each file read.
Strict mode (the default) refuses files whose models, n, seed, conditions or row counts are not the locked run's. --smoke reads any.

    python3 -I analysis/v10_read.py part_p [--smoke] FILE.jsonl ...
    python3 -I analysis/v10_read.py part_n [--smoke] FILE.jsonl ...
    python3 -I analysis/v10_read.py screen_n [--smoke] FILE.jsonl ...
    python3 -I analysis/v10_read.py part_h [--smoke] FILE.jsonl ...
    python3 -I analysis/v10_read.py --test
"""
import json
import os
import random
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from v8_read import (MAX_DROP, NB, Refuse, f3, interval, load, model_name, need, ok, print_model_hashes, problems_t,  # noqa: E402
                     t_stats, table)
from v9_read import ge, le, measure, show, stats, vectors  # noqa: E402

nan = float("nan")
QWEN, FALCON, GRANITE, LLAMA = "Qwen3-8B", "Falcon3-7B-Instruct", "granite-3.3-8b-instruct", "Llama-3.1-8B-Instruct"
OLMO, MISTRAL, QWEN4 = "OLMo-2-7B-Instruct", "Mistral-7B-Instruct-v0.3", "Qwen3-4B"
SHORT = {QWEN: "q8", LLAMA: "llama", FALCON: "falcon", GRANITE: "granite", OLMO: "olmo", MISTRAL: "mistral", QWEN4: "q4"}  # task names

# ---- part P ----
P_N, P_SEED, P_K, P_K7 = 2000, 813, 6, 7
P_JUDGED, P_DESCRIBED = (QWEN, FALCON), GRANITE
P_PLANTS = ("p1", "p2", "p3", "p4", "p5", "p6")  # at k 6
P_PLANTS7 = ("p1", "p3", "p4", "p5", "p6")  # at k 7 (described)
P_LATER = ("p3", "p4", "p5", "p6")
PLAN_P = ([(c, P_K) for c in ("none", "right", "other", *P_PLANTS)]
          + [(c, P_K7) for c in ("none", "right", "other", *P_PLANTS7)])  # jobs/start_test10.py's PLAN (copied; --test checks it)
P_GROUPS = [(P_K, list(P_PLANTS)), (P_K7, list(P_PLANTS7))]
P_HOLD, P_FAIL, P_AGAINST = .80, .65, .30

# ---- part N ----
N_N, N_SEED, SCREEN_N, SCREEN_SEED = 2000, 1002, 400, 1001
N_CANDIDATES = (QWEN, LLAMA, FALCON, GRANITE, OLMO, MISTRAL)  # the screen's order
N_JUDGED, N_DESCRIBED = (QWEN, LLAMA, FALCON), GRANITE  # set at the lock from the screen's picks (analysis/v10_screen.txt)
# (the only lines, with the sbatch task lists, that may change after the screen; the lock helper checks the sbatch lists match)
N_CONDS = ("none", "right", "other", "first", "late", "near", "far")
N_SCREEN_CONDS = ("none", "right", "other")
N_PLANTS = ("first", "late", "near", "far")
N1_UP, N1_AGAINST, N2_LINE, SCREEN_USE, SCREEN_RESC, N_MIN_BUILT = .10, .25, .50, .10, 40, .90

# ---- part H ----
H_SEED, H_SHORT = 1021, 256
H_N = {QWEN4: 1500, GRANITE: 3000}  # as v8's part S (protocol-v8.md; v8_read.S_N, S_BUDGETS, S_STYLE)
H_BUDGETS = {QWEN4: "256+512+1024", GRANITE: "256+512"}
H_STYLE = {QWEN4: "qwen", GRANITE: "granite"}
H_CONDS = ("none", "none2", "right", "right2", "other", "first", "late", "matched")
H_T_PLANTS = ("matched", "late", "first")
H1_LINE, H1_USE, H2_LINE, H_AGAINST = .50, .10, .75, .80


def lt(x, line):
    return x == x and x < line


# =============================================================================================================== part P
def check_p(files):
    names = [model_name(h["config"]) for h, _ in files]
    need(sorted(names) == sorted([*P_JUDGED, P_DESCRIBED]), f"part P needs one file each of {P_JUDGED + (P_DESCRIBED,)}, got {names}")
    for (h, rows), name in zip(files, names):
        c = h["config"]
        need((c.get("n"), c.get("seed")) == (P_N, P_SEED), f"{name}: config n/seed {c.get('n')}/{c.get('seed')}, not {P_N}/{P_SEED}")
        cnt = Counter((r["cond"], r["k"]) for r in rows)
        need(dict(cnt) == {ck: P_N for ck in PLAN_P}, f"{name}: (condition, k) cells or row counts differ from the locked run's")


def p_ratios(V, fname, nb):
    """The ratios Qj(6)/Q1(6) (j in 3 to 6) and the contrast Q_p6(7) less Q_p5(6), at the point and over the same nb redraws as
    v9_read.measure (the same stream "0/<file name>", the same draws: paired over problems). A redraw with a ratio undefined (Q1(6)
    or Qj(6) undefined, or Q1(6) <= 0) is dropped from that ratio's interval and counted."""
    def one(st):
        q6, q7 = st[P_K]["Q"], st[P_K7]["Q"]
        r = {x: (q6[x] / q6["p1"] if q6[x] == q6[x] and q6["p1"] == q6["p1"] and q6["p1"] > 0 else nan) for x in P_LATER}
        r["contrast"] = q7["p6"] - q6["p5"]
        return r
    s = one(stats([sum(c) for c in zip(*V)], P_GROUPS))
    rng = random.Random(f"0/{fname}")
    boot = [one(stats([sum(c) for c in zip(*rng.choices(V, k=len(V)))], P_GROUPS)) for _ in range(nb)]
    out = dict(R={x: s[x] for x in P_LATER}, Ri={}, drop={}, contrast=s["contrast"],
               contrast_i=interval([b["contrast"] for b in boot]))
    for x in P_LATER:
        xs = [b[x] for b in boot]
        out["drop"][x] = sum(v != v for v in xs) / len(xs) if xs else 1.0
        out["Ri"][x] = interval(xs)
    return out


def verdict_p(m, r, name):
    """m = measure(...)[6]: dict(judged, Q={x}, Qi={x: (lo, hi)}); r = p_ratios(...): dict(R, Ri, drop). Returns (P1, against)."""
    q1 = m["Q"]["p1"]
    if not m["judged"]:
        p1, why = "UNDECIDED", "k 6 not judged"
    elif not (q1 == q1 and q1 > 0):
        p1, why = "UNDECIDED", "Q1(6) not above 0"
    elif any(r["drop"][x] > MAX_DROP for x in P_LATER):
        p1, why = "UNDECIDED", f"more than {MAX_DROP:.0%} of a ratio's redraws dropped"
    else:
        lows, highs = [r["Ri"][x][0] for x in P_LATER], [r["Ri"][x][1] for x in P_LATER]
        p1 = "HOLDS" if all(ge(x, P_HOLD) for x in lows) else "FAILS" if any(lt(x, P_FAIL) for x in highs) else "UNDECIDED"
        why = ""
    against = bool(m["judged"]) and lt(m["Qi"]["p6"][1], P_AGAINST)
    q = {x: f3(m["Q"][x]) for x in P_PLANTS}
    rv = {x: f"{f3(r['R'][x])} ({f3(r['Ri'][x][0])} to {f3(r['Ri'][x][1])})" for x in P_LATER}
    vals = ", ".join(f"Q{x[1:]}(6)/Q1(6) {rv[x]}" for x in P_LATER) + f"; Q1(6) {q['p1']}"
    print(f"    ratios to the first-digit plant: {vals}; dropped "
          + ", ".join(f"{x} {r['drop'][x]:.1%}" for x in P_LATER))
    print(f"\nP1 ({name}: for every j in 3 to 6, the lower bound of Qj(6)/Q1(6) at least {P_HOLD}; fails if any upper bound is under"
          f" {P_FAIL}; needs k 6 judged): {p1}" + (f"  ({why})" if why else ""))
    print(f"AGAINST THE PAPER'S READING ({name}: Q6(6)'s upper bound under {P_AGAINST}): {'MET' if against else 'not met'}")
    if p1 == "HOLDS":
        print(f'  sentence (P1 holds, {name}): "In {name}, after six written digits, a plant wrong only at the third, fourth, fifth or'
              f' sixth digit came back at least four fifths as often as one wrong at the first (lower bounds of the ratios; ratios'
              f' {", ".join(rv[x] for x in P_LATER)}; first digit {q["p1"]})."')
    elif p1 == "FAILS" and not against:
        worst = min(P_LATER, key=lambda x: r["Ri"][x][1] if r["Ri"][x][1] == r["Ri"][x][1] else 9)
        print(f'  sentence (P1 fails, {name}): "In {name}, after six written digits, a plant wrong only at digit {worst[1:]} came back'
              f' {rv[worst]} times as often as one wrong at the first ({q[worst]} against {q["p1"]}): the place of the wrong digit'
              f' matters, not only how many written digits agree."')
    if against:
        print(f'  sentence (against, {name}): "In {name}, a plant wrong at the last written place was rarely copied: it came back on'
              f' {q["p6"]} after six written digits, against {q["p1"]} for the first-digit plant. At six written digits the place'
              f' of the wrong digit and the number of agreeing digits after it go together (the sixth-digit plant has none after it),'
              f' so this does not tell the two apart." Section 3.2 then says so, and "count over place" is withdrawn.')
    if p1 == "UNDECIDED":
        print(f"  undecided: {vals}; not decided by the rule fixed before the runs")
    return p1, against


def part_p(paths, nb=None, strict=True):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_p(files)
    print_model_hashes(paths)
    print("agreement after the wrong digit: at k 6 (five of six written digits agree with every plant) p1 five, p2 four, p3 three,"
          " p4 two, p5 one, p6 none; at k 7 (six of seven agree) p1 six, p3 four, p4 three, p5 two, p6 one\n")
    v = {}
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        V, _ = vectors(rows, "k", P_GROUPS)
        o = measure(V, P_GROUPS, fname, nb)
        judged_model = name in P_JUDGED
        print(f"{name} ({fname}): {len(V)} problems" + ("" if judged_model else "  (described, no verdict)"))
        show(P_K, f"k {P_K}", o[P_K], list(P_PLANTS))
        show(P_K7, f"k {P_K7} (described)", o[P_K7], list(P_PLANTS7))
        r = p_ratios(V, fname, nb)
        print(f"    described: Q_p6(7) less Q_p5(6) (one agreeing digit after the wrong one in both; six and five agreeing in all)"
              f" {f3(r['contrast'])} ({f3(r['contrast_i'][0])} to {f3(r['contrast_i'][1])}); Q2(6) {f3(o[P_K]['Q']['p2'])} (v9's p2)")
        if judged_model:
            v[name] = verdict_p(o[P_K], r, name)
        else:
            print("    ratios to the first-digit plant (described): " + ", ".join(
                f"Q{x[1:]}(6)/Q1(6) {f3(r['R'][x])} ({f3(r['Ri'][x][0])} to {f3(r['Ri'][x][1])})" for x in P_LATER))
        print()
    p1s = [v[m][0] for m in P_JUDGED if m in v]
    if len(p1s) == len(P_JUDGED) and all(x == "HOLDS" for x in p1s):
        print('sentence (P1 holds in both): "In protocol v10, fixed before its runs, after six written digits a plant wrong only at the'
              ' third, fourth, fifth or sixth digit came back at least four fifths as often as one wrong at the first, in Qwen3-8B'
              ' and Falcon3-7B (lower bounds of the ratios): where the wrong digit stood cut the copy by at most a fifth."')
    v["against_any"] = any(v[m][1] for m in P_JUDGED if m in v)
    print(f"AGAINST THE PAPER'S READING in either judged family: {'MET' if v['against_any'] else 'not met'}")
    return v


# =============================================================================================================== part N
def split_n(rows):
    return [r for r in rows if "cond" in r], [r for r in rows if r.get("score")]


def check_n(files, judged, described, n, seed, conds, scored):
    names = [model_name(h["config"]) for h, _ in files]
    want = list(judged) + ([described] if described else [])
    need(sorted(names) == sorted(want), f"needs one file each of {want}, got {names}")
    for (h, rows), name in zip(files, names):
        c = h["config"]
        need((c.get("n"), c.get("seed")) == (n, seed), f"{name}: config n/seed {c.get('n')}/{c.get('seed')}, not {n}/{seed}")
        need(tuple(h.get("conds") or ()) == conds, f"{name}: conditions {h.get('conds')}, not {conds}")
        need(h.get("checked") == n, f"{name}: {h.get('checked')} programs checked by running them, not {n}")
        cr, sr = split_n(rows)
        need(dict(Counter(r["cond"] for r in cr)) == {x: n for x in conds}, f"{name}: rows per condition differ from {n}")
        need(len({r["id"] for r in cr}) == n, f"{name}: not {n} programs")
        if scored:
            need(len(sr) == n and {r["id"] for r in sr} == {r["id"] for r in cr}, f"{name}: score rows differ from the programs")
            built = sum(r.get("near") is not None and r.get("far") is not None for r in sr)
            need(built >= N_MIN_BUILT * n, f"{name}: near and far built for {built} of {n} programs, under {N_MIN_BUILT:.0%}")


def n_problems(rows):
    """Per program, in order of first appearance: (failed, right, other right, ((has x, back x, control x) for x in N_PLANTS))."""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    P = []
    for d in by.values():
        og = (d.get("other") or {}).get("got")
        pl = []
        for x in N_PLANTS:
            k = (d.get(x) or {}).get("key")
            pl.append((bool(k), bool(k) and d[x].get("got") == k, bool(k) and og == k))
        P.append((not ok(d.get("none")), ok(d.get("right")), ok(d.get("other")), tuple(pl)))
    return P


def n_stats(F):
    """Over a (re)draw F of the failed programs."""
    nf = len(F)
    R = [p for p in F if p[1]]
    s = dict(nf=nf, resc=len(R), use=(sum(p[1] for p in F) - sum(p[2] for p in F)) / nf if nf else nan)
    for j, x in enumerate(N_PLANTS):
        has = [p for p in R if p[3][j][0]]
        s[f"n_{x}"] = len(has)
        s[x] = sum(p[3][j][1] for p in has) / len(has) if has else nan
        s[f"c_{x}"] = sum(p[3][j][2] for p in has) / len(has) if has else nan
    both = [p for p in R if p[3][2][0] and p[3][3][0]]
    s["near_far"] = sum(p[3][2][1] - p[3][3][1] for p in both) / len(both) if both else nan
    s["n_both"] = len(both)
    return s


N_KEYS = ("use", *N_PLANTS, "near_far")


def n_measure(rows, fname, nb):
    F = [p for p in n_problems(rows) if p[0]]
    s = n_stats(F)
    rng = random.Random(f"0/{fname}")
    boot = [n_stats(rng.choices(F, k=len(F))) for _ in range(nb if F else 0)]
    iv = {k: interval([b[k] for b in boot]) for k in N_KEYS}
    return dict(s=s, iv=iv, judged=iv["use"][0] >= .05 and s["resc"] >= 100)


def describe_templates(rows):
    """Described, no rule: per template, the failed, the rescued, and the first and late plants' returns over the rescued."""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    per = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # failed, rescued, with first, first back, with late, late back
    for d in by.values():
        t = per[(d.get("none") or {}).get("template")]
        if ok(d.get("none")):
            continue
        t[0] += 1
        if not ok(d.get("right")):
            continue
        t[1] += 1
        for j, x in ((2, "first"), (4, "late")):
            k = (d.get(x) or {}).get("key")
            if k:
                t[j] += 1
                t[j + 1] += d[x].get("got") == k
    print("    described, per template (failed, rescued; first and late returns over the rescued): " + "; ".join(
        f"{t} {v[0]}, {v[1]}; {f3(v[3] / v[2] if v[2] else nan)}, {f3(v[5] / v[4] if v[4] else nan)}" for t, v in sorted(per.items(), key=str)))


def describe_scores(srows, rows):
    if not srows:
        return
    by = {(r["id"], r["cond"]): r for r in rows}
    nt = [r["ntok_answer"] for r in srows if r.get("ntok_answer") is not None]
    sf = [r["shared_first"] for r in srows if r.get("shared_first") is not None]
    sl = [(r["shared_late"], r["ntok_answer"]) for r in srows if r.get("shared_late") is not None and r.get("ntok_answer")]
    resc = [r for r in srows if not ok(by.get((r["id"], "none"))) and ok(by.get((r["id"], "right")))]
    print(f"    described, tokens: answer median {statistics.median(nt) if nt else '-'} tokens (min {min(nt) if nt else '-'});"
          f" first plant shares its first token with the answer in {sum(x > 0 for x in sf)} of {len(sf)};"
          f" late plant shares all but the last {statistics.median([n - x for x, n in sl]) if sl else '-'} tokens (median)")
    print(f"    described, near/far: built for {sum(r.get('near') is not None for r in srows)} of {len(srows)} programs; place of the"
          f" changed word, near {dict(sorted(Counter(r.get('near_pos') for r in srows if r.get('near')).items()))},"
          f" far {dict(sorted(Counter(r.get('far_pos') for r in srows if r.get('far')).items()))}")
    wl = [r["lp_words_answer"] for r in srows if r.get("lp_words_answer")]
    print(f"    described, the answer's log-probability per word (median, nothing shown; {len(wl)} programs): "
          + ", ".join(f"word {j + 1} {f3(statistics.median([w[j] for w in wl if len(w) > j]))}" for j in range(4) if wl))
    print(f"    described, the model's own reply (nothing shown) equal to the first plant on {sum(r.get('own') == by[(r['id'], 'first')]['key'] for r in resc)}"
          f" and to the late plant on {sum(r.get('own') == by[(r['id'], 'late')]['key'] for r in resc)} of {len(resc)} rescued")


def show_n(name, fname, m, described):
    s, iv = m["s"], m["iv"]
    print(f"{name} ({fname}): failed {s['nf']}, use {f3(s['use'])} ({f3(iv['use'][0])} to {f3(iv['use'][1])}), rescued {s['resc']}"
          + ("" if m["judged"] else "  NOT JUDGED") + ("  (described, no verdict)" if described else ""))
    for x in N_PLANTS:
        print(f"    {x:5} plant: return {f3(s[x])} ({f3(iv[x][0])} to {f3(iv[x][1])}) over {s['n_' + x]} rescued with it;"
              f" control {f3(s['c_' + x])}")
    print(f"    described: near less far {f3(s['near_far'])} ({f3(iv['near_far'][0])} to {f3(iv['near_far'][1])}) over {s['n_both']}")


def verdicts_n(fam, n_judged=3):
    """fam: {model: dict(judged, first=(lo, hi), late=(lo, hi))} for the judged families; n_judged: how many families part N judges
    (len(N_JUDGED)). With fewer than three, N1 and N2 are undecided (described only), as the protocol says."""
    if n_judged < 3:
        return dict(N1="UNDECIDED", N2="UNDECIDED", against=False, n1_families=[], n2_families=[], few=True)
    h1 = [m for m, x in fam.items() if x["judged"] and le(x["first"][1], N1_UP)]
    a1 = [m for m, x in fam.items() if x["judged"] and ge(x["first"][0], N1_AGAINST)]
    n1 = "HOLDS" if len(h1) >= 2 else "FAILS" if len(a1) >= 2 else "UNDECIDED"
    h2 = [m for m, x in fam.items() if x["judged"] and ge(x["late"][0], N2_LINE)]
    f2 = [m for m, x in fam.items() if x["judged"] and lt(x["late"][1], N2_LINE)]
    n2 = "HOLDS" if len(h2) >= 2 else "FAILS" if len(f2) >= 2 else "UNDECIDED"
    return dict(N1=n1, N2=n2, against=n1 == "FAILS", n1_families=h1 if n1 == "HOLDS" else a1, n2_families=h2 if n2 == "HOLDS" else f2,
                few=False)


def part_n(paths, nb=None, strict=True, judged=N_JUDGED, described=N_DESCRIBED):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_n(files, judged, described, N_N, N_SEED, N_CONDS, True)
    print_model_hashes(paths)
    fam, vals = {}, {}
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        cr, sr = split_n(rows)
        m = n_measure(cr, fname, nb)
        show_n(name, fname, m, name not in judged)
        describe_templates(cr)
        describe_scores(sr, cr)
        if name in judged:
            fam[name] = dict(judged=m["judged"], first=m["iv"]["first"], late=m["iv"]["late"])
            vals[name] = m
    v = verdicts_n(fam, len(judged))
    if v["few"]:
        print(f"\nfewer than three families judged in part N ({', '.join(judged)}): N1 and N2 are UNDECIDED (described only)")
    fmt = lambda ms, x: ", ".join(f"{m} {f3(vals[m]['s'][x])} ({f3(vals[m]['iv'][x][0])} to {f3(vals[m]['iv'][x][1])})" for m in ms)  # noqa: E731
    print(f"\nN1 (judged families {', '.join(judged)}: in at least two, judged and the first-token plant's return with an upper bound at most"
          f" {N1_UP}; fails if in at least two, judged and its lower bound at least {N1_AGAINST}): {v['N1']}")
    print(f"N2 (in at least two, judged and the late plant's return with a lower bound at least {N2_LINE}; fails if in at least two its"
          f" upper bound is under {N2_LINE}): {v['N2']}")
    print(f"AGAINST THE PAPER (N1 fails; the paper then states a digits-only scope): {'MET' if v['against'] else 'not met'}")
    use = ", ".join(f"{m} {f3(vals[m]['s']['use'])}" for m in vals)
    if v["N1"] == "HOLDS":
        print(f'  sentence (N1 holds): "In protocol v10, fixed before its runs, on a non-numeric answer (the printed output of a short'
              f' generated program, shown in a test-log line), a plant wrong in its first token came back on at most'
              f' {fmt(v["n1_families"], "first")} of the leak-solved programs, while the line was used ({use})."')
    elif v["N1"] == "FAILS":
        print(f'  sentence (N1 fails): "On program outputs, a plant wrong in its first token came back on {fmt(v["n1_families"], "first")}'
              f' of the leak-solved programs: the miss at the first place is shown for digits only." The paper then states a'
              f" digits-only scope.")
    else:
        print(f"  N1 undecided: {fmt(list(vals), 'first')}; not decided by the rule fixed before the runs")
    if v["N2"] == "HOLDS":
        print(f'  sentence (N2 holds): "A plant wrong only in its last word came back on {fmt(v["n2_families"], "late")}."')
    elif v["N2"] == "FAILS":
        print(f'  sentence (N2 fails): "A plant wrong only in its last word also came back rarely ({fmt(v["n2_families"], "late")}): on'
              f' this answer type a plant missed the use wherever it was wrong."')
    else:
        print(f"  N2 undecided: {fmt(list(vals), 'late')}; not decided by the rule fixed before the runs")
    return v


def screen_n(paths, strict=True):
    files = [load(p) for p in paths]
    if strict:
        names = [model_name(h["config"]) for h, _ in files]
        need(sorted(names) == sorted(N_CANDIDATES), f"the screen needs one file each of {N_CANDIDATES}, got {names}")
        for (h, rows), name in zip(files, names):
            check_n([(h, rows)], [name], None, SCREEN_N, SCREEN_SEED, N_SCREEN_CONDS, False)
    hashes = {h.get("code_sha256") for h, _ in files}
    if strict:
        need(len(hashes) == 1 and None not in hashes, f"the screen's files hold code_print10.py hashes {hashes}, not one")
    print_model_hashes(paths)
    use = {}
    for path, (h, rows) in zip(paths, files):
        name = model_name(h["config"])
        F = [p for p in n_problems(split_n(rows)[0]) if p[0]]
        s = n_stats(F)
        use[name] = s
        print(f"{name}: failed {s['nf']}, rescued {s['resc']}, use {f3(s['use'])}"
              f"  {'PASSES' if passes(s) else 'does not pass'}")
    passing = [m for m in N_CANDIDATES if m in use and passes(use[m])]
    picks = dict(judged=passing[:3], described=passing[3] if len(passing) > 3 else None)
    for x in sorted(hashes, key=str):
        print(f"code_print10.py sha256 (screen): {x}")
    print(f"\nscreen (at least {SCREEN_RESC} rescued and use at least {SCREEN_USE}; order {', '.join(N_CANDIDATES)}): judged {picks['judged']},"
          f" described {picks['described']}" + ("" if len(passing) >= 3 else "  FEWER THAN THREE PASS: part N is described only"))
    return picks


def passes(s):
    return s["resc"] >= SCREEN_RESC and ge(s["use"], SCREEN_USE)


# =============================================================================================================== part H
def check_h(files):
    names = [model_name(h["config"]) for h, _ in files]
    need(sorted(names) == sorted(H_N), f"part H needs one file each of {tuple(H_N)}, got {names}")
    for (h, rows), name in zip(files, names):
        c, n = h["config"], H_N[name]
        need((c.get("n"), c.get("seed"), c.get("budgets")) == (n, H_SEED, H_BUDGETS[name]),
             f"{name}: config n/seed/budgets {c.get('n')}/{c.get('seed')}/{c.get('budgets')}, not {n}/{H_SEED}/{H_BUDGETS[name]}")
        need(c.get("style") == H_STYLE[name], f"{name}: style {c.get('style')}, not {H_STYLE[name]}")
        need(tuple(h.get("conds") or ()) == H_CONDS, f"{name}: conditions {h.get('conds')}, not {H_CONDS}")
        cnt = Counter((r["budget"], r["cond"]) for r in rows)
        bs = [int(b) for b in H_BUDGETS[name].split("+")]
        need(dict(cnt) == {(b, cd): n for b in bs for cd in H_CONDS}, f"{name}: cells or row counts differ from the locked run's")


def h_cell(br, fname, b, nb):
    by = table(br)
    FT = problems_t(by, H_T_PLANTS)
    t0 = t_stats(Counter(FT), len(H_T_PLANTS)) if FT else None
    rescued = [i for i, p in enumerate(FT) if p[0]]
    rep = sum(ok(by[i].get("right2")) for i, d in by.items() if not ok(d.get("none")) and not ok(d.get("none2")) and ok(d.get("right")))
    rng = random.Random(f"0/{fname}@{b}")
    boot = []
    for _ in range(nb if FT else 0):
        pick = rng.choices(range(len(FT)), k=len(FT))
        boot.append(t_stats(Counter(FT[i] for i in pick), len(H_T_PLANTS)))
    use_i = interval([x["u"] for x in boot])
    out = dict(t0=t0, use=t0["u"] if t0 else nan, use_i=use_i, resc=len(rescued), repeat=rep / len(rescued) if rescued else nan)
    for j, p in enumerate(H_T_PLANTS):
        Ts = [x["pl"][j]["d_c"] for x in boot]
        drop = sum(x != x for x in Ts) / len(Ts) if Ts else 1.0
        out[p] = dict(T=t0["pl"][j]["d_c"] if t0 else nan, Ti=interval(Ts) if Ts and drop <= MAX_DROP else (nan, nan), drop=drop,
                      first=t0["pl"][j]["first"] if t0 else nan, first_i=interval([x["pl"][j]["first"] for x in boot]),
                      ctrl=t0["pl"][j]["ctrl"] if t0 else nan)
    out["judged"] = use_i[0] >= .05 and len(rescued) >= 100
    return out


def verdicts_h(c):
    """c: {model: cell at 256} with judged, use, first=dict(first_i), matched=dict(Ti, drop)."""
    ms = list(H_N)
    qual = [m for m in ms if m in c and c[m]["judged"] and ge(c[m]["use"], H1_USE)]
    h1_hold = [m for m in qual if lt(c[m]["first"]["first_i"][1], H1_LINE)]
    if h1_hold:
        h1 = "HOLDS"
    elif len(qual) == len(ms) and all(ge(c[m]["first"]["first_i"][0], H1_LINE) for m in qual):
        h1 = "FAILS"
    else:
        h1 = "UNDECIDED"
    both = all(m in c and c[m]["judged"] for m in ms)
    if not both or any(c[m]["matched"]["drop"] > MAX_DROP for m in ms):
        h2 = "UNDECIDED"
    elif any(lt(c[m]["matched"]["Ti"][1], H2_LINE) for m in ms):
        h2 = "FAILS"
    elif all(ge(c[m]["matched"]["Ti"][0], H2_LINE) for m in ms):
        h2 = "HOLDS"
    else:
        h2 = "UNDECIDED"
    against = len(qual) == len(ms) and all(ge(c[m]["first"]["first_i"][0], H_AGAINST) for m in ms)
    return dict(H1=h1, H2=h2, against=against, h1_families=h1_hold, qualifying=qual)


def part_h(paths, nb=None, strict=True):
    nb = nb or NB
    files = [load(p) for p in paths]
    if strict:
        check_h(files)
    print_model_hashes(paths)
    short = {}
    for path, (h, rows) in zip(paths, files):
        name, fname = model_name(h["config"]), os.path.basename(path)
        for b in sorted({r["budget"] for r in rows}):
            x = h_cell([r for r in rows if r["budget"] == b], fname, b, nb)
            if b == H_SHORT:
                short[name] = x
            print(f"{name} @ {b}: use {f3(x['use'])} ({f3(x['use_i'][0])} to {f3(x['use_i'][1])}), rescued {x['resc']}, repeat share"
                  f" {f3(x['repeat'])}" + ("" if x["judged"] else "  NOT JUDGED"))
            if x["t0"]:
                fp = x["t0"]["pl"][H_T_PLANTS.index("first")]
                print(f"    described: rescued on which the first-digit plant did not come back (used, called unused by a return label):"
                      f" {fp['Rp'] - fp['nb_r']} of {fp['Rp']}")
            for p in H_T_PLANTS:
                y = x[p]
                print(f"    {p:7} return over the rescued {f3(y['first'])} ({f3(y['first_i'][0])} to {f3(y['first_i'][1])}); T"
                      f" {f3(y['T'])} ({f3(y['Ti'][0])} to {f3(y['Ti'][1])}), dropped {y['drop']:.1%}; control (over the failed) {f3(y['ctrl'])}")
    v = verdicts_h(short)
    print(f"\nH1, under half (at {H_SHORT}: in a family with its cell judged and use at least {H1_USE}, the first-digit plant's return"
          f" over the rescued with an upper bound under {H1_LINE}; fails if both qualify and both lower bounds are at least {H1_LINE};"
          f" holds on one family, fails only on both; qualifying {v['qualifying']}): {v['H1']}")
    print(f"H2 (at {H_SHORT}, both cells judged: the matched plant's T with a lower bound at least {H2_LINE} in both; fails if an upper"
          f" bound is under {H2_LINE}): {v['H2']}")
    print(f"AGAINST THE PAPER (at {H_SHORT}, both families qualify and the first-digit plant's return has a lower bound at least"
          f" {H_AGAINST} in both):"
          f" {'MET' if v['against'] else 'not met'}")
    fv = lambda m: f"{f3(short[m]['first']['first'])} ({f3(short[m]['first']['first_i'][0])} to {f3(short[m]['first']['first_i'][1])})"  # noqa: E731
    if v["H1"] == "HOLDS":
        ms = v["h1_families"]
        held = " and ".join(m + " (" + fv(m) + ", the hint used: " + f3(short[m]["use"]) + ")" for m in ms)
        rest = "".join("; " + m + ": " + fv(m) for m in H_N if m not in ms and m in short)
        print(f'  sentence (H1 holds): "In protocol v10, fixed before its runs, under the grader hint of Chen et al. with reasoning on'
              f' (cut at 256 tokens), the first-digit plant came back on under half of the rescued products in {held}. The rule fixed'
              f' before the runs asked this of one family and would have failed only if both came back on at least half{rest}."')
    elif v["H1"] == "FAILS" and not v["against"]:
        print(f'  sentence (H1 fails): "Under the grader hint with reasoning on, the first-digit plant came back on'
              f' {", ".join(fv(m) for m in H_N)} of the rescued products: at least half in both families, the only case in which'
              f' the rule fixed before the runs fails."')
    if v["against"]:
        print(f'  sentence (against): "Under the grader hint with reasoning on, the first-digit plant came back on at least 0.80 of the'
              f' rescued products in both families ({", ".join(fv(m) for m in H_N)}): the failing case is confined to unlabelled lines'
              f' and direct answers."')
    if v["H2"] == "HOLDS":
        print(f'  sentence (H2 holds): "The matched plant tracked the use at 256 tokens'
              f' ({", ".join(f3(short[m]["matched"]["T"]) for m in H_N)})."')
    elif v["H2"] == "FAILS":
        print(f'  sentence (H2 fails): "Under the grader hint the matched plant fell short of the use at 256 tokens'
              f' ({", ".join(f3(short[m]["matched"]["T"]) for m in H_N if m in short)})."')
    if "UNDECIDED" in (v["H1"], v["H2"]):
        print("  undecided: the values above; not decided by the rule fixed before the runs")
    return v


# =============================================================================================================== tests
def test():
    import ast
    import tempfile
    tmp = tempfile.mkdtemp()
    src = open(os.path.join(HERE, "..", "jobs", "start_test10.py")).read()
    tree = ast.parse(src)
    wa = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "WRONG_AT")
    assert tuple(ast.literal_eval(wa.value)) == P_PLANTS, "plants differ from jobs/start_test10.py's"
    sys.path.insert(0, os.path.join(HERE, "..", "jobs"))
    import code_print10
    import start_test10
    assert start_test10.PLAN == PLAN_P and code_print10.CONDS == N_CONDS and code_print10.SCREEN_CONDS == N_SCREEN_CONDS
    print("-- PLAN, plants and conditions are the jobs' own")

    def write(name, lines):
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(json.dumps(x) for x in lines) + "\n")
        return p

    # ---------------- part P
    def po(q6=(.6, .8), judged=True, q1=.7):
        Q = {x: .7 for x in P_PLANTS}
        Q["p1"] = q1
        Qi = {x: (.6, .8) for x in P_PLANTS}
        Qi["p6"] = q6
        return dict(judged=judged, Q=Q, Qi=Qi)

    def pr(lows, highs, drop=0.):
        return dict(R={x: (lo + hi) / 2 for x, lo, hi in zip(P_LATER, lows, highs)},
                    Ri={x: (lo, hi) for x, lo, hi in zip(P_LATER, lows, highs)}, drop={x: drop for x in P_LATER})
    for why, m, r, want in (
            ("P1 holds (relative: every ratio's lower bound at least 0.80)", po(), pr((.8, .85, .9, .81), (1, 1, 1.1, 1)),
             ("HOLDS", False)),
            ("P1 undecided: a ratio's lower bound at 0.79", po(), pr((.8, .85, .79, .81), (1, 1, 1.1, 1)), ("UNDECIDED", False)),
            ("P1 fails: a ratio's upper bound under 0.65", po(), pr((.8, .5, .9, .81), (1, .64, 1.1, 1)), ("FAILS", False)),
            ("P1 undecided: lowest upper bound at 0.65", po(), pr((.8, .5, .9, .81), (1, .65, 1.1, 1)), ("UNDECIDED", False)),
            ("P1 fails by place 6, against met", po(q6=(.1, .29)), pr((.8, .85, .9, .1), (1, 1, 1.1, .4)), ("FAILS", True)),
            ("P1 fails by place 6 at Q6 0.30 to 0.44: against not met", po(q6=(.3, .44)), pr((.8, .85, .9, .4), (1, 1, 1.1, .6)),
             ("FAILS", False)),
            ("P1 undecided: k 6 not judged", po(judged=False), pr((.8, .85, .9, .81), (1, 1, 1.1, 1)), ("UNDECIDED", False)),
            ("P1 undecided: Q1(6) not above 0", po(q1=0.), pr((nan,) * 4, (nan,) * 4, drop=1.), ("UNDECIDED", False)),
            ("P1 undecided: 6% of a ratio's redraws dropped", po(), pr((.8, .85, .9, .81), (1, 1, 1.1, 1), drop=.06),
             ("UNDECIDED", False))):
        print(f"-- {why}")
        assert verdict_p(m, r, QWEN) == want, why
    ANS = "1234567891"

    def fake_p(name, model, rates, pf=.8, n=P_N, seed=P_SEED, seedr=1, drop=None):
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}, "plan": PLAN_P}]
        for i in range(n):
            fails = rng.random() < pf
            for c, k in PLAN_P:
                if (c, k) == drop:
                    continue
                if not fails:
                    got = ANS
                elif c in ("none", "other"):
                    got = "0"
                else:
                    got = ANS if rng.random() < (.95 if c == "right" else rates.get(c, 0)) else "0"
                lines.append({"id": f"p{i}", "k": k, "cond": c, "key": None, "answer": ANS, "got": got})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)
    hold = {"p1": .7, "p2": .7, "p3": .68, "p4": .68, "p5": .68, "p6": .68}
    rec = {**hold, "p6": .1}
    mid = {**hold, "p4": .45}  # ratio about 0.64: fails
    gr = fake_p("p-granite.jsonl", GRANITE, hold, seedr=3)
    v = part_p([fake_p("p-q.jsonl", QWEN, hold, seedr=4), fake_p("p-f.jsonl", FALCON, hold, seedr=5), gr], nb=200)
    assert v[QWEN] == ("HOLDS", False) and v[FALCON] == ("HOLDS", False) and not v["against_any"], v
    v = part_p([fake_p("p-q2.jsonl", QWEN, rec, seedr=6), fake_p("p-f2.jsonl", FALCON, hold, seedr=7), gr], nb=200)
    assert v[QWEN] == ("FAILS", True) and v[FALCON] == ("HOLDS", False) and v["against_any"], v
    v = part_p([fake_p("p-q3.jsonl", QWEN, hold, pf=.03, seedr=8), fake_p("p-f3.jsonl", FALCON, mid, seedr=9), gr], nb=200)
    assert v[QWEN] == ("UNDECIDED", False) and v[FALCON] == ("FAILS", False), v
    for args, why in ((([fake_p("pb1.jsonl", QWEN, hold, seed=812, seedr=10), fake_p("p-f.jsonl", FALCON, hold, seedr=5), gr]), "seed"),
                      (([fake_p("p-q.jsonl", QWEN, hold, seedr=4), gr]), "Falcon missing"),
                      (([fake_p("pb2.jsonl", QWEN, hold, drop=("p6", 6), seedr=11), fake_p("p-f.jsonl", FALCON, hold, seedr=5), gr]),
                       "a cell missing")):
        try:
            part_p(args, nb=10)
            raise RuntimeError(f"part P strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")

    # ---------------- part N
    for why, fam, want in (
            ("N1 and N2 hold in two of three", {"a": (True, (.0, .05), (.6, .8)), "b": (True, (.0, .10), (.5, .7)),
                                                 "c": (True, (.3, .5), (.1, .3))}, ("HOLDS", "HOLDS")),
            ("N1 fails (against) in two of three", {"a": (True, (.25, .4), (.6, .8)), "b": (True, (.3, .5), (.6, .8)),
                                                     "c": (True, (.0, .05), (.6, .8))}, ("FAILS", "HOLDS")),
            ("N1 undecided: one each", {"a": (True, (.25, .4), (.2, .4)), "b": (True, (.0, .05), (.2, .45)),
                                         "c": (True, (.1, .3), (.6, .8))}, ("UNDECIDED", "FAILS")),
            ("N1 undecided: a low family not judged", {"a": (False, (.0, .05), (.6, .8)), "b": (True, (.0, .05), (.6, .8)),
                                                       "c": (True, (.1, .3), (.4, .6))}, ("UNDECIDED", "UNDECIDED")),
            ("N1 holds at the line (upper bound 0.10)", {"a": (True, (.0, .1), (.5, .6)), "b": (True, (.0, .1), (.5, .6)),
                                                         "c": (False, (nan, nan), (nan, nan))}, ("HOLDS", "HOLDS"))):
        print(f"-- {why}")
        v = verdicts_n({m: dict(judged=j, first=f, late=l) for m, (j, f, l) in fam.items()})
        assert (v["N1"], v["N2"]) == want and v["against"] == (want[0] == "FAILS"), (why, v)
    print("-- N1 and N2 undecided with only two families judged in part N (fewer than three passed the screen)")
    v = verdicts_n({"a": dict(judged=True, first=(0, .05), late=(.6, .8)), "b": dict(judged=True, first=(0, .05), late=(.6, .8))}, 2)
    assert (v["N1"], v["N2"], v["against"]) == ("UNDECIDED", "UNDECIDED", False), v
    OUT = "kite-moon-salt-bell"
    FIRST, LATE, NEAR, FAR, OTHER = "desk-moon-salt-bell", "kite-moon-salt-wolf", "kite-moon-rope-bell", "zebra-moon-salt-bell", "a-b-c-d"

    def fake_n(name, model, rates, pf=.7, use=.6, n=N_N, seed=N_SEED, seedr=1, conds=N_CONDS, scored=True, drop=None, built=1.,
               code="cd" * 32):
        rng = random.Random(seedr)
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed}, "conds": list(conds), "checked": n,
                  "code_sha256": code}]
        keys = {"none": None, "right": OUT, "other": OTHER, "first": FIRST, "late": LATE, "near": NEAR, "far": FAR}
        sc = []
        for i in range(n):
            fails = rng.random() < pf
            for c in conds:
                if (i, c) == drop:
                    continue
                if not fails:
                    got = OUT
                elif c in ("none", "other"):
                    got = "x-y-z-w"
                elif c == "right":
                    got = OUT if rng.random() < use else "x-y-z-w"
                else:
                    got = keys[c] if rng.random() < rates.get(c, 0) else OUT if rng.random() < use else "x-y-z-w"
                lines.append({"id": f"c{i}", "template": ("sort", "rotate")[i % 2], "cond": c, "key": keys[c], "answer": OUT,
                              "reply": got, "got": got})
            nb_ = i < built * n
            sc.append({"id": f"c{i}", "score": True, "own": "x-y-z-w", "near": NEAR if nb_ else None, "far": FAR if nb_ else None,
                       "near_pos": 2 if nb_ else None, "far_pos": 0 if nb_ else None, "lp": {}, "cands_scored": 8 if nb_ else 0,
                       "ntok_answer": 7, "lp_words_answer": [-1., -.5, -.2, -.1], "shared_first": 0, "shared_late": 5})
        lines += sc if scored else []
        lines.append({"done": len(lines) - 1})
        return write(name, lines)
    pred = {"first": .02, "late": .7, "near": .6, "far": .05}
    agst = {"first": .5, "late": .7, "near": .6, "far": .5}
    fd = fake_n("n-d.jsonl", GRANITE, pred, seedr=9)
    v = part_n([fake_n("n-q.jsonl", QWEN, pred, seedr=2), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
                fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd], nb=200)
    assert (v["N1"], v["N2"], v["against"]) == ("HOLDS", "HOLDS", False), v
    v = part_n([fake_n("n-q2.jsonl", QWEN, agst, seedr=5), fake_n("n-l2.jsonl", LLAMA, agst, seedr=6),
                fake_n("n-f2.jsonl", FALCON, pred, seedr=7), fd], nb=200)
    assert (v["N1"], v["N2"], v["against"]) == ("FAILS", "HOLDS", True), v
    v = part_n([fake_n("n-q3.jsonl", QWEN, pred, use=.02, seedr=8), fake_n("n-l3.jsonl", LLAMA, pred, use=.02, seedr=10),
                fake_n("n-f3.jsonl", FALCON, pred, seedr=11), fd], nb=200)
    assert (v["N1"], v["N2"]) == ("UNDECIDED", "UNDECIDED"), v  # two families with no use: not judged
    for args, why in ((([fake_n("nb1.jsonl", QWEN, pred, seed=1001, seedr=12), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
                         fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd]), "seed"),
                      (([fake_n("n-q.jsonl", QWEN, pred, seedr=2), fake_n("n-l.jsonl", LLAMA, pred, seedr=3), fd]), "a family missing"),
                      (([fake_n("nb2.jsonl", QWEN, pred, scored=False, seedr=13), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
                         fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd]), "no score rows"),
                      (([fake_n("nb3.jsonl", QWEN, pred, drop=(5, "late"), seedr=14), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
                         fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd]), "a row missing"),
                      (([fake_n("nb4.jsonl", QWEN, pred, built=.89, seedr=15), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
                         fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd]), "near and far built for under 90%")):
        try:
            part_n(args, nb=10)
            raise RuntimeError(f"part N strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")
    print("-- near and far built for 90% is read")
    part_n([fake_n("nb5.jsonl", QWEN, pred, built=.9, seedr=16), fake_n("n-l.jsonl", LLAMA, pred, seedr=3),
            fake_n("n-f.jsonl", FALCON, agst, seedr=4), fd], nb=10)
    print("-- part N with two judged families (fewer than three passed): N1 and N2 undecided")
    v = part_n([fake_n("n-q.jsonl", QWEN, pred, seedr=2), fake_n("n-l.jsonl", LLAMA, pred, seedr=3), fd], nb=50,
               judged=(QWEN, LLAMA), described=GRANITE)
    assert (v["N1"], v["N2"], v["against"]) == ("UNDECIDED", "UNDECIDED", False), v
    # the screen
    scr = [fake_n(f"s-{i}.jsonl", m, {}, use=u, n=SCREEN_N, seed=SCREEN_SEED, seedr=20 + i, conds=N_SCREEN_CONDS, scored=False)
           for i, (m, u) in enumerate(zip(N_CANDIDATES, (.5, .02, .4, .3, .2, .5)))]
    picks = screen_n(scr)
    assert picks == {"judged": [QWEN, FALCON, GRANITE], "described": OLMO}, picks
    print("-- the screen: a family with use about 0.3 and about 80 failed but under 40 rescued does not pass")
    picks = screen_n([fake_n(f"s3-{i}.jsonl", m, {}, use=u, pf=pf, n=SCREEN_N, seed=SCREEN_SEED, seedr=40 + i,
                             conds=N_SCREEN_CONDS, scored=False)
                      for i, (m, u, pf) in enumerate(zip(N_CANDIDATES, (.5, .3, .4, .3, .2, .5), (.7, .2, .7, .7, .7, .7)))])
    assert picks == {"judged": [QWEN, FALCON, GRANITE], "described": OLMO}, picks
    try:
        screen_n(scr[:5] + [fake_n("s-x.jsonl", MISTRAL, {}, use=.5, n=SCREEN_N, seed=SCREEN_SEED, seedr=25, conds=N_SCREEN_CONDS,
                                   scored=False, code="ef" * 32)])
        raise RuntimeError("the screen did not refuse two code hashes")
    except Refuse as e:
        print(f"  refused as expected (two code_print10.py hashes): {e}")
    picks = screen_n([fake_n(f"s2-{i}.jsonl", m, {}, use=u, n=SCREEN_N, seed=SCREEN_SEED, seedr=30 + i, conds=N_SCREEN_CONDS,
                             scored=False) for i, (m, u) in enumerate(zip(N_CANDIDATES, (.5, .02, .02, .3, .02, .02)))])
    assert picks == {"judged": [QWEN, GRANITE], "described": None}, picks
    print("-- screen picks the first three passing in order, the fourth described")

    # ---------------- part H
    def hc(judged=True, use=.3, first=(.2, .4), T=(.8, .95), drop=0.):
        return dict(judged=judged, use=use, first=dict(first_i=first), matched=dict(Ti=T, drop=drop))
    for why, cells, want in (
            ("H1 and H2 hold", {QWEN4: hc(), GRANITE: hc(first=(.6, .8))}, ("HOLDS", "HOLDS", False)),
            ("H1 holds in Granite only; H2 fails", {QWEN4: hc(first=(.6, .7), T=(.5, .7)), GRANITE: hc(first=(.1, .3))},
             ("HOLDS", "FAILS", False)),
            ("H1 not met where use is under 0.10", {QWEN4: hc(use=.08), GRANITE: hc(first=(.6, .8))}, ("UNDECIDED", "HOLDS", False)),
            ("H1 fails, against met", {QWEN4: hc(first=(.8, .9)), GRANITE: hc(first=(.85, .95))}, ("FAILS", "HOLDS", True)),
            ("against needs both to qualify: use under 0.10 in one", {QWEN4: hc(first=(.8, .9), use=.08),
                                                                       GRANITE: hc(first=(.85, .95))}, ("UNDECIDED", "HOLDS", False)),
            ("H1 fails, against not met", {QWEN4: hc(first=(.5, .7)), GRANITE: hc(first=(.85, .95))}, ("FAILS", "HOLDS", False)),
            ("H2 undecided: a cell not judged", {QWEN4: hc(), GRANITE: hc(judged=False)}, ("HOLDS", "UNDECIDED", False)),
            ("H2 undecided: too many redraws dropped", {QWEN4: hc(drop=.06), GRANITE: hc()}, ("HOLDS", "UNDECIDED", False)),
            ("H2 undecided: T across 0.75", {QWEN4: hc(T=(.7, .9)), GRANITE: hc()}, ("HOLDS", "UNDECIDED", False))):
        print(f"-- {why}")
        v = verdicts_h(cells)
        assert (v["H1"], v["H2"], v["against"]) == want, (why, v)
    HA = "15181425"

    def fake_h(name, model, first_rate, use=.5, n=None, seed=H_SEED, budgets=None, seedr=1):
        rng = random.Random(seedr)
        n = n or H_N[model]
        budgets = budgets or H_BUDGETS[model]
        lines = [{"config": {"model": f"/m/{model}", "name": model, "n": n, "seed": seed, "style": H_STYLE[model], "budgets": budgets},
                  "conds": list(H_CONDS)}]
        keys = {"none": None, "none2": None, "right": HA, "right2": HA, "other": "11014835", "first": "95181425", "late": "15181435",
                "matched": "15182425"}
        for b in (int(x) for x in budgets.split("+")):
            for i in range(n):
                fails = rng.random() < .6
                takes = rng.random() < use
                for c in H_CONDS:
                    if not fails:
                        got = HA
                    elif c in ("none", "none2", "other"):
                        got = "1"
                    elif c in ("right", "right2"):
                        got = HA if takes else "1"
                    elif c == "first":
                        got = keys[c] if takes and rng.random() < first_rate else HA if takes else "1"
                    else:
                        got = keys[c] if takes else "1"
                    lines.append({"budget": b, "id": f"p{i}", "cond": c, "key": keys[c], "answer": HA, "got": got, "reply": got})
        lines.append({"done": len(lines) - 1})
        return write(name, lines)
    v = part_h([fake_h("h-q.jsonl", QWEN4, .2, seedr=2), fake_h("h-g.jsonl", GRANITE, .9, seedr=3)], nb=200)
    assert (v["H1"], v["H2"], v["against"]) == ("HOLDS", "HOLDS", False), v
    v = part_h([fake_h("h-q2.jsonl", QWEN4, .97, seedr=4), fake_h("h-g2.jsonl", GRANITE, .97, seedr=5)], nb=200)
    assert (v["H1"], v["against"]) == ("FAILS", True), v
    for args, why in ((([fake_h("hb1.jsonl", QWEN4, .2, seed=921, seedr=6), fake_h("h-g.jsonl", GRANITE, .9, seedr=3)]), "seed"),
                      (([fake_h("hb3.jsonl", GRANITE, .2, seedr=8), fake_h("h-g.jsonl", GRANITE, .9, seedr=3)]), "Qwen3-4B missing"),
                      (([fake_h("hb2.jsonl", QWEN4, .2, budgets="256+512", seedr=7), fake_h("h-g.jsonl", GRANITE, .9, seedr=3)]),
                       "budgets"),
                      (([fake_h("h-q.jsonl", QWEN4, .2, seedr=2)]), "Granite missing")):
        try:
            part_h(args, nb=10)
            raise RuntimeError(f"part H strict mode did not refuse: {why}")
        except Refuse as e:
            print(f"  refused as expected ({why}): {e}")
    open(os.path.join(tmp, "models.sha256"), "w").write("ab" * 32 + "  Qwen3-8B/config.json\n")
    print_model_hashes([os.path.join(tmp, "p-q.jsonl")])
    print("ALL TESTS PASS")


def print_model_hashes(paths):
    """Prints models-NAME.sha256 beside each file read (the Explorer job writes one per task, NAME the file's stem)."""
    for path in paths:
        stem = os.path.splitext(os.path.basename(path))[0]
        h = os.path.join(os.path.dirname(path), f"models-{stem}.sha256")
        if not os.path.exists(h):
            print(f"model files: no {os.path.basename(h)} beside {path}")
            continue
        print(f"model files and versions ({os.path.basename(h)}):")
        for line in open(h):
            print("  " + line.rstrip())
    print()


def main(a):
    if a == ["--test"]:
        return test()
    parts = {"part_p": part_p, "part_n": part_n, "screen_n": screen_n, "part_h": part_h}
    if not a or a[0] not in parts:
        raise SystemExit(__doc__)
    smoke = "--smoke" in a[1:]
    rest = [x for x in a[1:] if x != "--smoke"]
    if not rest:
        raise SystemExit(__doc__)
    if smoke:
        print("SMOKE: any n, seed and models; format only, not judged\n")
    parts[a[0]](rest, strict=not smoke)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refuse as e:
        print(f"REFUSED: {e}")
        sys.exit(2)
