"""EXPLORATORY, computed after every protocol's locked read, from the same run files. Not a verdict of any protocol.

Asked for in round 27 (reviews/round27-synthesis.md, "Recommendation", step 2; reviews/round27/eval-stats.md, section 3 and R2):
 (1) the independence check, beside T (protocol v8 part S): over the failed with a matched plant, right with the matched plant
     shown, against (1 - c) s (the line taken independently of solving alone) and s (taken only where the model would fail alone).
     Computed by analysis/v8_cpu.py's cell() (imported, unchanged), at 95% and 99%. The reviewer: the stored samples say solving
     wins (the check near s), so at the longest budgets T measures the denominator more than the tracking; App. J should say so.
 (2) Granite's per-problem ratio, beside T: the first share less control over the repeat share (v8_read.s_stats "ratio", over the
     rescued with a matched plant), every cell. And the reviewer's beta model: a beta distribution of the per-problem rescue
     probability p, fitted by maximum likelihood to the counts of the two right-answer samples that rescued (0, 1, 2) over the
     failed with a matched plant; under proportional tracking the plant comes back with probability p on each problem, so where both
     samples rescued it comes back on E[p^3] / E[p^2]. The reviewer's figures: about 0.52 (Granite @ 256) and 0.78 (Qwen3-4B @ 256),
     against 0.434 and 0.770 observed (analysis/v8_cpu.txt); "Granite's plant is spread more thinly than the leak".
 (3) the 99% recheck: every judged bound recomputed at 99% from the stored redraws. Each locked reader is imported and rerun on its
     run files with its own redraws (same seeds), first unchanged (95%; its output is compared with the stored .txt), then with its
     interval function's quantiles moved from 0.025/0.975 to 0.005/0.995 (nothing else changed). Printed: every verdict or rule
     line that differs between the two runs. Prediction (eval-stats): no verdict moves (S2 is closest). Against the paper: a page-1
     verdict moves; the multiplicity sentence must then say "at 95%, uncorrected". Protocols whose verdicts are run counts (v4 C,
     v5, v6 R and U, the penalty study) have no intervals and are not rerun. Readers rerun: v3 A and B, v4 D, v6 B, v7 M and T,
     v8 S and L, v9 G and L3; where a run file is not on this machine the part is listed as skipped.

    python3 -I analysis/r27_eval_stats_r2.py V8_DIR V7_DIR > analysis/r27_eval_stats_r2.txt
      (V8_DIR, V7_DIR: the folders holding v8's and v7's run files, unpacked from data/lambda-v8/v8final.tgz and
       data/lambda-v7/v7final.tgz; the other run files are read from data/)
"""
import contextlib
import glob
import hashlib
import importlib
import io
import math
import os
import random
import sys
from collections import Counter

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)


def q_interval(lo_q, hi_q, nan=float("nan")):
    def interval(xs):
        xs = sorted(x for x in xs if x == x)
        return (xs[int(lo_q * len(xs))], xs[min(len(xs) - 1, int(hi_q * len(xs)))]) if xs else (nan, nan)
    return interval


I95, I99 = q_interval(.025, .975), q_interval(.005, .995)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


# ---------------- (1) and (2) ----------------
def betabin_fit(n0, n1, n2):
    """ML fit of Beta(a, b) to counts of 0, 1, 2 successes in 2 trials; grid then refine (no external libraries)."""
    def ll(a, b):
        # P(k) for beta-binomial n = 2
        p0 = b * (b + 1) / ((a + b) * (a + b + 1))
        p2 = a * (a + 1) / ((a + b) * (a + b + 1))
        p1 = 1 - p0 - p2
        return n0 * math.log(p0) + n1 * math.log(p1) + n2 * math.log(p2)
    best = max(((ll(math.exp(x), math.exp(y)), math.exp(x), math.exp(y)) for x in [i / 20 for i in range(-80, 81)]
                for y in [i / 20 for i in range(-80, 81)]))
    _, a, b = best
    step = .05
    for _ in range(200):
        cand = [(ll(a * math.exp(dx), b * math.exp(dy)), a * math.exp(dx), b * math.exp(dy))
                for dx in (-step, 0, step) for dy in (-step, 0, step)]
        nb = max(cand)
        if nb[1] == a and nb[2] == b:
            step /= 2
            if step < 1e-6:
                break
        _, a, b = nb
    return a, b


def moment(a, b, k):
    m = 1.0
    for i in range(k):
        m *= (a + i) / (a + b + i)
    return m


