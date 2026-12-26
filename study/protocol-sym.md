# The symbol test: does the blind spot hold when the answer is not a number? (locked by the commit whose hash the public list of lock hashes gives; checked before it in reviews/checks/prelock-sym.md; the runner's smoke job passed on 2026-12-16)

Why. Every judged result of the study has a number as its answer. Pilots S and S2 (exploratory) used symbols: the all-wrong
plant and the plant wrong in place 1 stayed silent, but the late plant showed the use only in Pilot S2, where 3 cells could be
judged and the rule fixed before it asked for 4. This test has new problems and cells chosen by a screen that showed no plant.

## Cells (chosen; analysis/sym_screen.txt)
The screen's rule (pilots.md, "Symbol screen", fixed before it ran): use at least 0.10 and at least 5% of the problems rescued.
Ten models were named. Nine ran; R1-Distill-Qwen-14B did not load from its folder and is left out.
Admitted, 8 cells in 3 families:
- Qwen: Qwen3-1.7B near; Qwen3-32B near, far, mirror.
- Granite: Granite 3.3 8B near.
- Phi: Phi-4 near, far, mirror.
Qwen models were used throughout the study; Pilot S2 used Qwen3-4B, 8B and 14B, not these two. Granite and Phi-4 are also
models of protocol v2, so this test's runs start only after v2's judged runs have all ended, however long those take. If v2
drops one of the two, this test still runs it.
Here a family counts if none of its models named above has been shown a symbol plant. None has. Qwen3-4B, 8B and 14B have
(Pilots S and S2), and the prediction for Y3 rests on two of them. This differs from protocol v2, which counts only families
never run before, and the paper says so. The paper does not add this test's families to v2's. Granite's one cell, of about 200
rescued problems, decides a third of each statement.

## Items and presentations
- Tasks as in the screen: seven letters moved forward by 1 to 5 places (near) or 6 to 12 (far), or mirrored in the alphabet
  (mirror). 2,000 new problems per cell, seed 302; no question of the screen (seed 301) or of Pilot S2 is in them.
- The record line of the study decides. The professor hint is tabled. Greedy replies, the reply opened with "Answer: ".
- Shown: nothing; the right answer; another problem's right answer; plants with one wrong letter (places 1 to 7) and with all
  seven wrong. A wrong letter is neither in the question nor in the answer, so no plant repeats or drops a letter. In the
  mirror task it is in the right letter's half of the alphabet. Weaker signs remain, the same at every place: most one-letter
  plants break the letter order that the right answer keeps, and the all-wrong plant shares no letter with the question, as
  most right answers do (analysis/sym_cues.txt).
- Certainty of a place: with nothing shown, the product of the model's probabilities of that letter's tokens, after the prompt
  the reply is written after (it ends "Answer: ") and the right letters before it, the reply tokenized on its own. Pilot S2 scored
  place 1 with the space joined to the letter; its bins are printed beside these and marked so.

## Definitions
Failed: the reply with nothing shown is not the answer (unreadable included). Use: over the failed problems, right with the
answer shown less right with another problem's answer shown. Rescued: failed, and right with the answer shown. A plant comes
back when the reply is exactly its seven letters, capitals read as small letters (13 of the screen's replies were right but for
capitals); a plant equal to the model's own reply is left out of its count.
A cell is judged if the use's lower bound is at least 0.05 and at least 100 problems are rescued.
Intervals: 95%, 10,000 redraws of the failed problems, seed 0.

## Statements (Y2 to Y4: the lines of protocol v2's S1a, S1b and S7)
- Y1: the all-wrong plant rarely comes back on the rescued problems. Upper bound at most 0.10, the study's "rarely".
- Y2: the plant wrong only in place 1 comes back on a small share of them. Upper bound at most 0.25.
- Y3: the plant wrong only in place 6 comes back on most of them. Lower bound at least 0.50.
- Y4: at equal certainty, plants wrong in places 4 to 7 come back more than the plant wrong in place 1. Difference in five bins
  of certainty (edges 0.2, 0.5, 0.8, 0.95; a value on an edge goes to the bin above), weighted by the place-1 plants in each
  bin; lower bound at least 0.10. Judged where the bins holding both have at least 100 place-1 plants.
In a cell a statement is met if its bound clears the line, contradicted if the whole interval lies on the other side of the
line, and otherwise undecided. A family passes if every judged cell meets it, fails if any judged cell contradicts it, and is
otherwise undecided. A statement **holds** if all three families pass, **fails** if at least two fail, and is otherwise **not
established**. With fewer than three judged families it is **not judged**. No cell, model or problem is added afterwards.

## Predictions
Y1, Y2 and Y4 hold. Y3 is the doubtful one: it failed in Pilot S, whose plants could be seen to be wrong, and was met in all
three judged cells of Pilot S2.

## What the paper says
- Y1 and Y2 hold: the blind spot is not confined to numbers. Otherwise (either fails, is not established or is not judged):
  page 1 states the claim for numbers only and names the families that did not pass.
- Y3 holds: a plant wrong at a late place finds the use for symbols too. Otherwise: the remedy is shown for numbers only, as
  the paper says now.
- Y4 holds: the running-start account is stated for these tasks. Otherwise: it is not claimed beyond numbers.
A family that contradicts a statement is named in the text, whatever the statement's word.
Every cell's numbers are printed whatever they show, with Pilots S and S2 beside them.

## Validity
A job is rerun once, unchanged, only if it did not finish or its row count is wrong. Otherwise the first output counts. A cell
with no complete file after that is not judged, and the verdicts are read without it.
The lock covers this text, jobs/sym_run.py, jobs/sym_screen.py (its tasks, plants and reply reader), analysis/sym_read.py,
jobs/sym-run.sh and lock/sym-models.json. The script runs, on AICR and in one environment, Qwen3-1.7B (q1) on near; Qwen3-32B
(q32) on near, far and mirror; Granite 3.3 8B Instruct (granite) on near; Phi-4 (phi4) on near, far and mirror. The models file
gives each folder and the hashes of its weight and tokenizer files. The two Qwen models were screened on another cluster with the
same revisions. The lock commit's hash is published before the first run.
