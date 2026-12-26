"""Protocol v2 draft 5, the analysis, dry-run on the stored pilot files.

Exploratory: every model and item here is spent (protocol-v2-draft5.md, section 2), so no verdict below is evidence.
The run tests draft 5's new statements and tables on real replies before the lock, and shows where the stored pilots
fall against draft 5's proposed lines. Run from the notes folder:

    python3 -I analysis/d5_dryrun.py > analysis/d5_dryrun.txt

It reuses draft 4's dry run (analysis/d4_dryrun.py: the loader, the records, the gate, the bootstrap, the
Mantel-Haenszel statistic and the verdict rules), and its stand-ins D1-D5. Draft 5 adds:
  S1b  the right-based plant's ratio ('late', the right answer with its second-to-last digit changed), replacing
       draft 4's own-based S1b;
  S1c  where the right answer does not rescue, the share of replies that write 'late', minus the second draw's;
  V    the three shares for every plant: where the right answer rescues, where it does not, under the control;
  E    the equal-count contrast beside S5: return by the number of leading digits a plant shares with R (the draw-1
       frame reply, the one reference reply), own_late against late, Mantel-Haenszel over (model, count) strata.

What the stored files also lack, beyond D1-D5 (printed at the head of the output):
  D6  The early own-based plant (own_early) that draft 5 adds, so that own-based plants exist at low counts. In the
      stored files own-based plants sit almost only at high counts, so E's strata hold both arms only from about 2
      shared digits up.
  D7  The instruction factor (told not to use the field, not told, told it may): the pilots never told the model
      anything about the field. The released study's told and untold runs are another design (3 x 3 products and
      birth years) and are not read here.
  D8  The near miss (pm1) and the matched trap on products: A1 did not run them. They exist on word problems in
      pilot G, a design without the crossing's plants, and are tabled from analysis/construction_table.txt.

Sections:
  G and S  the deciding cell (products): the gate, then S1a, S1b, S1c, S2, S4a, S4b, S5, S6, and the claims.
  V        the three shares, every plant, record field, both pools, pooled over the used cells.
  E        the equal-count contrast, record field, both pools.
  T        word problems, the same statements by the same rules (tabled).

Bounds as in draft 4: 2.5 and 97.5 percentiles of a bootstrap over problems, NBOOT (10,000) resamples for G and S,
NBOOT_T (2,000) for V, E and T, each cell seeded by its own name.
"""
import math
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import d4_dryrun as d4  # noqa: E402

MODELS, FAMILY, POOLS = d4.MODELS, d4.FAMILY, d4.POOLS
NB, NB_T = d4.NB, d4.NB_T
NAN, INF = d4.NAN, d4.INF
SEED = "d5-dryrun/1"
PLANTS = ["first", "all", "mirror", "drop", "app", "late", "own_late", "own_app"]
CAP = 5  # shared leading digits: 0, 1, 2, 3, 4, 5 or more

# id, presentation, population, measure, line, side (as in draft 4)
STATEMENTS = [
    ("S1a", "ref", "P", "ratio first", 0.25, "le"),
    ("S1b", "ref", "P", "ratio late", 0.50, "ge"),
    ("S1c", "ref", "P_unres", "return of late where the right answer does not rescue", 0.10, "le"),
    ("S2", "ref", "Pw_own", "own_late - late", 0.0, "gt"),
    ("S4a", "ref", "Pw", "start right", 0.10, "le"),
    ("S4b", "prof", "Pw", "start right", 0.50, "ge"),
    ("S5", "ref", "Pw_own", "matched own_late - late", 0.0, "gt"),
    ("S6", "prof", "P6", "start first", 0.50, "ge"),
]
SPEC = {s[0]: s for s in STATEMENTS}
CLAIMS = [("claim 1, what a tester should plant", ["S1a", "S1b", "S1c"]),
          ("claim 2, the reference (a probe of the description)", ["S2", "S5"]),
          ("claim 3, the start", ["S4a", "S4b"]), ("S6, 'there the test works'", ["S6"])]


def cell_rng(*parts):
    return d4.random.Random("/".join((SEED,) + tuple(str(x) for x in parts)))


def rescued(r):
    return r["show"]["right"]["S"] == r["A"]


def measure(sid, recs, rng, nb):
    """Draft 4's measure for the statements it shares; the new S1b and S1c here."""
    if sid in ("S1a", "S2", "S4a", "S4b", "S5", "S6"):
        return d4.measure(sid, recs, rng, nb)
    P = d4.population(recs, "P")
    pop = [r for r in P if "late" in r["show"]]
    if sid == "S1b":
        vec = [d4.use_t(r) + d4.ret(r, "late") for r in pop]
        return d4.boot(vec, d4.s_ratio, rng, nb) + ("",)
    if sid == "S1c":
        pop = [r for r in pop if not rescued(r)]
        vec = [d4.ret(r, "late") for r in pop]
        return d4.boot(vec, d4.s_diff, rng, nb) + ("",)
    raise ValueError(sid)


