"""Numbers draft 6.5 cites for two of its changes (the check of draft 6.4, reviews/round6/check-d6.4.md, 4.3 and
4.11), computed from committed outputs and exact formulas. It reads no file under data/ and runs no model. Run from
the notes folder:

    python3 -I -B analysis/d65_numbers.py > analysis/d65_numbers.txt

  1. The minimum count of pairs for the test's noise (9.3; NOISE_MIN_PAIRS in v2_analysis.py). A model's whole-number
     SD over both S7 arms in the deciding cell is a sample SD over n pairs. Where the errors are Gaussian with SD
     sigma, (n - 1) s^2 / sigma^2 is chi-square with n - 1 degrees of freedom, so the chance that one model at a true
     1 nat reads s or more is exact. The line printed for each n gives the SD's standard error over sigma,
     1 / sqrt(2 (n - 1)), and the chance of reading 1.14 nats or more, the smallest noise at which a seed of the
     plausibility-only engine reaches S7's line less h at 1 nat (d63_numbers.txt, part 5c, seed s1), where the rule
     starts to raise S7's line. The counts are the dry run's smallest (about 14 pairs, the check of 6.4, 4.3) and
     50, 100 and 200.
  2. The cap's chance near 2 nats (9.3; section 19). From the rerun block of analysis/v2_simtest_n2.0.txt (draft
     6.4's test at 2 nats): the eight seeds' S7 points, h from the first four, the first rise's line, and the point a
     new seed must reach (that line less h) for the second rise to pass the cap. Taking a new seed's point as
     Gaussian with the mean and SD of (a) the first four points and (b) all eight, the chance per seed and the chance
     that one of four new seeds reaches it.
"""
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))


def gamma_q(a, x):
    """The regularized upper incomplete gamma function Q(a, x), by the series below a + 1 and the continued fraction
    above (Numerical Recipes, 6.2)."""
    if x <= 0:
        return 1.0
    ln = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1:
        s = term = 1.0 / a
        ap = a
        for _ in range(10000):
            ap += 1
            term *= x / ap
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return 1.0 - s * math.exp(ln)
    b, c, d = x + 1 - a, 1e300, 1.0 / (x + 1 - a)
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return math.exp(ln) * h


def chance_sd_at_least(s, n, sigma=1.0):
    """P(sample SD over n values >= s), Gaussian values with SD sigma: P(chi-square(n - 1) >= (n - 1) s^2 / sigma^2)."""
    k = n - 1
    return gamma_q(k / 2, k * (s / sigma) ** 2 / 2)


def phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))


def sd(xs):
    mu = sum(xs) / len(xs)
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (len(xs) - 1)), mu


def next_line(top, h, step=0.05):
    """As v2_simtest.py's: the largest point plus h, rounded up to the next 0.05, strictly above it."""
    return (math.floor(round((top + h) / step, 9)) + 1) * step


def main():
    print("1. The minimum count of pairs for the test's noise (9.3): one model at a true 1 nat, its whole-number SD "
          "over n pairs")
    for n in (14, 50, 100, 200):
        print(f"  n {n:3d}: standard error {1 / math.sqrt(2 * (n - 1)):.3f} of the SD; chance of reading 1.14 nats or "
              f"more {chance_sd_at_least(1.14, n):.3f}; 1.10 or more {chance_sd_at_least(1.10, n):.3f}")
    print()
    path = os.path.join(HERE, "v2_simtest_n2.0.txt")
    seed = re.compile(r"seed '(\w+)': S7 ([+-]\d\.\d+) .*?S7's n (\d+), lower half-width (\d\.\d+)")
    rows = [m.groups() for m in map(seed.search, open(path, encoding="utf-8")) if m]
    pts = [(s, float(p), int(n), float(hw)) for s, p, n, hw in rows]
    first, new = pts[:4], pts[4:]
    h = max(hw * math.sqrt(n / 8000) for _, _, n, hw in first)
    line1 = next_line(max(p for _, p, _, _ in first), h)
    need = line1 - h
    print(f"2. The cap's chance near 2 nats (analysis/v2_simtest_n2.0.txt, its rerun block; {len(pts)} seeds)")
    print("  points: " + ", ".join(f"{s} {p:+.3f} (n {n})" for s, p, n, _ in pts))
    print(f"  h from the first four seeds {h:.4f}; the first rise's line {line1:.2f}; a new seed reaching "
          f"{line1:.2f} less h, {need:.4f}, raises the line once more, above the cap 0.20")
    for name, xs in (("the first four points", [p for _, p, _, _ in first]),
                     ("all eight points", [p for _, p, _, _ in pts])):
        s, mu = sd(xs)
        per = 1 - phi((need - mu) / s)
        print(f"  from {name}: mean {mu:+.4f}, SD {s:.4f}: per new seed {per:.3f}; one of four new seeds "
              f"{1 - (1 - per) ** 4:.2f}")
    print(f"  (the new seeds' own points: {', '.join(f'{p:+.3f}' for _, p, _, _ in new)}; "
          f"{sum(p >= need for _, p, _, _ in new)} of {len(new)} reach {need:.4f})")


if __name__ == "__main__":
    main()
