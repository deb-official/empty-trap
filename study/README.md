# Complete study artifact

This artifact contains the released study and the later pilots, training studies and protocols v2–v12: exact code
snapshots, protocols and locks, raw model replies and audit inputs, analysis readers, and their stored outputs.
Model checkpoints are preserved separately and are not needed for CPU reproduction.

## Reproduce

```bash
python3 -I reproduce.py --manifest
```

The driver uses only the Python standard library and local files. It checks every file against `manifest.sha256`, reruns
every CPU reader, and compares the result with the stored output. To run one reader or a few:

```bash
python3 -I reproduce.py v2_report v2_heldout_audit robustness_package v10_P v11_M_fix1 v12_screen
```

The v2 report and held-out audit use `--workers 8`, fixed in `commands.json`. The held-out audit and robustness package
also rewrite their structured JSON, which the driver compares byte-for-byte. The robustness package adds the all-digit
operating analysis, post-hoc model-clustered training reads and the R1 head control from stored outputs. The v12 screen
writes a fresh admission manifest and compares it with the stored one. A small release checkout is initialised locally
because some early readers inspect the `v0.1.0` tag; this does not download anything.

For new already-scored data, `analysis/calibrated_audit.py` constructs late plants and applies the complete calibration,
abstention and cross-fitted decision rules to model-agnostic JSONL; see `CALIBRATED_AUDIT.md`. It runs no model and needs
no raw study data. See `READERS.md` for the locked, corrected and reported reader map and the 15 synthetic-test entry
points.

## Layout

| Path | Contents |
|---|---|
| `code/release` | released study at `v0.1.0` |
| `code/penalty` | penalty study and its unpenalised-plant addendum |
| `code/pilots` | exploratory pilot runner |
| `code/v2`, `code/v4`, `code/v5`, `code/later` | exact later-study code snapshots |
| `data` | raw replies, audit inputs, run records and source data used by the readers |
| `analysis` | CPU readers and their stored outputs |
| `jobs` | generation scripts, run lists and cluster wrappers |
| `lock` | locked inputs, model records, file hashes and admission manifests |
| `protocol-*.md`, `e1-protocol-v1.1.md`, `e1v12` | final protocols and the penalty addendum |
| `commands.json` | exact command for every reproduced output |
| `provenance.json`, `manifest.sha256` | code/data provenance and file-level integrity record |

The three Marin scorer replacements on AICR are preserved: their `rerun1` bytes are the canonical local inputs used by
the judged v2 analysis. All 95 judged v2 files were compared with AICR by SHA-256 after accounting for those names.
Recent v9, v10 and v12 archives were also checked byte-for-byte against Explorer.

## What is separate

- Training checkpoints and duplicate full snapshots are bulk archive assets, not Git repository contents.
- ClashEval passages and rows made from them are omitted under the existing distribution restriction. Analyses needing
  those passages are not part of the reproduction driver.
- Derived tokenizer caches, AppleDouble files and duplicate code bundles inside raw-output archives are omitted.
- No model inference or training is run by `reproduce.py`; it verifies the stored experimental record on a CPU.

See `DATA_LICENSES.md` for third-party data terms and sources. `bulk-manifest.json` records the separate final-run and checkpoint assets, their sizes and their SHA-256 hashes.
