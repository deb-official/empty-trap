# Erratum: protocol v11's status at the lock

Written 2026-12-20 (US Eastern; its last sentence corrected 2026-12-21), after the judged runs were read; found in the round 30 check of the v11 write-up (E38).

`local/icml2027/protocol-v11.md`, section "Status", says (lines 433-434) that before the lock "only the smoke and the
screens ran; no judged task ran and no judged item was generated", and (line 446) that the smoke showed "nothing that
bears on a rule". Neither is exact:

- **Part M's calibration generated the judged route problems.** `jobs/heads11.py` builds the route problems
  (`items = make(a.n, a.seed)`, line 412) in every mode, the calibration included, and writes one planted prompt built
  from `items[0]` into each output file's header (lines 434-439). The calibration files, committed and hashed at the
  lock, therefore hold one example prompt of the judged route problems. The calibration ran none of them: it measured
  only the capability cost on its own three-digit products.
- **The smoke ran part M's held-out capability problems.** `route` builds the 300 held-out capability products
  (`make_cap(300, SEED_CAP)`, line 322) whatever the number of route problems, so the smoke ran the same held-out
  products that the judged run later used for own accuracy (intact Qwen3-8B: 0.330 in both,
  `analysis/v11smoke/v11_smoke_part_m.txt` and `analysis/v11_M_fix1.txt`).
- **The smoke printed preliminary part M and E values.** Its committed readers' outputs print part M's verdict lines on
  20 problems (M1 undecided, M2 fails, M4 holds; `v11_smoke_part_m.txt` lines 120, 134, 137 and 165) and part E's near and
  far returns (`v11_smoke_part_e.txt` lines 88-109). They were not read for a verdict.

No judged route outcome was measured before the lock: the smoke's route problems are not the judged ones (seed 9, `jobs/v11-run.sh` line 164, against the judged seed 1203),
and no rule, line or prediction changed after the smoke or the calibration. The protocol file is left unchanged, as
locked; this note records what happened. The paper's appendix (Protocol v11) says the same of the smoke and the
held-out products; the calibration's header prompt is recorded here only.