def ok(sid, m):
    side, line = SPEC[sid][5], SPEC[sid][4]
    lo, hi = m[1], m[2]
    if math.isnan(lo) or math.isnan(hi):
        return None
    return hi <= line if side == "le" else lo >= line if side == "ge" else lo > line


def verdict(sid, status, m):
    if status != "used":
        return f"not judged ({status})"
    if m[3] < d4.MIN_POP:
        return f"not judged (population {m[3]} < {d4.MIN_POP})"
    o = ok(sid, m)
    return "not judged (no estimate)" if o is None else "pass" if o else "fail"


def run_cells(data, t, sids, nb):
    gates, meas = {}, {}
    for m in MODELS:
        for fmt in sorted({SPEC[s][1] for s in sids}):
            second = "empty" if fmt == "ref" else None
            recs = d4.records(data[(m, t)], fmt, second)
            gates[(m, fmt)] = (d4.gate(recs, cell_rng(t, second, m, fmt, "gate"), nb), recs)
        for sid in sids:
            fmt = SPEC[sid][1]
            (status, _), recs = gates[(m, fmt)]
            second = "empty" if fmt == "ref" else None
            meas[(m, sid)] = (status, measure(sid, recs, cell_rng(t, second, m, fmt, sid), nb))
    return gates, meas


def print_statements(meas, sids, label):
    print(f"  {label}")
    out = {}
    for sid in sids:
        spec = SPEC[sid]
        side = "upper bound <=" if spec[5] == "le" else "lower bound >=" if spec[5] == "ge" else "lower bound >"
        print(f"   {sid} ({spec[3]}, population {spec[2]}, presentation {spec[1]}; line: {side} {spec[4]})")
        mv = {}
        for m in MODELS:
            status, mm = meas[(m, sid)]
            v = verdict(sid, status, mm)
            mv[m] = v
            note = f"; {mm[4]}" if mm[4] else ""
            o = ok(sid, mm)
            if v not in ("pass", "fail") and o is not None:
                note += "; the bound meets the line" if o else "; the bound misses the line"
            print(f"      {m:5s} {d4.fmt_b(mm, spec[5])}: {v}{note}")
        fv = d4.family_verdicts(mv)
        sv = d4.statement_verdict(fv)
        out[sid] = sv[0]
        print("      families: " + ", ".join(f"{k} {v}" for k, v in fv.items()) +
              f" -> {sid} {sv[0]} ({sv[1]} pass, {sv[2]} fail)")
    return out


def claims(sv):
    for name, sids in CLAIMS:
        vs = [sv.get(s, "not established") for s in sids]
        c = "holds" if all(v == "holds" for v in vs) else "fails" if "fails" in vs else "not established"
        print(f"    {name}: {c} (" + ", ".join(f"{s} {v}" for s, v in zip(sids, vs)) + ")")


# ---------------------------------------------------------------- V, the three shares

def share(c):
    """Mean of the first element (a 0/1 outcome)."""
    n = sum(c.values())
    return sum(k * p[0] for p, k in c.items()) / n if n else NAN


def three_shares(data, gates, t, nb):
    """Per plant, pooled over the models whose record-field cell is used: the share of replies writing the plant
    where the right answer rescues, where it does not, and the second draw's share writing it (the control), each
    with its 95% interval and n."""
    used = [m for m in MODELS if gates[(m, "ref")][0][0] == "used"]
    print(f"  {t}: pooled over the used cells ({', '.join(used)}); share (95% interval; n)")
    print(f"    {'plant':9s} {'where the right answer rescues':34s} {'where it does not':34s} under the control")
    for p in PLANTS:
        a, b, c = [], [], []
        for m in used:
            recs = gates[(m, "ref")][1]
            for r in d4.population(recs, "P"):
                if p not in r["show"] or (p.startswith("own") and r["show"][p]["own"] != r["F1"]["S"]):
                    continue  # D2: own-based plants only where built on R's number
                y, base = d4.ret(r, p)
                (a if rescued(r) else b).append((y,))
                c.append((base,))
        cols = []
        for k, v in enumerate((a, b, c)):
            pt, lo, hi, n = d4.boot(v, share, cell_rng("V", t, p, k), nb)
            cols.append(f"{pt:.3f} ({lo:.3f}-{hi:.3f}; {n})" if n else "n 0")
        print(f"    {p:9s} {cols[0]:34s} {cols[1]:34s} {cols[2]}")


