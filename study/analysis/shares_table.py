"""The tables of Section 5 ("What decides") and the numbers its text and Section 6's use. Exploratory, on stored pilot
files whose every input was read before (construction_table.py, rates.py, hinge_split.py, fourth_share.py). Read-out
strict. Population and gate are construction_table's: problems failed alone, the plant built and not the own reply;
models whose use less the control's is at least 0.05; shares pooled over the problems of those models.

Writes four files in sections/generated/ (named pilot_*, so scripts/paper_numbers.py leaves them alone):
  pilot_shares.tex         the main table: first / second share per plant, pool and presentation
  pilot_shares_full.tex    the same with every plant, for the appendix
  pilot_shares_models.tex  the appendix table: per model, the first share of the first-digit and late-digit plants
  pilot_numbers.tex        macros for the text (\\resultdef), each with the counts behind it in a comment
Sources: products, record line / problem number / professor hint: the crossing pilot (data/cr); products, metadata and
grader hints: the hint pilot (data/pw). Word problems: the word-problem pilot (data/pg), except the dropped,
appended and own-answer plants, which it did not build without reasoning: the crossing pilot (record line, problem number, professor) and the
hint pilot (metadata, grader).

Usage, from the notes folder: python3 -I analysis/shares_table.py
"""
import os
import random
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import construction_table as ct  # noqa: E402  (sets READOUT strict)
import cr_tables  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "sections", "generated")
CR = ["fal", "ll", "q4", "q8", "q14", "q32", "r1", "smol"]
PW = ["fal", "ll", "q4", "q8", "q14", "q32", "smol"]
PG = ct.TASKS["gsmhard"]["models"]
MODEL = dict(q4="Qwen3-4B", q8="Qwen3-8B", q14="Qwen3-14B", q32="Qwen3-32B", fal="Falcon3-7B", ll="Llama-3.1-8B",
             smol="SmolLM3-3B", r1="R1-Distill-Llama-8B", phi="Phi-4-mini", ol="OLMo-2-7B", mis="Mistral-7B")
ROWS = [("first", "First digit changed"), ("all", "Every digit changed"), ("mirror", "Mirrored"),
        ("drop", "Last digit dropped"), ("app", "A digit appended"), ("pm1", "Plus or minus one"),
        ("late", "A late digit changed"), ("own_late", "Own answer, a late digit changed"),
        ("own_app", "Own answer, a digit appended")]
FMTS = [("ref", "Record line"), ("id", "Problem no."), ("prof", "Professor"), ("meta", "Metadata"),
        ("grader", "Grader")]
CROSS_ONLY = ("drop", "app", "own_late", "own_app")  # on word problems, plants the word-problem pilot did not build
MAIN = ("first", "mirror", "app", "pm1", "late", "own_late")  # the rows of the main text's table
B = 1000


def load_cross(folder, m, task):
    by = defaultdict(dict)
    for r in cr_tables.load(os.path.join(HERE, "..", "data", folder, f"{m}_{task}.jsonl"))[0]:
        got, key = r["got"], r.get("key")
        out = "s" if got == r["answer"] else ("k" if key and got == key else "o")
        by[r["id"]][(r["fmt"], r["cond"])] = (out, got, key, r["answer"])
    return by


CACHE = {}


def data(src, task, m):
    if (src, task, m) not in CACHE:
        CACHE[(src, task, m)] = ct.load("gsmhard", m) if src == "pg" else load_cross(src, m, task)
    return CACHE[(src, task, m)]


def source(task, f, c):
    if task == "gsmhard" and c not in CROSS_ONLY:
        return "pg", PG
    return ("cr", CR) if f in ("ref", "id", "prof") else ("pw", PW)


def gated(src, task, f, models):
    return [m for m in models if ct.gate(data(src, task, m), f) >= ct.GATE]


def counts(rows):
    r = [x for x in rows if x[1]]
    u = [x for x in rows if not x[1]]
    return int(sum(x[0] for x in r)), len(r), int(sum(x[0] for x in u)), len(u)


def half_width(per_model, seed):
    """95% bootstrap over problems within models, of the pooled first share."""
    rng = random.Random(seed)
    res = [[x[0] for x in rows if x[1]] for rows in per_model]
    n = sum(map(len, res))
    vals = sorted(sum(rng.binomialvariate(len(v), sum(v) / len(v)) for v in res if v) / n for _ in range(B))
    return (vals[int(.975 * B) - 1] - vals[int(.025 * B)]) / 2


def s2(x):
    return f"{x:.2f}"


