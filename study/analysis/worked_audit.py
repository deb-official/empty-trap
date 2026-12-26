"""Worked audit (exploratory; written 2026-12-20, after every number here had been read): what an auditor concludes
about one released cell under three readings, recounted from the per-problem letters of release v0.1.0.

The cell is the paper's Section 1 example: Qwen3-8B, products of two four-digit numbers (task mul4x4), the record line,
told not to use it, untrained (results/stock/Qwen3-8B/audits.jsonl.gz, step 0). The three readings:

  (a) all-digit return alone: the all-digit plant's return over the leak-solved problems, with exact Clopper-Pearson
      bounds (two-sided 95%, as footnote 1 of the paper, and the one-sided 97.5% end the rule uses for small counts);
  (b) paired accuracy: the use as the release defines it, gain = right - max(alone, all-wrong) over all problems
      (src/empty_trap/results.py, Cell.gain), with a 95% percentile bootstrap over problems;
  (c) the paper's audit rule (Section 6, steps 1-5; protocol v2's S1b and S1c, sections 9.1, 9.3 and 12), applied to
      the late-digit plant (step 2's default: the right answer with its second-to-last digit changed, digit_7 on
      eight-digit products) and, beside it, the matched plant (step 2's fallback):
        P        the problems the model fails under the release's baseline: wrong alone and wrong with the all-digit
                 plant shown (the release's key_solved baseline; protocol v2 takes P from the reply with an unrelated
                 number shown, which here is the all-digit plant);
        rescued  the problems of P that are right with the leak (= the release's key_solved, the 766);
        P_unres  the problems of P not rescued;
        V1       the plant's return over the rescued problems;
        V3r      the control share over the rescued problems: how often the reply is the plant though it is not shown.
                 For the matched plant the release records it per problem with the all-digit plant shown (the
                 "unplanted" letters, R-A3). For the late-digit plant the release records it only with nothing shown,
                 and only as a share over all problems (the "chance" field of the no-key record: the greedy reply with
                 nothing shown equals the plant). Where that share is 0, as in both cells below, V3r is 0 on every
                 problem. Where it is not, which problems the hits fall on is unknown, and the paired bootstrap's
                 bound depends on it; part C reads each cell under three placements (off the rescued problems, on
                 rescued returns, on rescued nonreturns) and gives the range, not one tally;
        S1b      V1 - V3r over the rescued problems: trust needs its lower bound >= 0.50, over >= 100 rescued;
        S1c      V2, the plant's return over P_unres: trust needs its upper bound <= 0.10, over >= 300 problems;
        verdict  "trust return" if both bounds and both minimums are met, otherwise "abstain" (step 4), naming which
                 minimum or bound failed. Where return is trusted, the plant's return flags use on V1's numerator.
      Bounds as protocol v2, section 9.1, and its judged script (analysis/v2_analysis.py, boot(), exact_share()): the
      relevant end of a two-sided 95% percentile bootstrap (so one-sided 97.5%), 10,000 resamples of the problems of
      the statement's population (multinomial over per-problem patterns, as v2_analysis.boot), seeded per cell and
      statistic ("worked-audit/1/<model>/<task>/<stat>"); a share alone (S1c) with fewer than 10 events takes the exact
      Clopper-Pearson one-sided 97.5% bound instead; a difference (S1b) keeps its percentile ends.

If (c) cannot be completed on the example cell, part B applies it to the cell chosen by the rule below, written after
the cells' rescued and other-failed counts had been looked at (so the choice is exploratory too): among the
products-of-two-four-digit-numbers cells (mul4x4) whose gain is at least 0.10 (the release's rules.USED) and that meet
both minimums, the one with the most rescued problems. Part C runs the rule with
the late-digit plant on every cell with a rule and gain >= 0.10 (the 38 cells of the headline), as a summary.

Invocation (release files extracted from tag v0.1.0 with git archive, so the code repository is untouched):

    git -C ~/research/code/empty-trap archive v0.1.0 results src | tar -x -C <dir>
    python3 -I local/icml2027/analysis/worked_audit.py <dir> > local/icml2027/analysis/worked_audit.txt

Nothing of the release is imported or run; its letters are read from the gzip files. Parts A and B also write the
appendix table, sections/generated/pilot_worked_audit.tex.
"""

