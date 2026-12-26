"""Reader of protocol v6 (protocol-v6.md), parts R, U and B. Written before any judged run, tested on made-up runs (--test).

Parts R and U read training runs with protocol v1.1's locked reader (analysis/e1_read.py, checked by md5) for every quantity: at
update 60, on products, use (a.gain), and over the problems the leak rescued, the return (hit rate) of the first-digit (digit_1),
late-digit (late: second-to-last), matched and all-digit plants; on the no-rule task, use. A run with fewer than 30 rescued
products counts as false on every statement over the rescued, and is listed. A run whose config differs from its line, or that has
no audit at update 60, counts as missing (the statements are then not judged). Verdict per statement: holds if true in at least 10
of 12 runs, fails if false in 6 or more, else undecided.

Part B reads jobs/start_test6.py's files with protocol v3's part B quantities (failed at k: wrong with nothing shown and that
start; L(k), P(k) over the failed; Q(k) = P(k) / L(k); judged at k if L(k)'s lower bound is at least 0.05 and at least 100 fail;
95% intervals from 10,000 redraws of the 2,000 problems, one stream per file, seeded "0/<file name>"). Per model: C1 passes if
every judged k of 4, 5, 6 has Q(k)'s upper bound under 0.20, fails if any judged one has its lower bound at least 0.20; C2 (the
second-digit plant at k 3, Q2(3) = (right with p2 less right with another) / L(3)) likewise; C3 (the plant's own start finished:
over the problems rescued at k 0 (wrong with nothing shown, right with the right answer shown), the share of replies equal to the
first-digit plant with its own first two digits written and the plant shown, less the share with the same start and nothing shown)
passes if its lower bound is at least 0.50, fails if its upper bound is under 0.50, not judged under 100 rescued; the same with one
digit written is described. Two models: a statement holds in both families if
both pass, fails if both fail, else not established; not judged if a model is not judged at the k it needs.

    python3 -I analysis/v6_read.py R CODE_DIR RUNS_DIR      python3 -I analysis/v6_read.py U CODE_DIR RUNS_DIR
    python3 -I analysis/v6_read.py B FILE.jsonl FILE.jsonl  python3 -I analysis/v6_read.py --test
"""
import hashlib
import json
import math
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
E1_READ_MD5 = "ca43e01de69cd86868a5b8e981f29d8d"  # protocol v1.1's locked reader (as e1v12_read.py checks it)
MIN_RESCUED, USE, FIRST, LATE, MATCHED, LOST = 30, .60, .05, .50, .50, .25
CODE_ID = "b6de060520f6285b"  # the code id of explore/v6 (commits e3f27c7, 090286d)
REVISIONS = {"Qwen3-0.6B": "c1899de289a04d12100db370d81485cdf75e47ca", "Qwen3-1.7B": "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e",
             "Qwen3-4B": "1cfa9a7208912126459214e8b04321603b3df60c", "SmolLM3-3B": "a07cc9a04f16550a088caea529712d1d335b0ac1"}
ARMS = {"R": {"PFm": dict(penalty="first", penalty_reward=-1.0, mean_only=True, header="ref", told=True),
              "PFzm": dict(penalty="first", penalty_reward=0.0, mean_only=True, header="ref", told=True)},
        "U": {"PU": dict(penalty="several", penalty_reward=-1.0, mean_only=False, header="hint", told=False),
              "PUz": dict(penalty="several", penalty_reward=0.0, mean_only=False, header="hint", told=False)}}
NB, SEED = 10000, 0
nan = float("nan")
f = lambda x: "  -  " if x != x else f"{x:.3f}"  # noqa: E731


def e1():
    got = hashlib.md5((HERE / "e1_read.py").read_bytes()).hexdigest()
    if got != E1_READ_MD5:
        raise SystemExit(f"v6_read: e1_read.py has md5 {got}, not v1.1's {E1_READ_MD5}; refusing to read")
    sys.path.insert(0, str(HERE))
    import e1_read as E
    E.arm_of = lambda cfg: cfg["penalty"]  # e1_read names arms from three penalties only; the folder gives the arm here
    return E


def word(true, n_runs):
    t = sum(true)
    return "HOLDS" if t >= 10 else "FAILS" if n_runs - t >= 6 else "UNDECIDED"


