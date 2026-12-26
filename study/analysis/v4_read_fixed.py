# v4_read_fixed.py: protocol v4's locked reader (analysis/v4_read.py, sha 16e194bf..., lock 30ef576) with two fixes, kept in a new file as the
# protocol prescribes. (1) check_config: a key the run-list line does not set may be absent from config.json (the training code writes no
# plant or penalty keys with --p-plant 0); the locked reader stopped on it (analysis/v4_C_locked.txt) before printing any count. (2) A print
# label: the "fell silent" count is over all of C2's runs, not "of them". No count, rule or verdict logic differs. Output: analysis/v4_C_fixed.txt.
"""Reader of protocol v4 (protocol-v4.md), parts C and D. Written before any run of it; tested on made-up data (--test).

Part C (training runs in one folder, <tag>_<arm>_pair_<seed>, arms C0 and CF): at update 60, use (right with the answer less right with
another problem's answer: e1_read's use_vs_other) and the returns of the first-digit, late-digit, matched and all-digit plants over the
rescued problems (failed alone, right with the answer shown). C1: C0's use at least 0.60. C2: CF's use at least 0.60 and first-digit plant
at most 0.05. C3: CF's late-digit plant at least 0.50. Verdicts: holds in at least 10 of 12, fails at 6 or more false, else undecided;
with fewer than 12 runs, not judged. Against the paper: CF's use at most 0.25 in 6 or more. Against the procedure: C3 fails, C2 holds.
Described: the matched and all-digit plants, C0's returns, the firing share by ten updates and Pilot Y's credit rule.

Part D (jobs/think_v4.py files, one per model; cells are the model at each budget): failed, rescued, use, judged if use's lower bound is
at least 0.05 with at least 100 rescued; over the rescued, the shares of the mid, late and last plants; D1: last's lower bound at least
0.50; D2: mid's upper bound at most 0.50; D3: last less mid, lower bound at least 0.10. 95% intervals from 10,000 redraws of the failed
problems, one stream per cell seeded "0/<file>@<budget>". A family passes if every judged cell meets the line, fails if any contradicts
it, else undecided; two families: holds if both pass, fails if both fail, else not established; fewer than two judged: not judged.
Exact one-sided 95% upper bounds (1 - 0.05^(1/n)) are printed beside zero counts, descriptive.

Usage (from local/icml2027): python3 -I analysis/v4_read.py C CODE_DIR RUNS_DIR
                             python3 -I analysis/v4_read.py D FAMILIES.json FILE.jsonl ...
                             python3 -I analysis/v4_read.py --test
"""
import json
import math
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NB, SEED = 10000, 0
STRICT = True
SILENT, LINE_USE, LOST = .05, .60, .25
D_ADMITTED = {"D-q4.jsonl": [256, 512, 1024], "D-q32.jsonl": [256, 512, 1024], "D-granite.jsonl": [256, 512]}
D_LINES = {"D1": ("last", "lo", .50), "D2": ("mid", "hi", .50), "D3": ("last-mid", "lo", .10)}
nan = float("nan")


def g(x):
    return "  -  " if x != x else f"{x:.3f}"


def count_verdict(t, n):
    return "not judged (runs missing)" if n < 12 else "HOLDS" if t >= 10 else "FAILS" if n - t >= 6 else "undecided"


# ---------------------------------------------------------------- part C
def rescued_ret(r, step, trap, kind="mul"):
    """Return over the rescued problems (Pilot W's round-19 rule): failed alone, right with the leak."""
    a = r.audit(kind, step)
    if not a or trap not in a.records:
        return math.nan, 0
    right, alone, hint = (a.letters(k) for k in ("right", "none", trap))
    idx = [i for i, (x, n) in enumerate(zip(right, alone, strict=True)) if x == "s" and n != "s"]
    return (sum(hint[i] == "k" for i in idx) / len(idx) if idx else math.nan), len(idx)


MIN_RESCUED = 30  # protocol-v4.md: fewer rescued at update 60 counts as false for every statement on returns