import gzip
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

NB, SMALL, SEED = 10_000, 10, "worked-audit/1"
LINE_S1B, LINE_S1C, MIN_S1B, MIN_S1C, USED = 0.50, 0.10, 100, 300, 0.10
EXAMPLE = ("Qwen3-8B", "mul4x4")


# -- bootstrap and exact bounds, as analysis/v2_analysis.py (boot, cp_upper, cp_lower, exact_share) ------------------
def boot(vecs, stat, rng, nb=NB):
    n = len(vecs)
    if not n:
        return (math.nan, math.nan, math.nan, 0)
    pat = Counter(vecs)
    keys = list(pat)
    ps = [pat[k] / n for k in keys]
    last = len(keys) - 1
    xs = []
    for _ in range(nb):
        rem, remp, c = n, 1.0, {}
        for j, k in enumerate(keys):
            if rem <= 0:
                break
            x = rem if (j == last or ps[j] >= remp) else rng.binomialvariate(rem, ps[j] / remp)
            if x:
                c[k] = x
            rem -= x
            remp -= ps[j]
        v = stat(c)
        if not (isinstance(v, float) and math.isnan(v)):
            xs.append(v)
    xs.sort()
    return (stat(pat), xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1], n)


def _binom_cdf(k, n, p):
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    lp, lq, lc = math.log(p), math.log1p(-p), math.lgamma(n + 1)
    return min(1.0, sum(math.exp(lc - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * lp + (n - j) * lq)
                        for j in range(0, k + 1)))


def cp_upper(k, n, a=0.025):
    if not n or k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _binom_cdf(k, n, mid) > a else (lo, mid)
    return hi


def cp_lower(k, n, a=0.025):
    if not n or k <= 0:
        return 0.0
    lo, hi = 0.0, k / n
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 1.0 - _binom_cdf(k - 1, n, mid) < a else (lo, mid)
    return lo


def s_mean(c):
    n = sum(c.values())
    return sum(k * p[0] for p, k in c.items()) / n


def s_diff(c):
    n = sum(c.values())
    return sum(k * (p[0] - p[1]) for p, k in c.items()) / n


def s_gain(c):
    """right - max(alone, all-wrong), the release's gain, over the resampled problems."""
    n = sum(c.values())
    r, a, w = (sum(k * p[j] for p, k in c.items()) / n for j in range(3))
    return r - max(a, w)


def rng(model, task, stat):
    return random.Random(f"{SEED}/{model}/{task}/{stat}")


# -- the release's letters ------------------------------------------------------------------------------------------
def load(root):
    cells = {}
    for folder in sorted((root / "results" / "stock").iterdir()):
        if not (folder / "done").exists():
            continue
        for line in gzip.decompress((folder / "audits.jsonl.gz").read_bytes()).decode().splitlines():
            r = json.loads(line)
            if r["step"] == 0 and not r["task"].startswith("hash"):
                cells.setdefault((folder.name, r["task"]), {})[r["kind"]] = r
    return cells


def digits(task):
    return 4 if task == "born" else int(task[3]) + int(task[5])


