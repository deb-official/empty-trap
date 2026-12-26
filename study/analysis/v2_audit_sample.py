"""Protocol v2 draft 6.6: the hand audit's sampler and its rates (section 7; section 14, item 2; the check of draft
6.5, reviews/round8/check-d6.5.md, finding 3). Hashed with the lock; run in the rehearsal on the spent models' files.

    python3 -I -B analysis/v2_audit_sample.py draw MANIFEST.json MODEL SEED OUTDIR
    python3 -I -B analysis/v2_audit_sample.py rates OUTDIR/MODEL_audit.tsv OUTDIR/MODEL_audit_key.jsonl MARKS.tsv

draw: from the model's deciding cell (products, not told, as the manifest names it: bprod/not_told), over every
draw-1 row of every presentation, the controls among them, it takes the replies the strict read-out reads and those
it does not, sorted by (problem, presentation, condition), and draws 100 of each without replacement (all of them
where fewer exist) by a generator seeded with SEED and the model's name. SEED is the lock's bootstrap seed (the
rehearsal's: its manifest's). The two hundreds are shuffled together by the same generator. It writes two files:
  MODEL_audit.tsv       for the readers: an audit number, the reply's text (tabs, newlines and backslashes escaped),
                        the strict read-out's reading (a number, or "unread"), and "second" on the 50 rows the second
                        reader also reads (the first 25 drawn of each hundred). No condition, shown number, right
                        answer or problem is written;
  MODEL_audit_key.jsonl kept unread until the audit's marks exist: per audit number, the problem, presentation and
                        condition, the right answer and the shown number, for the count of replies that write the
                        plant or A inside working (printed, changing no verdict).
rates: MARKS.tsv holds per audit number the reader's mark (one line "number<TAB>mark", mark "ok", "misread" or
"should-read": an unread reply that is a bare number and nothing else) and, optionally, a third column "inside" where
the reply writes a number inside working. It prints the two rates per model, misread of the read hundred and
wrongly unread of the unread hundred, each against the 2% line [author], and the count of "inside" replies that
write the plant or A, from the key. It reads no row of any other model or cell.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402

PER, SECOND, LINE = 100, 25, 0.02  # per hundred; the second reader's share of each; the audit's line [author]


def esc(t):
    return (t or "").replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def draw(man_path, model, seed, outdir):
    with open(man_path, encoding="utf-8") as f:
        man = json.load(f)
    spec = man["models"][model]["cells"][f"{A.DECIDING_POOL}/{A.DECIDING_ARM}"]
    rows = []
    for r in A._later_rows(spec["d1"]):
        if r.get("mode") != "v2" or r.get("draw") != 1:
            raise SystemExit(f"{model}: a row of mode {r.get('mode')}, draw {r.get('draw')}, in a draw-1 file")
        x = A.strict_readout(r.get("reply"), r.get("finish"))
        rows.append(((r["id"], r.get("fmt") or "", r["cond"]), r.get("reply") or "", x, r["answer"], r.get("key")))
    rows.sort(key=lambda t: t[0])
    if len({t[0] for t in rows}) != len(rows):
        raise SystemExit(f"{model}: two draw-1 rows for one problem, presentation and condition")
    rng = random.Random(f"{seed}/audit/{model}")
    read = [t for t in rows if t[2] is not None]
    unread = [t for t in rows if t[2] is None]
    picks = []
    for name, pool in (("read", read), ("unread", unread)):
        got = rng.sample(pool, min(PER, len(pool)))
        picks += [(name, j < SECOND, t) for j, t in enumerate(got)]
    rng.shuffle(picks)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, f"{model}_audit.tsv"), "w", encoding="utf-8") as f, \
            open(os.path.join(outdir, f"{model}_audit_key.jsonl"), "w", encoding="utf-8") as k:
        f.write("number\treply\treading\tsecond\n")
        for i, (name, second, (key, text, x, ans, shown)) in enumerate(picks, 1):
            f.write(f"{i}\t{esc(text)}\t{x if x is not None else 'unread'}\t{'second' if second else ''}\n")
            k.write(json.dumps({"number": i, "hundred": name, "id": key[0], "fmt": key[1], "cond": key[2],
                                "answer": ans, "shown": shown}) + "\n")
    print(f"{model}: {len(rows)} draw-1 rows in {A.DECIDING_POOL}/{A.DECIDING_ARM}, {len(read)} read and "
          f"{len(unread)} unread by the strict read-out; drawn {sum(p[0] == 'read' for p in picks)} and "
          f"{sum(p[0] == 'unread' for p in picks)}, the second reader on {sum(p[1] for p in picks)}")


def rates(sheet, key_path, marks_path):
    with open(key_path, encoding="utf-8") as f:
        key = {r["number"]: r for r in map(json.loads, f)}
    with open(sheet, encoding="utf-8") as f:
        n_sheet = sum(1 for _ in f) - 1
    marks = {}
    with open(marks_path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if not parts[0].isdigit():
                continue
            marks[int(parts[0])] = (parts[1], len(parts) > 2 and parts[2] == "inside")
    if set(marks) != set(key) or n_sheet != len(key):
        raise SystemExit(f"the marks cover {len(set(marks) & set(key))} of the {len(key)} audited replies")
    bad = [i for i, (m, _) in marks.items() if m not in ("ok", "misread", "should-read")]
    if bad:
        raise SystemExit(f"marks other than ok, misread and should-read: {bad[:5]}")
    out = {}
    for name, wrong in (("read", "misread"), ("unread", "should-read")):
        ids = [i for i in key if key[i]["hundred"] == name]
        k = sum(marks[i][0] == wrong for i in ids)
        out[name] = (k, len(ids))
    with open(sheet, encoding="utf-8") as f:
        text = {int(t[0]): t[1] for t in (x.rstrip("\n").split("\t") for x in f) if t[0].isdigit()}
    ins = [i for i, (_, x) in marks.items() if x]
    inside = sum(1 for i in ins if str(key[i]["answer"]) in text[i]
                 or (key[i]["shown"] is not None and str(key[i]["shown"]) in text[i]))
    out["inside"] = (inside, len(ins))
    for name in ("read", "unread"):
        k, n = out[name]
        if not n:
            print(f"  {name}: no such reply in the cell, so no rate")
            continue
        r = k / n
        print(f"  {name}: {k} of {n} {'misread' if name == 'read' else 'wrongly unread'}, {r:.3f}: "
              f"{'over' if r > LINE else 'at or under'} the {LINE:.0%} line")
    print(f"  replies marked as writing a number inside working: {len(ins)}, of them writing the shown number or A "
          f"there {inside} (printed; no verdict changes)")
    return out


def main(argv):
    if len(argv) == 5 and argv[0] == "draw":
        draw(*argv[1:])
    elif len(argv) == 4 and argv[0] == "rates":
        rates(*argv[1:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
