# Data sources and licenses

## Study-generated material

The code and study-generated outputs are distributed under the repository's Apache-2.0 license. The released study's
birth-year list comes from Wikidata (CC0). Model names and revisions are recorded in the lock files; model weights are
not redistributed in this artifact.

## Third-party datasets

- **ClashEval:** passages and rows made from them are omitted under the existing distribution restriction. The released
  aggregate analyses that do not contain those passages remain where their readers permit them.
- **PopQA:** Mallen et al., *When Not to Trust Language Models: Investigating Effectiveness and Limitations of
  Parametric and Non-Parametric Memories*. The local dataset card is included in `data/popqa/README.md`. The
  [upstream repository](https://github.com/AlexTMallen/adaptive-retrieval) is MIT-licensed.
- **GSM8K / GSM-Hard / AIME:** source inputs used for protocol screens and disjointness checks are retained with the
  raw study outputs. Their original dataset terms apply.
- **Big-Math:** Albalak et al., *Big-Math: A Large-Scale, High-Quality Math Dataset for Reinforcement Learning*. Protocol
  v12 uses a pinned public TRACE-derived copy and records its source revision and pool hash in the lock files. The
  [upstream repository](https://github.com/SynthLabsAI/big-math) is MIT-licensed.
- **Wikidata:** CC0, for the released birth-year list and the entities from which PopQA was constructed.

This file is a provenance summary, not a replacement for the upstream license texts.