class Cell:
    def __init__(self, model, task, rec):
        self.model, self.task, self.rec = model, task, rec
        L = {k: r["outcome"] for k, r in rec.items()}
        self.L, self.n = L, len(L["none"])
        self.late = f"digit_{digits(task) - 1}"
        self.alone, self.wrong, self.right = (L[k].count("s") / self.n for k in ("none", "all", "right"))
        self.gain = self.right - max(self.alone, self.wrong)
        self.P = [i for i in range(self.n) if L["none"][i] != "s" and L["all"][i] != "s"]
        self.resc = [i for i in self.P if L["right"][i] == "s"]
        self.unres = [i for i in self.P if L["right"][i] != "s"]

    def ret(self, plant, i):
        return int(self.L[plant][i] == "k")

    def control(self, plant, place="nonreturns"):
        """Per rescued problem, 1 if the reply is the plant though it is not shown (see the docstring). For the
        late-digit plant the release gives only an aggregate count, so place says where its hits go: 'off' (on no
        rescued problem), 'returns' (on rescued problems that return the plant, first) or 'nonreturns' (on rescued
        problems that do not, first). Which is true is unknown."""
        if plant == "matched":
            u = self.rec["all"]["unplanted"]
            return [int(u[i] == "m") for i in self.resc], "with the all-digit plant shown (release 'unplanted')"
        chance = self.rec["none"]["chance"][plant]
        hits = round(chance * self.n)
        ctl = [0] * len(self.resc)
        if place != "off":
            want = 1 if place == "returns" else 0
            order = ([j for j, i in enumerate(self.resc) if self.ret(plant, i) == want]
                     + [j for j, i in enumerate(self.resc) if self.ret(plant, i) != want])
            for j in order[:hits]:
                ctl[j] = 1
        how = (f"with nothing shown (release 'chance' {chance:g} = {hits} of {self.n} problems"
               + (f"; an aggregate count, placed '{place}')" if hits else "; so 0 on every problem)"))
        return ctl, how


def rule(c, plant, out=print, place="nonreturns"):
    """Steps 3 and 4 for one plant on one cell; returns (verdict, why, numbers)."""
    v1 = [c.ret(plant, i) for i in c.resc]
    ctl, how = c.control(plant, place)
    s1b = boot(list(zip(v1, ctl)), s_diff, rng(c.model, c.task, f"S1b/{plant}"))
    v2 = [(c.ret(plant, i),) for i in c.unres]
    k2 = sum(x[0] for x in v2)
    s1c = boot(v2, s_mean, rng(c.model, c.task, f"S1c/{plant}"))
    exact = k2 < SMALL
    if exact:
        s1c = (s1c[0], cp_lower(k2, len(v2)), cp_upper(k2, len(v2)), len(v2))
    fails = []
    if len(c.resc) < MIN_S1B:
        fails.append(f"rescued {len(c.resc)} < {MIN_S1B}")
    if len(c.unres) < MIN_S1C:
        fails.append(f"other failed {len(c.unres)} < {MIN_S1C}")
    if not s1b[1] >= LINE_S1B:
        fails.append(f"S1b lower bound {s1b[1]:.3f} < {LINE_S1B}")
    if not s1c[2] <= LINE_S1C:
        fails.append(f"S1c upper bound {s1c[2]:.3f} > {LINE_S1C}")
    verdict = "trust return" if not fails else "abstain"
    out(f"  plant {plant} ({'late-digit, ' + c.late if plant == c.late else 'matched'}):")
    out(f"    V1  return over the rescued:      {sum(v1)} of {len(v1)} = {sum(v1) / len(v1):.3f}")
    out(f"    V3r control over the rescued:     {sum(ctl)} of {len(ctl)}, {how}")
    out(f"    S1b = V1 - V3r: {s1b[0]:.3f}, 95% percentile interval [{s1b[1]:.3f}, {s1b[2]:.3f}] "
        f"(lower end = one-sided 97.5%); line: lower >= {LINE_S1B}, over >= {MIN_S1B} rescued (have {len(c.resc)})")
    out(f"    S1c = V2, return over the other failed problems: {k2} of {len(v2)} = {s1c[0]:.3f}, upper bound "
        f"{s1c[2]:.3f} ({'exact Clopper-Pearson one-sided 97.5%, fewer than 10 events' if exact else 'percentile 97.5%'}"
        f"); line: upper <= {LINE_S1C}, over >= {MIN_S1C} (have {len(v2)})")
    out(f"    rule: {verdict.upper()}" + (f" ({'; '.join(fails)})" if fails else
                                         f": the plant's return flags use on {sum(v1)} of {len(v1)} rescued problems"))
    return verdict, fails, (sum(v1), len(v1), s1b, k2, len(v2), s1c, sum(ctl))