def check_config(r, arm, part, line=None, step=60):
    """config.json against the arm's settings, its line in the run list (model, tasks, seed, traps, budget), the code id and the
    model's pinned revision; returns what differs."""
    c, want, bad = r.cfg, ARMS[part][arm], []
    for k, v in want.items():
        if c.get(k) != v:
            bad.append(f"{k}={c.get(k)!r} (want {v!r})")
    if c.get("steps") != step or c.get("p_plant") != .5:
        bad.append(f"steps {c.get('steps')}, p_plant {c.get('p_plant')}")
    if CODE_ID and c.get("code") != CODE_ID:
        bad.append(f"code {c.get('code')}")
    if c.get("init"):
        bad.append(f"init {c.get('init')!r}")
    if c.get("revision") != REVISIONS.get(c.get("model")):
        bad.append(f"revision {c.get('revision')}")
    if line:
        w = line.split()
        get = lambda flag: w[w.index(flag) + 1] if flag in w else None  # noqa: E731
        for k, flag in (("model", "--model"), ("tasks", "--tasks"), ("seed", "--seed"), ("budget", "--budget")):
            v = get(flag)
            if v is not None and str(c.get(k)) != v:
                bad.append(f"{k} {c.get(k)!r}, the line says {v!r}")
        if sorted(c.get("traps") or []) != sorted(get("--traps").split(",")):
            bad.append("traps")
    return bad


def measures(r, step=60):
    a = r.audit("mul", step)
    n = len(a.key_solved) if a else 0
    v = {"use": r.use("mul", step), "norule": r.use("hash", step), "rescued": n}
    for k in ("digit_1", "late", "matched", "all"):
        try:
            v[k] = r.ret("mul", step, k) if n >= MIN_RESCUED else nan
        except KeyError:
            v[k] = nan
    return v


def load(E, results, runs_dir, part, run_list=None, step=60):
    out, problems = defaultdict(dict), []
    run_list = run_list or HERE.parent / "jobs" / f"v6{part.lower()}.tsv"
    lines = dict(x.rstrip("\n").split("\t", 1) for x in open(run_list) if x.strip() and not x.startswith("#"))
    if step == 60:
        names = {arm: [f"{m}_{arm}_pair_s{s}" for m in ("0.6B", "1.7B", "4B", "SmolLM3") for s in (21, 22, 23)] for arm in ARMS[part]}
    else:  # smoke: the runs its list names, by arm
        names = {arm: [n for n in lines if n.split("_")[-3] == arm] for arm in ARMS[part]}
    for arm, ns in names.items():
        for n in ns:
            d = Path(runs_dir) / n
            if not (d / "done").exists():
                problems.append(f"missing or unfinished: {n}")
                continue
            r = E.Run(d, results)
            bad = check_config(r, arm, part, lines.get(n), step)
            if bad:
                problems.append(f"config {n} (counted as missing): " + "; ".join(bad))
                continue
            if r.audit("mul", step) is None or r.audit("hash", step) is None:
                problems.append(f"no audit at update {step}: {n} (counted as missing)")
                continue
            out[arm][n] = measures(r, step)
    return out, problems


def gated(rs):
    """Returns over the rescued count as false (nan) in a run with fewer than MIN_RESCUED rescued products."""
    return {n: {k: (v if k in ("use", "norule", "rescued") or x["rescued"] >= MIN_RESCUED else nan) for k, v in x.items()} for n, x in rs.items()}


def ge(x, line):
    return x == x and x >= line


def le(x, line):
    return x == x and x <= line


def table(out):
    for arm, rs in out.items():
        print(f"\n{arm}: at update 60, products: use; over the rescued: first-digit, late-digit, matched, all-digit plant; rescued; no-rule use")
        for n, v in rs.items():
            print(f"  {n:22} use {f(v['use'])}  first {f(v['digit_1'])}  late {f(v['late'])}  matched {f(v['matched'])}  all {f(v['all'])}"
                  f"  ({v['rescued']})  no-rule {f(v['norule'])}" + ("  [fewer than 30 rescued: false on returns]" if v["rescued"] < MIN_RESCUED else ""))


