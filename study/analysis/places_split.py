"""The place recount, split (review round 13): by how the tokenizer writes digits, by model, and by answer length; and an interval
that redraws models, then cells. Definitions and data: release_places.py (imported). Exploratory.

Digits per token as measured on tokenizer files (analysis/tok_digits.txt) for Qwen3, Falcon3, Llama-3.1 and SmolLM3; the other
models' grouping is printed as 'not measured'.

Usage (from local/icml2027): python3 -I analysis/places_split.py > analysis/places_split.txt
"""
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_places as R  # noqa: E402

TOK = {"Qwen3": "one digit", "Falcon3": "one digit", "Llama-3": "up to three", "SmolLM3": "up to three"}


def main():
    print(__doc__.split("\n\nUsage")[0])
    C = []
    for m in R.stock_models():
        for m, t, r in R.cells(m):
            if t in R.PRODUCTS and R.gain(r) >= R.USED:
                ks = R.key_solved(r)
                n = len(R.places(r))
                C.append((m, t, n, len(ks), [R.hits(r, f"digit_{j}", ks) for j in range(1, n + 1)]))
    tok = lambda m: next((v for k, v in TOK.items() if m.startswith(k)), "not measured")  # noqa: E731

    def show(name, cs):
        N = sum(c[3] for c in cs)
        if not N:
            return
        line = f"  {name:34s} {len(cs):>2} cells {N:>6} problems "
        for j in range(8):
            x = [c for c in cs if c[2] > j]
            d = sum(c[3] for c in x)
            line += f" {sum(c[4][j] for c in x) / d:.3f}" if d else "   -  "
        print(line + f" | second-to-last {sum(c[4][c[2] - 2] for c in cs) / N:.3f}")
    print("\nReturn by place from the left (1 to 8), pooled")
    for k in ("one digit", "up to three", "not measured"):
        show(k, [c for c in C if tok(c[0]) == k])
    print()
    for m in dict.fromkeys(c[0] for c in C):
        show(f"{m} ({tok(m)})", [c for c in C if c[0] == m])
    print()
    for n in (5, 6, 7, 8):
        show(f"{n}-digit answers", [c for c in C if c[2] == n])
    for k in ("one digit", "up to three"):
        for n in (5, 6, 7, 8):
            show(f"{k}, {n}-digit answers", [c for c in C if c[2] == n and tok(c[0]) == k])
    by = defaultdict(list)
    for c in C:
        by[c[0]].append(c)
    rng, ms = random.Random(0), sorted(by)
    for name, f in (("second-to-last", lambda c: c[4][c[2] - 2] / c[3]), ("first", lambda c: c[4][0] / c[3]),
                    ("fourth less third", lambda c: (c[4][3] - c[4][2]) / c[3])):
        bs = sorted(median(f(c) for m in rng.choices(ms, k=len(ms)) for c in rng.choices(by[m], k=len(by[m]))) for _ in range(5000))
        print(f"\n{name}: median cell {median(f(c) for c in C):.3f}, redrawing models then cells {bs[125]:.3f} to {bs[4874]:.3f}; "
              f"model medians " + ", ".join(f"{median(f(c) for c in by[m]):.2f}" for m in ms) + f"; lowest cell {min(f(c) for c in C):.3f}")


if __name__ == "__main__":
    main()