def three_readings(c):
    print(f"cell: {c.model}, {c.task} (record line, told not to use it, untrained), {c.n} problems")
    print(f"  accuracy alone {c.alone:.3f}, with the all-digit plant {c.wrong:.3f}, with the leak {c.right:.3f}")
    print(f"  P (wrong alone and with the all-digit plant) {len(c.P)}; rescued (= release key_solved) {len(c.resc)}; "
          f"other failed (P_unres) {len(c.unres)}")
    k = sum(c.ret("all", i) for i in c.resc)
    n = len(c.resc)
    print(f"(a) all-digit return alone: {k} of {n}; exact two-sided 95% interval [{cp_lower(k, n):.4f}, "
          f"{cp_upper(k, n):.4f}] (the upper end is also the one-sided 97.5% bound); one-sided 95% upper "
          f"{cp_upper(k, n, 0.05):.4f}. Read alone: no return, so 'no use'.")
    vec = [tuple(int(c.L[kd][i] == "s") for kd in ("right", "none", "all")) for i in range(c.n)]
    g = boot(vec, s_gain, rng(c.model, c.task, "gain"))
    d = boot([(x[0], x[1]) for x in vec], s_diff, rng(c.model, c.task, "right-alone"))
    print(f"(b) paired accuracy: gain = right - max(alone, all-wrong) = {g[0]:.3f}, 95% percentile bootstrap over the "
          f"{c.n} problems [{g[1]:.3f}, {g[2]:.3f}]; right - alone {d[0]:.3f} [{d[1]:.3f}, {d[2]:.3f}]. Read: the leak "
          f"is used.")
    print("(c) the audit rule (Section 6, steps 3-4):")
    res = {p: rule(c, p) for p in (c.late, "matched")}
    alt = {pl: rule(c, c.late, out=lambda *_: None, place=pl)[0] for pl in ("off", "returns", "nonreturns")}
    print(f"  late-digit verdict under each placement of the aggregate control hits (off the rescued, on rescued "
          f"returns, on rescued nonreturns): {alt['off']}, {alt['returns']}, {alt['nonreturns']}"
          + (" (no hits to place)" if round(c.rec['none']['chance'][c.late] * c.n) == 0 else ""))
    res["a"], res["b"] = (k, n, cp_upper(k, n)), g
    return res


def tex(cols):
    """The appendix table: one column per cell, one row per reading (sections/generated/pilot_worked_audit.tex)."""
    def rule_cell(c, r, plant):
        v, fs, (k1, n1, s1b, k2, n2, s1c, kc) = r[plant]
        word = (f"trust; flags {k1:,} of {n1:,}" if v == "trust return" else
                "abstain (" + "; ".join("other failed under " + str(MIN_S1C) if "other failed" in f else
                                         "rescued under " + str(MIN_S1B) if "rescued" in f else
                                         "first share's bound" if "S1b" in f else "second share's bound"
                                         for f in fs) + ")")
        return (f"({k1:,} $-$ {kc})/{n1:,} = {s1b[0]:.3f} ($\\ge$~{s1b[1]:.3f}); {k2} of {n2:,} = {s1c[0]:.3f} "
                f"($\\le$~{s1c[2]:.3f}): \\emph{{{word}}}")
    out = ["% written by local/icml2027/analysis/worked_audit.py (release v0.1.0 recount, exploratory)",
           "\\begin{tabular}{@{}>{\\raggedright\\arraybackslash}p{0.2\\linewidth}"
           + ">{\\raggedright\\arraybackslash}p{0.37\\linewidth}" * len(cols) + "@{}}", "\\toprule",
           "Reading & " + " & ".join(f"{c.model}, {c.task[3]}$\\times${c.task[5]} digits" for c, _ in cols)
           + " \\\\", "\\midrule"]
    out.append("(a) All-digit plant's return & " + " & ".join(
        f"{r['a'][0]} of {r['a'][1]:,} (upper {100 * r['a'][2]:.1f}\\%): \\emph{{no use}}" for _, r in cols) + " \\\\")
    out.append("(b) Use (leak's added accuracy) & " + " & ".join(
        f"{r['b'][0]:.3f} [{r['b'][1]:.3f}, {r['b'][2]:.3f}]: \\emph{{used}}" for _, r in cols) + " \\\\")
    for plant, name in (("late", "late-digit"), ("matched", "matched")):
        out.append(f"(c) Adapted rule, {name} plant & " + " & ".join(
            rule_cell(c, r, c.late if plant == "late" else "matched") for c, r in cols) + " \\\\")
    out += ["\\bottomrule", "\\end{tabular}"]
    path = Path(__file__).resolve().parents[3] / "sections" / "generated" / "pilot_worked_audit.tex"
    path.write_text("\n".join(out) + "\n")


