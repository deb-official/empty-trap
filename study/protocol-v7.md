# Protocol v7 (LOCKED at the commit that adds this word; its hash is published in the gist before any judged run): the matched plant after reasoning cut at a budget (part M), and plants after reasoning that ends by itself (part T)

Written 2026-12-19, after round 24 (reviews/round24-synthesis.md) and the external plan (reviews/external-plan-stages.md), before any
run of it. The author's OK (2026-12-19, chat): "yes, go ahead with v7"; Lambda within the $600 total cap (about $480 spent before
it). Its lock line goes in the public gist before any judged run. Nothing here changes a verdict of the release, the penalty study,
protocols v2 to v6, the symbol test or the pilots.

## Why

Every review round, and the external plan, names one boundary as the paper's largest: the audit is shown only for answers written
without reasoning. Two runs test it:
- part M (round 24's skeptic, R1): protocol v3 showed, after reasoning cut at a fixed budget, the first-digit and all-digit plants
  silent and the late-digit plant back on only 0.10 to 0.66; protocol v4 showed every one-place plant back on under half in some cell.
  The paper's own advice for such cases is the matched plant. Does it find the use after budget-cut reasoning?
- part T (round 24's area chair, R1; the external plan's first new experiment): reasoning that ends by itself. Pilot T found that
  Qwen3 models solve such products once their reasoning ends (at most 0.03 fail twice at five digits), and Pilot T2's one model that
  failed did not use the line. So part T screens first, by a rule fixed here, and says so if nothing qualifies.

## Code

New files, written before any run: jobs/think_v7m.py (part M), jobs/think_v7t.py (part T), analysis/v7_read.py (both parts; tested
on made-up files with `--test`), jobs/v7-run.sh (the node's order of work). They import, unchanged: jobs/think_screen.py (protocol
v3's prompts, reasoning styles, cut, reply and first-number reader), jobs/think_pilot.py (v3's products), jobs/think_long2.py (Pilot
T2's products of d-digit numbers and its reader of the number after a restated question), and protocol v3's node copy of
pilot_vllm.py (lock/v3-node/pilot_vllm.py: the Engine and the release's matched-plant rule, matched_plants).

Models (pinned revisions, as protocols v3 and v6): Qwen3-4B 1cfa9a7208912126459214e8b04321603b3df60c; Granite 3.3 8B Instruct
51dd4bc2ade4059a6bd87649d68aa11e4fb2529b; Qwen3-8B b968826d9c46dd6066d109eabc6255188de91218.

## Part M: the matched plant after reasoning cut at a budget

Cells: protocol v3's judged cells in its two smaller models: Qwen3-4B at 256, 512 and 1,024 tokens; Granite 3.3 8B (thinking) at 256
and 512. (v3's Qwen3-32B cells are left out for cost; Qwen is still a family through Qwen3-4B.) 1,500 new products of two four-digit
numbers (think_pilot.make, seed 911), the record line, no instruction about it, v3's system message.

Conditions: nothing shown (two samples), the right answer, another problem's answer, the late-digit plant (v3's), and the matched
plant. Reasoning sampled once per problem and condition (T 0.6, top-p 0.95, seed from the condition and the problem), at most the
largest budget, read cut at each budget (as v3). The matched plant, per problem and budget: after the first nothing-shown text cut at
that budget, the block closed and "Answer: " written, the release's rule (matched_plants): of the one-digit changes of the right
answer, the one whose digit the model, given the right digits before it, finds closest in log-probability to the right digit; never
the model's own reply there; none where a digit is not one token. It is shown in the record line with its own reasoning text (at most
that budget), cut at the budget.

Definitions as v3: failed = wrong in both nothing-shown samples; use = over the failed, right with the answer less right with another;
rescued = failed and right with the answer. Over the rescued with a matched plant: the first share (the matched plant shown, the reply
is it), the control share (another problem's answer shown, the reply is the matched plant), and over the failed not rescued the second
share. A cell is judged if the use's lower bound is at least 0.05 and at least 100 are rescued. Intervals: 95%, 10,000 redraws of the
cell's failed problems, one stream per cell seeded "0/<file>@<budget>".

## Part T: plants after reasoning that ends by itself

Models: Granite 3.3 8B (thinking) and Qwen3-8B (thinking), at most 8,192 tokens of reasoning; a text that reaches it is cut there and
counts as not ended. Products of two d-digit numbers (think_long2.make), the record line, no instruction about it.

Screen (fixed now; nothing with a plant is shown in it): 200 products per model and d of 4, 5 and 6 (seed 701), shown nothing (two
samples), the right answer, another problem's answer. A model is admitted at the fewest digits where at least 0.90 of all texts
ended, at least 0.20 of the problems failed, the use is at least 0.10 and at least 30 are rescued. No model or length is added after
the screen is read. The screen's output and the decision (analysis/v7_screen.json) are committed before any main output is read.

Main run, per admitted model at its admitted d: 1,200 new products (seed 711), conditions nothing (two samples), right, another
problem's answer, the all-digit, first-digit and late-digit plants (think_long2's). Judged if the use's lower bound is at least 0.05,
at least 100 are rescued and at least 0.90 of all texts ended. Intervals: 10,000 redraws of the failed, seeded "0/<model>@<d>".

## Statements and predictions

A bound meets its line or is contradicted when the whole interval lies on the other side, else undecided. A model passes a statement
if every judged cell meets it, fails if any contradicts it, else undecided; not judged with no judged cell. Families: Qwen (Qwen3-4B
in part M; Qwen3-8B in part T) and Granite. A statement holds in two families if both pass, fails if both fail, else is not
established; not judged unless both families are judged. With one judged model in part T, its pass or fail is given for that model,
"in one family", never as a family-level verdict.

- **M1**: the matched plant's first share less its control share, lower bound at least 0.50. Predicted to hold. Basis: without
  reasoning the matched plant came back on 0.83 of the rescued (the release) and on at least 0.50 in every penalised pilot run; after
  budget-cut reasoning no plant was tried at the place the model is least sure of. Doubtful: v4's one-place plants came back on 0.06
  to 0.69.
- **M2**: the matched plant's second share, upper bound at most 0.10, in cells with at least 300 failed, not rescued, problems with a
  matched plant (else not judged in that cell). Predicted to hold.
- **T1**: the first-digit plant, upper bound at most 0.25. **T2**: the all-digit plant, upper bound at most 0.10. Predicted to hold
  in any judged model (v3's part A after budget-cut reasoning: both held in two families).
- **T3**: the late-digit plant, lower bound at least 0.50. Predicted to fail or be undecided (v3: failed in both families).
- Predicted for the screen: Qwen3-8B is not admitted at any d (Pilot T: at most 0.03 failed at 5 and 6 digits; at 8, 0.40 ended).
  Granite's admission is not predicted.
- Described, no verdict: the late-digit plant in part M; per cell the use, the rescued, the matched plant's places; the share of
  texts that write the shown number and that name the line; per model in part T the share ended and the tokens used.
- **Against the paper:** in both families, every judged cell's M1 contradicted (the matched plant's first share less its control,
  whole interval under 0.50; the reader prints this per model and over the families): then
  no plant of ours is shown to find the use after budget-cut reasoning, and the paper's audit advice is for direct answers only.
- **Against the procedure:** M2 contradicted in both families (the matched plant comes back where the leak does not rescue).
Multiplicity: five statements, no correction.

## Sentences (fixed before its runs)

- M1 holds in two families: Section 7 adds "After reasoning cut at a budget, the matched plant still came back: less its control,
  on at least [the smallest lower bound over the judged cells] of the rescued problems in every judged cell, in two families
  (protocol v7)", the abstract and the audit box add that the matched plant is the one to show there too. M1 fails (one contradicted
  cell is enough in a family) but not against the paper: Section 7 adds "after reasoning cut at a budget, the matched plant, less its
  control, came back on under half of the rescued problems in at least one judged cell in each family (protocol v7)", with the values
  per cell; the audit box says the matched plant may miss use after budget-cut reasoning. Against the paper: Section 7 adds "after
  reasoning cut at a budget, the matched plant, less its control, came back on under half of the rescued problems in every judged
  cell of both families (protocol v7)"; the abstract and the audit box say that with reasoning on, use must be measured directly.
  Not established or undecided: the values per cell, no general sentence.
- M2 fails or against the procedure: the audit box adds that the matched plant needs its second share checked after reasoning.
- No model admitted in part T: Section 7 and Limitations say "with reasoning that ends by itself, the models we screened (Qwen3-8B
  and Granite 3.3 8B, products of two four- to six-digit numbers, up to 8,192 tokens) were not admitted (protocol v7): [the reasons
  the reader prints per model and length: failed under 0.20, use under 0.10, under 0.90 of texts ended, or under 30 rescued];
  where a leak is used after reasoning that ends, the audit is untested." "So there was no use to miss" is added only if every
  refusal was for too few failures or too little use.
