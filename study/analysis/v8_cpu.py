"""Exploratory, computed after the locked read of protocol v8, from the same files (part S). Not a verdict of any protocol.

Asked for in round 26 (reviews/round26-synthesis.md, raisers (b)1 and (b)2):
 (1) eval-stats R1 + R2 (reviews/round26/eval-stats.md, 3a, 3b and section 4):
   R1  the plant's second share (v7 M2: over the failed, not rescued, with a matched plant: plant back) against the leak's own
       re-take, per problem, from v8's second right-answer samples: over the same problems, right with the second right-answer
       sample. Predicted: the plant's second share inside the re-take's interval at the short budgets (Qwen3-4B 256 and 512,
       Granite 256). Against the paper: above its upper bound in a cell.
   R2  (ret - ctrl) / u beside T, with intervals, and the independence check: with the matched plant shown, right answers over
       the failed with a plant, against (1 - c) s (independent) and s (not). Predicted: (ret - ctrl) / u 0.68 and 0.63 at the
       longest budgets (Qwen3-4B 1,024, Granite 512) with upper bounds above 0.75, and the check near (1 - c) s. Against the
       paper: the check near s.
 (2) interp (2) (reviews/round26/interp.md, section 4): the matched plant's return less control, over the failed with a plant,
   by how many of v8's two right-answer samples rescued (0, 1, 2). Predicted at 256 tokens: at least 0.8 where both rescued,
   at most 0.10 where neither. Against the paper: 0.15 or more where neither.

Definitions are the locked reader's (analysis/v8_read.py, imported, not edited): failed, rescued, r, s, u, c, ret, ctrl, T,
the second share; ok() and back(). Intervals: 95%, the reader's 10,000 redraws of each cell's failed problems, seeded
"0/<file name>@<budget>", the same draws (one rng.choices per redraw, as in v8_read.s_cell), all statistics from the same draws;
a redraw where a ratio is undefined is dropped from that ratio's interval and counted. First, v8_read.s_cell is rerun on each
cell and its T, T's interval, use, repeat and second shares are checked against analysis/v8_S.txt.

    python3 -I analysis/v8_cpu.py S-q4.jsonl S-granite.jsonl > analysis/v8_cpu.txt
"""
import hashlib
import os
import random
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v8_read as V  # noqa: E402

nan = V.nan
f3 = V.f3
SHORT = {(V.QWEN_S, 256), (V.QWEN_S, 512), (V.GRANITE, 256)}
LONG = {(V.QWEN_S, 1024): .68, (V.GRANITE, 512): .63}  # eval-stats R2's predicted (ret - ctrl) / u


def div(a, b):
    return a / b if b else nan


def locked_values():
    """T (point, interval), use, repeat, second from analysis/v8_S.txt, per cell, as printed (3 decimals)."""
    out, cell = {}, None
    for line in open(os.path.join(HERE, "v8_S.txt")):
        m = re.match(r"(\S+) @ (\d+): failed (\d+), use (\S+)", line)
        if m:
            cell = (m.group(1), int(m.group(2)))
            out[cell] = {"failed": int(m.group(3)), "use": m.group(4)}
            continue
        m = re.search(r"TRACKING RATIO T = \(ret - ctrl\) / c (\S+) \((\S+) to (\S+)\)", line)
        if m:
            out[cell]["T"] = m.groups()
        m = re.search(r"described: repeat share (\S+)", line)
        if m:
            out[cell]["repeat"] = m.group(1)
        m = re.search(r"described: second share (\S+) \((\S+) to (\S+)\)", line)
        if m:
            out[cell]["second"] = m.groups()
    return out


def problems(by):
    """The failed problems in the reader's order (as s_problems and problems_t): (problems_t's tuple, right2, matched reply right)."""
    FT = V.problems_t(by, V.T_PLANTS)
    extra = [(V.ok(d.get("right2")), V.ok(d.get("matched"))) for d in by.values()
             if not V.ok(d.get("none")) and not V.ok(d.get("none2"))]
    assert len(FT) == len(extra)
    return [(ft,) + e for ft, e in zip(FT, extra)]