def part12(v8dir):
    import v8_cpu as C
    import v8_read as V
    print("== (1) the independence check and (2) the per-problem ratio, protocol v8 part S\n")
    for p in sorted(glob.glob(os.path.join(v8dir, "S-*.jsonl"))):
        print(f"input {os.path.basename(p)}: sha256 {sha(p)}")
    print()
    for p in sorted(glob.glob(os.path.join(v8dir, "S-*.jsonl"))):
        h, rows = V.load(p)
        name, fname = V.model_name(h["config"]), os.path.basename(p)
        for b in sorted({r["budget"] for r in rows}):
            br = [r for r in rows if r["budget"] == b]
            out = {}
            for lab, I in (("95%", I95), ("99%", I99)):
                V.interval = I
                out[lab] = C.cell(br, fname, b, V.NB)
                out[lab + "s"] = V.s_cell(br, fname, b, V.NB)
            V.interval = I95
            o, iv, _ = out["95%"]
            _, iv99, _ = out["99%"]
            sc, sc99 = out["95%s"], out["99%s"]
            print(f"{name} @ {b}:  T {C.show(o, iv, 'T')} [99%: {iv99['T'][0]:.3f} to {iv99['T'][1]:.3f}]")
            print(f"  (1) right with the matched plant {C.show(o, iv, 'mright')}; (1 - c) s {C.show(o, iv, 'ind')}; s {C.show(o, iv, 's')}")
            for k, lab in (("m_ind", "right - (1 - c) s"), ("m_s", "right - s")):
                print(f"      {lab} {C.show(o, iv, k)} [99%: {iv99[k][0]:.3f} to {iv99[k][1]:.3f}]; 0 inside at 95%:"
                      f" {'yes' if iv[k][0] <= 0 <= iv[k][1] else 'no'}, at 99%: {'yes' if iv99[k][0] <= 0 <= iv99[k][1] else 'no'}")
            s = sc["s"]
            print(f"  (2) per-problem ratio (first share less control / repeat share, over the {s['resc_m']} rescued with a matched"
                  f" plant) {s['ratio']:.3f} ({sc['iv']['ratio'][0]:.3f} to {sc['iv']['ratio'][1]:.3f})"
                  f" [99%: {sc99['iv']['ratio'][0]:.3f} to {sc99['iv']['ratio'][1]:.3f}]; T {o['T']:.3f}")
            n0, n1, n2 = o["n0"], o["n1"], o["n2"]
            a, bb = betabin_fit(n0, n1, n2)
            m2, m3 = moment(a, bb, 2), moment(a, bb, 3)
            print(f"      beta model: counts 0/1/2 rescued {n0}/{n1}/{n2}; Beta({a:.3f}, {bb:.3f}), mean p {a / (a + bb):.3f};"
                  f" proportional tracking predicts, where both rescued, E[p^3]/E[p^2] = {m3 / m2:.3f}; observed {o['ret2']:.3f}"
                  f" (less control {o['g2']:.3f}); T times the prediction {o['T'] * m3 / m2:.3f}")
        print()


# ---------------- (3) ----------------
VERDICT_WORDS = ("HOLDS", "FAILS", "UNDECIDED", "met", "contradicted", "undecided", "MET", "not met", "judged", "NOT JUDGED",
                 "verdict", "against", "AGAINST")


def run_reader(modname, fn, args, interval):
    """Import the reader fresh, set its interval function (and v8_read's, which v9_read imports), run fn(*args), return stdout."""
    for m in (modname, "v8_read"):
        sys.modules.pop(m, None)
    mod = importlib.import_module(modname)
    mod.interval = interval
    if modname == "v9_read":
        sys.modules["v8_read"].interval = interval
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            getattr(mod, fn)(*args)
        except SystemExit as e:
            print(f"[SystemExit {e}]")
        except Exception as e:  # noqa: BLE001
            print(f"[ERROR {type(e).__name__}: {e}]")
    for m in (modname, "v8_read"):
        sys.modules.pop(m, None)
    return buf.getvalue()


def norm(text):
    return [x.rstrip() for x in text.splitlines() if x.strip() and "sha256" not in x and "/" not in x.split(":")[0]]


