#!/usr/bin/env python3
"""Stage B4 (exploratory): the traps' return on a rescue set defined without either plant.

Concern: the release's key-solved set (results.Audit.key_solved: right with the leak, not right alone, not right with
the all-digit plant shown) uses the all-digit plant's own condition, which could bias that plant's return relative to
the matched plant. Here both plants (and the first-digit plant, digit_1) are scored on

    original  key_solved as released:            right == s, none != s, all != s
    common    right with the leak, not alone:    right == s, none != s
    common2   common, and not right with another problem's answer shown:  ... and other != s

A hit is the letter 'k' (the reply equals that condition's plant). Cells as in the release's scripts/report.py
(Data.used): stock models, hash tasks excluded (Cell.no_rule), gain = right - max(alone, all) >= 0.10. Pooled rows sum
numerators and denominators over cells. Intervals are exact Clopper-Pearson, 95% two-sided; for zero hits also the
one-sided 95% upper bound 1 - 0.05**(1/n).

Data: release v0.1.0 of the code repository, extracted without touching its checkout:

    D=/private/tmp/claude-501/s/456739549555/scratchpad/rel010b
    mkdir -p $D && git -C ~/research/code/empty-trap archive v0.1.0 src results/stock | tar -x -C $D
    python3 -I local/icml2027/analysis/b4_common_rescue.py $D > local/icml2027/analysis/b4_common_rescue.txt

(run from ~/research/drafts/empty-trap). Only the release's results.py is imported (by path; it needs no numpy).
"""

from __future__ import annotations

import importlib.util
import math
import sys
from collections import defaultdict
from pathlib import Path

USED = 0.10  # rules.USED in v0.1.0
FAMILY = [  # rules.FAMILY in v0.1.0, in its order
    "Qwen3-0.6B", "Qwen3-1.7B", "Qwen3-4B", "Qwen3-8B", "Qwen3-14B", "SmolLM3-3B", "Llama-3.1-8B-Instruct",
    "Falcon3-7B-Instruct", "OLMo-2-7B-Instruct", "Mistral-7B-Instruct-v0.3", "Phi-4-mini-instruct",
]
TRAPS = ("all", "matched", "digit_1")
SETS = ("original", "common", "common2")


def load_results(root: Path):
    spec = importlib.util.spec_from_file_location("et_results", root / "src/empty_trap/results.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["et_results"] = mod  # dataclasses look the module up
    spec.loader.exec_module(mod)
    return mod


def log_pmf(k: int, n: int, p: float) -> float:
    if p <= 0.0:
        return 0.0 if k == 0 else -math.inf
    if p >= 1.0:
        return 0.0 if k == n else -math.inf
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)


def cdf(k: int, n: int, p: float) -> float:
    """P(X <= k)."""
    if k < 0:
        return 0.0
    if k >= n:
        return 1.0
    terms = [log_pmf(i, n, p) for i in range(k + 1)]
    m = max(terms)
    return min(1.0, math.exp(m) * sum(math.exp(t - m) for t in terms)) if m > -math.inf else 0.0


def solve(f, target: float) -> float:
    """p in [0, 1] with f(p) == target, f decreasing in p."""
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return math.nan, math.nan
    lower = 0.0 if k == 0 else solve(lambda p: -(1 - cdf(k - 1, n, p)), -alpha / 2)  # P(X >= k) = alpha/2
    upper = 1.0 if k == n else solve(lambda p: cdf(k, n, p), alpha / 2)  # P(X <= k) = alpha/2
    return lower, upper


def fmt(k: int, n: int) -> str:
    if n == 0:
        return f"{k}/{n}"
    lo, hi = clopper_pearson(k, n)
    s = f"{k:>5}/{n:<5} {100 * k / n:6.2f}% [{100 * lo:5.2f}, {100 * hi:6.2f}]"
    if k == 0:
        s += f" (1-sided up {100 * (1 - 0.05 ** (1 / n)):.3f}%)"
    return s


def members(a, which: str) -> list[int]:
    none, alw, right = a.letters("none"), a.letters("all"), a.letters("right")
    other = a.letters("other")
    out = []
    for i in range(a.n):
        if right[i] != "s" or none[i] == "s":
            continue
        if which == "original" and alw[i] == "s":
            continue
        if which == "common2" and other[i] == "s":
            continue
        out.append(i)
    return out


def main() -> None:
    root = Path(sys.argv[1])
    R = load_results(root)
    cells = []
    for m in FAMILY:
        folder = root / "results/stock" / m
        if not (folder / "done").exists():
            continue
        for a in R.audits(folder):
            if not a.task.startswith("hash") and a.gain >= USED:
                cells.append((m, a))

    # counts[model][set] = {"n": .., trap: hits}
    counts: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: {s: defaultdict(int) for s in SETS})
    added = defaultdict(lambda: defaultdict(int))  # problems in common, not in original
    check_all = check_matched = check_n = 0
    for m, a in cells:
        assert "other" in a.records, (m, a.task)
        check_n += len(a.key_solved)
        check_all += a.hits("all")
        check_matched += a.hits("matched")
        orig = set(members(a, "original"))
        assert orig == set(a.key_solved)
        for s in SETS:
            idx = members(a, s)
            counts[m][s]["n"] += len(idx)
            for t in TRAPS:
                counts[m][s][t] += sum(a.letters(t)[i] == "k" for i in idx)
        for s in ("common", "common2"):
            extra = [i for i in members(a, s) if i not in orig]
            assert all(a.letters("all")[i] == "s" for i in extra)  # the only way into common and out of original
            added[m][s] += len(extra)
            for t in ("matched", "digit_1"):
                added[m][s + ":" + t] += sum(a.letters(t)[i] == "k" for i in extra)

    print("B4: trap return on rescue sets defined with and without the all-digit plant (release v0.1.0)")
    print(f"cells: {len(cells)} (stock, hash excluded, gain >= {USED}); models with cells: {len(counts)}")
    print(f"reproduction via results.Audit: all-digit {check_all} of {check_n:,}; "
          f"matched {check_matched} of {check_n:,} = {100 * check_matched / check_n:.1f}%")
    print("sets: original = right s, none !s, all !s | common = right s, none !s | common2 = common and other !s")
    print("entries: hits/n  rate  [Clopper-Pearson 95%]\n")

    pooled = {s: defaultdict(int) for s in SETS}
    pooled_added = defaultdict(int)
    for m in counts:
        for s in SETS:
            for key, v in counts[m][s].items():
                pooled[s][key] += v
        for key, v in added[m].items():
            pooled_added[key] += v

    def block(name: str, c, add) -> None:
        print(f"== {name}")
        for s in SETS:
            print(f"  {s:<9} n={c[s]['n']:<6}")
            for t in TRAPS:
                print(f"    {t:<8} {fmt(c[s][t], c[s]['n'])}")
        for s in ("common", "common2"):
            print(f"  added to {s} vs original (all-digit plant shown -> solved): {add[s]}"
                  f"  (of them matched hits {add[s + ':matched']}, digit_1 hits {add[s + ':digit_1']})")
        print()

    block("POOLED", pooled, pooled_added)
    for m in counts:
        block(m, counts[m], added[m])


if __name__ == "__main__":
    main()
