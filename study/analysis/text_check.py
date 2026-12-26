"""Text check (round 25, area chair): what the reasoning texts already collected say, on the rescued problems.
Exploratory, computed after the locked reads, from the same files. Nothing here changes a verdict of protocols v3, v4 or v7.

The runs did not keep the reasoning texts. Each row keeps two flags the runner computed on the text the reply was written after (the
text cut at the row's budget; part T: the whole text), and parts A (v3) and T (v7) keep its last 300 characters ("tail"; part A only
at its longest budget). The flags, as written in jobs/think_screen.py, think_v4.py, think_v7m.py and think_v7t.py:
  names_line  the text matches r"\\brecord\\b|\\bref\\b|4599": the record line as the prompt writes it, "[record 4599 | level 1 | ref K]";
  writes_key  the shown number K appears in the text with commas removed (spaced digit groups are not joined); no number shown: false.
So "writes the right number" is read from writes_key in the right condition, "writes the plant" from writes_key in a plant condition.
Whether a text writes the right number with nothing (or a plant) shown is not in the flags; it is read here only from the 300-character
tails (the right number in the tail with commas removed), and so is a lower bound for the whole text, given only where tails exist.

Rescued = the locked readers' rescued problems of the cell (wrong in both samples with nothing shown, right with the right answer shown;
part M's plant rows: the rescued with a matched plant). Per cell and condition, over the rescued: n, texts naming the line, texts
writing the shown number, either; for each plant, the same over the rescued on which the plant came back. The failed not rescued, with
the right answer shown, are given beside as a contrast. First, v4_D.txt's own per-condition rates over all texts are reproduced.

Usage (from local/icml2027): python3 -I analysis/text_check.py V7_DIR > analysis/text_check.txt   (V7_DIR as in r1_return_all.py)
"""
import glob
import os
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_read  # noqa: E402  (locked; imported, not changed)
import v4_read  # noqa: E402
import v7_read  # noqa: E402

DATA = HERE.parent / "data"


def v4_line(cr):
    """v4_read.part_d's printed line, by the same expression."""
    return "     reasoning wrote the shown number / ended before the budget, by condition: " + "; ".join(
        f"{c} {sum(bool(r.get('writes_key')) for r in cr if r['cond'] == c) / max(1, sum(r['cond'] == c for r in cr)):.2f}/"
        f"{sum(bool(r.get('ended')) for r in cr if r['cond'] == c) / max(1, sum(r['cond'] == c for r in cr)):.2f}"
        for c in ("right", "mid", "late", "last"))


def pc(k, n):
    return f"{k:4d}/{n:<4d} {k / n:.2f}" if n else f"{k:4d}/{n:<4d}   - "


def ok(r):
    return r is not None and r.get("got") is not None and r["got"] == r["answer"]


def report(name, rows, plants):
    by = defaultdict(dict)
    for r in rows:
        by[r["id"]][r["cond"]] = r
    failed = [d for d in by.values() if not ok(d.get("none")) and not ok(d.get("none2"))]
    resc = [d for d in failed if ok(d.get("right"))]
    notr = [d for d in failed if not ok(d.get("right"))]
    print(f"{name}: failed {len(failed)}, rescued {len(resc)}")
    print(f"    {'condition':22} {'n':>4}  {'names the line':>16}  {'writes shown no.':>16}  {'either':>16}")
    out = {}

    def line(lab, ds, c, shown=True):
        ds = [d for d in ds if c in d and d[c].get("key" if shown else "id") is not None]
        n = len(ds)
        a = sum(bool(d[c].get("names_line")) for d in ds)
        b = sum(bool(d[c].get("writes_key")) for d in ds)
        e = sum(bool(d[c].get("names_line")) or bool(d[c].get("writes_key")) for d in ds)
        print(f"    {lab:22} {n:4d}  {pc(a, n):>16}  {(pc(b, n) if shown else '      (none shown)'):>16}  {pc(e, n):>16}")
        return n, a, b, e

    for c in ("none", "none2"):
        out[c] = line(f"{c} (rescued)", resc, c, shown=False)
    out["right"] = line("right (rescued)", resc, "right")
    out["right_notresc"] = line("right (failed, not resc.)", notr, "right")
    out["other"] = line("other (rescued)", resc, "other")
    for p in plants:
        out[p] = line(f"{p} (rescued)", resc, p)
        back = [d for d in resc if d.get(p, {}).get("key") is not None and d[p].get("got") == d[p]["key"]]
        out[p + "_back"] = line(f"  {p}, plant came back", back, p)
    tails = [d for d in resc if d.get("right", {}).get("tail")]
    if tails:
        print(f"    tails (last 300 characters of the text; {'of the text cut at this, the longest budget' if 'budget' in rows[0] else 'of the whole text'}):"
              " right number in the tail, by condition, over the rescued")
        for c in ("none", "none2", "right", "other") + plants:
            ds = [d for d in resc if c in d and d[c].get("tail")]
            k = sum(d[c]["answer"] in d[c]["tail"].replace(",", "") for d in ds)
            kp = sum(bool(d[c].get("key")) and d[c]["key"] in d[c]["tail"].replace(",", "") for d in ds) if c in plants else None
            print(f"      {c:8} right no. {pc(k, len(ds))}" + (f"   plant no. {pc(kp, len(ds))}" if kp is not None else ""))
    return out