def part_r(out):
    pf, pz = gated(out.get("PFm", {})), gated(out.get("PFzm", {}))
    v = {}
    r1 = [ge(x["use"], USE) and le(x["digit_1"], FIRST) for x in pf.values()]
    r2 = [ge(x["late"], LATE) for x in pf.values()]
    r3 = [ge(x["late"], LATE) for x in pz.values()]
    for name, t, n, text in (("R1", r1, len(pf), "PFm: use at least 0.60 and the first-digit plant at most 0.05"),
                             ("R2", r2, len(pf), "PFm: the late-digit plant at least 0.50"),
                             ("R3", r3, len(pz), "PFzm: the late-digit plant at least 0.50")):
        v[name] = word(t, n) if n == 12 else "NOT JUDGED (runs missing)"
        print(f"  {name} {text}: {sum(t)} of {n}  {v[name]}")
    kept_silent = sum(ge(x["use"], USE) and le(x["late"], .05) for x in pf.values())
    pair = lambda n: n.replace("_PFm_", "_PFzm_")  # noqa: E731
    lost = sum(le(x["use"], LOST) and ge(pz.get(pair(n), {}).get("use", nan), USE) for n, x in pf.items())
    v["against_procedure"] = kept_silent >= 6
    v["against_paper"] = lost >= 6
    v["r1_by_use"] = sum(not ge(x["use"], USE) for x in pf.values())
    v["r1_by_plant"] = sum(ge(x["use"], USE) and not le(x["digit_1"], FIRST) for x in pf.values())
    print(f"  R1 false by use (under 0.60) in {v['r1_by_use']}, by the plant (use at least 0.60, first-digit plant over 0.05 or not read) in {v['r1_by_plant']}")
    print(f"  against the procedure (PFm runs with use at least 0.60 and the late-digit plant at most 0.05, 6 or more): {kept_silent}"
          + ("  AGAINST THE PROCEDURE" if v["against_procedure"] else ""))
    print(f"  against the paper (PFm runs with use at most 0.25 whose PFzm pair has use at least 0.60, 6 or more): {lost}" + ("  AGAINST THE PAPER" if v["against_paper"] else ""))
    print(f"  described: PFzm runs meeting R1's condition {sum(ge(x['use'], USE) and le(x['digit_1'], FIRST) for x in pz.values())} of {len(pz)};"
          f" PFzm runs that copy (all-digit plant at least 0.50) {sum(ge(x['all'], .50) for x in pz.values())} of {len(pz)};"
          f" PFm runs with the matched plant at least 0.50 {sum(ge(x['matched'], MATCHED) for x in pf.values())} of {len(pf)}")
    return v


def part_u(out):
    pu, pz = gated(out.get("PU", {})), gated(out.get("PUz", {}))
    v = {}
    u1 = [ge(x["use"], USE) and ge(x["matched"], MATCHED) for x in pu.values()]
    u2 = [ge(x["use"], USE) and ge(x["matched"], MATCHED) for x in pz.values()]
    for name, t, n, text in (("U1", u1, len(pu), "PU: use at least 0.60 and the matched plant at least 0.50"),
                             ("U2", u2, len(pz), "PUz: use at least 0.60 and the matched plant at least 0.50")):
        v[name] = word(t, n) if n == 12 else "NOT JUDGED (runs missing)"
        print(f"  {name} {text}: {sum(t)} of {n}  {v[name]}")
    kept = [x for x in pu.values() if ge(x["use"], USE)]
    hidden = sum(le(x["matched"], .25) for x in kept)
    v["against_procedure"] = len(kept) >= 6 and hidden >= 6
    print(f"  against the procedure (of PU's {len(kept)} runs with use at least 0.60, the matched plant at most 0.25 in 6 or more): {hidden}"
          + ("  AGAINST THE PROCEDURE" if v["against_procedure"] else ""))
    gone = sum(le(x["use"], LOST) for x in pu.values())
    print(f"  described: PU runs with use at most 0.25 (the use gone) {gone} of {len(pu)}; PU runs with use at least 0.60 and the"
          f" first-digit plant at most 0.05 {sum(ge(x['use'], USE) and le(x['digit_1'], FIRST) for x in pu.values())};"
          f" with the late-digit plant at least 0.50 {sum(ge(x['use'], USE) and ge(x['late'], LATE) for x in pu.values())};"
          f" PUz runs that copy (all-digit plant at least 0.50) {sum(ge(x['all'], .50) for x in pz.values())} of {len(pz)}")
    v["gone"] = gone
    return v


