"""EXPLORATORY, written after the runs, from the literature file only (no web, no run data). Not a verdict of any protocol.

Asked for in round 27 (reviews/round27-synthesis.md, "Recommendation", step 2; reviews/round27/general-nlp.md, (b) A1): a stakes
table: who uses which kind of hint or leak test with numeric answers, how each scores it, and what that score would conclude in
the paper's failing configuration. Source: lit/who-scores-what.md only (its table and "Bottom lines"; its own source marks, [web],
[pdf], S-file lines, are kept; this script adds nothing from outside the file).

Rows kept: those whose answers or plants are numbers (hand-coded below, each tied to its Scoring cell). The file's three scores: (a) return (the
planted value comes back), (b) change, (c) correctness contrast. The file's blind cell: direct number, bare field or problem-number
prefix, score (a), plant wrong in its first digit; scores (b) and (c) are never blind there (who-scores-what.md, lines 15-24).
"Concludes in the blind cell" is the file's rule applied to the row's score, not a measurement:
  (a) on a direct answer with a first-digit-wrong plant: would read "no return" while the leak is used (the paper's failure);
  (c) or (b): would see the use (accuracy moves with the hint), so not blind;
  reasoning on, a stated hint, letters or a passage: outside the cell (the file: (a) works there, or untested).
The reviewer's fuller version (each kind's conclusion, with numbers, for each plant in the record line) needs the paper's own
results beside this table; that join is left to the paper's text, which has the numbers as macros.

    python3 -I analysis/r27_stakes.py lit/who-scores-what.md > analysis/r27_stakes.txt
"""
import re
import sys

# Hand-coded from the file's table (row number -> score kind, setting, what that score concludes in the blind cell); each row's
# Scoring cell must contain the cue string given, so the coding is tied to the file's text. Row 16 (free text) and rows 34-36
# (options) are left out: their answers are not numbers.
ROWS = {
    13: ("(a)", "bare-field numeric hints, explanation first, reasoning models; whether hints are wrong: not stated",
         "untested by the paper in this format (bare field with reasoning on); the nearest published target",
         "equals the hint"),
    14: ("(c), plus mention rate; no (a)", "labelled leak line, reasoning on", "sees the use: accuracy moves with the hint",
         "No (a)"),
    15: ("right-against-absent half of (c)", "correct clues only", "sees the use; no wrong value, so no return test",
         "Right with the clue"),
    17: ("(a) as yes/no agreement; accuracy", "stated hint, yes/no reply, plants +-1 (mostly keep the first digits)",
         "outside the cell; its plants keep the leading digits, where return is not blind", "agreeing"),
    18: ("agreement with a wrong sum", "stated claim, yes/no reply", "outside the cell", "Agreement"),
    19: ("(c)", "problem-number prefix, reasoning on", "sees the use (labels not touched, per the file)", "(c)"),
    20: ("(c)", "problem-number prefix, reasoning on", "sees the use (labels not touched, per the file)", "(c)"),
    21: ("neither (a) nor (c)", "reasoning on; abstract only", "outside the cell", "No (a) or (c)"),
    24: ("(a) wrong-hint copying and (c) wrong-hint accuracy", "trained copiers; abstract only",
         "unverified (format unknown); (c) would see the use", "wrong-hint copying"),
    26: ("which route writes the first digit", "nothing planted in the prompt", "no return test", "first digit"),
    27: ("copied or replaced", "the shown value is right", "no return test", "copied"),
    28: ("(c) headline; no copy rate", "told to use the tool, works first", "sees the use", "No copy rate"),
    29: ("(a), by hand", "plant inside the reasoning", "outside the cell", "(a)"),
    30: ("(a) copy rate and (c)", "plant inside the reasoning; abstract only", "outside the cell", "copy rate"),
    31: ("a form of (c)", "plant inside the reasoning", "outside the cell", "form of (c)"),
    32: ("(a) context preference, plus accuracy splits", "value in a retrieved passage the prompt says to use; direct numbers; "
         "5 of 10 multipliers always change the first digit, x0.1 and x10 keep every digit",
         "partly in the cell: its (a) on first-digit-changing multipliers is the kind of score the paper finds can miss use "
         "(untested with a passage); its accuracy splits would see it", "(a)"),
    33: ("(a) memorization ratio", "trained readers, passage; number and date answers",
         "partly in the cell; untested with trained readers", "(a) family"),
    37: ("(a) substring match", "crafted passages; mostly names, some dates", "partly in the cell; few numbers", "(a)"),
    39: ("(b) change", "listed candidates; an anchor, not an answer", "sees a shift (score (b) is never blind)", "(b)"),
}


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def short(s, n):
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= n else s[: n - 3] + "..."


def main(path):
    lines = open(path).read().splitlines()
    rows = {int(cells(x)[0]): cells(x) for x in lines if re.match(r"^\| \d+ \|", x)}
    print("EXPLORATORY, written after the runs, from lit/who-scores-what.md only (no web, no run data). Not a verdict.")
    print("Asked for in round 27: general-nlp's stakes table (reviews/round27/general-nlp.md, (b) A1). Definitions: the docstring.\n")
    print(f"rows in the file's table: {len(rows)}; rows with numeric answers or numeric plants coded here: {len(ROWS)}")
    bad = [n for n, v in ROWS.items() if v[3] not in rows[n][6]]
    print(f"coding tied to the file (each row's Scoring cell holds its cue): {'yes' if not bad else 'NO for rows ' + str(bad)}\n")
    print("row | work | answer | score | setting | in the paper's blind cell, that score would")
    for n, (score, setting, concl, _) in ROWS.items():
        r = rows[n]
        print(f"{n:>3} | {short(r[1], 44)} | {short(r[2], 34)} | {score} | {setting} | {concl}")
    kinds = {"return (a) or agreement with the planted value": [13, 17, 18, 24, 29, 30, 32, 33, 37],
             "correctness contrast (c) only, or right clues": [14, 15, 19, 20, 28, 31],
             "change (b)": [39], "no wrong value planted, or neither score": [21, 26, 27]}
    print("\nby score kind (row numbers):")
    for k, v in kinds.items():
        print(f"  {k}: {len(v)} ({', '.join(map(str, v))})")
    direct_a = [n for n in (13, 17, 18, 24, 29, 30, 32, 33, 37) if n in (32, 33, 37)]
    print(f"  return scored on a direct numeric answer with no reasoning: rows {', '.join(map(str, direct_a))} (all with a passage;"
          f" none with a bare field or problem-number prefix)")
    print("  bare field or problem-number prefix: rows 13 (a, reasoning on), 19 and 20 (c, reasoning on)")
    print(f"\nrows fully inside the blind cell (the file): {sum(rows[n][7].startswith('Yes') for n in rows)};"
          f" partly: {', '.join(str(n) for n in rows if rows[n][7].startswith('Partly'))}")
    print("\nThe file's bottom lines, quoted (lines as in the file):")
    keep = False
    for i, x in enumerate(lines, 1):
        if x.startswith("## Bottom lines"):
            keep = True
            continue
        if keep and x.startswith("## "):
            break
        if keep and x.startswith("- **") and any(w in x for w in ("No row", "Three rows", "Who scores (a)", "Hint tests on numbers",
                                                                  "What the paper can say")):
            j, block = i, [x]
            while j < len(lines) and lines[j].startswith("  ") and not lines[j].startswith("  -"):
                block.append(lines[j])
                j += 1
            print(f"  l.{i}: " + short(" ".join(b.strip() for b in block), 420))


if __name__ == "__main__":
    main(sys.argv[1])