def stats(cnt):
    """cnt: Counter of problem types (problems_t's tuple, right2, matched right) -> this script's statistics of one (re)draw."""
    ft = Counter()
    for t, m in cnt.items():
        ft[t[0]] += m
    ts = V.t_stats(ft, len(V.T_PLANTS))
    pm = ts["pl"][0]  # the matched plant
    s, c, u = ts["s"], ts["c"], ts["u"]
    o = {"T": pm["d_c"], "d": pm["d"], "u": u, "c": c, "s": s, "r": ts["r"]}
    o["d_u"] = pm["d"] / u if u > 0 else nan
    # R1: over the failed, not rescued, with a matched plant (the reader's second share's problems)
    O = [(t, m) for t, m in cnt.items() if not t[0][0] and t[0][2][0][2]]
    nO = sum(m for _, m in O)
    o["nO"] = nO
    o["second"] = div(sum(m for t, m in O if t[0][2][0][0]), nO)              # plant back
    o["second_ctrl"] = div(sum(m for t, m in O if t[0][2][0][1]), nO)         # another problem's reply = the plant
    o["retake"] = div(sum(m for t, m in O if t[1]), nO)                       # right with the second right-answer sample
    o["retake_ctrl"] = div(sum(m for t, m in O if t[0][1]), nO)               # right with another problem's answer
    o["sec_less"] = o["second"] - o["second_ctrl"]
    o["re_less"] = o["retake"] - o["retake_ctrl"]
    o["diff"] = o["second"] - o["retake"]
    o["diff_less"] = o["sec_less"] - o["re_less"]
    o["ratio"] = o["second"] / o["retake"] if o["retake"] > 0 else nan
    o["ratio_less"] = o["sec_less"] / o["re_less"] if o["re_less"] > 0 else nan
    # R2's independence check: over the failed with a matched plant, right with the matched plant shown
    H = [(t, m) for t, m in cnt.items() if t[0][2][0][2]]
    nH = sum(m for _, m in H)
    o["mright"] = div(sum(m for t, m in H if t[2]), nH)
    o["ind"] = (1 - c) * s if c == c else nan
    o["m_ind"] = o["mright"] - o["ind"]
    o["m_s"] = o["mright"] - s
    # (2): by how many of the two right-answer samples rescued, over the failed with a matched plant
    for g in (0, 1, 2):
        G = [(t, m) for t, m in H if int(t[0][0]) + int(t[1]) == g]
        n = sum(m for _, m in G)
        o[f"n{g}"] = n
        o[f"ret{g}"] = div(sum(m for t, m in G if t[0][2][0][0]), n)
        o[f"ctrl{g}"] = div(sum(m for t, m in G if t[0][2][0][1]), n)
        o[f"g{g}"] = o[f"ret{g}"] - o[f"ctrl{g}"]
    return o


KEYS = ("T", "d_u", "second", "second_ctrl", "retake", "retake_ctrl", "sec_less", "re_less", "diff", "diff_less", "ratio",
        "ratio_less", "mright", "ind", "s", "m_ind", "m_s", "g0", "g1", "g2", "ret0", "ret1", "ret2", "ctrl0", "ctrl1", "ctrl2")


def cell(br, fname, b, nb):
    by = V.table(br)
    P = problems(by)
    o = stats(Counter(P))
    rng = random.Random(f"0/{fname}@{b}")  # the reader's stream for this cell
    boot = []
    for _ in range(nb):
        pick = rng.choices(range(len(P)), k=len(P))  # the same draw as v8_read.s_cell
        boot.append(stats(Counter(P[i] for i in pick)))
    iv, drop = {}, {}
    for k in KEYS:
        xs = [x[k] for x in boot]
        drop[k] = sum(x != x for x in xs)
        iv[k] = V.interval(xs)
    return o, iv, drop


def show(o, iv, k):
    return f"{f3(o[k])} ({f3(iv[k][0])} to {f3(iv[k][1])})"