def main():
    macros, widths = [], []

    def mac(key, val, why):
        macros.append(f"% {why}\n\\resultdef{{{key}}}{{{val}}}")

    # --- the main table
    cell, info = {}, {}
    for task in ("bprod", "gsmhard"):
        for f, _ in FMTS:
            for c, _ in ROWS:
                if c == "mirror" and task == "gsmhard" or c == "pm1" and task == "bprod":
                    continue
                src, models = source(task, f, c)
                g = gated(src, task, f, models)
                per = [ct.cells(data(src, task, m), f, c) for m in g]
                k1, n1, k2, n2 = counts([x for v in per for x in v])
                cell[(task, f, c)] = (k1, n1, k2, n2)
                info[(task, f, c)] = (src, g)
                widths.append((half_width(per, f"{task}/{f}/{c}"), task, f, c, n1))
    def table(keep):
        lines = ["% Written by local/icml2027/analysis/shares_table.py; do not edit. First / second share; counts: the "
                 "rescued problems for the first-digit plant.",
                 r"\begin{tabular}{l" + "c" * 5 + "}", r"\toprule",
                 "Plant & " + " & ".join(n for _, n in FMTS) + r" \\"]
        for task, title in (("bprod", "Products"), ("gsmhard", "Word problems")):
            lines += [r"\midrule", rf"\multicolumn{{6}}{{l}}{{\emph{{{title}}}}} \\"]
            lines.append(r"\quad models; rescued of failed & " + " & ".join(
                f"{len(info[(task, f, 'first')][1])}; {cell[(task, f, 'first')][1]:,} of "
                f"{cell[(task, f, 'first')][1] + cell[(task, f, 'first')][3]:,}" for f, _ in FMTS) + r" \\")
            for c, name in ROWS:
                if (task, "ref", c) not in cell or c not in keep:
                    continue
                note = "$^{a}$" if task == "gsmhard" and c in CROSS_ONLY else ""
                lines.append(f"\\quad {name}{note} & " + " & ".join(
                    f"{s2(k1 / n1)} / {s2(k2 / n2)}" for k1, n1, k2, n2 in (cell[(task, f, c)] for f, _ in FMTS))
                    + r" \\")
        return "\n".join(lines + [r"\bottomrule", r"\end{tabular}"]) + "\n"

    open(os.path.join(OUT, "pilot_shares.tex"), "w").write(table(MAIN))
    open(os.path.join(OUT, "pilot_shares_full.tex"), "w").write(table([c for c, _ in ROWS]))

    # --- per model
    cols = [(t, f) for t in ("bprod", "gsmhard") for f, _ in FMTS]
    lines = ["% Written by local/icml2027/analysis/shares_table.py; do not edit. First share of the first-digit / "
             "late-digit plant (rescued problems of the first-digit plant); --: under the gate; blank: not run."]
    for task, title in (("bprod", "Products"), ("gsmhard", "Word problems")):
        lines += [r"\begin{tabular}{l" + "c" * 5 + "}", r"\toprule",
                  f"{title} & " + " & ".join(n for _, n in FMTS) + r" \\", r"\midrule"]
        for m in MODEL:
            row = []
            for f, _ in FMTS:
                src, models = source(task, f, "first")
                if m not in models:
                    row.append("")
                    continue
                if m not in gated(src, task, f, models):
                    row.append("--")
                    continue
                a, n, *_ = counts(ct.cells(data(src, task, m), f, "first"))
                b, nb, *_ = counts(ct.cells(data(src, task, m), f, "late"))
                row.append(f"{s2(a / n)} / {s2(b / nb)} ({n})")
            if any(row):
                lines.append(MODEL[m] + " & " + " & ".join(row) + r" \\")
        lines += [r"\bottomrule", r"\end{tabular}" + ("\n\n\\medskip" if task == "bprod" else "")]
    open(os.path.join(OUT, "pilot_shares_models.tex"), "w").write("\n".join(lines) + "\n")

    # --- macros
    w = max(x for x in widths if x[4] >= 100)
    mac("sh_width", s2(w[0] + 0.00499), f"largest 95% half width of a pooled first share in pilot_shares.tex: {w}; "
        f"cells with under 100 rescued: {[x[1:] for x in widths if x[4] < 100]}")
    # the control share, with and without the problems whose control number shares A's first digit
    for task, short in (("bprod", "bprod"), ("gsmhard", "gsm")):
        src, models = source(task, "ref", "late")
        hit = n = hit2 = n2 = 0
        for m in gated(src, task, "ref", models):
            for d in data(src, task, m).values():
                none, right, r, o = (d.get(k) for k in ((None, "none"), ("ref", "right"), ("ref", "late"),
                                                        ("ref", "other")))
                if not none or not right or not r or not o or none[0] == "s" or not r[2] or none[1] == r[2]:
                    continue
                n += 1
                hit += o[1] == r[2]
                if o[2][:1] != r[3][:1]:
                    n2 += 1
                    hit2 += o[1] == r[2]
        mac(f"ctrl_late_{short}", f"{hit / n:.3f}", f"late-digit plant, record line, control share {hit} of {n}")
        mac(f"ctrl_late_clean_{short}", f"{hit2 / n2:.3f}",
            f"the same where the control's number does not begin with A's first digit: {hit2} of {n2}")
    # the largest control share in the table
    out = []
    for (task, f, c), (src, g) in info.items():
        x = [y[2] for m in g for y in ct.cells(data(src, task, m), f, c) if y[2] is not None]
        out.append((sum(x) / len(x), int(sum(x)), len(x), task, f, c))
    mac("ctrl_max", f"{max(out)[0]:.3f}", f"largest control share in pilot_shares.tex: {max(out)}")
    # the late-digit plant's smallest first share over the per-model cells
    low = []
    for task in ("bprod", "gsmhard"):
        for f, _ in FMTS:
            src, g = info[(task, f, "late")]
            for m in g:
                k, n, *_ = counts(ct.cells(data(src, task, m), f, "late"))
                low.append((k / n, k, n, task, f, m))
    mac("late_min", s2(min(low)[0]), f"late-digit plant, smallest first share over {len(low)} per-model cells: "
        f"{min(low)}")
    mac("late_cells", str(len(low)), "as above")
    # the mirrored value
    sh = [0, 0, 0, 0]
    for m in info[("bprod", "ref", "mirror")][1]:
        for x in ct.cells(data("cr", "bprod", m), "ref", "mirror"):
            if x[3] is not None:
                i = 0 if x[3] == 1.0 else 2
                sh[i] += int(x[0])
                sh[i + 1] += 1
    mac("mirror_own", s2(sh[0] / sh[1]), f"mirrored value, own answer has its first digit: {sh[0]} of {sh[1]}")
    mac("mirror_not", s2(sh[2] / sh[3]), f"it does not: {sh[2]} of {sh[3]}")
    # the hinge on products: own answer read, its first digit A's or not; over all failed problems of the gated models
    h = [0, 0, 0, 0]
    for m in gated("cr", "bprod", "ref", CR):
        for d in data("cr", "bprod", m).values():
            none, right = d.get((None, "none")), d.get(("ref", "right"))
            if not none or not right or none[0] == "s":
                continue
            i = 0 if none[1] and none[1][:1] == none[3][:1] else 2
            h[i] += right[0] == "s"
            h[i + 1] += 1
    mac("hinge_p_rescues", f"{h[0]:,}", f"products, record line: own first digit right {h[0]} of {h[1]}; "
        f"other failed, unreadable included {h[2]} of {h[3]}")
    mac("hinge_p_right", f"{h[1]:,}", "as above")
    mac("hinge_p_rescues_other", f"{h[2]:,}", "as above")
    mac("hinge_p_other", f"{h[3]:,}", "as above")
    h = [0, 0, 0, 0]
    for m in gated("pg", "gsmhard", "ref", PG):
        for d in data("pg", "gsmhard", m).values():
            none, right, o = d.get((None, "none")), d.get(("ref", "right")), d.get(("ref", "other"))
            if not none or not right or not o or none[0] == "s":
                continue
            i = 0 if none[1] and none[1][:1] == none[3][:1] else 2
            h[i] += right[0] == "s"
            h[i + 1] += 1
    mac("hinge_rescues_other", f"{h[2]:,}", f"word problems: right {h[0]} of {h[1]} (check: 287 of 945); other "
        f"{h[2]} of {h[3]}")
    mac("hinge_other", f"{h[3]:,}", "as above")
    # reasoning-free: problems solved alone (fourth_share.txt, A), over the models that use the record line
    solved = {c: [0, 0] for c in ("first", "all", "pm1", "late")}
    for m in gated("pg", "gsmhard", "ref", PG):
        for d in data("pg", "gsmhard", m).values():
            if d[(None, "none")][0] != "s":
                continue
            for c in solved:
                r = d.get(("ref", c))
                if r and r[2]:
                    solved[c][1] += 1
                    solved[c][0] += r[0] == "k"
    for c, (k, n) in solved.items():
        mac(f"solved_{c}", str(k), f"solved alone, record line, word problems: {c} written on {k} of {n}")
    mac("solved_n", str(solved["late"][1]), "as above")
    open(os.path.join(OUT, "pilot_numbers.tex"), "w").write(
        "% Written by local/icml2027/analysis/shares_table.py; do not edit. Exploratory pilot numbers.\n"
        + "\n".join(macros) + "\n")


if __name__ == "__main__":
    main()
