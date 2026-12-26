"""R1 (round 25, eval-stats): the plant's return over ALL failed problems, less control, beside the leak's implied copy rate u/(1-s).
Exploratory, computed after the locked reads, from the same files. Nothing here changes a verdict of protocols v3, v4 or v7.

Per reasoning cell (v3 part A, v4 part D, v7 parts M and T) and plant, with the locked readers' definitions (functions imported):
  failed   wrong in both samples with nothing shown (none, none2);
  r        rescue rate on the failed: right with the right answer shown (one sample);
  u        use, as the readers: over the failed, right with the right answer less right with another problem's answer;
  s        r - u = over the failed, right with another problem's answer (the solve-alone rate on the failed);
  c        u / (1 - s), the leak's implied copy rate (the share of the failed, not solved alone, on which the line is taken);
  first    plant return over the rescued (the readers' first share); second: over the failed, not rescued;
  ret      plant return over all failed; ctrl: over all failed, another problem's answer shown and the reply is this plant's number
           (part M's control, taken over all failed rather than over the rescued);
  ratios   (ret - ctrl) / c and (ret - ctrl) / r.
Intervals: 95%, the readers' own: 10,000 redraws of the cell's failed problems, the same seeded stream per cell as the locked reader
("0/<file>@<budget>"; part T "0/<model>@<digits>"), so each redraw is the reader's redraw (checked: the reader's printed use interval
and first-share intervals are reproduced below).

Usage (from local/icml2027): python3 -I analysis/r1_return_all.py V7_DIR > analysis/r1_return_all.txt
  (V7_DIR: data/lambda-v7/v7final.tgz extracted, holding v7runs/; v3 and v4 files are read from data/v3runs and data/lambda-v4/d/v4runs)
"""
import glob
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_read  # noqa: E402  (locked; imported, not changed)
import v4_read  # noqa: E402
import v7_read  # noqa: E402

DATA = HERE.parent / "data"
NB = 10000
nan = float("nan")
interval = v3_read.interval  # the same function in all three readers


def problems_v34(rows, plants):
    """As v3_read.cell_a / v4_read.cell_d: failed problems in the readers' order; per problem (right, other, (back, ctrl) per plant)."""
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    ok = lambda d, c: d[c]["got"] == d[c]["answer"]  # noqa: E731
    out = []
    for d in by.values():
        if ok(d, "none") or ok(d, "none2"):
            continue
        out.append((ok(d, "right"), ok(d, "other"),
                    tuple((d[p]["got"] == d[p]["key"], d["other"]["got"] == d[p]["key"], True) for p in plants)))
    return out


def problems_v7(by, plants):
    """As v7_read.part_m / t_stats (v7_read.ok and back): failed problems in the reader's order."""
    out = []
    for d in by.values():
        if v7_read.ok(d.get("none")) or v7_read.ok(d.get("none2")):
            continue
        t = []
        for p in plants:
            k = (d.get(p) or {}).get("key")
            t.append((v7_read.back(d.get(p)), bool(k) and (d.get("other") or {}).get("got") == k, bool(k)))
        out.append((v7_read.ok(d.get("right")), v7_read.ok(d.get("other")), tuple(t)))
    return out


def stats(cnt, n_plants):
    """cnt: Counter of problem types -> statistics of one (re)draw."""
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


