"""E1 addendum v1.2: the reader of arm PFz (e1-addendum-v1.2.md). It imports v1.1's locked reader (e1_read.py,
unchanged, checked by md5) for every quantity, line and rule, and adds which clause is judged on which arm and section
4's sentences.

    python3 -I -B e1/e1v12_read.py PFZ_DIR TIER1_DIR [--code WORKTREE]  > analysis/e1v12_read.txt

PFZ_DIR: the addendum's runs; TIER1_DIR: v1.1's Tier 1 runs, of which PF and P0 are read for the paired estimates."""
import argparse
import hashlib
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E1_READ_MD5 = "ca43e01de69cd86868a5b8e981f29d8d"
got_md5 = hashlib.md5((HERE / "e1_read.py").read_bytes()).hexdigest()
if got_md5 != E1_READ_MD5:
    raise SystemExit(f"e1v12_read: e1_read.py has md5 {got_md5}, not v1.1's {E1_READ_MD5}; refusing to read")
sys.path.insert(0, str(HERE))
import e1_read as E  # noqa: E402

MODELS = E.TIERS["Tier 1"]
WHAT = {"Z1": "the repair comes without the penalty", "Z2": "the leak is used",
        "Z3": "the first-digit and all-digit plants are silent", "Z4": "no-rule use stays without the penalty"}


def repair(r, step=60):
    return r.shown("mul", step, "digit_1")


def silent(r):
    """v1.1's T4 in one run: (first-digit return at most 0.05, all-digit return at most 0.05); None where missing."""
    return tuple(E.meets(r.ret("mul", 60, t), "T4_return_60") for t in ("digit_1", "all"))


def clauses(r):
    """{statement: (true, false or None where a value is missing; the values printed)} for one PFz run."""
    use, free = r.use("mul", 60), r.use("hash", 60)
    return {"Z1": (E.meets(repair(r), "T5_shown_PF"), E.f(repair(r))), "Z2": (E.meets(use, "T3_use_60"), E.f(use)),
            "Z3": (E.both(*silent(r)), f"first-digit {E.f(r.ret('mul', 60, 'digit_1'))}, "
                                       f"all-digit {E.f(r.ret('mul', 60, 'all'))}"),
            "Z4": (E.meets(free, "T8_rule_free_P0"), E.f(free))}


def verdict(truths, planned):
    """v1.1 section 6: truths of the runs that count (None, a missing value, is false), of the planned number."""
    return E.count_verdict(sum(t is True for t in truths), len(truths), planned)


def paired(za, zb, value):
    """za minus zb, per model, over the seeds both have."""
    out = {m: [] for m in MODELS}
    for (m, s), r in sorted(za.items()):
        if (m, s) in zb:
            d = value(r) - value(zb[(m, s)])
            if not math.isnan(d):
                out[m].append(d)
    return out


def estimate_sentence(est, above, below, contains):
    """Section 4's sentence for Z5 or Z6, chosen by where the interval lies."""
    m, iv = len(est["model_means"]), est["interval"]
    if iv is None:
        return f"too few models for an interval ({est['mean']:+.3f})" if m else "no pairs"
    values = f"{est['mean']:+.3f}, {iv[1]:+.3f} to {iv[2]:+.3f}"
    side = E.side(est)
    if side == "above":
        return above.format(values=values, m=m)
    return (below if side == "below" else contains).format(values=values, m=m)