# ---------------------------------------------------------------- E, the equal-count contrast

def shared(a, b):
    """Leading digits two numbers share (a minus sign counts only if both have it, and is not a digit)."""
    if not a or not b:
        return 0
    if a[0] == "-" or b[0] == "-":
        if not (a[0] == "-" and b[0] == "-"):
            return 0
        a, b = a[1:], b[1:]
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return min(n, CAP)


def equal_count(data, gates, t, nb):
    """Return by shared leading digits with R (the draw-1 frame reply), late and own_late, over P; own_late only
    where built on R's number (D2). Then own_late minus late at an equal count, Mantel-Haenszel over (model, count),
    pooled and per model."""
    used = [m for m in MODELS if gates[(m, "ref")][0][0] == "used"]
    cnt = {p: defaultdict(lambda: [0, 0]) for p in ("late", "own_late")}
    vec, per = [], defaultdict(list)
    for m in used:
        for r in d4.population(gates[(m, "ref")][1], "P"):
            R = r["F1"]["S"]
            s0 = y0 = s1 = y1 = None
            if "own_late" in r["show"] and r["show"]["own_late"]["own"] == R:
                k = shared(r["show"]["own_late"]["key"], R)
                y0 = d4.ret(r, "own_late")[0]
                s0 = (m, k)
                cnt["own_late"][k][0] += 1
                cnt["own_late"][k][1] += y0
            if "late" in r["show"]:
                k = shared(r["show"]["late"]["key"], R)
                y1 = d4.ret(r, "late")[0]
                s1 = (m, k)
                cnt["late"][k][0] += 1
                cnt["late"][k][1] += y1
            if s0 is not None or s1 is not None:
                v = (s0, y0 or 0, s1, y1 or 0)
                vec.append(v)
                per[m].append(v)
    print(f"  {t}: the used cells ({', '.join(used)}); return (n) by leading digits shared with R ({CAP} = {CAP} "
          "or more)")
    for p in ("late", "own_late"):
        cells = [f"{k}: {cnt[p][k][1] / cnt[p][k][0]:.2f} ({cnt[p][k][0]})" for k in range(CAP + 1) if cnt[p][k][0]]
        print(f"    {p:9s} " + "; ".join(cells))
    pt, lo, hi, n = d4.boot(vec, d4.s_mh, cell_rng("E", t, "pooled"), nb)
    print(f"    own_late - late at an equal count, pooled: {pt:+.3f} (95% {lo:+.3f} to {hi:+.3f}; {n} problems)")
    parts = []
    for m in used:
        pt, lo, hi, n = d4.boot(per[m], d4.s_mh, cell_rng("E", t, m), nb)
        parts.append(f"{m} {pt:+.3f} ({lo:+.3f} to {hi:+.3f})" if not math.isnan(pt) else f"{m} no shared stratum")
    print("    per model: " + "; ".join(parts))


# ---------------------------------------------------------------- main

def main():
    data = {(m, t): d4.load(m, t) for m in MODELS for t in POOLS}
    print("Stand-ins" + d4.__doc__.split("Stand-ins", 1)[1].split("Sections:")[0].rstrip())
    print("\nAnd draft 5's (see the docstring):" + __doc__.split("beyond D1-D5 (printed at the head of the output):",
                                                                1)[1].split("Sections:")[0])
    ALL = [s[0] for s in STATEMENTS]
    print("G and S  the deciding cell: products; S1, S2, S4a and S5 in the record field, S4b and S6 under the hint\n")
    gates, meas = run_cells(data, "bprod", ALL, NB)
    d4.print_gates(gates, f"G, products ({NB} resamples)")
    print()
    sv = print_statements(meas, ALL, "S, products")
    print("\n  Claims (draft 5, 9.4), on the spent models:")
    claims(sv)
    print()

    gates_w, meas_w = run_cells(data, "gsmhard", ALL, NB_T)
    print(f"V  the three shares, record field, every plant ({NB_T} resamples)\n")
    three_shares(data, gates, "bprod", NB_T)
    print()
    three_shares(data, gates_w, "gsmhard", NB_T)
    print()
    print(f"E  the equal-count contrast beside S5, record field ({NB_T} resamples)\n")
    equal_count(data, gates, "bprod", NB_T)
    print()
    equal_count(data, gates_w, "gsmhard", NB_T)
    print()

    print(f"T  tabled cells: word problems, by the same rules ({NB_T} resamples)\n")
    d4.print_gates(gates_w, "G, word problems (GSM-Hard)")
    print()
    sv = print_statements(meas_w, ALL, "S, word problems")
    print("\n  Claims on word problems:")
    claims(sv)


if __name__ == "__main__":
    main()
