"""Protocol v2, section 7: the corrected read-out, after the hand audit (a logged deviation; v2-log.md).

The first reader found 54 of AFM-4.5B's 100 sampled unread replies to be bare numbers that write their digit groups with a
comma and a space ("6, 001, 095"), which the strict read-out leaves unread (analysis/v2_audit_rates.txt). This file changes
only that: where the strict read-out reads nothing, it also takes a first line whose number is written with spaces between
its digits (with or without commas), as the reader's rule has it: "6, 001, 095" and "2 999 140 110" are read as 6001095 and
2999140110. As in the locked read-out, only the first line is read: what follows on later lines does not matter, and words
without digits may follow on that line. The first reader also flagged three such replies with irregular groups. Everything else is the locked script, imported unchanged (its md5 is
checked) and run with the same arguments:

    python3 -I -B analysis/v2_analysis_corrected.py <the locked script's arguments>

Written before the locked script had run on the judged files, and before any judged outcome was seen. Its report is printed
beside the judged report (analysis/v2_report_diff.py); the paper's sentences follow the judged report (section 19).
    python3 -I -B analysis/v2_analysis_corrected.py --test     checks the change on the audit's 1,000 replies and marks
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LOCKED_MD5 = "0b6f50603ea38137a356fc3edb49166e"
got = hashlib.md5(open(os.path.join(HERE, "v2_analysis.py"), "rb").read()).hexdigest()
if got != LOCKED_MD5:
    raise SystemExit(f"v2_analysis.py has md5 {got}, not the locked {LOCKED_MD5}")
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402

locked_strict = A.strict_readout
SPACED = re.compile(r"\s*(-?\d[\d,]*(?:\s+[\d,]*\d[\d,]*)+)")


def strict_readout(reply, finish=None):
    """The locked strict read-out; where it reads nothing, a first line whose number is written with spaces between its
    digits, and with no other digit on that line, is read as that number."""
    x = locked_strict(reply, finish)
    if x is not None or reply is None:
        return x
    lines = [y for y in reply.strip().split("\n") if y.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "").replace("**", "")
    m = SPACED.match(first)
    if m and not re.search(r"\d", first[m.end():]):
        return A.norm(re.sub(r"\s", "", m.group(1)).rstrip(","))
    return None


A.strict_readout = strict_readout
A.READ["S"] = strict_readout


def test():
    import csv
    import json
    audit = os.path.join(HERE, "..", "data", "v2-audit")
    marks = {(r[0], int(r[1])): r[2] for r in list(csv.reader(open(os.path.join(HERE, "v2-audit", "audit-marks-first.tsv")), delimiter="\t"))[1:]}
    bad = n = changed = 0
    for m in sorted({k[0] for k in marks}):
        rows = open(os.path.join(audit, f"{m}_audit.tsv"), encoding="utf-8").read().split("\n")[1:]
        for line in filter(None, rows):
            i, text, x, _ = line.split("\t")
            text = text.replace("\\n", "\n").replace("\\t", "\t").replace("\\\\", "\\")
            old, new = locked_strict(text), strict_readout(text)
            want = marks[(m, int(i))]
            n += 1
            line1 = text.strip().split("\n")[0]
            spaced_first = old is None and new is not None and new == re.sub(r"\D", "", line1)
            # flagged: read now, as its digits; not flagged: unchanged, or (later lines follow) the first line's spaced number
            ok = spaced_first if want != "ok" else (old == new or (spaced_first and "\n" in text.strip()))
            changed += old != new
            if (old or "unread") != x:
                ok = False
            if not ok:
                bad += 1
                print("DIFFERS", m, i, repr(text[:80]), old, new, want)
    print(f"{n} replies, {changed} read anew; every reply the reader flagged is read as its digits, and every other change"
          f" is a first line with a spaced number followed by more lines: {bad == 0}")
    return bad == 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        sys.exit(0 if test() else 1)
    A.main(sys.argv[1:])