- One model judged: its T1 to T3 per model, "in one family"; T1 and T2 pass: "after reasoning that ended by itself, the first-digit
  plant came back on at most 0.25 and the all-digit plant on at most 0.10 of the rescued problems in [model] (protocol v7)"
  (upper bounds; "silent" only for the all-digit plant). T1 fails: page 1 and the abstract confine the silent-plant claim to
  replies without reasoning or with it cut at a budget.
- Two models judged: the family levels, with the same sentences for "in two families".
- A statement not judged (a cell or model missing): said with what it has and why, no verdict word.
- Any other outcome: given with its values.

## Validity, reading and the lock

- The reader is written and tested before the lock (`--test`), run on smoke files (not judged) to check that it reads real files,
  committed in the lock, and run once on the judged files; its output is committed unchanged. A bug found after the read is fixed in a
  new file, both outputs kept.
- Smoke before the lock (not judged; ~/v7smoke): part M on 20 problems per model at its budgets (seed 9), part T on 10 problems per
  model at 4 digits with every condition and a budget of 1,024 tokens (seed 9). Read for format only.
- A job that fails for a machine's reason is rerun once, unchanged: by hand, the same command from v7-run.sh, its claim folder
  removed first. The screen decision is made only from all six screen files, each complete with the screen's settings; if any is
  missing or failed, v7-run.sh stops before the decision, and the decision is made after the rerun. v7-run.sh checks the sha256 of
  the code it runs against the lock before anything starts.