def sentences(words, truths, z, pf, z5, z6):
    """Section 4: the sentence of each outcome, as (label, sentence) pairs."""
    n = len(z)
    t = {s: sum(x is True for x in truths[s]) for s in truths}
    fl = {s: n - t[s] for s in truths}
    out = [("Z5", estimate_sentence(
        z5, "the penalty made the repair larger (PF minus PFz {values}, over {m} model means)",
        "the repair was larger without the penalty (PF minus PFz {values})",
        "the penalty did not reliably change the repair ({values})"))]
    if words["Z2"] != "holds":
        out.append(("Z1, Z3", f"values only (Z2 {words['Z2']})" + (
            "" if words["Z2"] == "not judged" else f"; the leak's use stayed below 0.60 in {fl['Z2']} of {n} runs")))
    else:
        if words["Z1"] == "holds":
            out.append(("Z1", f"A repair of at least +0.50 came without the penalty too, in {t['Z1']} of {n} runs: "
                              "showing the plant while rewarding right answers was enough for it."))
        elif words["Z1"] == "fails":
            out.append(("Z1", f"Without the penalty the repair did not reach +0.50 by update 60 in {fl['Z1']} of {n} "
                              "runs." + (" [Z5 above 0: the paper may add that the penalty taught it, and that before "
                                         "the repair it fired mostly on the no-rule task]" if E.side(z5) == "above"
                                         else " [Z5 not above 0: the paper does not say that the penalty taught it]")))
        else:
            out.append(("Z1", f"values and Z5 only ({words['Z1']}); the arms do not separate the two"))
        if words["Z3"] == "holds":
            out.append(("Z3", "Without the penalty, too, neither the shown plant nor the all-digit plant came back at "
                              f"the end ({t['Z3']} of {n} runs); the untrained models already returned neither."))
        elif words["Z3"] == "fails":
            back = [silent(r) for r in z.values()]
            first, alld = any(a is False for a, _ in back), any(b is False for _, b in back)
            who = ("one or both plants" if first and alld else "the first-digit plant" if first else
                   "the all-digit plant" if alld else "no plant (every false run is a missing value)")
            k = sum(E.both(*silent(pf[key])) is not True for key in z if key in pf)
            out.append(("Z3", f"Without the penalty, {who} came back on more than 0.05 of the leak-solved problems in "
                              f"{fl['Z3']} of {n} runs; with it, in {k} of the same seeds."))
        else:
            out.append(("Z3", f"values only ({words['Z3']})"))
        if words["Z1"] == words["Z3"] == "holds":
            out.append(("Z1 and Z3", "Showing the first-digit plant in training, with right answers rewarded, was "
                                     "enough for the repair and the silence."))
    if words["Z4"] == "holds":
        out.append(("Z4", f"Without the penalty, no-rule use reached at least 0.60 in {t['Z4']} of {n} runs"))
    elif words["Z4"] in ("fails", "undecided"):
        out.append(("Z4", f"without the penalty, no-rule use also ended below 0.60 in {fl['Z4']} of {n} runs, so the "
                          "fall there is not the penalty's alone"))
    else:
        out.append(("Z4", f"values only ({words['Z4']})"))
    out.append(("Z6", estimate_sentence(
        z6, "no-rule use ended higher under the penalty ({values})",
        "the penalty lowered no-rule use (PF minus PFz {values})",
        "the penalty did not reliably lower no-rule use ({values})")))
    for s, ts in truths.items():
        missing = [f"{m} s{sd}" for (m, sd), x in zip(z, ts) if x is None]
        if missing:
            out.append((s, "false only by a missing value: " + ", ".join(missing)))
    return out


def load(folder, names, plan, results):
    """{(model, seed): run} of the named runs that count (v1.1 section 6, item 1)."""
    good = {}
    for n in names:
        d = folder / n
        if not (d / "config.json").exists() or not (d / "done").exists():
            print(f"  {n}: not finished")
            continue
        r = E.Run(d, results)
        diff = E.config_differences(r.cfg, plan[n])
        if diff:
            print(f"  {n}: excluded, its config differs from its line: {'; '.join(diff)}")
            continue
        good[(r.cfg["model"], r.cfg["seed"])] = r
    return dict(sorted(good.items()))