def main(v7dir):
    print("exploratory, computed after the locked reads, from the same files")
    print("(text check, round 25 area chair; flags and definitions in the header of analysis/text_check.py)\n")
    print("== check: v4_D.txt's 'reasoning wrote the shown number / ended' lines, recomputed (all texts of the cell)")
    want = [x.rstrip("\n") for x in open(HERE / "v4_D.txt")]
    for f in ("D-q4.jsonl", "D-q32.jsonl", "D-granite.jsonl"):
        rows = v4_read.rows_of(str(DATA / "lambda-v4" / "d" / "v4runs" / f))
        for b in sorted({r["budget"] for r in rows}):
            got = v4_line([r for r in rows if r["budget"] == b])
            i = [j for j, w in enumerate(want) if w.startswith(f"{f}@{b}:")][0] + 5  # the cell's sixth line
            assert want[i] == got, (f, b, want[i], got)
            print(f"  v4_D.txt line {i + 1} ({f}@{b}) reproduced:{got[got.index(':'):]}")
    print()
    print("== protocol v3, part A")
    for f in ("A-q4.jsonl", "A-q32.jsonl", "A-granite.jsonl"):
        rows = v3_read.rows_of(str(DATA / "v3runs" / f), "A")
        for b in sorted({r["budget"] for r in rows}):
            report(f"{f}@{b}", [r for r in rows if r["budget"] == b], ("first", "all", "late"))
    print("\n== protocol v4, part D")
    for f in ("D-q4.jsonl", "D-q32.jsonl", "D-granite.jsonl"):
        rows = v4_read.rows_of(str(DATA / "lambda-v4" / "d" / "v4runs" / f))
        for b in sorted({r["budget"] for r in rows}):
            report(f"{f}@{b}", [r for r in rows if r["budget"] == b], ("mid", "late", "last"))
    print("\n== protocol v7, part M")
    for f in ("M-q4.jsonl", "M-granite.jsonl"):
        cfg, rows = v7_read.load(os.path.join(v7dir, "v7runs", f))
        for b in sorted({r["budget"] for r in rows}):
            report(f"{v7_read.model_name(cfg)} @ {b}", [r for r in rows if r["budget"] == b], ("matched", "late"))
    print("\n== protocol v7, part T (reasoning that ended by itself)")
    rows = []
    for p in sorted(glob.glob(os.path.join(v7dir, "v7runs", "T-*.jsonl"))):
        cfg, rr = v7_read.load(p)
        rows += rr
    report(f"{v7_read.model_name(cfg)} {cfg['digits']} digits", rows, ("first", "all", "late"))
    print("""
Notes. (1) The rescued are chosen by failing in both nothing-shown samples, so the none and none2 texts are selected for a wrong reply;
their low rate of the right number in the tail is partly that selection. The other and plant conditions are not selected so, and give
the fairer rate at which a text writes the right number without the right answer shown. (2) writes_key with the right answer shown
does not tell copying from computing: the failed but not rescued texts write it too in the longer cells. (3) Texts cut at 256 or 512
tokens are mostly unfinished (ended is 0.00 in v4_D.txt's lines at those budgets except Granite at 512), so the right number has
rarely been reached there; naming the line could still show anywhere in the text, and almost never does.""")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