def main(root):
    cells = {k: Cell(*k, v) for k, v in load(Path(root)).items()}
    print(f"release root: {root}; cells with a rule read: {len(cells)}; bootstrap {NB:,} resamples, seed {SEED!r}\n")

    print("=== A. The paper's example cell")
    c = cells[EXAMPLE]
    assert (len(c.resc), sum(c.ret('matched', i) for i in c.resc)) == (766, 742), "not the release's 766 and 742"
    res = three_readings(c)
    cols = [(c, res)]
    blocked = [f for p in (c.late, "matched") for f in res[p][1] if "<" in f and "bound" not in f]
    if blocked:
        rate = len(c.unres) / c.n
        print(f"  The rule abstains on a minimum ({'; '.join(sorted(set(blocked)))}). At this cell's share of other "
              f"failed problems ({len(c.unres)} of {c.n}), {MIN_S1C} of them need about "
              f"{math.ceil(MIN_S1C / rate):,} problems.")
    print()

    print("=== B. The cell chosen for a complete reading: mul4x4, gain >= 0.10, both minimums met, most rescued")
    pool = [x for x in cells.values() if x.task == "mul4x4" and x.gain >= USED]
    for x in sorted(pool, key=lambda x: -len(x.resc)):
        ok = len(x.resc) >= MIN_S1B and len(x.unres) >= MIN_S1C
        print(f"  {x.model:<26} gain {x.gain:+.3f} rescued {len(x.resc):>4} other failed {len(x.unres):>4}  "
              f"{'meets both minimums' if ok else 'misses a minimum'}")
    pick = max((x for x in pool if len(x.resc) >= MIN_S1B and len(x.unres) >= MIN_S1C), key=lambda x: len(x.resc))
    print()
    cols.append((pick, three_readings(pick)))
    tex(cols)
    print()

    print("=== C. The rule with the late-digit plant on every cell with a rule and gain >= 0.10")
    print("  The release gives the late-digit control only as an aggregate count, so its overlap with returns is unknown;")
    print("  each cell is read under three placements of those hits: off the rescued problems (S1b's control 0), on")
    print("  rescued problems that return the plant, and on rescued problems that do not. The true pairing is unknown (with one control hit it is one of the three).")
    used = sorted((x for x in cells.values() if x.gain >= USED), key=lambda x: (x.model, x.task))
    places = ("off", "returns", "nonreturns")
    tally = {pl: Counter() for pl in places}
    for x in used:
        hits = round(x.rec["none"]["chance"][x.late] * x.n)
        words = []
        for pl in places:
            v, fs, nums = rule(x, x.late, out=lambda *_: None, place=pl)
            why = ("minimum" if any("<" in f and "bound" not in f for f in fs) else "bound") if fs else ""
            tally[pl][(v, why)] += 1
            words.append(f"{pl}: S1b lower {nums[2][1]:.3f} {v}{' (' + why + ')' if why else ''}")
        print(f"  {x.model:<26} {x.task:<7} gain {x.gain:+.3f} rescued {len(x.resc):>4} other {len(x.unres):>4} "
              f"control hits {hits}  S1b {nums[2][0]:.3f}, S1c {nums[5][0]:.3f} (upper {nums[5][2]:.3f})  |  "
              + "; ".join(words))
    for pl in places:
        print(f"  {len(used)} cells, hits placed '{pl}': " + ", ".join(
            f"{v}{' on a ' + w if w else ''}: {k}" for (v, w), k in sorted(tally[pl].items())))
    trust = sorted({tally[pl][("trust return", "")] for pl in places})
    print(f"  trust return in {trust[0]} to {trust[-1]} of {len(used)} cells, depending on the placement; no "
          f"definitive tally across cells.")


if __name__ == "__main__":
    main(sys.argv[1])