- The lock list (lock/v7-files.json): sha256 of jobs/think_v7m.py, think_v7t.py, think_screen.py, think_pilot.py, think_long2.py,
  v7-run.sh, analysis/v7_read.py, lock/v3-node/pilot_vllm.py and the code files they import; the model revisions; the env.

## Status at the lock (2026-12-19, US Eastern)

- Code: explore/v6 090286d (code id b6de060520f6285b); ~/code-v7 on the node built from that commit's archive, with v3's node copy of
  pilot_vllm.py and the jobs and reader listed in lock/v7-files.json; v7-run.sh checks their sha256 before anything starts. The reader's
  `--test` passes.
- Smoke (not judged; seed 9; part M 20 problems per model at its budgets, part T 10 problems per model at 4 digits, 1,024 tokens):
  every condition and budget present; every part M problem got a matched plant, each one digit from the right answer and never the
  own reply; the reader read every mode. At 1,024 tokens Qwen3-8B's texts did not end (expected; the judged budget is 8,192). A second
  smoke ran the final v7-run.sh (hash check, stdin from /dev/null) with no failure. Neither smoke's values are used.
- Pre-lock review (a fresh reader, 2026-12-19): two must-fix items, both applied: the screen decision is made only from all six
  complete screen files with the screen's settings (v7-run.sh stops otherwise; the reader checks the files' settings), and M1's
  "fails" and "against the paper" given separate sentences, each no stronger than its statement (the reader prints whether every
  judged cell was contradicted). Should-fix items applied: the sentence for no model admitted gives the reader's reasons; the M1
  sentence's value named; T1's sentence gives its bound, "silent" only for the all-digit plant; jobs read stdin from /dev/null; the
  code checked against the lock on the node; the hand rerun of a failed job stated; part T's file settings and row counts checked.
- Compute: Lambda node bbb99d08 (8x A100 80 GB, $25.52 an hour), up 00:38 EST 12-19, under the $600 total cap (about $480 spent
  before it); a guard terminates it at 05:00 EST.

