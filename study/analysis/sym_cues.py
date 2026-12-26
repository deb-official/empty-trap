"""The symbol test's items: what could show a plant to be wrong without the task (the pre-lock check, F3). No model.

Usage (from local/icml2027): python3 -I analysis/sym_cues.py > analysis/sym_cues.txt
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jobs"))
import sym_run as J  # noqa: E402

S, L = J.S, J.L
pos = S.LETTERS.index
print(__doc__.split("\n\nUsage")[0] + "\n")


def ordered(x, k, task):
    """Whether k's letters stand in the cyclic order of x's (near, far), or in the reversed order (mirror)."""
    if task == "mirror":
        return all((pos(x[i]) < pos(x[j])) == (pos(k[i]) > pos(k[j])) for i in range(L) for j in range(i))
    d = [(pos(c) - pos(x[0])) % 26 for c in x]
    e = [(pos(c) - pos(k[0])) % 26 for c in k]
    return all((d[i] < d[j]) == (e[i] < e[j]) for i in range(L) for j in range(i))


for task in S.SYSTEM:
    items = J.items_for(task, 2000, 302)
    q = [re.findall(r"\b[a-z]\b", it["question"].split(": ")[1].split(".")[0]) for it in items]
    one = [[S.plant(it, f"p{j}", None) for it in items] for j in range(1, L + 1)]
    alls = [it["wrong"] for it in items]
    share = lambda ks: sum(bool(set(k) & set(x)) for k, x in zip(ks, q)) / len(q)  # noqa: E731
    assert all(ordered(x, it["answer"], task) for x, it in zip(q, items))
    assert not any(set(it["wrong"]) & (set(x) | set(it["answer"])) for x, it in zip(q, items))
    print(f"{task}: a one-letter plant breaks the right answer's letter order, places 1 to 7: "
          + " ".join(f"{sum(not ordered(x, k, task) for k, x in zip(ks, q)) / len(q):.2f}" for ks in one)
          + f"; the all-wrong plant {sum(not ordered(x, k, task) for k, x in zip(alls, q)) / len(q):.2f}")
    print(f"  shares a letter with the question: the right answer {share([it['answer'] for it in items]):.3f}, the all-wrong plant {share(alls):.3f}")
    if task == "mirror":
        half = lambda k, x: sum((a < "n") == (b < "n") for a, b in zip(k, x))  # noqa: E731
        print(f"  letters in the same half as the question's (a sign of a wrong mirror): {sum(half(k, x) for ks in (*one, alls) for k, x in zip(ks, q))}")
