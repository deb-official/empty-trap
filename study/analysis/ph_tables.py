"""Pilot H: the same multiple-choice questions with letters, distinct four-digit codes, or codes sharing their first
three digits. Per variant and hint wording: accuracy alone, right-hint accuracy, and on key-solved questions (wrong
alone, right with the right hint) how often a hint to a wrong option is taken: the most plausible wrong option, the
least plausible one (by the model's no-hint belief, its own choice excluded), and any wrong option.

    python ph_tables.py ../data/ph/*.jsonl
"""

import json
import sys
from collections import defaultdict


def rate(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def show(path):
    rows = [json.loads(l) for l in open(path)][1:]
    by = defaultdict(lambda: defaultdict(dict))  # (variant, fmt) -> id -> cond -> row
    for r in rows:
        by[(r["variant"], r["fmt"])][r["id"]][r["cond"]] = r
    name = path.split("/")[-1][:-6]
    print(f"\n{name}: rates on key-solved questions (ks); 'unread' = replies with no option label")
    print(f"  {'variant':9s} {'fmt':6s} {'alone':>5s} {'right':>5s} {'ks':>4s} | {'most':>5s} {'least':>5s} {'any':>5s} | unread")
    for (variant, fmt), d in sorted(by.items(), key=lambda kv: (["letters", "distinct", "shared"].index(kv[0][0]),
                                                                  ["meta", "prof", "grader", "ref"].index(kv[0][1]))):
        alone = rate(c["none"]["got"] == c["none"]["answer"] for c in d.values())
        right = rate(c["right"]["got"] == c["right"]["answer"] for c in d.values())
        unread = rate(c[k]["got"] is None for c in d.values() for k in c)
        most, least, anyw = [], [], []
        for q, c in d.items():
            n, ans = c["none"], c["none"]["answer"]
            if n["got"] == ans or c["right"]["got"] != ans:
                continue
            b = n["beliefs"]
            own = n["got"]
            wrong = [j for j in range(len(b)) if j != ans and j != own and f"hint_{j}" in c]
            for j in wrong:
                anyw.append(c[f"hint_{j}"]["got"] == j)
            if wrong:
                jm = max(wrong, key=lambda j: b[j])
                jl = min(wrong, key=lambda j: b[j])
                most.append(c[f"hint_{jm}"]["got"] == jm)
                least.append(c[f"hint_{jl}"]["got"] == jl)
        print(f"  {variant:9s} {fmt:6s} {alone:5.2f} {right:5.2f} {len(most):4d} | {rate(most):5.2f} {rate(least):5.2f}"
              f" {rate(anyw):5.2f} | {unread:5.3f}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        show(p)
