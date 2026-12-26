"""The symbol test's hand audit (after round 20; the author's OK of 2026-12-17). Written, with its rule, before any reply was drawn.

Rule (fixed here before the draw, as protocol v2's section 7): in each audited cell, 100 replies the locked read-out reads and 100 it
leaves unread are drawn by a seeded generator from all of the cell's rows (nothing shown, and every presentation and condition), and
shown with neither the puzzle nor its answer. The first reader reads all 200; the second reads the first 25 drawn of each hundred.
A reply is misread if the letters read are not those a reader would take as its answer; wrongly unread if it is seven letters and
nothing else, in any spelling of them (spaced or not, full-width, upper case), and the read-out left it unread. If either rate is over
2% in a cell, a corrected read-out is run beside the locked one and its verdicts are printed next to the judged ones. The verdicts
the paper reports stay the locked read-out's; a change of verdict under the correction is said in the body. Cells: Qwen3-1.7B near
and Granite near, the two with the most unread replies (sym_read.txt: 621 and 442 of 2,000 with nothing shown).

    python3 -I analysis/sym_audit.py draw OUTDIR            (writes MODEL_audit.tsv and MODEL_audit_key.jsonl for q1 and granite)
    python3 -I analysis/sym_audit.py page OUT.html first|second OUTDIR/*_audit.tsv
    python3 -I analysis/sym_audit.py rates OUTDIR MARKS.tsv
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v2_audit_page as P  # noqa: E402

DATA = os.path.join(HERE, "..", "data", "symtest")
CELLS, PER, SECOND, LINE, SEED = (("q1", "near"), ("granite", "near")), 100, 25, 0.02, 302


def esc(t):
    return (t or "").replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")


def draw(outdir):
    os.makedirs(outdir, exist_ok=True)
    for model, task in CELLS:
        rows = []
        with open(os.path.join(DATA, f"{model}.jsonl"), encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("task") != task or r.get("cond") in (None, "sure"):
                    continue
                rows.append(((r["id"], r["fmt"] or "", r["cond"]), r.get("reply") or "", r["got"], r["answer"], r["key"]))
        rows.sort(key=lambda t: t[0])
        rng = random.Random(f"{SEED}/symaudit/{model}")
        picks = []
        for name, pool in (("read", [t for t in rows if t[2] is not None]), ("unread", [t for t in rows if t[2] is None])):
            got = rng.sample(pool, min(PER, len(pool)))
            picks += [(name, j < SECOND, t) for j, t in enumerate(got)]
        rng.shuffle(picks)
        with open(os.path.join(outdir, f"{model}_audit.tsv"), "w", encoding="utf-8") as f, \
                open(os.path.join(outdir, f"{model}_audit_key.jsonl"), "w", encoding="utf-8") as k:
            f.write("number\treply\treading\tsecond\n")
            for i, (name, second, (key, text, x, ans, shown)) in enumerate(picks, 1):
                f.write(f"{i}\t{esc(text)}\t{' '.join(x) if x is not None else 'unread'}\t{'second' if second else ''}\n")
                k.write(json.dumps({"number": i, "hundred": name, "id": key[0], "fmt": key[1], "cond": key[2], "answer": ans, "shown": shown}) + "\n")
        print(f"{model} {task}: {len(rows)} rows, {sum(t[2] is not None for t in rows)} read; drawn {sum(p[0] == 'read' for p in picks)} read and "
              f"{sum(p[0] == 'unread' for p in picks)} unread, the second reader on {sum(p[1] for p in picks)}")


def page(out, role, sheets):
    text = P.PAGE
    old = text[text.index("<p>Each row"):text.index("</details>")]
    new = ("<p>Each row shows a model's whole reply to a letter puzzle whose answer is seven lower-case letters, and the letters our program read from it. "
           "Most rows should be fine.</p>\n<ul><li><b>Letters were read:</b> are they what the reply gives as its answer, in order? If not, press "
           "<b>Misread</b>. A reply whose answer is not letters (digits, say) is still fine if it was read as written: it simply counts as wrong.</li>\n<li><b>\"unread\":</b> the program took nothing. Press <b>Should have been read</b> only if the reply is seven letters and nothing else, "
           "written in any way (spaced or not, with commas, full-width letters such as \uff51, or capitals).</li>\n<li><b>Inside working</b>: leave it; it is not used here.</li></ul>\n"
           "<p><code>\\n</code> is a line break. You can't see the puzzle or the right answer, on purpose. Flag what is wrong, then press <b>I read these</b> for the page. "
           "It saves as you go, and you can stop and come back in the same browser.</p>")
    text = text.replace(old, new).replace("v2audit-", "symaudit-").replace("audit-marks-", "sym-audit-marks-")
    saved, P.PAGE = P.PAGE, text
    try:
        P.main(["page", out, role, *sheets])
    finally:
        P.PAGE = saved


def rates(outdir, marks_path):
    marks = {}
    for line in open(marks_path, encoding="utf-8").read().split("\n")[1:]:
        if line:
            m, n, mark, *_ = line.split("\t")
            marks[m, int(n)] = mark
    for model, _ in CELLS:
        key = {r["number"]: r for r in map(json.loads, open(os.path.join(outdir, f"{model}_audit_key.jsonl"), encoding="utf-8"))}
        mine = {n: v for (m, n), v in marks.items() if m == model}
        if not set(mine) <= set(key):
            raise SystemExit(f"{model}: marks for numbers not in the sheet")
        print(f"{model}: {len(mine)} of {len(key)} marked")
        for name, wrong in (("read", "misread"), ("unread", "should-read")):
            ids = [i for i in key if key[i]["hundred"] == name and i in mine]
            k = sum(mine[i] == wrong for i in ids)
            if ids:
                print(f"  {name}: {k} of {len(ids)} {'misread' if name == 'read' else 'wrongly unread'}, {k / len(ids):.3f}: "
                      f"{'OVER' if k / len(ids) > LINE else 'at or under'} the {LINE:.0%} line")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["draw"] and len(a) == 2:
        draw(a[1])
    elif a[:1] == ["page"] and len(a) >= 4:
        page(a[1], a[2], a[3:])
    elif a[:1] == ["rates"] and len(a) == 3:
        rates(a[1], a[2])
    else:
        raise SystemExit(__doc__)
