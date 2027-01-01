# Changelog

## 0.2.1 (2026-12-31)

The arXiv release of the complete paper record. Adds the model-agnostic calibrated-audit adapter and reader guide, expands third-party data provenance, completes the archive verification helpers, and keeps the derived held-out audit JSON under the repository's integrity checks. The README and citation metadata now describe the full paper.

## 0.2.0 (2026-12-26)

The complete later study under `study/`: the exploratory pilots, plant-exposure and penalty studies, and protocols v2–v12, with exact code snapshots, final protocols and locks, raw replies and audit inputs as separate archive assets, and one standard-library CPU reproduction driver. CI also checks the study's code-file integrity and later-protocol synthetic tests.

## 0.1.0 (2026-12-11)

First version: the audit, the matched trap, the trainer, the count on training logs, the head knock-outs, the protocol and its results.

Results as data: `results/tables.json` and `results/figures.json` hold the tables of `results/README.md` and the points of the figures, and `results/numbers.json` also the numbers behind the described results and how many cases each statement counted. `results/slurm/` holds the scheduler's records of the jobs that made the runs; `scripts/report.py` checks that they made every run on the list, after the lock. A reader for statement 6's test on the trained models (`results/induction_rl/`).
