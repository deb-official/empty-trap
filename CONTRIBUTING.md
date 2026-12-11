# Contributing

Bug reports, questions and pull requests are welcome. Audits of other models, tasks or kinds of key are especially welcome.

## Set-up

Python 3.11. On Linux x86_64, which the hash-pinned files are made for:

```bash
pip install --require-hashes -r requirements.lock.txt -r requirements.test.txt -r requirements.dev.txt
pip install --no-deps -e .
python scripts/ci/fetch_tokenizer.py      # Qwen3's tokenizer, 16 MB, checked by sha256
python -m pytest                          # on the CPU, under a minute
pre-commit install                        # the repository's checks, on every commit
```

On a Mac, `pip install -e . pytest pytest-cov` is enough for the tests. `requirements.dev.txt` also works there. The workflow check needs [actionlint](https://github.com/rhysd/actionlint/releases/tag/v1.7.12) on the `PATH`.

The tests use Qwen3's tokenizer only. If you change how prompts are written or numbers are cut, try the other chat formats too: `Policy.load(path, tiny=True)` gives a model's real tokenizer with a small random model of its architecture.

## Two rules

**Locked files stay as they are.** `protocol/lock.json` records the sha256 of the protocol, the run list, the code that made the runs and the code that judged them. CI fails if one of them changes. A change to what a run does needs new runs, so it goes into a new protocol and a new version. If you find a bug in a locked file, please open an issue: it will be described under "Changes after the lock" in `protocol/PROTOCOL.md`.

**Numbers come from the raw files.** `README.md`, `results/README.md`, the figures, and the same results as data (`results/numbers.json`, `tables.json` and `figures.json`) are written by `python scripts/report.py` from the audits in `results/`. Edit `docs/README.template.md`, not `README.md`.

## Where things are

| | |
|---|---|
| `src/empty_trap/` | the audit, the trainer, the count, the head knock-outs, the rules, and the toy that CI trains from scratch |
| `protocol/` | what was fixed before the runs: statements, rules, run list, lock |
| `results/` | the raw audits (one letter per problem) and the tables made from them |
| `scripts/` | the report and its figures, the download of the birth years, the check of the model copies, and CI's checks |
| `slurm/` | how the runs were made on a cluster |