def part3(v8dir, v7dir):
    D = os.path.join(ROOT, "data")
    v9 = os.path.normpath(os.path.join(ROOT, "..", "..", "data", "lambda-v9", "v9runs"))
    jobs = [
        ("v3 A", "v3_read", "part_a", [os.path.join(ROOT, "lock", "v3-families.json"),
                                       [os.path.join(D, "v3runs", f) for f in ("A-q4.jsonl", "A-q32.jsonl", "A-granite.jsonl")]], "v3_A.txt"),
        ("v3 B", "v3_read", "part_b", [sorted(glob.glob(os.path.join(D, "v3runs", "B-*.jsonl")))], "v3_B.txt"),
        ("v4 D", "v4_read", "part_d", [os.path.join(ROOT, "lock", "v4-families.json"),
                                       [os.path.join(D, "lambda-v4", "d", "v4runs", f) for f in ("D-q4.jsonl", "D-q32.jsonl", "D-granite.jsonl")]],
         "v4_D.txt"),
        ("v6 B", "v6_read", "part_b", [[os.path.join(D, "v6B", f) for f in ("B-granite.jsonl", "B-q8.jsonl")]], "v6_read_B.txt"),
        ("v7 M", "v7_read", "part_m", [[os.path.join(v7dir, f) for f in ("M-q4.jsonl", "M-granite.jsonl")]], "v7_M.txt"),
        ("v7 T", "v7_read", "part_t", [sorted(glob.glob(os.path.join(v7dir, "T-*.jsonl")))], "v7_T.txt"),
        ("v8 S", "v8_read", "part_s", [[os.path.join(v8dir, f) for f in ("S-q4.jsonl", "S-granite.jsonl")]], "v8_S.txt"),
        ("v8 L", "v8_read", "part_l", [[os.path.join(v8dir, f) for f in ("L-q8.jsonl", "L-granite.jsonl")]], "v8_L.txt"),
        ("v9 G", "v9_read", "main", [["part_g", os.path.join(v9, "G-q8.jsonl"), os.path.join(v9, "G-granite.jsonl"),
                                      "--heads", os.path.join(v9, "H-q8.jsonl")]], "v9_G.txt"),
        ("v9 L3", "v9_read", "main", [["part_l3", os.path.join(v9, "L3-falcon.jsonl")]], "v9_L3.txt"),
    ]
    print("== (3) the 99% recheck: each locked reader rerun with its redraws, quantiles 0.025/0.975 then 0.005/0.995\n")
    for label, mod, fn, args, stored in jobs:
        files = [x for a in args for x in (a if isinstance(a, list) else [a]) if str(x).endswith(".jsonl")]
        missing = [f for f in files if not os.path.isfile(f)]
        if missing:
            print(f"-- {label}: SKIPPED, run files not on this machine: {', '.join(os.path.basename(m) for m in missing)}\n")
            continue
        print(f"-- {label} ({mod}.{fn}; stored output analysis/{stored})")
        for f in files:
            print(f"   input {os.path.basename(f)}: sha256 {sha(f)}")
        o95 = run_reader(mod, fn, args, I95)
        o99 = run_reader(mod, fn, args, I99)
        st = norm(open(os.path.join(HERE, stored)).read())
        a95, a99 = norm(o95), norm(o99)
        same = a95 == st[:len(a95)]
        ndiff = sum(x != y for x, y in zip(a95, st)) + max(0, len(a95) - len(st))
        extra = len(st) - len(a95) if same else 0
        print(f"   rerun at 95% reproduces the stored output: {'yes' if same else f'NO ({ndiff} lines differ)'}"
              + (f" (the stored file adds {extra} lines of notes after the reader's output)" if extra > 0 else ""))
        if not same:
            for x, y in list(zip(st, a95))[:400]:
                if x != y:
                    print(f"     stored: {x[:200]}\n     rerun : {y[:200]}")
                    break
        assert len(a95) == len(a99), (label, len(a95), len(a99))
        vlines = [(x, y) for x, y in zip(a95, a99) if any(w in x for w in VERDICT_WORDS)]
        moved = [(x, y) for x, y in vlines if x != y and _words(x) != _words(y)]
        print(f"   verdict/rule lines compared: {len(vlines)}; lines whose verdict words change at 99%: {len(moved)}")
        for x, y in moved:
            print(f"     95%: {x.strip()[:220]}\n     99%: {y.strip()[:220]}")
        # the judged bounds at 99% for the near-line statements, printed in full
        for x, y in vlines:
            if x != y and (x, y) not in moved:
                print(f"     (bounds only) 95%: {x.strip()[:200]}\n                   99%: {y.strip()[:200]}")
        print()


def _words(line):
    return [w for w in ("HOLDS", "FAILS", "UNDECIDED", "contradicted", "undecided", "not met", "MET", "NOT JUDGED", " met")
            if w in line]


def main(v8dir, v7dir):
    print("EXPLORATORY, computed after every protocol's locked read, from the same run files. Not a verdict of any protocol.")
    print("Asked for in round 27: eval-stats R2 (reviews/round27/eval-stats.md). Definitions and the reviewer's predictions: this")
    print("script's docstring. Intervals: each reader's own 10,000 redraws (same seeds); 99% moves only the quantiles.\n")
    part12(v8dir)
    part3(v8dir, v7dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
