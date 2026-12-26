"""Protocol v2 draft 6.6: the verdict words two reports of the analysis script differ in (section 7, the hand audit;
section 14, item 2; the check of draft 6.5, reviews/round8/check-d6.5.md, finding 3). Hashed with the lock.

    python3 -I -B analysis/v2_report_diff.py JUDGED.txt CORRECTED.txt > analysis/v2_report_diff.txt

JUDGED.txt is the judged report: the lock's script, unchanged, on the judged runs (its header prints the committed
manifest's md5). CORRECTED.txt is the report of the same runs under a corrected read-out, written only where the hand
audit crosses its line, logged as a deviation. The output is printed beside the judged report. It lists, by section
of the report, statement, model, family, cell or row, every verdict word that differs between the two, the judged
report's word first; then every verdict that one report has and the other lacks; then, apart, the verdicts whose word
is the same and whose detail differs (a reason for 'not judged', a count of families, a row's sentence). It reads
the two texts alone, and no run file.

A verdict word is what the report prints as one:
  G   each cell's gate word (used, unreadable, field not used, use not established);
  S   per statement in its own cell, each model's word (pass, fail, not judged with its reason), each family's word,
      the statement's word (holds, fails, not established), and each claim's word;
  S7  per model, whether S7 may be judged under its gates (the agreement gate, the engine paths, the whole number);
  I   the same as S, per instruction arm (claim 1's statements and claim 1);
  T   each tabled cell's statement words;
  C   9.5.3: each cell's word, each pool and presentation's word over every judged model and under the copy line, and
      the contribution rule's outcome;
  P   9.5.1's two words, 9.5.2's hit or miss, 9.5.4's word;
  O   the words of the other read-outs that differ from the strict read-out's;
  Q   each row of the sentence table: the column it selects (its sentence is the detail).
The words are compared as classes: pass, fail, not judged, or the word itself. A report whose sections S and Q hold
no verdict, or that holds one verdict twice, stops the script: it is not a report of this analysis script.
"""
import hashlib
import re
import sys
from collections import OrderedDict

SECTIONS = ("V", "G", "S", "S7", "N", "I", "T", "E", "C", "P", "R", "O", "Q")
HEAD = re.compile(r"^([A-Z]\d?) {1,2}\S")
STATUSES = ("never-run", "seen", "replication")
MODEL = re.compile(r"^    (\S+)\s+(" + "|".join(STATUSES) + r")\s+(\S+)\s+(.*)$")
STMT = re.compile(r"^  (S\w+): ")
FAMS = re.compile(r"^    families: (.*) -> (S\w+) (holds|fails|not established) (\(.*\))$")
CLAIM = re.compile(r"^    (claim \d) \(([^)]*)\): (holds|fails|not established) (\(.*\))$")
ARM = re.compile(r"^  arm '([^']+)':$")
GATE = re.compile(r"^  (\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+readable .*fixed upper \S+: "
                  r"(used|unreadable|field not used|use not established); ")
AGREE = re.compile(r"^  agreement, (\S+): .*?: (S7 may be judged|S7 not judged .*)$")
TABLED = re.compile(r"^  (\S+/\S+/\S+): (S\w.*)$")
TABLED_PART = re.compile(r"(S\w+) (holds|fails|not established) \(([^)]*)\)")
C_CELL = re.compile(r"^  (\S+/\S+/[^:\s]+)(?: \[copy\])?: first \d+/\d+(?: \([^)]*\))?: (.*)$")
C_POOL = re.compile(r"^  (\S+/\S+): (holds|fails|not established) \((.*)\); under the copy line: "
                    r"(holds|fails|not established) \((.*)\)$")
C_RULE = re.compile(r"^  the contribution rule \(9\.5\.3\).* -> (a contribution|a description)$")
P951 = re.compile(r"^  9\.5\.1, .*: products (.+), word problems (.+)$")
P952 = re.compile(r"^  9\.5\.2 \(.*: (a hit|a miss)$")
P952N = re.compile(r"^  9\.5\.2: not scored: (.*)$")
P954 = re.compile(r"^  9\.5\.4(?:, .*: (yes|no) \((.*)\)|: (not scored|the 'answer' line on products was not run)(.*))$")
OTHER = re.compile(r"^  (fixed|first): (\S+) (S\w+): (.*) \(strict: (.*)\); (.*)$")
ROW = re.compile(r"^  ([^:]+): (.*?) -> ([^:]+): (.*)$")


def model_word(rest):
    """A model line's verdict word, after its measure: pass, fail, or 'not judged (...)' with its parentheses
    balanced."""
    m = re.search(r": (pass|fail|not judged \()", rest)
    if m is None:
        return None
    if m.group(1) != "not judged (":
        return m.group(1)
    i, depth = m.end(), 1
    while i < len(rest) and depth:
        depth += {"(": 1, ")": -1}.get(rest[i], 0)
        i += 1
    return rest[m.start(1):i]


def family_words(text):
    """'fA pass, fB not judged' -> [(fA, pass), (fB, not judged)]."""
    out = []
    for item in text.split(", "):
        for w in ("not judged", "pass", "fail"):
            if item.endswith(" " + w):
                out.append((item[:-len(w) - 1], w))
                break
    return out


def cls(word):
    """The class two words are compared by."""
    for c in ("pass", "fail", "not judged", "S7 not judged"):
        if word == c or word.startswith(c + " ("):
            return c
    return word


