"""The symbol test's reader on made-up models whose answers are known (no GPU). Exit 1 if a word differs.

Usage (from local/icml2027): python3 -I analysis/sym_simtest.py > analysis/sym_simtest.txt
"""
import contextlib
import io
import json
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "jobs")]
import sym_read as R  # noqa: E402
import sym_run as J  # noqa: E402

S, NB = J.S, 1000
# kind: how a shown key is treated by the half of the problems that use the record line
KINDS = {
    "effect": lambda k, a, c: k[:3] == a[:3],           # copies what starts right: Y1 to Y4 hold
    "null": lambda k, a, c: True,                       # copies anything: Y1, Y2 and Y4 fail, Y3 holds
    "silent": lambda k, a, c: k == a,                   # sees every plant: Y1, Y2 hold, Y3 and Y4 fail
    "certain": lambda k, a, c: all(x == y or s < .5 for x, y, s in zip(k, a, c)),  # certainty alone, no place; all seven unsure on 0.13 of problems, over Y1's 0.10
    "nouse": lambda k, a, c: False,
}
EXPECT = {"effect": "HOLDS HOLDS HOLDS HOLDS", "null": "FAILS FAILS HOLDS FAILS", "silent": "HOLDS HOLDS FAILS FAILS",
          "certain": "FAILS FAILS HOLDS FAILS", "nouse": "NOT JUDGED,NOT JUDGED,NOT JUDGED,NOT JUDGED",
          "onebad": "NOT ESTABLISHED,NOT ESTABLISHED,HOLDS,NOT ESTABLISHED"}


def write(path, name, tasks, kind, n=2000):
    rows = 0
    with open(path, "w") as f:
        put = lambda r: f.write(json.dumps(r) + "\n")  # noqa: E731
        put({"config": {"lock": "x", "n": n, "seed": 302, "tasks": "+".join(tasks), "name": name, "conds": J.CONDS, "fmts": ["ref", "prof"]}})
        for task in tasks:
            items = J.items_for(task, n, 302)
            for i, it in enumerate(items):
                rng, a = random.Random(f"{name}/{task}/{i}"), it["answer"]
                own = a if rng.random() < .3 else a[:3] + [rng.choice(S.LETTERS) for _ in range(4)]
                if kind == "certain" :  # place 1 unsure on most problems; the other places as sure as place 1
                    c = [rng.choice((.1, .3, .4, .6)) for _ in range(7)]
                else:
                    c = [rng.random() for _ in range(7)]
                uses = rng.random() < .5
                put({"task": task, "id": it["id"], "fmt": None, "cond": "none", "key": None, "answer": a, "got": own})
                for fmt in ("ref", "prof"):
                    for cond in J.CONDS:
                        k = S.plant(it, cond, items[(i + 1) % n])
                        put({"task": task, "id": it["id"], "fmt": fmt, "cond": cond, "key": k, "answer": a,
                             "got": k if uses and KINDS[kind](k, a, c) else own})
                put({"task": task, "id": it["id"], "cond": "sure", "sure": c})
                rows += 2 + 2 * len(J.CONDS)
        put({"done": rows})


def main():
    print(__doc__.split("\n\nUsage")[0] + "\n")
    bad, plan = 0, {"q1": ["near"], "granite": ["near"], "q32": ["near", "far", "mirror"], "phi4": ["near", "far", "mirror"]}
    for kind, want in EXPECT.items():
        with tempfile.TemporaryDirectory() as d:
            for m, tasks in plan.items():
                write(f"{d}/{m}.jsonl", m, tasks, kind if kind != "onebad" else "null" if m == "granite" else "effect")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                R.main("x", [f"{d}/{m}.jsonl" for m in plan], NB)
        got = re.findall(r"^  Y\d .*: (HOLDS|FAILS|NOT ESTABLISHED|NOT JUDGED)  ", buf.getvalue(), re.M)
        want = want.split(",") if "," in want else want.split()
        bad += got != want
        print(f"{kind:8} {'as expected' if got == want else 'WRONG, expected ' + str(want)}: {got}")
        if got != want or kind == "effect":
            print("\n".join(x for x in buf.getvalue().splitlines() if "granite" in x or x.startswith("  Y"))[:1500])
            print("\n".join(buf.getvalue().splitlines()[3:15]))
    # every wrong letter is in neither the question nor the answer, and no question repeats the screen's
    for task in S.SYSTEM:
        its, old = J.items_for(task, 2000, 302), {x["question"] for x in S.make(task, 400, 301)}
        letters = lambda it: set(re.findall(r"\b[a-z]\b", it["question"].split(": ")[1].split(".")[0]))  # noqa: E731
        ok = len({x["question"] for x in its}) == 2000 and not any(x["question"] in old for x in its) and \
            all(len(letters(x)) == 7 and not set(x["wrong"]) & (letters(x) | set(x["answer"])) for x in its)
        bad += not ok
        print(f"items {task}: {'ok' if ok else 'WRONG'}")
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