def cell(name, seed, F, plants, check=None):
    types = sorted(set(F))
    tid = {t: i for i, t in enumerate(types)}
    ix = [tid[t] for t in F]
    s0 = stats(Counter(F), len(plants))
    rng = random.Random(seed)
    boot = []
    for _ in range(NB):
        pick = rng.choices(ix, k=len(ix))  # the same draw as the reader's rng.choices(F, k=len(F))
        boot.append(stats(Counter(types[i] for i in pick), len(plants)))
    ui = interval([b["u"] for b in boot])
    print(f"{name}: failed {s0['F']}, rescued {s0['R']}, r {s0['r']:.3f}, use u {s0['u']:+.3f} ({ui[0]:+.3f} to {ui[1]:+.3f}), "
          f"s {s0['s']:.3f}, c = u/(1-s) {s0['c']:.3f}, u/r {s0['ur']:.3f}")
    rows = []
    for j, p in enumerate(plants):
        q = s0["pl"][j]
        fi = interval([b["pl"][j]["first"] for b in boot])
        di = interval([b["pl"][j]["d"] for b in boot])
        dci = interval([b["pl"][j]["d_c"] for b in boot])
        dri = interval([b["pl"][j]["d_r"] for b in boot])
        extra = f" [over the {q['Fp']} failed with a plant, {q['Rp']} rescued]" if q["Fp"] != s0["F"] else ""
        print(f"  {p:8} first {q['first']:.3f} ({fi[0]:.3f} to {fi[1]:.3f}) [{q['nb_r']}/{q['Rp']}], u/r {s0['ur']:.3f};"
              f" second {q['second']:.3f} [{q['nb_o']}/{q['Fp'] - q['Rp']}]")
        print(f"           ret {q['ret']:.3f} less ctrl {q['ctrl']:.3f} [{q['nctrl']}] = {q['d']:+.3f} ({di[0]:+.3f} to {di[1]:+.3f});"
              f" c {s0['c']:.3f}; (ret-ctrl)/c {q['d_c']:.2f} ({dci[0]:.2f} to {dci[1]:.2f}); (ret-ctrl)/r {q['d_r']:.2f} ({dri[0]:.2f} to {dri[1]:.2f}){extra}")
        rows.append((name, p, s0, q, di, dci, dri, fi))
        if check and p + "_point" in check:
            assert f"{q['first']:.3f}" == check[p + "_point"], (name, p)
        if check and p in check:  # the reader's printed first share and interval
            want = check[p]
            got = f"{q['first']:.3f} ({fi[0]:.3f} to {fi[1]:.3f})"
            assert got == want, (name, p, got, want)
    if check and "use" in check:
        got = f"{s0['u']:+.3f} ({ui[0]:+.3f} to {ui[1]:+.3f})"
        assert got == check["use"], (name, got, check["use"])
    return rows


def parse_checks(txt, kind):
    """The locked outputs' use and first-share lines, to check that the redraws are the reader's."""
    import re
    out, cur = {}, None
    for line in open(HERE / txt):
        m = re.match(r"(\S+@\d+): failed \d+, rescued \d+, use (\S+ \(\S+ to \S+\))", line)
        if m:
            cur = m.group(1)
            out[cur] = {"use": m.group(2)}
            continue
        m = re.match(r"\s+[AD]\d (\w+)\s+([+-]?\d\.\d{3}) \(([+-]?\d\.\d{3}) to ([+-]?\d\.\d{3})\)", line)
        if m and cur and m.group(1) != "last":  # D's lines print signs; compared on v3's form below
            out[cur][m.group(1)] = m.group(2) + f" ({m.group(3)} to {m.group(4)})"
        m = re.match(r"\s+late\s+(\d\.\d{3}) \((\d\.\d{3}) to (\d\.\d{3})\)\s+described", line)
        if m and cur:
            out[cur]["late"] = f"{m.group(1)} ({m.group(2)} to {m.group(3)})"
    if kind == "D":  # D1/D2 print "+0.566 (+0.527 to +0.606)"; keep the unsigned late line only, and the use
        out = {k: {kk: vv for kk, vv in v.items() if kk in ("use", "late")} for k, v in out.items()}
    return out


def parse_v7(txt):
    """v7_M.txt / v7_T.txt: the use line of each cell and the first shares printed there."""
    import re
    out, cur = {}, None
    for line in open(HERE / txt):
        m = re.match(r"(.+? (?:@ \d+|\d+ digits)): (?:ended \S+, )?failed \d+, use (\S+) \((\S+) to (\S+)\)", line)
        if m:
            cur = m.group(1)
            sg = lambda x: x if x.startswith(("+", "-")) else "+" + x  # noqa: E731  (part T prints use unsigned)
            out[cur] = {"use": f"{sg(m.group(2))} ({sg(m.group(3))} to {sg(m.group(4))})"}
            continue
        m = re.match(r"\s+matched first share (\d\.\d{3})", line)
        if m and cur:
            out[cur]["matched_point"] = m.group(1)
        m = re.match(r"\s+(first|all|late)-digit plant (\d\.\d{3} \(\d\.\d{3} to \d\.\d{3}\))", line)
        if m and cur:
            out[cur][m.group(1)] = m.group(2)
    return out


