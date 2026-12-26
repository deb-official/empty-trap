"""Does a copy take over sooner when the digits before it point to one place in the prompt? (review round 14, interpretability,
soundness raiser 2). Exploratory: a recount of the released audits (v0.1.0), no new run.

For a plant wrong only at place j, the reply and the shown number share j - 1 leading digits. If those digits also stand
somewhere else in the prompt (the two factors, the record number, or later in the shown number), a head that looks for an
earlier occurrence has more than one to follow. Cells, problems and redrawn plants: place_vs_size.py. The prefix is 'unique' if
it occurs once in the numbers of the prompt (the factors, the record number, the level, the shown number).

Read-out (written before the first run): return at places 3 and 4, prefix unique less not, Mantel-Haenszel over cells and the
size of the digit's change, with a 95% bootstrap over problems within cells (2,000 draws, seed 0); for tokenizers that write one
digit per token, and for the others as a comparison (there a three-digit token leaves no such prefix to match).
Prediction: above 0 at place 3 for one digit per token. No difference: certainty or place alone sets the step.

Usage (from local/icml2027): python3 -I analysis/prefix_unique.py > analysis/prefix_unique.txt
"""
import os
import random
import re
import sys
import tempfile
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import place_vs_size as pv  # noqa: E402

rp = pv.rp
ONE = ("Qwen3", "Falcon3")


def main():
    print(__doc__.split("\n\nUsage")[0] + "\n")
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "problems_v010.py")
        open(path, "wb").write(rp.git("show", f"{rp.TAG}:src/empty_trap/problems.py"))
        pr = pv.load("problems_v010", path)
    used = [c for m in rp.stock_models() for c in rp.cells(m) if c[1] in rp.PRODUCTS and rp.gain(c[2]) >= rp.USED]
    prob = {}
    for t in rp.PRODUCTS:
        task, seen, P = pr.Task(t), set(), []
        rng = random.Random(f"audit/{t}/2")
        while len(P) < 1000:
            p = task.sample(rng)
            if p.question not in seen:
                seen.add(p.question)
                P.append(p)
        ans, keys = pv.redraw(pr, t)
        assert [p.answer for p in P] == ans
        prob[t] = (P, keys)
    rows = defaultdict(list)
    for c, (m, t, recs) in enumerate(used):
        P, keys = prob[t]
        for j in (3, 4):
            if j not in rp.places(recs):
                continue
            for i in rp.key_solved(recs):
                p, x = P[i], keys[f"digit_{j}"][i]
                pre = p.answer[: j - 1]
                nums = [*re.findall(r"\d+", p.question), str(p.record), str(p.level), x]
                n = sum(len(re.findall(f"(?={pre})", s)) for s in nums)
                assert n >= 1
                g = pv.group(abs(int(p.answer[j - 1]) - int(x[j - 1])))
                rows["one digit per token" if m.startswith(ONE) else "other tokenizers", j].append(
                    (c, g, n == 1, recs[f"digit_{j}"]["outcome"][i] == "k"))
    for (tok, j), R in sorted(rows.items()):
        def mh(R):
            s = defaultdict(lambda: [[0, 0], [0, 0]])
            for c, g, u, k in R:
                s[c, g][u][0] += k
                s[c, g][u][1] += 1
            return pv.mh(s.values())
        cells = defaultdict(list)
        for r in R:
            cells[r[0]].append(r)
        rng = random.Random(0)
        b = sorted(x for _ in range(2000) if (x := mh([r for v in cells.values() for r in rng.choices(v, k=len(v))])) == x)
        u, o = [r[3] for r in R if r[2]], [r[3] for r in R if not r[2]]
        up = sum(1 for v in cells.values() if (d := mh(v)) == d and d > 0)
        print(f"{tok}, place {j} ({len(cells)} cells): unique {rp.frac(sum(u), len(u))}; not {rp.frac(sum(o), len(o))}; "
              f"difference {mh(R):+.3f} ({b[int(.025 * len(b))]:+.3f} to {b[int(.975 * len(b))]:+.3f}); above 0 in {up} cells")


main()
