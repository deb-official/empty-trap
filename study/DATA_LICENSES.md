# Data sources and licenses

## Study-generated material

The code and study-generated outputs are distributed under the repository's Apache-2.0 license. The released study's
birth-year list comes from Wikidata (CC0). Model names and revisions are recorded in the lock files; model weights are
not redistributed in this artifact.

## Third-party datasets

- **ClashEval:** passages and rows made from them are omitted under the existing distribution restriction. Released
  aggregate analyses remain only where their readers do not require those passages; affected analyses are excluded from
  the reproduction driver.
- **PopQA:** Mallen et al., *When Not to Trust Language Models: Investigating Effectiveness and Limitations of
  Parametric and Non-Parametric Memories*. Protocol v11 uses `akariasai/PopQA` at revision `098765c`, `test.tsv` with
  SHA-256 `9a5227f41bff0e4c331d4a774d946b12f95307892b58f860a9606ef356e6089b`. The dataset card is preserved as
  `data/popqa/README.md` and declares no dataset license. The [authors' code repository](https://github.com/AlexTMallen/adaptive-retrieval) is MIT-licensed; that code license is not a declared PopQA data
  license.
- **GSM8K:** Cobbe et al., *Training Verifiers to Solve Math Word Problems*. The [dataset card](https://huggingface.co/datasets/openai/gsm8k) and [official repository](https://github.com/openai/grade-school-math)
  declare MIT. Protocol v12's exclusion inputs are `data/v12/gsm8k_test.parquet`, SHA-256
  `ee7b8da9e381df27b9e3f7758a159ab2bdaa4dbaa910546cbbc47e0cb44e4f59`, and `data/v12/gsm8k_train.parquet`,
  `ea82612ea9582142387730c793eb67d3b12849002bc0b7fa6f8efafa7351419d`. Protocol v5's exact three-digit subset is
  rebuilt by `code/v5/scripts/gsm3.py` from the `main` train/test JSONL; its source and output hashes are in
  `lock/v5-files.json` and `protocol-v12.md`.
- **GSM-Hard:** Gao et al., *PAL: Program-Aided Language Models*. The [dataset card](https://huggingface.co/datasets/reasoning-machines/gsm-hard) declares MIT; the [PaL code repository](https://github.com/reasoning-machines/pal) is Apache-2.0. The retained `data/v12/gsmhard.jsonl` has SHA-256
  `2032b0188a49ac0ec38cbe1e695e7d62d6dddc44bbb64f920728aca710e9ddef`; the same bytes are pinned by
  `lock/v2-lock.json`.
- **AIME 1983--2024:** `gneubig/aime-1983-2024` at revision
  `5d610df981dec508dd93d0a16333a029ac1739d8`, whose [dataset card](https://huggingface.co/datasets/gneubig/aime-1983-2024) declares CC0-1.0. The retained
  `data/v12/aime_1983_2024.csv` has SHA-256
  `959358884aa93b30b8d85ecb80fd8b577014498c08f7569faf88f675cc3fb9f4`.
- **Big-Math:** Albalak et al., *Big-Math: A Large-Scale, High-Quality Math Dataset for Reinforcement Learning*.
  Protocol v12 uses the public TRACE-derived `xinpeng/Big-Math-RL-Verified-Combined-digit-hard-int-only` at revision
  `e4d25d1ec692dc6980a069623cd67e234cb3eb1e`. Its test/train bytes have SHA-256
  `24f90e3b2015cc21d3318e17b7cf0698015e4180af414f100e1be5275b385b4f` and
  `eaf4f4f3ae337b91db2f5dd9bc18c4a5d363e7ae919dc01c0c1bdf6d00ece4fb`; the derived `data/v12/pool.jsonl` has
  `ee872a3be99372b78d44af61f4379fab3ec86808608044a0c9e263f4cfbc8ede`. The derived dataset card declares no license.
  The [upstream code repository](https://github.com/SynthLabsAI/big-math) is MIT-licensed; the original dataset terms
  continue to apply to the data.
- **Wikidata:** CC0, for the released birth-year list and the entities from which PopQA was constructed.

File hashes above identify the exact distributed content versions even where an upstream repository revision was not
recorded. This file is a provenance summary, not a replacement for upstream license texts.
