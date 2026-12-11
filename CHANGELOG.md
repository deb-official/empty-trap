# Changelog

## 0.1.0 (2026-12-11)

First version: the audit, the matched trap, the trainer, the count on training logs, the head knock-outs, the protocol and its results.

Results as data: `results/tables.json` and `results/figures.json` hold the tables of `results/README.md` and the points of the figures, and `results/numbers.json` also the numbers behind the described results and how many cases each statement counted. `results/slurm/` holds the scheduler's records of the jobs that made the runs; `scripts/report.py` checks that they made every run on the list, after the lock. A reader for statement 6's test on the trained models (`results/induction_rl/`).
