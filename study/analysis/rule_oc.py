"""Exact error rates of protocol v2's rule for a claim (asked in review round 15). A model passes a line by the end of its 95% interval:
the percentile bootstrap, computed exactly (the resampled count is binomial), and Clopper-Pearson under 10 events. A claim then goes by
families (protocol v2, 9.4, step 4). One model per family, families independent; S1b, a difference of two shares in the protocol, is
treated as one share. No data are read. Checked against a second implementation: largest difference 2e-12.

Usage (from local/icml2027): python3 -I analysis/rule_oc.py > analysis/rule_oc.txt; the paper's table: analysis/rule_table.py
"""
import math
from functools import lru_cache


_LOG_0025 = math.log(0.025)
_LOG_0975 = math.log(0.975)


@lru_cache(maxsize=None)
def _log_factorials(n):
    values = [0.0] * (n + 1)
    for k in range(1, n + 1):
        values[k] = values[k - 1] + math.log(k)
    return values


def _log_add(a, b):
    if a < b:
        a, b = b, a
    if b == -math.inf:
        return a
    return a + math.log1p(math.exp(b - a))


def _log_binomial_pmf(k, n, p):
    logs = _log_factorials(n)
    return (
        logs[n]
        - logs[k]
        - logs[n - k]
        + k * math.log(p)
        + (n - k) * math.log1p(-p)
    )


def _log_binomial_sum(n, p, start, stop):
    if p == 0.0:
        return 0.0 if start == 0 else -math.inf
    if p == 1.0:
        return 0.0 if stop == n else -math.inf

    total = -math.inf
    for k in range(start, stop + 1):
        total = _log_add(total, _log_binomial_pmf(k, n, p))
    return total


def _log_binomial_cdf(k, n, p):
    return _log_binomial_sum(n, p, 0, k)


def _log_binomial_sf(k, n, p):
    return _log_binomial_sum(n, p, k + 1, n)


@lru_cache(maxsize=None)
def _clopper_pearson(n, x):
    if x == 0:
        lower = 0.0
    else:
        lo, hi = 0.0, x / n
        for _ in range(70):
            mid = (lo + hi) / 2.0
            if _log_binomial_sf(x - 1, n, mid) < _LOG_0025:
                lo = mid
            else:
                hi = mid
        lower = (lo + hi) / 2.0

    if x == n:
        upper = 1.0
    else:
        lo, hi = x / n, 1.0
        for _ in range(70):
            mid = (lo + hi) / 2.0
            if _log_binomial_cdf(x, n, mid) > _LOG_0025:
                lo = mid
            else:
                hi = mid
        upper = (lo + hi) / 2.0

    return lower, upper


@lru_cache(maxsize=None)
def _bootstrap_counts(n, x):
    if x == 0:
        return 0, 0
    if x == n:
        return n, n

    p = x / n
    total = -math.inf
    lower = None
    for k in range(n + 1):
        total = _log_add(total, _log_binomial_pmf(k, n, p))
        if lower is None and total >= _LOG_0025:
            lower = k
        if total >= _LOG_0975:
            return lower, k

    raise ArithmeticError("binomial CDF did not reach 0.975")


@lru_cache(maxsize=None)
def _interval(n, x):
    if x < 10:
        return _clopper_pearson(n, x)
    lower, upper = _bootstrap_counts(n, x)
    return lower / n, upper / n


def _check_probability(value, name):
    if not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} must be between 0 and 1")


def model_pass(n, p, side, line):
    if not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive integer")
    _check_probability(p, "p")
    _check_probability(line, "line")
    if side not in ("low", "high"):
        raise ValueError("side must be 'low' or 'high'")

    if p == 0.0:
        return float(_passes(n, 0, side, line))
    if p == 1.0:
        return float(_passes(n, n, side, line))

    weights = []
    for x in range(n + 1):
        if _passes(n, x, side, line):
            weights.append(math.exp(_log_binomial_pmf(x, n, p)))
    return min(1.0, math.fsum(weights))


def _passes(n, x, side, line):
    lower, upper = _interval(n, x)
    if side == "low":
        return upper <= line
    return lower >= line


def _claim_from_distribution(distribution):
    n = len(distribution) - 1
    holds = []
    fails = []
    opened = []
    for k, probability in enumerate(distribution):
        failures = n - k
        if k >= 2 and k > failures:
            holds.append(probability)
        elif failures >= 2 and failures >= k:
            fails.append(probability)
        else:
            opened.append(probability)
    return math.fsum(holds), math.fsum(fails), math.fsum(opened)


def claim(N, q):
    if not isinstance(N, int) or N < 0:
        raise ValueError("N must be a nonnegative integer")
    _check_probability(q, "q")

    if q == 0.0:
        distribution = [1.0] + [0.0] * N
    elif q == 1.0:
        distribution = [0.0] * N + [1.0]
    else:
        distribution = [
            math.exp(_log_binomial_pmf(k, N, q)) for k in range(N + 1)
        ]
    return _claim_from_distribution(distribution)


def claim_mixed(qs):
    distribution = [1.0]
    for q in qs:
        _check_probability(q, "q")
        updated = [0.0] * (len(distribution) + 1)
        for k, probability in enumerate(distribution):
            updated[k] += probability * (1.0 - q)
            updated[k + 1] += probability * q
        distribution = updated
    return _claim_from_distribution(distribution)


def _format_probability(value):
    if value > 0.0 and f"{value:.4f}" == "0.0000":
        return "<0.0001"
    return f"{value:.4f}"


def _print_table(headers, rows):
    widths = [len(header) for header in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    print("  ".join(header.rjust(widths[i]) for i, header in enumerate(headers)))
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(cell.rjust(widths[i]) for i, cell in enumerate(row)))


def main():
    headers = ["p", "n", "model_pass", "holds", "fails"]

    print("Table 1: side=low, line=0.2500, N=4")
    rows = []
    for p in [0.05, 0.10, 0.15, 0.20, 0.25, 0.30]:
        for n in [100, 300, 600]:
            q = model_pass(n, p, "low", 0.25)
            holds, fails, _ = claim(4, q)
            rows.append([
                f"{p:.4f}",
                str(n),
                _format_probability(q),
                _format_probability(holds),
                _format_probability(fails),
            ])
    _print_table(headers, rows)

    print("\nTable 2: side=high, line=0.5000, N=4")
    rows = []
    for p in [0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80]:
        for n in [100, 300, 600]:
            q = model_pass(n, p, "high", 0.50)
            holds, fails, _ = claim(4, q)
            rows.append([
                f"{p:.4f}",
                str(n),
                _format_probability(q),
                _format_probability(holds),
                _format_probability(fails),
            ])
    _print_table(headers, rows)

    print("\nTable 3: disagreeing families, N=4, n=300, side=low, line=0.2500")
    q_low = model_pass(300, 0.10, "low", 0.25)
    q_high = model_pass(300, 0.30, "low", 0.25)
    rows = []
    for j in range(5):
        holds, fails, opened = claim_mixed([q_low] * j + [q_high] * (4 - j))
        rows.append([
            str(j),
            _format_probability(holds),
            _format_probability(fails),
            _format_probability(opened),
        ])
    _print_table(["j", "holds", "fails", "open"], rows)


if __name__ == "__main__":
    main()