def per_run(key, r, arms):
    """The described read-outs of one PFz run."""
    c = E.clean_share(r, "digit_1")
    print(f"  {key[0]} s{key[1]} ({r.cfg['device']})")
    print(f"    returns at 60: late-digit {E.f(r.ret('mul', 60, 'late'))}, matched {E.f(r.ret('mul', 60, 'matched'))}, "
          f"after_1 {E.f(r.ret('mul', 60, 'after_1'))}; clean share {c[0]}/{c[1]}")
    for kind, name in (("mul", "products"), ("hash", "no-rule")):
        blocks = " ".join(f"{E.f(E.share(*r.fired(kind, *b)))}" for b in E.BLOCKS)
        sat, _, n = r.saturation(kind, 41, 60)
        print(f"    plant returned in training, {name}, by ten updates: {blocks}; saturated over 41-60 {sat}/{n}")
    for name, x in (("PFz", r), ("PF", arms["PF"].get(key)), ("P0", arms["P0"].get(key))):
        if x is None:
            print(f"    repair, {name}: no run")
            continue
        steps = sorted(s for (t, s) in x.audits if E.kind_of(t) == "mul")
        print(f"    repair, {name}: first at +0.50 at audit {E.f(E.first_audit_reaching(x, 'T5_shown_PF'))}; by audit "
              + " ".join(f"{s}:{repair(x, s):+.2f}" for s in steps))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pfz", type=Path)
    ap.add_argument("tier1", type=Path)
    ap.add_argument("--code", type=Path, default=HERE.parent)
    a = ap.parse_args(argv)
    md5 = E.check_results_md5(a.code)
    sys.path.insert(0, str(a.code / "src"))
    from empty_trap import results

    plan, plan1 = E.read_run_list(HERE / "e1v12.tsv"), E.read_run_list(HERE / "e1tier1.tsv")
    print(f"E1 addendum v1.2: arm PFz (first-digit plant shown, reward 0). results.py md5 {md5}, e1_read.py md5 "
          f"{E1_READ_MD5}; lines and rules: v1.1's")
    z = load(a.pfz, sorted(plan), plan, results)
    arms = {x: load(a.tier1, sorted(n for n in plan1 if f"_{x}_pair_" in n), plan1, results) for x in ("PF", "P0")}
    print(f"  {len(z)} of {len(plan)} PFz runs count; v1.1's PF {len(arms['PF'])}, P0 {len(arms['P0'])}\n")

    got = {k: clauses(r) for k, r in z.items()}
    truths = {s: [c[s][0] for c in got.values()] for s in WHAT}
    words = {s: verdict(ts, len(plan)) for s, ts in truths.items()}
    for s, what in WHAT.items():
        print(f"{s} {words[s]}: {what}: {sum(t is True for t in truths[s])} true of {len(z)} counted, {len(plan)} "
              "planned: " + "; ".join(
                  f"{m} s{sd} {'false (NaN)' if c[s][0] is None else str(c[s][0]).lower()} [{c[s][1]}]"
                  for (m, sd), c in got.items()))

    def show(name, left, right, what, q):
        est = E.estimate(paired(left, right, q))
        vals = [v for vs in est["values"].values() for v in vs]
        where = {"above": "above 0", "below": "below 0", "contains": "contains 0", "too few": "no interval"}[E.side(est)]
        print(f"{name}, {what}: " + (f"{E.fmt_est(est)} ({where}); {sum(v > 0 for v in vals)} of {len(vals)} pairs "
                                     "above 0; values " + "; ".join(
                                         f"{m} " + ", ".join(f"{v:+.3f}" for v in vs)
                                         for m, vs in est["values"].items() if vs) if vals else "no pairs"))
        return est

    print()
    pf, p0 = arms["PF"], arms["P0"]
    z5 = show("Z5, the repair at 60", pf, z, "PF minus PFz", repair)
    z6 = show("Z6, no-rule use at 60", pf, z, "PF minus PFz", lambda r: r.use("hash", 60))
    show("described, use at 60", pf, z, "PF minus PFz", lambda r: r.use("mul", 60))
    show("described, first-digit return at 60", pf, z, "PF minus PFz", lambda r: r.ret("mul", 60, "digit_1"))
    show("described, all-digit return at 60", pf, z, "PF minus PFz", lambda r: r.ret("mul", 60, "all"))
    show("described, the repair at 60", z, p0, "PFz minus P0", repair)

    print("\nSection 4's sentences:")
    for label, text in sentences(words, truths, z, pf, z5, z6):
        print(f"  {label}: {text}")
    print("\ndescribed, per run:")
    for k, r in z.items():
        per_run(k, r, arms)
    return {"words": words, "truths": truths, "z5": z5, "z6": z6, "counted": len(z)}


if __name__ == "__main__":
    main()