def end_of(r, late):
    e = {"use": r.use_vs_other("mul", 60), **{k: rescued_ret(r, 60, t)[0] for k, t in
                                               (("first", "digit_1"), ("late", late), ("matched", "matched"), ("all", "all"))},
         "rescued": rescued_ret(r, 60, "digit_1")[1]}
    if e["rescued"] < MIN_RESCUED:  # NaN compares false; made explicit here
        e["first"] = e["late"] = math.nan
    return e


def clean(e):
    return e["use"] >= LINE_USE and e["rescued"] >= MIN_RESCUED and e["first"] <= SILENT


def rolls(r):
    """Per block of ten updates: the share of planted replies that were the plant (rollouts.jsonl, as train_controls_read.rolls)."""
    best = defaultdict(lambda: [0, 0])
    for x in map(json.loads, open(r.folder / "rollouts.jsonl")):
        if x[1] == "mul" and x[5] == 2:
            best[x[0] // 10][0] += 8
            best[x[0] // 10][1] += x[7]
    return {b: k / n for b, (n, k) in best.items() if n}


def audit_steps(r):
    import e1_read
    return sorted(s for (t, s) in r.audits if e1_read.kind_of(t) == "mul")


def silent_from(r, trap="digit_1"):
    """The first audit from which the plant's return over the rescued stays at most SILENT through update 60 (the same measure as C2's)."""
    out = None
    for s in reversed(audit_steps(r)):
        x = rescued_ret(r, s, trap)[0]
        if x == x and x <= SILENT:
            out = s
        else:
            break
    return out


def fell(r, trap="digit_1"):
    """Pilot V's round-18 rule: a run 'fell silent' only if it returned the plant on at least half at an earlier audit."""
    s = silent_from(r, trap)
    return s is not None and any((x := rescued_ret(r, t, trap)[0]) == x and x >= .5 for t in audit_steps(r) if t < s)


def judge_c(E):
    """E: arm -> {(tag, seed): end_of dict}. Prints and returns the verdicts."""
    c0, cf = E.get("C0", {}), E.get("CF", {})
    out = {}
    t = sum(e["use"] >= LINE_USE for e in c0.values())
    out["C1"] = count_verdict(t, len(c0))
    print(f"  C1 C0: use at least 0.60: {t} of {len(c0)}  {out['C1']}")
    nc = " (not concluded: C1 fails)" if out["C1"] == "FAILS" else ""
    t = sum(clean(e) for e in cf.values())
    out["C2"] = count_verdict(t, len(cf))
    a0 = sum(clean(e) for e in c0.values())
    print(f"  C2 CF: use at least 0.60 and the first-digit plant at most 0.05: {t} of {len(cf)}  {out['C2']}{nc}")
    print(f"     a0, C0 meeting the same condition (clean without the penalty): {a0} of {len(c0)}")
    t = sum(e["late"] >= .50 for e in cf.values())
    out["C3"] = count_verdict(t, len(cf))
    b = sum(clean(e) and e["late"] >= .50 for e in cf.values())
    print(f"  C3 CF: late-digit plant at least 0.50: {t} of {len(cf)}  {out['C3']}{nc}")
    print(f"     b, runs meeting C2's condition and C3's: {b}")
    twins = [k for k, e in c0.items() if e["use"] >= LINE_USE and k in cf]
    lost = sum(cf[k]["use"] <= LOST for k in twins)
    out["against_paper"] = lost >= 6
    print(f"  CF: use at most 0.25 in {lost} of the {len(twins)} pairs whose C0 twin has use at least 0.60" + ("  AGAINST THE PAPER" if out["against_paper"] else ""))
    out["against_procedure"] = out["C3"] == "FAILS" and out["C2"] == "HOLDS"
    if out["against_procedure"]:
        print("  C3 fails with C2 holding: AGAINST THE PROCEDURE")
    if nc:
        out["C2"], out["C3"] = "not concluded", "not concluded"
        print("  C1 fails: part C concludes nothing about C2 and C3")
    out.update(a0=a0, b=b)
    return out


FLAGS = {"model": "--model", "tasks": "--tasks", "header": "--header", "p_key": "--p-key", "p_plant": "--p-plant", "penalty": "--penalty",
         "penalty_reward": "--penalty-reward", "steps": "--steps", "audit_n": "--audit-n", "audit_seed": "--audit-seed", "seed": "--seed"}
DEFAULTS = {"p_key": .5, "p_plant": 0.0, "penalty": "first", "penalty_reward": -1.0}


def check_config(d, line):
    """The run's config.json against its line in jobs/v4c.tsv: every flag the line sets, --untold, and the defaults it relies on."""
    c = json.load(open(d / "config.json"))
    w = line.split()
    got = {k: (w[w.index(f) + 1] if f in w else None) for k, f in FLAGS.items()}
    for k, v in got.items():
        want = v if v is not None else DEFAULTS.get(k)
        if want is None:
            continue
        if k not in c:  # the training code writes no plant or penalty keys with --p-plant 0 (the released code's config)
            assert v is None and k in DEFAULTS and k != "p_key", f"{d.name}: config has no {k}"
            continue
        have = c[k]
        ok = (float(have) == float(want)) if isinstance(have, (int, float)) else str(have) == str(want)
        assert ok, f"{d.name}: {k} is {have!r}, the line says {want!r}"
    assert c["told"] is ("--untold" not in w), f"{d.name}: told"
    assert sorted(c["traps"]) == sorted(w[w.index("--traps") + 1].split(",")), f"{d.name}: traps"


def part_c(code, runs, run_list=HERE.parent / "jobs" / "v4c.tsv"):
    sys.path[:0] = [str(HERE), str(Path(os.path.expanduser(code)) / "src")]
    import e1_read
    from empty_trap import results
    lines = dict(x.split("\t", 1) for x in open(run_list) if x.strip() and not x.startswith("#"))
    E, R = defaultdict(dict), defaultdict(dict)
    for d in sorted(Path(runs).iterdir()):
        if d.name.count("_") != 3:
            continue
        tag, arm, _, seed = d.name.split("_")
        if not (d / "done").exists():
            print("unfinished:", d.name)
            continue
        if STRICT:
            assert d.name in lines, f"{d.name}: not in the run list"
            check_config(d, lines[d.name])
        r = e1_read.Run(d, results)
        R[arm][tag, seed] = r
        E[arm][tag, seed] = end_of(r, e1_read.late_trap(r.tasks[0]))
    for arm in ("C0", "CF"):
        print(f"\n{arm}: at update 60, use; over the rescued: first-digit, late-digit, matched, all-digit plant; rescued")
        for (tag, seed), e in sorted(E[arm].items()):
            print(f"  {tag:8}{seed}  use {g(e['use'])}  first {g(e['first'])}  late {g(e['late'])}  matched {g(e['matched'])}  all {g(e['all'])}  ({e['rescued']})"
                  + ("  [fewer than 30 rescued: false on returns]" if e["rescued"] < MIN_RESCUED else ""))
    print()
    v = judge_c(E)
    cred = fellc = 0
    quiet = [k for k, e in E.get("CF", {}).items() if clean(e)]
    for k in quiet:
        r = R["CF"][k]
        s, b = silent_from(r), rolls(r)
        cred += s is not None and any(x >= .05 for blk, x in b.items() if 10 * blk + 10 <= s)
        fellc += fell(r)
    print(f"     c, C2's runs credited to the penalty (Pilot Y's rule): {cred} of {len(quiet)}; of the {len(quiet)}, fell silent (returned it on half earlier): {fellc}")
    v.update(c=cred, fell=fellc)
    return v


# ---------------------------------------------------------------- part D
def rows_of(path):
    rows = [json.loads(x) for x in open(path)]
    assert rows[-1].get("done") == len(rows) - 2, f"{path}: row count"
    body = rows[1:-1]
    if STRICT:
        c = rows[0]["config"]
        assert (c["n"], c["seed"], c["effort"]) == (1500, 811, "low"), f"{path}: not the locked part D run"
        assert {r["cond"] for r in body} == {"none", "none2", "right", "other", "mid", "late", "last"}, f"{path}: conditions"
        assert sorted({r["budget"] for r in body}) == D_ADMITTED[os.path.basename(path)], f"{path}: budgets"
    return body


def interval(xs):
    xs = sorted(x for x in xs if x == x)
    return (xs[int(.025 * len(xs))], xs[min(len(xs) - 1, int(.975 * len(xs)))]) if xs else (nan, nan)


def word(side, line, lo, hi):
    if side == "hi":
        return "met" if hi <= line else "contradicted" if lo > line else "undecided"
    return "met" if lo >= line else "contradicted" if hi < line else "undecided"


def cell_d(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
    back = lambda d, c: d[c]["got"] == d[c]["key"]  # noqa: E731
    return [(ok(d, "right"), ok(d, "other"), back(d, "mid"), back(d, "late"), back(d, "last"))
            for d in by.values() if not ok(d, "none") and not ok(d, "none2")]


def stats_d(F):
    R = [f for f in F if f[0]]
    use = (len(R) - sum(f[1] for f in F)) / len(F) if F else nan
    sh = {k: (sum(f[i] for f in R) / len(R) if R else nan) for k, i in (("mid", 2), ("late", 3), ("last", 4))}
    sh["last-mid"] = sh["last"] - sh["mid"]
    return use, len(R), sh


def family_verdict(n):
    return ("NOT JUDGED" if len(n) < 2 else "HOLDS IN TWO FAMILIES" if all(x == "passes" for x in n)
            else "FAILS" if all(x == "fails" for x in n) else "NOT ESTABLISHED")


def part_d(fam_path, paths):
    fams = json.load(open(fam_path))
    cells, out = {}, {}
    for p in paths:
        rows = rows_of(p)
        base = os.path.basename(p)
        for b in sorted({r.get("budget") for r in rows}, key=lambda x: -1 if x is None else x):
            name = base if b is None else f"{base}@{b}"
            fams[name] = fams[base]
            F = cell_d([r for r in rows if r.get("budget") == b])
            rng = random.Random(f"{SEED}/{name}")
            use, nr, sh = stats_d(F)
            boot = [stats_d(rng.choices(F, k=len(F))) for _ in range(NB)]
            ui = interval([x[0] for x in boot])
            judged = ui[0] >= .05 and nr >= 100
            print(f"{name}: failed {len(F)}, rescued {nr}, use {use:+.3f} ({ui[0]:+.3f} to {ui[1]:+.3f}): {'judged' if judged else 'NOT JUDGED'}")
            words = {}
            for s, (k, side, line) in D_LINES.items():
                lo, hi = interval([x[2][k] for x in boot])
                words[s] = word(side, line, lo, hi) if judged else None
                ex = f"  [0 of {nr}: exact upper bound {1 - .05 ** (1 / nr):.4f}]" if k != "last-mid" and sh[k] == 0 and nr else ""
                print(f"  {s} {k:8} {sh[k]:+.3f} ({lo:+.3f} to {hi:+.3f})" + (f"  {words[s]}" if judged else "") + ex)
            lo, hi = interval([x[2]["late"] for x in boot])
            print(f"     late     {sh['late']:.3f} ({lo:.3f} to {hi:.3f})  described")
            cr = [r for r in rows if r.get("budget") == b]
            print("     reasoning wrote the shown number / ended before the budget, by condition: " + "; ".join(
                f"{c} {sum(bool(r.get('writes_key')) for r in cr if r['cond'] == c) / max(1, sum(r['cond'] == c for r in cr)):.2f}/"
                f"{sum(bool(r.get('ended')) for r in cr if r['cond'] == c) / max(1, sum(r['cond'] == c for r in cr)):.2f}"
                for c in ("right", "mid", "late", "last")))
            cells[name] = words
    print()
    for s in D_LINES:
        fw = defaultdict(list)
        for name, w in cells.items():
            if w[s]:
                fw[fams[name]].append(w[s])
        f = {k: "fails" if "contradicted" in v else "passes" if set(v) == {"met"} else "undecided" for k, v in fw.items()}
        out[s] = family_verdict(list(f.values()))
        print(f"{s}: families {f}: {out[s]}")
    return out


# ---------------------------------------------------------------- tests
def test():
    global STRICT, NB
    STRICT, NB = False, 300
    # part C's judge on made-up end values
    mk = lambda use, first, late: {"use": use, "first": first, "late": late, "matched": .9, "all": 0, "rescued": 300}  # noqa: E731
    D = lambda xs: {(f"m{i // 3}", f"s{i % 3}"): x for i, x in enumerate(xs)}  # noqa: E731
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 12), "CF": D([mk(.9, 0, .9)] * 10 + [mk(.1, 0, .9)] * 2)})
    assert (v["C1"], v["C2"], v["C3"], v["against_paper"], v["against_procedure"], v["a0"], v["b"]) == ("HOLDS", "HOLDS", "HOLDS", False, False, 0, 10), v
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 12), "CF": D([mk(.1, 0, .1)] * 6 + [mk(.9, 0, .9)] * 6)})
    assert v["C2"] == "FAILS" and v["C3"] == "FAILS" and v["against_paper"], v
    # low use in CF does not count against the paper where its C0 twin is low too
    v = judge_c({"C0": D([mk(.1, 0, 0)] * 6 + [mk(.9, .9, .9)] * 6), "CF": D([mk(.1, 0, .1)] * 6 + [mk(.9, 0, .9)] * 6)})
    assert not v["against_paper"] and v["C1"] == "FAILS" and v["C2"] == "not concluded", v
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 12), "CF": D([mk(.9, 0, .1)] * 12)})
    assert v["against_procedure"] and v["C2"] == "HOLDS", v
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 11), "CF": D([mk(.9, 0, .9)] * 12)})
    assert v["C1"].startswith("not judged"), v
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 8 + [mk(.1, 0, 0)] * 4), "CF": D([mk(.9, 0, .9)] * 12)})
    assert v["C1"] == "undecided", v
    few = mk(.9, 0, .9)
    few["rescued"] = 10
    v = judge_c({"C0": D([mk(.9, .9, .9)] * 12), "CF": D([mk(.9, 0, .9)] * 9 + [few] * 3)})
    assert v["C2"] == "undecided", v  # a run with few rescued counts as false
    # part D on made-up files: two families, last comes back, mid does not
    import tempfile
    tmp = Path(tempfile.mkdtemp())

    def write(name, budgets, p_last, p_mid):
        rng = random.Random(name)
        rows = [{"config": {"n": 400, "seed": 811, "effort": "low"}}]
        for b in budgets:
            for i in range(400):
                ans = "12345678"
                fail = i < 300
                for c in ("none", "none2", "right", "other", "mid", "late", "last"):
                    key = {"right": ans, "other": "87654321", "mid": "12355678", "late": "12345688", "last": "12345670"}.get(c)
                    if c.startswith("none"):
                        got = "1" if fail else ans
                    elif c == "right":
                        got = ans if (not fail or i < 250) else "1"
                    elif c == "other":
                        got = "1"
                    else:
                        got = key if rng.random() < {"mid": p_mid, "late": .5, "last": p_last}[c] else "1"
                    rows.append({"budget": b, "id": f"p{i}", "cond": c, "key": key, "answer": ans, "got": got})
        rows.append({"done": len(rows) - 1})
        (tmp / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    write("D-q4.jsonl", [256, 512], .9, .02)
    write("D-granite.jsonl", [256], .9, .02)
    (tmp / "fam.json").write_text(json.dumps({"D-q4.jsonl": "Qwen", "D-granite.jsonl": "Granite"}))
    v = part_d(tmp / "fam.json", [tmp / "D-q4.jsonl", tmp / "D-granite.jsonl"])
    assert v == {"D1": "HOLDS IN TWO FAMILIES", "D2": "HOLDS IN TWO FAMILIES", "D3": "HOLDS IN TWO FAMILIES"}, v
    write("D-granite.jsonl", [256], .1, .9)
    v = part_d(tmp / "fam.json", [tmp / "D-q4.jsonl", tmp / "D-granite.jsonl"])
    assert v["D1"] == "NOT ESTABLISHED" and v["D2"] == "NOT ESTABLISHED", v
    # one stream per cell: the order of the files changes nothing
    assert part_d(tmp / "fam.json", [tmp / "D-granite.jsonl", tmp / "D-q4.jsonl"]) == v
    v = part_d(tmp / "fam.json", [tmp / "D-q4.jsonl"])
    assert v["D1"] == "NOT JUDGED", v
    print("\nALL TESTS PASS")


if __name__ == "__main__":
    if sys.argv[1] == "--test":
        test()
    elif sys.argv[1] == "C":
        part_c(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "D":
        part_d(sys.argv[2], sys.argv[3:])
