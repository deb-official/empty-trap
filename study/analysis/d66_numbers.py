"""Numbers draft 6.6 cites for one change (the check of draft 6.5, reviews/round8/check-d6.5.md, finding 13), from
exact formulas. It reads no file under data/ and runs no model. Run from the notes folder:

    python3 -I -B analysis/d66_numbers.py > analysis/d66_numbers.txt

  1. The test's noise is a maximum over as many as eight spent models (9.3). Where each model's whole-number errors
     are Gaussian at a true 1 nat, its sample SD over n pairs reads 1.14 nats or more with the exact chance of
     d65_numbers.py, part 1 (chi-square with n - 1 degrees of freedom), and the models are independent, so the
     chance that at least one of k models reads 1.14 or more is 1 - (1 - p)^k. Printed for n of 100, 150, 250 and 500
     pairs per model and k of 1, 4, 6 and 8 models.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from d65_numbers import chance_sd_at_least  # noqa: E402

print("1. The test's noise as a maximum over k spent models, each at a true 1 nat: the chance that one or more reads "
      "1.14 nats or more (9.3)")
for n in (100, 150, 250, 500):
    p = chance_sd_at_least(1.14, n)
    print(f"  n {n:3d} pairs per model: per model {p:.4f}; " +
          "; ".join(f"{k} models {1 - (1 - p) ** k:.3f}" for k in (1, 4, 6, 8)))