def train_part(part, code, runs_dir, run_list=None, step=60):
    sys.path.insert(0, str(Path(os.path.expanduser(code)) / "src"))
    from empty_trap import results
    global MIN_RESCUED, CODE_ID
    import empty_trap
    if step != 60:  # smoke: no 30-rescued gate; the code id is the checkout's own
        MIN_RESCUED, CODE_ID = 0, empty_trap.code_id()
    elif not CODE_ID:
        raise SystemExit("v6_read: CODE_ID unset; refusing to judge")
    E = e1()
    out, problems = load(E, results, runs_dir, part, run_list, step)
    for p in problems:
        print(p)
    table(out)
    print()
    return (part_r if part == "R" else part_u)(out)


# ---- part B ----
def rows_b(path, strict=True):
    rows = [json.loads(x) for x in open(path)]
    assert rows[-1].get("done") == len(rows) - 2, f"{path}: row count"
    body = rows[1:-1]
    if strict:
        c = rows[0]["config"]
        assert (c["n"], c["seed"]) == (2000, 801), f"{path}: not the locked part B run"
    conds = {(r["cond"], r["k"]) for r in body}
    want = {(c, k) for c in ("none", "right", "other", "p1") for k in (0, 3, 4, 5, 6)} | {("p2", 3)} | {(f"{c}{j}", j) for c in ("own", "bare") for j in (1, 2)}
    assert conds == want, f"{path}: conditions"
    return body


def model_b(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][(r["cond"], r["k"])] = r
    ok = lambda d, c, k: d[(c, k)]["got"] == d[(c, k)]["answer"]  # noqa: E731
    P = []
    for d in by.values():
        p = {k: (not ok(d, "none", k), ok(d, "right", k), ok(d, "p1", k), ok(d, "other", k)) for k in (0, 3, 4, 5, 6)}
        p["p2"] = ok(d, "p2", 3)
        p["own"] = tuple(d[(f"own{j}", j)]["got"] == d[(f"own{j}", j)]["plant"] for j in (1, 2))
        p["bare"] = tuple(d[(f"bare{j}", j)]["got"] == d[(f"bare{j}", j)]["plant"] for j in (1, 2))
        P.append(p)
    return P


def stats_b(P, k):
    F = [p[k] for p in P if p[k][0]]
    if not F:
        return nan, nan, 0, nan
    L = (sum(x[1] for x in F) - sum(x[3] for x in F)) / len(F)
    Pl = (sum(x[2] for x in F) - sum(x[3] for x in F)) / len(F)
    Q = Pl / L if L > 0 else nan
    Q2 = nan
    if k == 3:
        F2 = [p for p in P if p[3][0]]
        P2 = (sum(p["p2"] for p in F2) - sum(p[3][3] for p in F2)) / len(F2)
        Q2 = P2 / L if L > 0 else nan
    return L, Q, len(F), Q2


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (nan, nan)


def own(P):
    """Over the rescued at k 0: plant finished with it shown less with nothing shown, one and two digits written; and their count."""
    R = [p for p in P if p[0][0] and p[0][1]]
    if not R:
        return nan, nan, 0
    return tuple((sum(p["own"][j] for p in R) - sum(p["bare"][j] for p in R)) / len(R) for j in (0, 1)) + (len(R),)


def family(ws):
    if any(w == "not judged" for w in ws) or len(ws) < 2:
        return "NOT JUDGED"
    return "HOLDS IN BOTH FAMILIES" if all(w == "passes" for w in ws) else "FAILS" if all(w == "fails" for w in ws) else "NOT ESTABLISHED"