def verdicts(text, name="report"):
    """The report's verdicts: {key: (word, detail)}, in the report's order. A key is a tuple naming the section and
    the statement, model, family, cell or row."""
    out = OrderedDict()
    sec, sid, arm = None, None, None

    def put(key, word, detail=""):
        if key in out:
            raise SystemExit(f"{name}: the verdict {' | '.join(key)} printed twice: not a report of this script")
        out[key] = (word, detail)
    lines = text.splitlines()
    if not lines or not lines[0].startswith("Protocol v2 draft"):
        raise SystemExit(f"{name}: its first line is not the analysis script's header")
    for line in lines[1:]:
        h = HEAD.match(line)
        if h and h.group(1) in SECTIONS and not line.startswith("  "):
            sec = h.group(1)
            sid, arm = None, ("not_told" if sec == "S" else None)
            continue
        if sec in ("S", "I"):
            if sec == "I" and ARM.match(line):
                arm = ARM.match(line).group(1)
                continue
            m = STMT.match(line)
            if m:
                sid = m.group(1)
                continue
            m = MODEL.match(line)
            if m and sid:
                w = model_word(m.group(4))
                if w is not None:
                    put((sec, arm, sid, "model " + m.group(1)), w)
                continue
            m = FAMS.match(line)
            if m:
                for f, w in family_words(m.group(1)):
                    put((sec, arm, m.group(2), "family " + f), w)
                put((sec, arm, m.group(2), "statement"), m.group(3), m.group(4))
                continue
            m = CLAIM.match(line)
            if m:
                put((sec, arm, m.group(1), "claim"), m.group(3), m.group(4))
        elif sec == "G":
            m = GATE.match(line)
            if m:
                put(("G", "/".join(m.group(1, 2, 3)), "model " + m.group(4)), m.group(5))
        elif sec == "S7":
            m = AGREE.match(line)
            if m:
                put(("S7", "gates", "model " + m.group(1)), m.group(2))
        elif sec == "T":
            m = TABLED.match(line)
            if m:
                for p in TABLED_PART.finditer(m.group(2)):
                    put(("T", m.group(1), p.group(1)), p.group(2), p.group(3))
        elif sec == "C":
            m = C_CELL.match(line)
            if m:
                w = model_word(": " + m.group(2))
                put(("C", m.group(1), "9.5.3"), w or m.group(2), m.group(2))
                continue
            m = C_POOL.match(line)
            if m:
                put(("C", m.group(1), "9.5.3, every judged model"), m.group(2), m.group(3))
                put(("C", m.group(1), "9.5.3, under the copy line"), m.group(4), m.group(5))
                continue
            m = C_RULE.match(line)
            if m:
                put(("C", "the contribution rule", "9.5.3"), m.group(1))
        elif sec == "P":
            m = P951.match(line)
            if m:
                put(("P", "9.5.1", "products"), m.group(1))
                put(("P", "9.5.1", "word problems"), m.group(2))
                continue
            m = P952.match(line) or P952N.match(line)
            if m:
                put(("P", "9.5.2", "hit"), m.group(1) if m.re is P952 else "not scored",
                    "" if m.re is P952 else m.group(1))
                continue
            m = P954.match(line)
            if m:
                put(("P", "9.5.4", "word"), m.group(1) or m.group(3), m.group(2) or m.group(4) or "")
        elif sec == "O":
            m = OTHER.match(line)
            if m:
                put(("O", m.group(1), m.group(3), "model " + m.group(2)), m.group(4), f"strict: {m.group(5)}")
        elif sec == "Q":
            m = ROW.match(line)
            if m and not line.startswith("  'Line' in P1b"):
                put(("Q", m.group(1), "row"), m.group(3).strip(), m.group(4))
    if not any(k[0] == "S" for k in out) or not any(k[0] == "Q" for k in out):
        raise SystemExit(f"{name}: no verdict in its sections S and Q: not a report of this analysis script")
    return out


def compare(a, b):
    """(the keys whose word differs by class, the keys in one report alone, the keys whose word is the same and
    whose detail or reason differs)."""
    words, alone, detail = [], [], []
    for k in list(a) + [k for k in b if k not in a]:
        if k not in a or k not in b:
            alone.append(k)
        elif cls(a[k][0]) != cls(b[k][0]):
            words.append(k)
        elif a[k] != b[k]:
            detail.append(k)
    return words, alone, detail


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        raise SystemExit(__doc__)
    texts = []
    for p in argv:
        with open(p, "rb") as f:
            raw = f.read()
        texts.append((p, hashlib.md5(raw).hexdigest(), raw.decode("utf-8")))
    (pa, ma, ta), (pb, mb, tb) = texts
    a, b = verdicts(ta, pa), verdicts(tb, pb)
    words, alone, detail = compare(a, b)
    print("Protocol v2 draft 6.6, the verdict words two reports differ in (analysis/v2_report_diff.py; section 7)")
    print(f"  the judged report:    {pa}, md5 {ma}, {len(a)} verdicts; {ta.splitlines()[0][:160]}")
    print(f"  the corrected report: {pb}, md5 {mb}, {len(b)} verdicts; {tb.splitlines()[0][:160]}")
    print(f"\nverdict words that differ: {len(words)} (the judged report's word, then the corrected report's)")
    for k in words:
        print(f"  {' | '.join(x for x in k if x)}: {a[k][0]} -> {b[k][0]}")
    print(f"\nverdicts in one report only: {len(alone)}")
    for k in alone:
        print(f"  {' | '.join(x for x in k if x)}: " + (f"judged {a[k][0]}, not in the corrected" if k in a else
                                                        f"not in the judged, corrected {b[k][0]}"))
    print(f"\nthe same word, its detail differing: {len(detail)}")
    for k in detail:
        print(f"  {' | '.join(x for x in k if x)}: {a[k][0]} {a[k][1]} -> {b[k][0]} {b[k][1]}".rstrip())
    return words, alone, detail


if __name__ == "__main__":
    main()
