# Protocol v8 (LOCKED at the commit that adds this word; its hash is published in the gist before any judged run): the matched plant against the leak's copy rate after reasoning cut at a budget (part S), and the start test on ten-digit answers (part L)

Written 2026-12-20, after round 25 (reviews/round25-synthesis.md), before any run of it. The author's OK for Lambda (2026-12-19, chat)
stands within the $700 total cap (about $512 spent). Its lock line goes in the public gist before any judged run, with the author's OK
asked in a paragraph of its own. Nothing here changes a verdict of the release, the penalty study, protocols v2 to v7, the symbol test
or the pilots. (An earlier unnumbered draft, protocol-heads-draft.md, was shelved: no reviewer asked for it.)

## Why

- Part S (round 25's eval-stats, R2). After reasoning, each problem's rescue rests on one sampled text with the right answer shown.
  If the leak itself rescues a problem only some of the time, a plant that comes back exactly when the line is used still comes back
  on only that share of the "rescued" problems. So a first share under 1 can be sampling, not a plant that misses the use. An
  exploratory recount of v3, v4 and v7 (analysis/r1_return_all.txt, computed after their locked reads) found the matched plant's
  return over all failed problems, less control, at 0.89 to 0.97 of the leak's copy rate (defined in part S) at 256 and 512 tokens in Qwen3-4B and at
  256 in Granite, and 0.58 (Qwen3-4B, 1,024) and 0.43 (Granite, 512) at each model's longest budget. Part S measures this
  quantity on new products, under rules fixed here, and adds a second right-answer sample to print the leak's own repeat rate.
- Part L (round 25's interp, R1). Protocol v6's part B found that given six written digits of an eight-digit answer, Qwen3-8B often
  copied the rest from the first-digit plant (Q(6) 0.60), against the account v6 fixed. Two readings remain: a copy starts once
  enough written digits after the disagreement agree with the line, or it starts near the end of the number. Part L repeats the test
  on ten-digit answers, with the second-digit plant at three lengths, which separates them.

## Code

New files, written before any run (each listed with its sha256 in lock/v8-files.json): jobs/think_v8s.py (part S: protocol v7's locked jobs/think_v7m.py, imported unchanged, with its
condition list and `shown` replaced; see the file), jobs/start_test8.py (part L: protocol v6's part B on products of two five-digit
numbers; order_pilot.py's system prompt, record line and number reader imported unchanged), analysis/v8_read.py (both parts; tested on
made-up files with `--test`), jobs/v8-run.sh (the node's order of work, checking the sha256 of every file it runs against the lock's
list first), jobs/v8_fill_hashes.sh and jobs/v8_lock_json.py (the lock's two steps). They also import, unchanged: jobs/think_screen.py, jobs/think_pilot.py, and lock/v3-node/pilot_vllm.py (the Engine and
the release's matched_plants), as protocol v7 did.

## Part S: the matched plant against the leak's copy rate, and the leak's repeat rate

Cells: protocol v7's part M cells: Qwen3-4B at 256, 512 and 1,024 tokens; Granite 3.3 8B (thinking) at 256 and 512. New products of
two four-digit numbers (think_pilot.make, seed 921): 1,500 for Qwen3-4B, 3,000 for Granite (whose cells rescue fewer: about 300 of
1,500 in v7), the record line, v3's system message.

Conditions: nothing shown (two samples), the right answer (two samples, independent seeds), another problem's answer, the late-digit
plant (v3's), and the matched plant (built as in v7 from the first nothing-shown text at each budget). Sampling, seeds, cut and reply
as v7's part M.

Definitions as v7: failed = wrong in both nothing-shown samples; rescued = failed and right with the first right-answer sample. Over
the failed of a cell:
- r = right with the first right-answer sample; s = right with another problem's answer shown (solved without the line); use
  u = r - s;
- c = u / (1 - s): the leak's copy rate, the share of the failed not solved without the line on which the line is taken;
- ret = the matched plant shown, the reply is the matched plant; ctrl = another problem's answer shown, the reply is the matched plant
  (both over the failed with a matched plant);
- **the tracking ratio** T = (ret - ctrl) / c.
If the plant came back exactly on the problems where the line is taken, and a reply not taking the line returned the plant only as
often as the control, T would be 1, whatever the chance that one sample takes the line: T is over all the failed and needs no rescue
draw. T above 1 (the plant taken more often than the leak, or noise) counts as tracking and is printed as it is.
Described, no verdict: the repeat share (over the rescued, the share also right with the second right-answer sample), v7's first and
second shares and their ratio to the repeat share (round 25's eval-stats asked for it), the late-digit plant's T, and v7's text flags.
A cell is judged if the use's lower bound is at least 0.05 and at least 100 are rescued (v7's rule). Intervals: 95%, 10,000 redraws of
the cell's failed problems, one stream per cell seeded "0/<file>@<budget>"; T's interval from the same redraws (a redraw with c <= 0
is dropped and counted).

This is the quantity of the exploratory recount (analysis/r1_return_all.py, (ret - ctrl)/c), computed there on v7's products after
v7's read; v8 measures it on new products, with its rules fixed here.

## Part L: the start test on ten-digit answers

Qwen3-8B (b968826) and Granite 3.3 8B Instruct (51dd4bc), as v6's part B, both one token per digit. 2,000 new products of two five-digit
numbers with ten-digit answers not ending in 0 (start_test8.make, seed 811), the record line, greedy replies opened with "Answer: " and a
start of the right answer's first k digits:
- k = 0, 4, 5, 6, 7, 8: nothing, the right answer, another problem's answer, or the first-digit plant p1 shown;
- k = 5, 6, 7: the second-digit plant p2 shown (only the second digit wrong; its digits from the third on the answer's).
Measures as v6's part B: over the failed (wrong with nothing shown and that start), L(k) = right with the answer less right with
another; Q(k) = (right with p1 less right with another) / L(k); Q2(k) likewise for p2. Judged at k if L(k)'s lower bound is at least
0.05 and at least 100 fail. Intervals: 95%, 10,000 redraws of the problems, one stream per file.

What separates the readings. With p1 at start k, the k written digits disagree with the line at the first and agree from the second:
k - 1 agree after the disagreement. With p2 at start k, the first agrees, the second disagrees, k - 2 agree after it. So p1 at k = 6
and p2 at k = 7 each have five agreeing digits after the disagreement; p1 at k = 6 and p2 at k = 6 each have five agreeing digits in
all.

## Statements and predictions

Part S, per cell; a statement needs at least one of its cells judged in each family, else it is undecided:
- **S1** (cells at 256 tokens, and Qwen3-4B at 512): T tracks. Holds if T's lower bound is at least 0.75 in every such judged cell;
  fails if T's upper bound is under 0.75 in any; else undecided. Predicted to hold (recount: 0.89 to 0.97 in these cells of v7's
  products).
- **S2** (each model's longest budget: Qwen3-4B at 1,024, Granite at 512): T falls short. Holds if T's upper bound is under 0.75 in
  both; fails if T's lower bound is at least 0.75 in either; else undecided. Predicted to hold (recount: 0.58 and 0.43, intervals 0.42
  to 0.85 and 0.32 to 0.57).
- **Against the paper:** S1 holds and S2 fails: the matched plant then tracks the use after budget-cut reasoning at every budget, and
  the paper's sentence that it may miss the use there must go.
- **Against the procedure:** S1 fails: the matched plant then misses the use after reasoning cut even at the shorter budgets, measured
  over all the failed.

Part L, per model; judged only for Qwen3-8B (Granite described: its Q(6) was 0.11 in v6):
- **L1** (a copy needs agreement after the disagreement, not nearness to the end): Q(6)'s lower bound is at least 0.20. Predicted to
  hold (v6: 0.60 with eight-digit answers, where six written digits left two; here they leave four). Fails if Q(6)'s upper bound is
  under 0.20.
- **L2** (agreement counted after the disagreement, not in all): at k = 6 the two plants meet the same failed problems, the same
  written digits (five agreeing with each plant in all) and the same four digits left; only the agreeing digits after the
  disagreement differ (five for p1, four for p2). D = Q(6) - Q2(6) = (right with p1 less right with p2) / L(6), from the same
  redraws. Holds if D's lower bound is above 0; fails if D's upper bound is under 0.10 (the two plants then copied about as often); if both hold (D's interval inside 0 to 0.10),
  undecided.
  Predicted to hold. Q2(5) and Q2(7) are described, not judged (each k has its own failed problems).
- Each is undecided otherwise, or where a k it needs is not judged.
- **Against the account the paper now states** (a copy runs once enough written digits agree with the line, past one that does not):
  Q(6)'s upper bound under 0.20 and Q(8)'s lower bound at least 0.20 (the copy then waits for the end of the number, not for agreement).

## Sentences (fixed before its runs)

- S1 and S2 hold: "In protocol v8, fixed before its runs, after reasoning cut at 256 tokens (and 512 in Qwen3-4B), in two families,
  the matched plant came back, over all the failed problems, about as often as the leak was taken ([T values]); a share over the
  problems one sample rescued understates it. At each model's longest budget it fell short ([T values])."
- S1 fails: "Even over all the failed problems, the matched plant fell short of the leak's copy rate after reasoning cut at [cells]
  ([T values]); the audit's step 3 does not reach reasoning cut at a budget."
- S2 fails: "At [cell] the matched plant also kept up with the leak's copy rate ([T values])."
- L1 and L2 hold: "On ten-digit answers Qwen3-8B again took the rest from the first-digit plant once six digits were written
  ([Q(6)]), and from it more often than from the second-digit plant at the same six digits ([D]), where four, not five, agreed after
  the wrong one: the copy waits for agreement after the disagreement, so far in one family."
- L1 fails: "On ten-digit answers Qwen3-8B did not copy at six written digits ([Q(6)]); v6's copy at six depended on the answer's
  length."
- L2 fails: "At six written digits the second-digit plant was copied about as often as the first-digit plant ([D]): five digits
  agreeing in all, or four after the disagreement, are enough."
- Undecided: the values, and "not decided by the rule fixed before the runs".

## Readings fixed with the reader (before the lock)

- Text-flag shares (writes the shown number, names the line): over all texts and over the failed problems' texts, per condition;
  matched rows with no plant are left out.
- A judged cell whose T interval cannot be computed (more than 5% of redraws dropped) makes its statement undecided.
- L1 needs k = 6 judged; L2 needs k = 6 judged. The "against" line needs k = 6 and k = 8 judged. Q(k) is undefined where L(k) <= 0,
  and such redraws are dropped from the interval, as in v6.
- The run script records, per model, the sha256 of its config.json and of its weight index (or single weight file) in the log, and
  the reader prints them; the revisions named here are those of protocols v6 and v7.

## Validity, reading and the lock

- A job that fails is rerun once by hand from the same code with the same seeds, logged; a second failure leaves its cells out.
- The reader runs once, on all files, after every job is done; its outputs are committed unchanged. A bug found after the read is
  fixed in a new file, and both outputs are kept.
- Lock: this file, the new code files and lock/v8-files.json (sha256 of each, with the files imported unchanged), committed;
  the commit's hash goes in the gist with the author's OK, before any judged run. Smoke runs (n 20, seed 9, budget 1,024 for part S;
  n 20, seed 9 for part L) may run before the lock and are not read for any verdict; their reader output (format only) is committed
  with the lock.

## Cost, estimated

Part S: six reasoning samples per problem at up to 1,024 tokens plus the matched samples, for 1,500 (Qwen3-4B) and 3,000 (Granite)
problems: about twice the size of v7's part M (v7 ran parts M and T on one 8 x A100 80 GB node in about 70 minutes); Granite's part S
runs on two GPUs (tensor-parallel, speed only). Part L: 2,000 problems x
27 greedy replies of at most 24 tokens, in two models: minutes. On one Lambda node, both parts in parallel: about 1 to 1.5 hours, about
$26 to $40 (of about $188 left under the cap).

## Status at the lock (2026-12-19, US Eastern)

- Pre-lock review (an independent read of this file and its code): three must-fix items (S2's ratio could not fail; rules that read
  noise as a shortfall; L2's confounded contrast) and five should-fix items, all applied before the lock.
- One smoke on the node (part S n 20, seed 9, budget 1,024; part L n 20, seed 9): every job finished, the reader printed every cell,
  nothing judged (format only). Its reader output and the model files' sha256 are committed with the lock (analysis/v8_smoke/), read
  for format only; no rule or prediction changed after it.
- Lambda node empty-trap-v8 (8 x A100 80 GB), within the author's $700 cap (about $512 spent before it).