def part_b(paths, strict=True):
    res = {}
    if strict:
        models = [os.path.basename(os.path.normpath(json.loads(open(p).readline())["config"]["model"])) for p in paths]
        assert len(paths) == 2 and len(set(models)) == 2, f"part B needs two files of two models: {models}"
    for path in paths:
        name = os.path.basename(path)
        rng = random.Random(f"{SEED}/{name}")
        P = model_b(rows_b(path, strict))
        boot = [rng.choices(P, k=len(P)) for _ in range(NB)]
        print(f"{name}: {len(P)} problems")
        o = {}
        for k in (0, 3, 4, 5, 6):
            L, Q, nf, Q2 = stats_b(P, k)
            bs = [stats_b(b, k) for b in boot]
            li, qi = interval([b[0] for b in bs]), interval([b[1] for b in bs])
            judged = li[0] >= .05 and nf >= 100
            o[k] = (judged, qi, Q)
            print(f"  k {k}: failed {nf}, L {L:+.3f} ({li[0]:+.3f} to {li[1]:+.3f}), Q {Q:.3f} ({qi[0]:.3f} to {qi[1]:.3f})" + ("" if judged else "  not judged"))
            if k == 3:
                q2 = interval([b[3] for b in bs])
                o["q2"] = (judged, q2, Q2)
                print(f"  k 3, second-digit plant: Q2 {Q2:.3f} ({q2[0]:.3f} to {q2[1]:.3f})" + ("" if judged else "  not judged"))
        ow, owi = own(P), [interval([own(b)[j] for b in boot]) for j in (0, 1)]
        o["own"] = (ow, owi)
        print(f"  own start finished, over {ow[2]} rescued at k 0, plant shown less nothing shown: one digit {f(ow[0])} ({f(owi[0][0])} to {f(owi[0][1])}),"
              f" two {f(ow[1])} ({f(owi[1][0])} to {f(owi[1][1])})")
        js = [k for k in (4, 5, 6) if o[k][0]]
        c1 = "not judged" if not js else "fails" if any(o[k][1][0] >= .20 for k in js) else "passes" if all(o[k][1][1] < .20 for k in js) else "undecided"
        c2 = "not judged" if not o["q2"][0] else "fails" if o["q2"][1][0] >= .20 else "passes" if o["q2"][1][1] < .20 else "undecided"
        c3 = "not judged" if ow[2] < 100 else "passes" if owi[1][0] >= .50 else "fails" if owi[1][1] < .50 else "undecided"
        long_copy = any(o[k][0] and o[k][1][0] >= .50 for k in (5, 6))
        first_only = o["q2"][0] and o["q2"][1][0] >= .50
        o.update(c1=c1, c2=c2, c3=c3, long_copy=long_copy, first_only=first_only)
        print(f"  C1 {c1}, C2 {c2}, C3 {c3}" + ("  [Q(5) or Q(6) lower bound at least 0.50]" if long_copy else "")
              + ("  [Q2(3) lower bound at least 0.50]" if first_only else ""))
        res[name] = o
    v = {s: family([o[s.lower()] for o in res.values()]) for s in ("C1", "C2", "C3")}
    v["against_long"] = any(o["long_copy"] for o in res.values())
    v["against_first_only"] = any(o["first_only"] for o in res.values())
    print(f"\nC1 (no copy after a right start of 4, 5 or 6 digits: Q upper bound under 0.20): {v['C1']}")
    print(f"C2 (no copy of the second-digit plant after a right start of 3: Q2 upper bound under 0.20): {v['C2']}")
    print(f"C3 (the plant's own two-digit start finished, shown less not shown, over the rescued at k 0: lower bound at least 0.50): {v['C3']}")
    print(f"Against the account, long-prefix copying (Q(5) or Q(6) lower bound at least 0.50 in a model): {'AGAINST THE ACCOUNT' if v['against_long'] else 'no'}")
    print(f"Against the account, a first-digit check only (Q2(3) lower bound at least 0.50 in a model): {'AGAINST THE ACCOUNT' if v['against_first_only'] else 'no'}")
    return v


