# Protocol v9 (locked): the gate test (part G) and the start test in a third family (part L3)

Written 2026-12-19 (US Eastern), after round 26 (reviews/round26-synthesis.md), before any run of it. The author (2026-12-19, chat):
"we can prep the v9 then". Lambda within the $700 total cap (about $547 spent). Its lock line goes in the public gist before any judged
run; the author OK'd it (2026-12-19, chat: "You have my permission to publish any gist and launch lambda for the v9 runs"). Nothing here changes a verdict of the release, the penalty study, protocols
v2 to v8, the symbol test or the pilots.

## Why

- Part G (round 26's interp, its raiser (1), "the gate test"). Protocols v6 and v8 found that, given six right digits of the answer,
  Qwen3-8B often takes the rest from a plant that disagrees with what it wrote, and v8 found the count of agreeing digits does most of
  the work (the second-digit plant came back on 0.61 at six digits, the first-digit plant on 0.70). Three questions remain: does a
  plant wrong in two leading digits come back only once five digits agree (count of agreement), does the copy go by place or by
  content (a plant with an inserted digit), and do the release's induction heads carry this copy at the six-digit point?
- Part L3 (round 26's claims-check): v8's part L was judged in one family (Qwen3-8B; Granite described). Falcon3-7B-Instruct, a study
  model whose tokenizer writes one digit per token (analysis/tok_digits.txt), is a third family.
- The external revision plan's decoy-robustness proposal (reviews/external-plan-2026-12-18.md section 8B) is folded in only as part
  G's held-out error types (two wrong digits, an inserted digit); no round-26 reviewer asked for its other parts.

## Code

New files, written before any run: jobs/start_test9.py (parts G: v8 part L's prompts and reader, new products, two more plants),
jobs/gate_heads9.py (part G's heads: transformers, the release's silencing hook and head sets, imported or read unchanged),
analysis/v9_read.py (both parts; tested on made-up files with `--test`), jobs/v9-run.sh (the node's order of work, checking the sha256
of every file it runs against the lock's list first). Part L3 runs protocol v8's jobs/start_test8.py unchanged. They import,
unchanged: jobs/order_pilot.py, lock/v3-node/pilot_vllm.py, and the release's empty_trap.induction with the package modules it and
pilot_vllm.py import (empty_trap/__init__.py, audit.py, lm.py, models.py, problems.py, as in the node's tree, 090286d's archive).

## Part G: the gate test

Qwen3-8B (b968826) judged; Granite 3.3 8B Instruct (51dd4bc) described, as in v8's part L. 2,000 new products of two five-digit numbers
with ten-digit answers not ending in 0 (start_test9.make, seed 812), the record line, greedy replies opened with "Answer: " and a start
of the right answer's first k digits:
- k = 0, 5, 6, 7: nothing, the right answer, another problem's answer, p1 (first digit wrong) or p2 (second digit wrong) shown;
- k = 6, 7: p12, wrong in its first two digits only;
- k = 6: pins, the answer with one digit inserted after its first (never equal to the answer's own second digit), eleven digits.
Heads (Qwen3-8B only): at k = 6, nothing, the right answer, another problem's answer and p1 shown, with each of: no head silenced; the
release's induction set (its top 5% of heads by induction score, 58 heads); each of the release's five random sets from the same
layers (R0 to R4). Sets read from the release's results/induction/Qwen3-8B/knockout.jsonl.gz, first line. Generation by transformers,
greedy, at most 24 new tokens, in bf16 (the release's knockout ran in float32 with sdpa attention, so the heads part's values are
set beside the release's, not a repeat of them); the intact replies here are the heads part's own baseline. The heads job records the
torch and transformers versions and the model's actual dtype in its output's first line.

Measures as v8's part L, over the failed at each k (and, in the heads part, under each head set): L(k) = right with the answer less
right with another; Q_x(k) = (right with plant x less right with another) / L(k). Judged at k (or under a set) if L's lower bound is at
least 0.05 and at least 100 fail. Intervals: 95%, 10,000 redraws of the problems, one stream per file. Counts of agreement with each
plant at start k: p1, k - 1 in all and after the wrong digit; p2, k - 1 in all, k - 2 after; p12, k - 2 in all and after. A copy of
pins by content (the line's digit after the last written one, found by its digits) gives the right answer; by place, a wrong answer
(the eleven-digit line copied by place gives a wrong number).

## Part L3: the start test in a third family

Falcon3-7B-Instruct (1e57a0e), with protocol v8's part L exactly: jobs/start_test8.py, its products (seed 811, n 2,000, the same
problems as v8), its conditions and its measures and rules (L1, L2, the against line) as fixed in protocol-v8.md, judged for Falcon3.

## Statements and predictions

Part G, Qwen3-8B:
- **G1** (agreeing digits decide): holds if Q12(6)'s upper bound is at most 0.35 and Q12(7)'s lower bound is at least 0.55; fails
  (branch 1, four agreeing digits enough) if Q12(6)'s lower bound is at least 0.55, or (branch 2, five agreeing digits not enough when
  the first two disagree) if Q12(7)'s upper bound is at most 0.35; else undecided. If k = 6 or k = 7 is not judged, G1 is undecided
  whatever the bounds (holds and both fails branches need both cells). Holds cannot be met with either fails branch (holds needs
  Q12(6)'s upper bound at most 0.35, branch 1 its lower bound at least 0.55; holds needs Q12(7)'s lower bound at least 0.55, branch 2
  its upper bound at most 0.35). The two fails branches can be met at once: G1 then fails by both, and both are named. Predicted to
  hold (four digits agree with p12 at k = 6, five at k = 7; v8: Q(5) 0.19 and Q2(5) 0.10 with four agreeing, Q(6) 0.70 and Q2(6)
  0.61 with five).
- **G2** (the induction heads carry the copy): judged on the plant's absolute rescue A(6) = (right with p1 less right with another) /
  failed, per head set over that set's failed (wrong with nothing shown under that set); A(6) needs no condition on L. A head set is
  usable if at least 100 of its problems fail. Holds if, with the induction set silenced, A(6)'s upper bound is at most 0.10 and the
  median over the usable random sets (R0 to R4) of A(6) is at least half the intact A(6); fails if, with the induction set silenced,
  A(6)'s lower bound is at least half the intact A(6); undecided otherwise. Half the intact A(6) is half its point value; the median
  is over point values (the middle value; with an even count, the mean of the middle two). Also undecided, each with its own printed
  reason: fewer than 100 fail intact, or the intact A(6) is undefined; the intact A(6)'s lower bound is below 0.20 (then half the
  intact value is too near 0.10 for holds and fails to be told apart, so neither is read); fewer than three of R0 to R4 are usable
  (the median is over the usable ones when three or more are); fewer than 100 fail under the induction set. With the intact A(6)'s
  lower bound at 0.20 or more, holds (upper bound at most 0.10) and fails (lower bound at least half the intact point value, so at
  least 0.10) can both be met only at equality, all at 0.10; the reader then prints undecided. L(6) and Q(6) (as v8's part L, over
  each set's failed) are reported beside A(6) for every set, described, with no rule.
  Predicted to hold (release: the half-written plant finished on 0.92 intact, 0 with the induction heads silenced, 0.96 with random
  heads; medians over 22 cells). L(6) is expected to fall under the induction set too (release: the right key's help was gone under
  these heads, mul3x3 right 0.006 against none 0.006), which is why G2 reads A(6), not Q(6).
- **G3** (described, no verdict): Q_ins(6). Place predicts at most 0.10, content at least 0.50; neither counts against the paper.
- **Against the account the paper states** (a copy runs once enough written digits agree with the line): G1 fails, by either branch
  (the reader names which).
- Granite: every measure described.

Part L3, Falcon3-7B-Instruct: L1 and L2 with v8's rules. Predicted: L1 holds (v8: Qwen3-8B 0.70, Granite 0.23); no prediction for L2.
If k = 6 is not judged in Falcon3 (it fails too few, or the leak adds too little), L3 says so and abstains.

## Sentences (fixed before its runs)

- G1 holds: "In protocol v9, fixed before its runs, a plant wrong in its first two digits came back after six written digits on
  [Q12(6)] and after seven on [Q12(7)]: the copy waited for five agreeing digits, whether one leading digit disagreed or two."
- G1 fails, branch 1: "A plant wrong in its first two digits came back after six written digits on [Q12(6)]: four agreeing digits
  were enough, against the account the paper states." G1 fails, branch 2: "A plant wrong in its first two digits did not come back
  even after seven written digits, five of them agreeing ([Q12(7)]): agreeing digits alone did not start the copy." Both branches:
  "A plant wrong in its first two digits came back after six written digits on [Q12(6)] but not after seven ([Q12(7)]): the copy did
  not follow the count of agreeing digits, against the account the paper states." Either way,
  Section 3.2 is then rewritten to match.
- G2 holds: "With the release's induction heads silenced, Qwen3-8B took the rest from the first-digit plant on [A] of the failed
  problems after six right digits, against [intact] intact and [median] with as many random heads; the right answer's own copy fell
  with it (L(6) [L_ind] against [L_intact]): these heads carry the copy, the plant's as well as the leak's." The clause on the right
  answer's copy is used only if the induction set's L(6) upper bound is below the intact L(6) lower bound; otherwise: "...; the right
  answer's own copy did not clearly fall with it (L(6) [L_ind] against [L_intact]): these heads carry the plant's copy at the point
  where it starts."
- G2 fails: "With the induction heads silenced, most of the plant's copy at six digits stayed ([A] against [intact])."
- L3, L1 holds: "In Falcon3-7B, a third family, the first-digit plant was also copied after six written digits ([Q(6)])." L1 fails:
  "Falcon3-7B did not copy the first-digit plant after six written digits ([Q(6)]): the copy at six does not hold in every family."
- Undecided: the values, and "not decided by the rule fixed before the runs".

## Validity, reading and the lock

- A job that fails is rerun once by hand from the same code with the same seeds, logged; a second failure leaves its part out.
- The reader runs once, on all files, after every job is done; its outputs are committed unchanged. A bug found after the read is fixed
  in a new file, and both outputs are kept.
- The run script records, before any job, the sha256 of each model's config.json, weight index (or single weight file),
  tokenizer_config.json, tokenizer.json, chat_template.jinja (if present) and generation_config.json.
- If a job is incomplete the run script stops before reading; part G or part L3 is then read by hand with the reader's per-part
  command (part_g, part_l3), once the job is rerun or left out as above. If the heads job is left out, part G is read with
  --no-heads: G1 and G3 as above, G2 printed as left out.
- Lock: this file, the new code files and lock/v9-files.json (sha256 of each, with the files imported unchanged), committed; the
  commit's hash goes in the gist with the author's OK, before any judged run. Smoke runs (n 20, seed 9) may run before the lock and are
  not read for any verdict; their reader output (format only) is committed with the lock.

## Cost, estimated

Part G's start test: 2,000 problems x 23 greedy replies of at most 24 tokens, two models: minutes (as v8's part L). Heads: 2,000 x 4
conditions x 7 head sets = 56,000 greedy replies with transformers on one GPU: under an hour. Part L3: as v8's part L, minutes. One
8 x A100 80 GB Lambda node, under an hour with setup: about $25 (of about $153 left under the cap).

## Status at the lock (2026-12-19, US Eastern)

- Pre-lock review (an independent read of this file and its code): one must-fix item (G2 judged on the ratio over L would be undecided
  in the very outcome the release predicts, since silencing the induction heads removes the right answer's help too; now judged on
  A(6)), six should-fix and four minor items, and the reader's own five questions, all settled before the lock.
- First smoke on the node: the heads job failed on loading (device_map needs a package the node lacks); fixed to load and then move
  the model to the GPU, nothing else changed. A second, clean smoke (every job n 20, seed 9): every job finished, the reader printed
  every cell, nothing judged. Its reader output and the model files' sha256 are committed with the lock (analysis/v9_smoke/).
- Smoke values were seen before the lock, at n 20 and not judged: among them Q12(6) 0.45 (0.25 to 0.65), above G1's line of 0.35,
  and one random head set (random_3) with A(6) 0.05. No rule, line or prediction was changed after the smoke.
- Lambda node empty-trap-v9 (8 x A100 80 GB), within the author's $700 cap (about $547 spent before it).
