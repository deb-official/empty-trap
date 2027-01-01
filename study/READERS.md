# Reader guide: locked, corrected and reported analyses

The artifact retains the readers that produced the experimental record, including corrected readers and expected
locked-reader failures. `commands.json` is the authoritative command registry. From the complete artifact root, run one
entry with `python3 -I reproduce.py NAME`, or all entries with `python3 -I reproduce.py --manifest`.

## Central audit analyses

| Analysis | Command / reader | Status and use |
|---|---|---|
| v2 judged report | `v2_report` / `analysis/v2_analysis.py` | Locked strict readout and judged v2 verdicts. |
| v2 corrected report | `v2_report_corrected` / `analysis/v2_analysis_corrected.py` | Allows spaced digit groups under the protocol's correction rule; AFM's corrected readout. |
| Held-out decisions | `v2_heldout_audit` / `analysis/v2_heldout_audit.py` | Retrospective opposite-half calibration and cross-fitted evaluation. First/late are the primary operating analysis. |
| Robustness package | `robustness_package` / `analysis/robustness_package.py` | Post-hoc all-digit operating analysis, model-clustered training reads and R1 head control. It also checks all 574 original first/late calibration and point-estimate values exactly. |
| Generic new-data adapter | `analysis/calibrated_audit.py` | Late-plant construction and calibrated decisions for new scored JSONL. It generates no manuscript result and needs no study raw data. See `CALIBRATED_AUDIT.md`. |

The held-out and robustness commands also rewrite their structured JSON, which `reproduce.py` compares byte-for-byte.
Their intervals freeze calibration decisions, as documented in `CALIBRATED_AUDIT.md` and the manuscript's Appendix E.1.

## Deliberately retained corrections and failures

| Protocol | Locked / original | Corrected / reported | What a reader needs to know |
|---|---|---|---|
| v4 part C | `v4_C_locked` / `analysis/v4_read.py` | `v4_C_fixed` / `analysis/v4_read_fixed.py` | The locked entry is expected to stop with `KeyError: 'p_plant'`; the corrected entry supplies the reported part-C read. |
| v11 part M | `v11_M` / `analysis/v11_read.py` | `v11_M_fix1` / `analysis/v11_read_fix1.py` | The locked entry is expected to stop with `KeyError: 'set'`; the fix-1 entry is the reported read. |
| v12 screen driver | Original run/read driver | `jobs/v12-run-fix1.sh`, `jobs/v12-read-fix1.sbatch` | Only argument order changed. `analysis/v12_read.py` and the protocol stayed byte-identical; see `analysis/v12_reader_fix1.md`. |
| v12 screen | `v12_screen` / `analysis/v12_read.py` | Same locked reader | No model--mode cell passed admission and no judged plant run exists. The screen is an abstention record. |

`reproduce.py` explicitly recognizes the two expected locked-reader failures. Other entries must exit successfully and
match their stored reports after documented normalization of paths, commit identifiers and run hashes. The original and
corrected outputs are both retained rather than silently replacing the locked record.

## Integrity and tests

```bash
python3 -I verify_code.py --tests
```

This checks every non-data file in `manifest.sha256`, compiles the analysis/job Python sources and runs all 15 reader
synthetic-test entry points, including the generic adapter. Full manifest reproduction additionally needs the separately
distributed `data/` directory. Third-party restrictions and omissions are listed in `DATA_LICENSES.md` and `README.md`.
