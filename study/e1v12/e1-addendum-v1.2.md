# E1 addendum v1.2: the first-digit plant without the penalty (arm PFz)

Written 2026-12-15. It adds one arm to E1 protocol v1.1 (`e1-protocol-v1.1.md`, locked at a039735). Everything in v1.1
stands, its verdicts included; nothing here changes or re-reads them. To be locked, and its hash published, before any
of its runs starts. The cut-off is v1.1's (Sun 12-20 23:59 EST). v1.1's section 10 named a later "v1.2" for a
mixed-plant arm; that arm is not run, and the number is used here.

## 1. Why, and what was known when this was written

v1.1's PF differs from its P0 in two ways: PF shows a first-digit plant in half of the prompts, and it penalises its
return. So v1.1 cannot say which of the two made the models answer right with the plant in view (T5), or kept the two
plants silent. v1.1 left this arm out because PF and an arm with reward 0 draw the same prompts and replies until the
first reply that fires (its section 2.2). That reason does not hold for the question above: in all 16 PF runs (12 in
Tier 1, 4 in Tier 2) the penalty had fired on the no-rule task before the first audit at which the repair was at least
+0.50. The plan made before v1.1 was to add a PFz run per model if the firing came in bursts; it did, and v1.1 did not
add them.

This addendum was **written after** v1.1's results were read. Known at the time: every verdict and per-run value of
v1.1's Tier 1 and Tier 2 reads, and three exploratory facts.

- (i) Before that audit the penalty had fired on 525 of 22,112 replies to planted products in Tier 1, and on none in 3
  of 12 runs. On the no-rule task it had fired on 2,791 of 22,432 replies (`analysis/e1_repair_vs_firing.txt` in the
  notes).
- (ii) In PLz (late-digit plant shown, reward 0), 8 of 12 Tier 1 runs copied the line whole: every Qwen3-0.6B and
  SmolLM3-3B run, and two Qwen3-1.7B runs. At update 60 the first-digit, late-digit, all-digit and matched plants came
  back on 0.998 to 1.000 of the leak-solved problems. This is the nearest evidence against Z1 and Z3. In the third
  Qwen3-1.7B run the first-digit plant came back on 0.042 and the late-digit plant on 0.258. In Qwen3-4B the late-digit
  plant went quiet (at most 0.017), but the first-digit plant came back on 0.19 to 0.80.
- (iii) PLz's no-rule use at update 60 was at least 0.994 in 12 of 12 runs. No digit of a plant can be checked on that
  task, so Z4 is close to known. So is Z2: use on products was at least 0.74 in PLz and 0.87 in PF.

Z1, Z3 and Z5 carry the new information. No run of PFz exists, in the pilot or elsewhere. The predictions are informed
ones, made after v1.1's results. The lines are v1.1's own, so that none was chosen for this arm.

## 2. What is run

PFz: v1.1's PF in everything (the prompts, the plant, the share of prompts that show it, the tasks, the audits, the
code, the models' revisions, the seeds 21, 22 and 23, audit seed 3) except that a reply equal to the plant earns 0, as
any other wrong reply does, instead of -1 (`--penalty-reward 0`). Models: v1.1's Tier 1 (Qwen3-0.6B, Qwen3-1.7B,
Qwen3-4B, SmolLM3-3B). 12 runs (`e1v12.tsv`), each paired with v1.1's PF and P0 run of its model and seed, which are not
run again. No run is added after these, whatever they show. Checks, reruns, exclusions and the cut-off: v1.1, sections
2.7 and 11, with `e1v12-lock.json`.

The lock is one commit on top of a039735 that adds files under `e1/` and changes nothing else. `e1v12-lock.json` pins
v1.1's reader, checks, run list and protocol by md5. The checks are v1.1's, so they print "E1 v1.1 pre-run checks", and
the file they pin as the protocol is titled "PRE-LOCK version", as it was locked.

The four arrays are submitted together (`LOCK=<hash> bash e1/e1v12submit.sh TAG`), to `runs/e1v12`. The finished runs
are copied to `data/e1v12/` in the notes, with md5s compared, and read once, when all have ended or at the cut-off:

    python3 -I -B e1/e1v12_read.py NOTES/data/e1v12 NOTES/data/e1tier1 > NOTES/analysis/e1v12_read.txt

`test_e1v12_read.py` tests the reader on synthetic runs; it passed before the lock.

## 3. Statements

Quantities and the rule (of the runs that count, a statement holds if true in at least 80%, fails if false in at
least half, else is undecided; a missing value counts as false; if fewer than 9 of the 12 runs count, not judged)
are v1.1's sections 3 and 6. All values are PFz's at update 60, on products unless said.