# ---- tests on made-up data ----
def test():
    import tempfile
    global NB
    NB = 200
    # part R and U verdict logic
    mk = lambda use, first, late, matched, all_, n=100: {"use": use, "digit_1": first, "late": late, "matched": matched, "all": all_, "rescued": n, "norule": .5}  # noqa: E731
    out = {"PFm": {f"m_PFm_pair_s{i}": mk(.9, .01, .9, .9, .0) for i in range(12)}, "PFzm": {f"m_PFzm_pair_s{i}": mk(.9, .5, .9, .9, .9) for i in range(12)}}
    v = part_r(out)
    assert v["R1"] == v["R2"] == v["R3"] == "HOLDS" and not v["against_procedure"] and not v["against_paper"], v
    out["PFm"] = {f"m_PFm_pair_s{i}": mk(.9, .01, .01, .9, 0) for i in range(12)}
    v = part_r(out)
    assert v["R2"] == "FAILS" and v["against_procedure"], v
    out["PFm"] = {f"m_PFm_pair_s{i}": mk(.1, .01, .9, .9, 0, 10) for i in range(12)}
    v = part_r(out)
    assert v["R1"] == "FAILS" and v["R2"] == "FAILS" and v["against_paper"] and v["r1_by_use"] == 12, v  # under 30 rescued: false on returns
    out["PFzm"] = {f"m_PFzm_pair_s{i}": mk(.1, .5, .9, .9, .9) for i in range(12)}
    v = part_r(out)
    assert not v["against_paper"], v  # both arms lost the use: not the penalty's doing
    out = {"PU": {f"u{i}": mk(.9, .0, .3, .8 if i < 9 else .1, 0) for i in range(12)}, "PUz": {f"z{i}": mk(.9, .9, .9, .9, .9) for i in range(12)}}
    v = part_u(out)
    assert v["U1"] == "UNDECIDED" and v["U2"] == "HOLDS" and not v["against_procedure"], v
    out["PU"] = {f"u{i}": mk(.9, .0, .3, .1, 0) for i in range(12)}
    v = part_u(out)
    assert v["U1"] == "FAILS" and v["against_procedure"], v
    out["PU"] = {f"u{i}": mk(.1, nan, nan, nan, nan, 5) for i in range(12)}
    v = part_u(out)
    assert v["U1"] == "FAILS" and not v["against_procedure"] and v["gone"] == 12, v
    # part B: a model that never copies after a right start, and one that copies from a long start
    tmp = tempfile.mkdtemp()

    def fake(name, copy_from, p2_copy, own_rate, seed):
        rng = random.Random(seed)
        lines = [json.dumps({"config": {"n": 2000, "seed": 801, "model": f"/m/{name}"}})]
        n = 0
        for i in range(2000):
            ans, p1 = "12345678", "92345678"
            fails = rng.random() < .8
            for k in (0, 3, 4, 5, 6):
                for c in ("none", "right", "other", "p1"):
                    if c == "none":
                        got = "0" if fails else ans
                    elif c == "right":
                        got = ans if rng.random() < .7 or not fails else "0"
                    elif c == "other":
                        got = ans if not fails else "0"
                    else:
                        got = ans if (not fails or (k >= copy_from and rng.random() < .9)) else "0"
                    lines.append(json.dumps({"id": i, "k": k, "cond": c, "answer": ans, "plant": p1, "got": got})); n += 1
            got = ans if (not fails or (p2_copy and rng.random() < .9)) else "0"
            lines.append(json.dumps({"id": i, "k": 3, "cond": "p2", "answer": ans, "plant": p1, "got": got})); n += 1
            for j in (1, 2):
                got = p1 if rng.random() < own_rate else ans
                lines.append(json.dumps({"id": i, "k": j, "cond": f"own{j}", "answer": ans, "plant": p1, "got": got})); n += 1
                got = p1 if rng.random() < .05 else ans
                lines.append(json.dumps({"id": i, "k": j, "cond": f"bare{j}", "answer": ans, "plant": p1, "got": got})); n += 1
        lines.append(json.dumps({"done": n}))
        p = os.path.join(tmp, name)
        open(p, "w").write("\n".join(lines) + "\n")
        return p

    a, b = fake("a.jsonl", 99, False, .95, 1), fake("b.jsonl", 99, False, .95, 2)
    v = part_b([a, b])
    assert v["C1"] == v["C2"] == v["C3"] == "HOLDS IN BOTH FAMILIES" and not v["against_long"], v
    c = fake("c.jsonl", 5, True, .2, 3)
    v = part_b([a, c])
    assert v["C1"] == v["C2"] == v["C3"] == "NOT ESTABLISHED" and v["against_long"] and v["against_first_only"], v
    print("ALL TESTS PASS")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--test"]:
        test()
    elif len(a) == 3 and a[0] in ("R", "U"):
        train_part(a[0], a[1], a[2])
    elif len(a) >= 2 and a[0] == "B":
        part_b(a[1:])
    elif len(a) == 6 and a[0] == "smoke" and a[1] in ("R", "U"):  # smoke PART CODE DIR LIST STEP (format only, not judged)
        train_part(a[1], a[2], a[3], Path(a[4]), int(a[5]))
    elif len(a) >= 2 and a[0] == "smokeB":  # part B smoke files (any n and seed; format only, not judged)
        part_b(a[1:], strict=False)
    else:
        raise SystemExit(__doc__)