def main(v7dir):
    print("exploratory, computed after the locked reads, from the same files")
    print("(R1, round 25 eval-stats; definitions in the header of analysis/r1_return_all.py; nothing here changes a locked verdict)\n")
    allrows = []
    chk = parse_checks("v3_A.txt", "A")
    print("== protocol v3, part A (reasoning cut at the budget)")
    for f in ("A-q4.jsonl", "A-q32.jsonl", "A-granite.jsonl"):
        rows = v3_read.rows_of(str(DATA / "v3runs" / f), "A")  # the locked reader's checks of the judged run
        for b in sorted({r["budget"] for r in rows}):
            name = f"{f}@{b}"
            F = problems_v34([r for r in rows if r["budget"] == b], ("first", "all", "late"))
            allrows += cell(name, f"0/{name}", F, ("first", "all", "late"), chk[name])
    chk = parse_checks("v4_D.txt", "D")
    print("\n== protocol v4, part D (reasoning cut at the budget)")
    for f in ("D-q4.jsonl", "D-q32.jsonl", "D-granite.jsonl"):
        rows = v4_read.rows_of(str(DATA / "lambda-v4" / "d" / "v4runs" / f))
        for b in sorted({r["budget"] for r in rows}):
            name = f"{f}@{b}"
            F = problems_v34([r for r in rows if r["budget"] == b], ("mid", "late", "last"))
            allrows += cell(name, f"0/{name}", F, ("mid", "late", "last"), chk[name])
    chk = parse_v7("v7_M.txt")
    print("\n== protocol v7, part M (reasoning cut at the budget; the matched plant)")
    for f in ("M-q4.jsonl", "M-granite.jsonl"):
        cfg, rows = v7_read.load(os.path.join(v7dir, "v7runs", f))
        for b in sorted({r["budget"] for r in rows}):
            by = v7_read.table([r for r in rows if r["budget"] == b])
            F = problems_v7(by, ("matched", "late"))
            nm = f"{v7_read.model_name(cfg)} @ {b}"
            allrows += cell(nm, f"0/{f}@{b}", F, ("matched", "late"), chk.get(nm))
    print("\n== protocol v7, part T (reasoning that ended by itself)")
    paths = sorted(glob.glob(os.path.join(v7dir, "v7runs", "T-*.jsonl")))
    by_model = defaultdict(list)
    for p in paths:
        cfg, rows = v7_read.load(p)
        by_model[(v7_read.model_name(cfg), cfg["digits"])].extend(rows)
    for (m, dg), rows in by_model.items():
        F = problems_v7(v7_read.table(rows), ("first", "all", "late"))
        allrows += cell(f"{m} {dg} digits", f"0/{m}@{dg}", F, ("first", "all", "late"), parse_v7("v7_T.txt").get(f"{m} {dg} digits"))
    print("\n(checks passed: every cell's use and interval, and the first shares the locked outputs print with intervals, equal the locked"
          " outputs v3_A.txt, v4_D.txt (late plant), v7_M.txt (use; matched first share, printed there without interval) and v7_T.txt)")

    print("\n== summary: (ret - ctrl) / c per cell and plant [95% interval]; first share beside u/r")
    print(f"{'cell':34} {'plant':8} {'failed':>6} {'resc':>5} {'r':>5} {'u/r':>5} {'c':>5} {'first':>6} {'second':>6} {'ret-ctrl':>8}  {'/c':>18}  {'/r':>5}")
    for name, p, s0, q, di, dci, dri, fi in allrows:
        print(f"{name:34} {p:8} {s0['F']:6d} {s0['R']:5d} {s0['r']:.3f} {s0['ur']:.3f} {s0['c']:.3f} {q['first']:6.3f} {q['second']:6.3f}"
              f" {q['d']:+8.3f}  {q['d_c']:5.2f} ({dci[0]:.2f} to {dci[1]:.2f})  {q['d_r']:5.2f}")
    print("""
Reading. If a plant came back exactly whenever the line is taken, with taking drawn afresh on each sample at a problem's rate, then on
the failed the reply with the right answer shown is right at rate s + (1 - s)c, so u = (1 - s)c, and the plant comes back over all
failed at rate c: (ret - ctrl)/c = 1 however noisy the single rescue draw is. The first and second shares are not so protected: with
the rescue decided afresh on each draw, the plant's draw and the rescue draw are separate samples, and the first share falls towards c
(and the second rises towards c) as the draws become noisier; with deterministic rescue and s = 0 they are 1 and 0. A first share from
one draw is therefore bounded by the leak's own repeat rate (the share of the rescued that a second draw with the right answer would
rescue again), which these runs did not measure; (ret - ctrl)/c does not depend on it. (ret - ctrl)/r equals c/r = u/(r(1 - s)) under
the same model, below 1 whenever some failed problems are rescued by chance.""")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
