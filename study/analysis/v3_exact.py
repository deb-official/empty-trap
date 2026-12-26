"""Exact one-sided 95% upper bounds for protocol v3 part A's zero counts (after the locked read; descriptive, no verdict changes).
A1 and A2 came back on 0 of each cell's rescued problems (v3_A.txt); the locked bootstrap gives zero-width intervals there.
For 0 of n the exact (Clopper-Pearson) one-sided upper bound is 1 - 0.05**(1/n).
    python3 -I analysis/v3_exact.py analysis/v3_A.txt > analysis/v3_exact.txt"""
import re, sys
rows = []
for line in open(sys.argv[1]):
    m = re.match(r"(\S+): failed \d+, rescued (\d+)", line)
    if m: cell, n = m.group(1), int(m.group(2)); continue
    m = re.match(r"\s+(A[12]) \S+\s+([\d.]+)", line)
    if m and float(m.group(2)) == 0.0:
        rows.append((cell, m.group(1), n, 1 - 0.05 ** (1 / n)))
for cell, s, n, ub in rows: print(f"{cell:20s} {s}: 0 of {n}, exact upper bound {ub:.4f}")
print(f"range {min(r[3] for r in rows):.4f} to {max(r[3] for r in rows):.4f} over {len(rows)} zero cells")