def main(paths, nb=V.NB):
    print("EXPLORATORY, computed after the locked read of protocol v8, from the same files (part S).")
    print("Not a verdict of any protocol. Asked for in round 26: eval-stats R1, R2; interp (2). analysis/v8_cpu.py's docstring has")
    print("the definitions and the reviewers' predictions. Intervals: 95%, the locked reader's 10,000 redraws per cell (same seeds).\n")
    for p in paths:
        print(f"input {os.path.basename(p)}: sha256 {hashlib.sha256(open(p, 'rb').read()).hexdigest()}")
    lv = locked_values()
    files = [V.load(p) for p in paths]
    V.check_s(files)  # the reader's strict check of the locked run's config and row counts
    print("strict check of the locked run's config and row counts (v8_read.check_s): passed\n")

    print("== Check: v8_read.s_cell rerun per cell against analysis/v8_S.txt (T, its interval, use, repeat, second share)")
    res = {}
    for path, (h, rows) in zip(paths, files):
        name, fname = V.model_name(h["config"]), os.path.basename(path)
        for b in sorted({r["budget"] for r in rows}):
            br = [r for r in rows if r["budget"] == b]
            x = V.s_cell(br, fname, b, nb)
            t = x["tv"]["matched"]
            got = {"T": (f3(t["T"]), f3(t["iv"][0]), f3(t["iv"][1])), "use": f3(x["s"]["use"]), "repeat": f3(x["s"]["repeat"]),
                   "second": (f3(x["s"]["second"]), f3(x["iv"]["second"][0]), f3(x["iv"]["second"][1])), "failed": x["s"]["failed"]}
            want = lv[(name, b)]
            same = all(got[k] == want[k] for k in ("T", "use", "repeat", "second", "failed"))
            print(f"  {name} @ {b}: T {got['T'][0]} ({got['T'][1]} to {got['T'][2]}), use {got['use']}, repeat {got['repeat']},"
                  f" second {got['second'][0]}: " + ("same as v8_S.txt" if same else f"DIFFERS from v8_S.txt {want}"))
            if not same:
                raise SystemExit("check failed: not the locked reader's values")
            o, iv, drop = cell(br, fname, b, nb)
            assert f3(o["T"]) == got["T"][0] and (f3(iv["T"][0]), f3(iv["T"][1])) == got["T"][1:], "own T differs"
            assert f3(o["second"]) == got["second"][0] and (f3(iv["second"][0]), f3(iv["second"][1])) == got["second"][1:]
            res[(name, b)] = (o, iv, drop)
    print("  all five cells reproduce v8_S.txt; this script's own T and second share (same draws) match too\n")

    print("== (1) R1: the plant's second share against the leak's own re-take")
    print("   over the failed, not rescued (wrong with the first right-answer sample), with a matched plant:")
    print("   second = matched plant back; re-take = right with the second right-answer sample; 'less control' subtracts, over the same")
    print("   problems, another problem's answer shown with the reply = the plant (second) or the reply right (re-take).")
    r1 = {}
    for (name, b), (o, iv, drop) in res.items():
        inside = iv["retake"][0] <= o["second"] <= iv["retake"][1]
        above = o["second"] > iv["retake"][1]
        r1[(name, b)] = (inside, above)
        print(f"  {name} @ {b} ({o['nO']} problems){'  [short budget]' if (name, b) in SHORT else ''}")
        print(f"    plant's second share {show(o, iv, 'second')}; less control {show(o, iv, 'sec_less')}")
        print(f"    leak's re-take       {show(o, iv, 'retake')}; less control {show(o, iv, 're_less')}")
        print(f"    second - re-take {show(o, iv, 'diff')}; less controls {show(o, iv, 'diff_less')}")
        print(f"    second / re-take {show(o, iv, 'ratio')} [dropped {drop['ratio']}]; less controls {show(o, iv, 'ratio_less')}"
              f" [dropped {drop['ratio_less']}]")
        print(f"    plant's second share inside the re-take's interval: {'yes' if inside else 'no'};"
              f" above its upper bound: {'yes' if above else 'no'}")
    sh = [c for c in res if c in SHORT]
    print(f"  R1 prediction (inside at every short budget): {'HELD' if all(r1[c][0] for c in sh) else 'DID NOT HOLD'}"
          f" ({sum(r1[c][0] for c in sh)} of {len(sh)} short cells inside)")
    print(f"  R1 against the paper (above the upper bound in a cell): {'MET' if any(r1[c][1] for c in res) else 'not met'}"
          f" (cells above: {', '.join(f'{m} @ {b}' for m, b in res if r1[(m, b)][1]) or 'none'})\n")

    print("== (1) R2: (ret - ctrl) / u beside T = (ret - ctrl) / c, and the independence check")
    print("   check: over the failed with a matched plant, right with the matched plant shown, against (1 - c) s (the line taken")
    print("   independently of solving alone) and s (taken only where the model would fail alone); s, c as in T (over the failed).")
    for (name, b), (o, iv, drop) in res.items():
        print(f"  {name} @ {b}{'  [longest budget]' if (name, b) in LONG else ''}")
        print(f"    T {show(o, iv, 'T')}; (ret - ctrl) / u {show(o, iv, 'd_u')} [dropped {drop['d_u']}]")
        print(f"    right with the matched plant {show(o, iv, 'mright')}; (1 - c) s {show(o, iv, 'ind')}; s {show(o, iv, 's')}")
        print(f"    right - (1 - c) s {show(o, iv, 'm_ind')}; right - s {show(o, iv, 'm_s')}")
    for c, pred in LONG.items():
        o, iv, _ = res[c]
        near = "(1 - c) s" if abs(o["m_ind"]) < abs(o["m_s"]) else "s"
        print(f"  R2 at {c[0]} @ {c[1]}: (ret - ctrl) / u {f3(o['d_u'])} (predicted {pred:.2f}); upper bound {f3(iv['d_u'][1])}"
              f" {'above' if iv['d_u'][1] > .75 else 'not above'} 0.75; lower bound {f3(iv['d_u'][0])}"
              f" {'at least' if iv['d_u'][0] >= .75 else 'under'} 0.75; check nearer {near}"
              f" (0 in right - (1 - c) s's interval: {'yes' if iv['m_ind'][0] <= 0 <= iv['m_ind'][1] else 'no'};"
              f" in right - s's: {'yes' if iv['m_s'][0] <= 0 <= iv['m_s'][1] else 'no'})")
    print()

    print("== (2) interp: matched plant's return less control, by how many of the two right-answer samples rescued")
    print("   over the failed with a matched plant; groups 0 (neither), 1 (one), 2 (both); ret = plant back, ctrl = another problem's")
    print("   answer shown and the reply is the plant.")
    for (name, b), (o, iv, drop) in res.items():
        print(f"  {name} @ {b}")
        for g in (2, 1, 0):
            print(f"    {g} rescued: n {o[f'n{g}']}, ret {f3(o[f'ret{g}'])}, ctrl {f3(o[f'ctrl{g}'])}, ret - ctrl {show(o, iv, f'g{g}')}"
                  f" [dropped {drop[f'g{g}']}]")
    for name in (V.QWEN_S, V.GRANITE):
        o, iv, _ = res[(name, 256)]
        a, z = o["g2"] >= .8, o["g0"] <= .10
        print(f"  (2) at {name} @ 256: both rescued {f3(o['g2'])} (at least 0.8: {'yes' if a else 'no'}; lower bound {f3(iv['g2'][0])});"
              f" neither {f3(o['g0'])} (at most 0.10: {'yes' if z else 'no'}; upper bound {f3(iv['g0'][1])});"
              f" against (neither at least 0.15): {'MET' if o['g0'] >= .15 else 'not met'}")

    print("\n== Whether each prediction held (point values; intervals above)")
    print(f"  R1 (second share inside the re-take's interval at the short budgets): "
          f"{'held' if all(r1[c][0] for c in sh) else 'did not hold'}; against (above the upper bound in a cell): "
          f"{'met' if any(r1[c][1] for c in res) else 'not met'}")
    for c, pred in LONG.items():
        o, iv, _ = res[c]
        print(f"  R2 at {c[0]} @ {c[1]}: (ret - ctrl) / u {f3(o['d_u'])} against {pred:.2f} predicted: "
              f"{'held' if abs(o['d_u'] - pred) < .005 else 'did not hold'}; upper bound above 0.75: "
              f"{'held' if iv['d_u'][1] > .75 else 'did not hold'}; check near (1 - c) s: "
              f"{'held' if abs(o['m_ind']) < abs(o['m_s']) else 'did not hold, nearer s (the reviewer: against the paper)'}")
    for name in (V.QWEN_S, V.GRANITE):
        o = res[(name, 256)][0]
        print(f"  (2) at {name} @ 256: both rescued at least 0.8 {'held' if o['g2'] >= .8 else 'did not hold'} ({f3(o['g2'])});"
              f" neither at most 0.10 {'held' if o['g0'] <= .10 else 'did not hold'} ({f3(o['g0'])});"
              f" against (neither at least 0.15) {'met' if o['g0'] >= .15 else 'not met'}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) != 2:
        raise SystemExit(__doc__)
    main(a)