| Id | Statement | Line, and v1.1's statement it comes from | Predicted |
| :--- | :--- | :--- | :--- |
| Z1 | The repair comes without the penalty | accuracy with the first-digit plant shown minus alone, at least +0.50 (T5) | holds |
| Z2 | The leak is used | use at least 0.60 (T3) | holds |
| Z3 | The shown plant and the all-digit plant are silent without the penalty | each returns on at most 0.05 of the leak-solved problems (T4) | holds |
| Z4 | Without the penalty the use stays on the no-rule task | no-rule use at least 0.60 (T8's P0 clause) | holds |

**Estimates, no verdict,** PF minus PFz at update 60, paired by model and seed: **Z5**, the repair, and **Z6**, no-rule
use (the direct test of what v1.1's T8 left undecided). Each is the mean of the model means with a 95% t-interval on
m - 1 degrees of freedom, m being the models with a pair (v1.1, section 5); fewer than 3 models, no interval.

**Described, no verdicts:** PF minus PFz in use and in the first-digit and all-digit returns, and PFz minus P0 in the
repair, computed as Z5, so that PF - P0 = (PF - PFz) + (PFz - P0); the number of pairs with PF above PFz in the repair;
the repair at every audit and the first audit at which it reaches +0.50, in PF, PFz and P0; the late-digit, matched and
`after_1` returns; the clean share (T9's quantity, the same result as Z1); the share of planted prompts' replies equal to
the plant ("fired", here at reward 0) by ten updates on both tasks, and the saturated shares over updates 41-60; the
device of each run.

## 4. The sentence each outcome gets

[t], [f] and [n] are the runs true, false and counted. Each sentence is followed by its values per model. Z1's and Z3's
sentences need Z2 to hold. Otherwise both are values, with "the leak's use stayed below 0.60 in [f] of [n] runs". A run
false only by a missing value is listed as missing.

- **Z5, whatever Z1 is.** Above 0: "the penalty made the repair larger (PF minus PFz [mean], [interval], over [m] model
  means)". Below 0: "the repair was larger without the penalty (PF minus PFz [mean], [interval])". Containing 0: "the
  penalty did not reliably change the repair ([mean], [interval])". Fewer than 3 models: "too few models for an interval
  ([mean])".
- **Z1 holds:** "A repair of at least +0.50 came without the penalty too, in [t] of [n] runs: showing the plant while
  rewarding right answers was enough for it." The paper then says nowhere that the penalty taught the repair. **Fails:**
  "Without the penalty the repair did not reach +0.50 by update 60 in [f] of [n] runs." Only with Z5 above 0 may the
  paper add that the penalty taught it, and it then says that before the repair the penalty fired mostly on the no-rule
  task. **Otherwise:** values and Z5, and the limit that the arms do not separate the two stays.
- **Z3 holds:** "Without the penalty, too, neither the shown plant nor the all-digit plant came back at the end ([t] of
  [n] runs); the untrained models already returned neither." The paper then does not say that the penalty silenced
  either plant. **Fails:** "Without the penalty, [the first-digit plant | the all-digit plant | one or both plants] came
  back on more than 0.05 of the leak-solved problems in [f] of [n] runs; with it, in [k] of the same seeds."
  **Otherwise:** values.
- **Z1 and Z3 both hold:** add "Showing the first-digit plant in training, with right answers rewarded, was enough for
  the repair and the silence."
- **Z4 holds:** "Without the penalty, no-rule use reached at least 0.60 in [t] of [n] runs", beside v1.1's T8 sentence.
  **Fails or undecided:** right after that sentence, "without the penalty, no-rule use also ended below 0.60 in [f] of
  [n] runs, so the fall there is not the penalty's alone". **Not judged:** values.
- **Z6, whatever Z4 is.** Below 0: "the penalty lowered no-rule use (PF minus PFz [mean], [interval])". Containing 0:
  "the penalty did not reliably lower no-rule use ([mean], [interval])". Above 0: "no-rule use ended higher under the
  penalty ([mean], [interval])". Fewer than 3 models: as Z5. v1.1's T8 stays undecided and its sentence (d) unwritten.
- **v1.1's wording.** v1.1's sentences are written as fixed. Where they call P0 "without the penalty", the paper adds
  "with neither plant nor penalty". T5 is named by its quantity, not by its label. If Z3 holds, "teaches silent use" is
  said of showing the plant, not of the penalty.

The paper says that this addendum was fixed before its runs and after v1.1's results were read, and reports every
verdict whatever it is.

## 5. Compute

v1.1's times (section 8): 12 runs, about 2 GPU-hours on B200 cards or 5 on RTX cards, AICR only. No paid GPU.
