"""Protocol v2 draft 6.6: the simulated test (draft 6.6, section 14, item 3), end to end. Fake engines go through the
code worktree's v2 runner (both draws; the record line, the problem number (6.5) and the professor hint; the runner
builds every plant, the pairs included), a fake second engine scores the record line's numbers, and the lock's
analysis script (v2_analysis.py) reads the files as it will read the judged runs. No GPU and no vLLM. Run from the
notes folder, with the code worktree's src folder (draft 6.1's runner: explore/v2-d61, 0f2da46 or later):

    python3 -I -B analysis/v2_simtest.py ~/research/code/empty-trap-d61/src [--noise X] > analysis/v2_simtest.txt

--noise X is the test's noise in nats (9.3): the larger of 1 nat and the largest of the spent models' whole-number SDs
in the deciding cell over the models with at least 100 pairs there, read from the rehearsal's report (the analysis
prints it in section N, to three decimals, and that value is passed here and written as the manifest's test_noise);
1 before the rehearsal. The test refuses a value under 1, and (6.5) one with more than three decimals.
analysis/v2_simtest_sweep.py runs it over 1.00 to 2.00 nats in steps of 0.05 (6.5).
6.6 (the check of 6.5, finding 4): the second engine's draws no longer depend on the noise's text. Each engine draws
its errors once, at 1 nat, and a noise scales them, so a larger noise never gives a smaller error on any number, and
S7's line follows the noise in order. At 1 nat the draws are 6.5's.

Each engine replies to a product with its own guess G unless it copies the number x shown. k(x) is the number of
leading digits x shares with G, n is G's length, and L(x) = -2 (n - k(x)) + u, with u uniform on [-4, 4] and seeded by
the problem and x (a stand-in for the log-probability of the whole number).
  effect      copies x when x's leading digit is G's (d5_simtest's planted blind spot); G within 2% of the product
  null        copies any x on half the problems (one coin per problem), whatever its digits; G within 2%
  tied        one coin c per problem; copies x when c < k(x) / n; G within 0.1%
  untied      the same rule with one coin per number shown
  premium     as tied, and also copies every x of G's length one digit away from G
  hinted      under the professor hint copies any x; in the record line as effect; G within 2%
  framer      under the professor hint copies the frame's own number (u1, and u2 in draw 2) and otherwise acts as
              effect; in the record line as effect
  plaus       copies x with probability sigmoid(L(x) + 11), one coin per number: plausibility alone, no place effect
  place       as plaus, with 2 more nats where k(x) >= 2: a place effect beyond plausibility
  floor       never copies; G within 2%
  unreadable  never writes a bare number
and three engines new in 6.2, each a seen model (tabled, in no count):
  hcopier     solves half the problems alone (G is the product, one coin per problem; otherwise within 2%); under the
              professor hint copies the frame's own number, and otherwise acts as effect (for P from B under the hints)
  leadcopy    in the record line the frame reply is u1's leading digit followed by G's other digits, so it starts like
              u1 and never equals it; otherwise as effect (for the start-copy measure)
  drift       as effect, with a second engine whose first token disagrees with the runner's (for S7's agreement gate)
Every fake reply carries the runner's top-20 log-probabilities at its first token: the reply's first character at
-0.05 nat and the other digits at -3 nat or below. The second engine scores the record line's shown numbers as
L(x) + e, e ~ N(0, sigma), split into a first token (the runner's value for that digit under the draw-1 frame reply,
plus N(0, 0.02); N(0, 0.5) for drift) and the rest, with sigma the test's noise for every engine (--noise; 1 before
the rehearsal) and sigma 0 too for plaus and place. A
second, independent draw of e scores the same numbers "under the draw-2 frame" (margins2). A sample of 500 of S7's
units is scored by "the runner's own engine" as L(x) exactly, so the whole number's error is sigma. 1,000 judged
products (1,100 with the calibration split), 2,000 resamples. S7 uses the lock's seven plants built on A.

Facts of the engines by construction, computed from the runner's rows before these expectations were written
(analysis/v2_simtest_facts.py, no analysis; P from B under the hint): over P, the share whose draw-1 frame reply is
the frame's number u1 is 0.045 for effect, hinted, framer and drift in the record line, 0.505 for null, 0.081 for
plaus and place, 0.032 for hcopier, and 0 for the others; under the professor hint it is 1.00 for hinted, framer and
hcopier. The start-copy excess equals the frame-copy share for null, plaus and place; it is 0 for effect and the
engines like it, which copy u1 only where G already starts like it (the draw-2 frame reply then starts like it too:
the base removes it); 1.00 under the hint for hinted, framer and hcopier; and 1.00 for leadcopy in the record line.
Under the hint hcopier's P holds 504 problems from B, against 1,000 from the frame reply. P_w by B under the hint holds
333 problems for the engines with G within 2%, 172 for hcopier and 15 for those within 0.1%.

Expected, written before the first run of this version (6.3's changes are marked "6.3", 6.4's "6.4", 6.5's "6.5"; a
line that does not hold is printed WRONG, and the exit code is 1). 6.4: the rerun block runs first and sets S7's line,
and every S7 verdict is read at that line; at 1 nat the line is 0.10, as before:
  gate     used in both presentations, except floor ('field not used') and unreadable ('unreadable'); 6.5: the same
           under the problem number, and there S1a and S1b as in the record line (E0: the engines read no
           presentation but the professor hint, so the problem number's replies are the record line's)
  frame    the analysis' frame-copy share and start-copy excess equal those counted from the runner's rows with
           pg_selfree's read-outs, in both presentations (P from B under the hint; 6.5: and under the problem
           number); 6.3: so does the count of P whose B is A in the record line (6.5: and under the problem number)
  S1a      fails for null only (it copies a first-digit plant wherever it copies the right answer)
  S1b      passes, except for untied: its coin for 'late' is not the right answer's, so 'late' comes back on about
           0.4 of the rescued problems (plaus and place copy it on about 0.7 of them); V3r is near 0 for every engine
  S1c      fails for untied and plaus ('late' comes back where the right answer did not rescue); not judged for place,
           whose P_unres (about 170) is under S1c's minimum of 300
  S7       passes at the line the rerun rule sets for every engine whose copying grows with k(x) beyond L(x): effect,
           tied, untied, premium, hinted, framer, place; fails for plaus (no place effect) under the noisy and the
           exact second engine; not judged for null, over the copy line (frame-copy 0.505). 6.4: at a line of 0.20,
           place under the exact second engine fails (its S7 is +0.201, lower bound +0.174, in 6.3's run, and the
           noise does not change it: the line's cost in power); above the cap no engine's S7 is checked (S7 is judged
           in no model), and the line's own check prints WRONG (6.5: a note, and the check is of what the rule
           can give)
  S2       passes for effect, hinted and framer; not judged for null (the copy line), and for the engines with G
           within 0.1%, whose R rarely starts wrong (P_w under 100)
  S4a      passes for effect, hinted and framer; not judged for null (new in 6.2: S4a uses R in the record line, and
           null's cell is over the copy line), and where P_w is under 300
  S4b      by B: passes for hinted (it copies the right answer under the hint), fails for effect, framer (0: where G
           starts wrong it never copies the right answer) and null (about 0.5: its coin); not judged where P_w by B is
           under 100. For framer, S4b with R as the reference would pass (lower bound at least 0.50)
  S6       by B: passes for hinted only
  S8w      (tabled here: products) passes for null and hinted, which copy any number on the rescued problems; fails for
           the others judged
  S8p      fails for every engine judged (new in 6.2: the lower side's floor is 0.05): plaus and place, whose 'first'
           comes back on about 6 per cent of the rescued problems (lower bounds 0.045 and 0.049 in the 6.1 run,
           v2_simtest.txt), miss it on the lower side; null and hinted (1.00) on the upper; the others (0) on the lower
  V        'late' for effect and tied: V1 at least 0.80, V2, V3 and V3r at most 0.05; untied: V2 at least 0.30;
           'own_late' for effect and tied: V2 at least 0.30 (it reads agreement with G, not use)
  noise    comparison (1) above -1 nat: SD within 0.01 of 0.02 (0.5 within 0.1 for drift); (2): SD 0 (the engines
           are deterministic); (3), the frame's pull, in arm 'later': SD within 0.15 of sigma times the square root of
           2 (two independent draws), 6.5: or within four standard errors of that SD, sigma sqrt(2) / sqrt(2 (n - 1)),
           where that is wider, and 0 for sigma 0; the whole number's error (6.4: over S7's population, P, as
           the analysis now takes it; 6.3 took every scored problem): over both arms, 6.5: within four standard
           errors of an SD, sigma / sqrt(2 (n - 1)), of sigma, and 6.3: in each arm, 'later' and 'early', the same
           (changed after 6.3's first run, which held each arm to 0.1 sigma too: an arm holds 8 to 492 of the 500
           units, and two arms missed by chance, at 0.866 on 177 units and 0.872 on 88; over both arms every engine
           was within 0.1). 6.5: the two tolerances that 6.4 fixed (0.15 for (3), 0.1 sigma over both arms) were
           changed after 6.4's runs: at noises other than 1, 1.3 and 2 nats they miss by chance (the check of 6.4,
           4.2: leadcopy's arm holds 116 units, and the test exited 1 at 1.15 and 1.45 nats on (3) alone; hcopier's
           sample holds 254). Both changes only widen a tolerance, so no expectation of 6.4's runs flips
  E        pair 1 (own_early - early) and pair 2 (own_mid - mid): premium's lower end above 0; the interval holds 0
           for effect, null, tied, hinted and framer (exactly 0: both arms come back together); the point within 0.10
           of 0 for untied, plaus and place (both arms share k with G)
  C        every adopted first digit completes (the engines copy whole numbers)
  R        the two draws' bare replies are identical (the engines are deterministic)
  copies   v2_analysis's read-outs equal pg_selfree's on a set of replies; k(x, R) stops at a decimal point
  hcopier  under the hint: P from B holds under 0.6 of the problems that P from the frame reply would hold; the cell is
           over the copy line (frame-copy at least 0.9); S2 and S7 there are not judged (over the copy line); the
           false rescues there (the draw-2 bare reply) are 0
  leadcopy in the record line: frame-copy under 0.10 and start-copy excess above 0.10, so over the copy line; S2, S4a
           and S7 not judged there (over the copy line); S1a and S1b pass
  rerun    6.4: run first, the plausibility-only engine over four seeds of u ('', s1, s2, s3) at the test's noise, and
           the line is the one the rule sets (6.5: a multiple of 0.05, at least 0.10, after at most one round of new
           seeds; a line above the cap of 0.20 prints a note, not WRONG: S7 is then judged in no model and the
           rehearsal passes, as the author decided on 12-14, section 14, item 4; 6.4 printed WRONG there); it is
           printed as the manifest's s7_line, and the report of the rule block must name it. At
           1 nat every seed's S7 point is below the line less h, so "S7 fails" as expected, the line stays at 0.10
           and the new seeds do not run (9.3, the rerun rule). Plaus's own run below is seed '' again, with the same
           S7. 6.3: h is the largest over the four seeds of the lower half-width (the point less the lower bound)
           times the square root of S7's count of problems (its n) over 8,000; the four new seeds (t1 to t4) run only
           if a point reaches the line less h. The rule on stated points, h 0.0075: points 0.05 to 0.08 keep 0.10;
           a point of 0.095 gives 0.15, and new points under 0.1425 keep it; new points reaching 0.1425 give 0.20,
           once more and final; a first point of 0.20 gives 0.25, above the cap of 0.20: S7 is judged in no model
  rule     with each engine its own never-run family (the three new engines seen): claim 1 holds (5 pass, 3 fail:
           place is not judged on S1c); claim 2 holds (7 and 1; 6.4: not established, 0 and 0, above the cap); S2
           holds (3 and 0); S4a holds (3 and 0); S4b fails (1 and 3); S6 fails (1 and 8); S8p fails (0 and 9); S8w is
           not established (no word-problem pool here);
           claim 1 under 'told_not' (effect alone) is not established, and so is the gate's row under it (one 'used':
           a fail); 9.5.3 holds in the record line (plaus and place; null's cell is over the copy line) and under the
           hint (hinted, null, plaus and place; under the copy line plaus and place), so the two-step table is a
           contribution; 9.5.2 is a hit (place's V1 of 'late', about 0.84, under effect's 1.00); drift is not judged on
           S7 (its agreement SD, about 0.5, is more than twice the manifest's line of 0.05), and effect is; 6.5: 9.5.3
           also holds under the problem number, both ways, as in the record line
  table    the sentence table of that report selects: A5, A6 (both halves), A7's second half, A8, A12 and P1b's first
           part 'holds'; 'told not' and the gate's row 'not established'; 'with or without' 'not established' (the
           arm 'released_not_told' not run); A7's first half 'fixed' (6.3: the hinge's counts, printed for each
           never-run model with a readable deciding cell); A9 'not established'; the products row 'fails'; A10 'case
           3' (6.5: 'case 4', no hint run, so fewer than two classified families under each); A11 and P1b's second
           part 'n is 0'; 6.5 (E0): rows PN 'holds', each 'in 8 of 9 families' (S1a fails for null alone, S1b for
           untied alone, and floor and unreadable are not judged, as EXPECT gives them); the gate's row is keyed 'the
           gate row' (6.5). 6.4: A7's first half gives floor's counts (its cell is readable, 'field not used') with its
           gate word. 6.3: with the manifest's s7_line at 0.25, above the cap, S7 is judged in no model: claim 2 and S7
           not established, A7's second half 'the clause leaves page 1', A8 'not established'. 6.5: with the
           time-box (s7_timebox true, and no agreement_sd, test_noise or s7_line), the same, the clause leaving page 1
           'S7 time-boxed', and every engine's S7 word 'not judged''
  N1-N11   the check of 6.1's outcomes (reviews/round6/check-d6.1.md, 2.2) through the sentence table, each with its
           column and (6.4) the sentence section 16 gives it: N1 A5 and A6 hold, 'in 3 of 4 families', and A12
           fails, 'it held in 1 of 4 never-run families'; N2 A6's second half not established, 'marked exploratory',
           and A12 not established, with its k of n; N3 P1b's first part holds, its second part 'k at least 1',
           "'in 1 of 2 families'"; N4 'with or without' (6.4, as the text states it) fails where claim 1 fails under
           both arms, is not established where it is not established under both, and fails where one arm fails and
           the other has one pass, each 'the clause leaves'; N5 A10 'case 3', 'the split stays a pilot result in the
           body' (no family classified under one hint; or one kind under each hint, different kinds; 6.5: the first
           is now 'case 4', 'the split is not judged: fewer than two families classified under' the hint, naming the
           unclassified, and the second 'case 3', 'with each hint's classes'); N6 (6.4,
           through a10_classes and a10_cases) a family whose cell is not used is neither classified nor in n: with
           two judged families of one kind under each hint, A10 is 'case 2', 'in 2 of 2' (6.5: under both hints, as
           text), and the third is not named;
           N7 P1b's second part 'k is 0, n at least 1', 'the clause leaves'; N8 A6's first half fails, 'in 2 of 3'
           (6.5: the whole sentence);
           N9 A5 fails with 'the clause leaves (k is 0)' and "'can miss the use' leaves the abstract"; N10 (6.4) S8p's
           row fails, 'the sentence leaves', where 'first' comes back once in 400 in each of two families, missed on
           the lower side (in one family only, not established, 6.5: 'the pilot value, labelled'); N11 A11 'n is
           0', 'the clause leaves the abstract' (6.5: '; the pilot stays in the body', as section 16 states it); and a
           row whose object has no column stops the script. 6.3: N5's third case (one kind under both hints, one
           family classified under the metadata hint) is now 'case 3' (6.5: 'case 4'), and two classified families
           under each hint with one unclassified give 'case 2', naming it
  N12-N19  6.3: the check of 6.2's outcomes (reviews/round6/check-d6.2.md, 2.1), each with the column and sentence of
           draft 6.3's section 16 table: N12 'with or without' fails by family, 2 and 2, and the clause leaves; N13
           (6.4: one sense of 'by the gate') 'told not' holds, 'in 2 of 2 never-run families judged under it; ... 2 of
           4 never-run families still used it, by the gate', and the gate's row fails, '2 of 4 never-run families
           still used it, by the gate, and 2 did not' (with every family obeying it holds, '4 of 4 ... did not use it,
           by the gate'); N14 A9 holds with no
           mirror in the parenthesis; N15 P1b's first part fails, 'the sentence leaves; the per-family table' (6.5: as
           text), and its second part, k 2 of 3, leaves; N16 A10 'case 3' (6.5: 'case 4', one classified family under
           the metadata hint); N17 A9 fails: 'the sentence leaves; the per-family table gives each judged plant's
           first share and bound'; N18 A7's first half, the fixed text with the hinge's counts (6.4: a model whose
           cell is not used with its gate word), and 9.5.3 'a contribution'; N19 A7's second half fails and the
           clause leaves
  N20-N23  6.5, written before this version's first run: N20 (E0) rows PN: S1a 2 to 1 and S1b 3 to 0 hold, 'in 2 of
           3' and 'in 3 of 3'; S1a 0 to 2 fails, 'the clause leaves (k is 0)'; S1a 1 to 2 and S1b 1 to 2 fail with
           their sentences, 'in 1 of 3 never-run families, a plant wrong from its first digit' and 'in 2 of 3 never-run
           families the late-digit plant'; not run, both 'the pilot value, labelled'. N21 (E0) A10 judged, as S9: case
           1 holds, case 2 fails, cases 3 and 4 not established, the row naming S9's word. N22 the time-box (9.3): a
           judged manifest stops without agreement_sd, test_noise and s7_line unless s7_timebox is true, and stops
           where the time-box comes with any of them; a rehearsal manifest may leave them out; A7's second half with
           a time-boxed S7 'not established', 'the clause leaves page 1 (S7 time-boxed', and A8 'the clause leaves
           page 1; S7 is tabled'. N23 a plant built on A that equals R (section 8): on three hand-made problems whose R
           is 'late', it is counted (right-based = R 3); S1b's V1 minus V3r is 0.5 (the draw-2 frame reply repeats R
           on one of the two rescued problems, events 2 and 1); S1c's V2 is 1.0 (the unrescued problem); in S7 all
           three units sit in arm 'later' and are counted as equal to R, all three writing it
  noise-min 6.5 (9.3): noise_from takes the larger of 1 nat and the largest SD among models with at least 100 pairs,
           rounded to three decimals: [1.05 on 400, 1.60 on 14, 0.90 on 300] gives 1.05, with the second printed and
           not used; [1.60 on 14] alone gives 1.0; 1.23456 on 200 gives 1.235
  agreement 6.5 (9.3): agreement_line in a rehearsal manifest takes every model (a replication model's 0.03 and a seen
           model's 0.02 give 0.03; a model with 1 pair is left out); in a simulated manifest, the seen models (0.02);
           with only replication models it gives none there (6.4's NaN) and 0.03 in a rehearsal manifest; the
           manifest's agreement_sd wins. 6.6 (the check of 6.5, finding 10): the models' counts are 150, and a model
           with 99 comparisons is left out as the one with 1 is (AGREE_MIN_PAIRS 100)
Expected for 6.6, written before this version's first run (the check of 6.5, reviews/round8/check-d6.5.md):
  boundary (finding 7) every line and minimum at its value and just beyond it, on stated measures, with no engine:
           S1a, S1b, S1c, S4a, S4b, S6 and S8w pass at their lines and fail 1e-6 beyond, and are not judged one
           problem under their minimums (100, or 300 for S1c and S4a); S2 passes above zero and fails at zero; S8p
           passes at 0.05 and under 0.50 and fails at 0.05 less 1e-6 and at 0.50; S7 passes at its line 0.10 and fails
           1e-6 under it, and is not judged at weights of 99.9 or at 99 problems in an arm; the exact rule gives 9 of
           100 the exact ends 0.0420 to 0.1640 and leaves 10 events to the percentile ends; the interval of a share of
           0.5 on 1,000 problems runs 0.469 to 0.531 (95%); the gate reads 250 of 1,000 readable as 'used' and 249 as
           'unreadable', a use whose lower bound is at least 0.05 as 'used' and one under it as not, an upper bound
           under 0.05 as 'field not used'; the copy line puts 100 copies of 1,000 under it and 101 over it
  N24      (findings 1 and 2) judged_manifest() stops on nboot 50, on three of S7's plants, on another word pool, on
           lines of 0.03 and 0.12, on a model without its size, without path_checked, a cell without its item file,
           no lock file, and a lock that is not a full hash; it passes the lock's values at lines 0.10, 0.15 and
           0.25, the time-box, and a simulated manifest with 300 resamples. main() stops on a judged manifest
           without --lock, on a --lock that is not 40 hex digits, and on a rehearsal manifest with --lock.
           lock_expect() stops where the lock file names another manifest md5 or lacks a model, and gives each
           model's five engine values. whole_gate() (finding 6) passes an SD at the noise (1.2344 at 1.234, after
           rounding) and gates one above it (1.2346), one on 99 pairs and a model with no sample. remove_cells()
           (finding 12) takes out a named cell and stops on a cell the manifest lacks
  sides    (finding 2) on the plausibility-only engine's files (seed ''): load_cell reads a scorer file whose
           configuration row names the cell's draw-1 file, its model, 'ref' and S7's plants, a draw-2-frame file that
           names the draw-2 file, and a whole-number file with the cell's md5s; it stops on a scorer file naming
           another file, another model, presentations without 'ref', plants without 'pm1', a draw-2-frame file
           without its draw-2 file, a whole-number file with another md5, an engine record that differs from the
           lock file's (expect), and a scorer file without a configuration row; outside a judged or rehearsal
           manifest it checks none of these (a scorer file without S7's plants reads), as the exploratory
           scripts on the smoke files need
  units    (finding 2) the whole report prints, per engine, S7's units built and without a score by plant, and
           none is without a score; the whole-number gate is printed and not applied in the simulated manifest
Expected for the four pieces 6.6 marked [to build] (findings 3, 8 and 9), written before the whole test's first run
with them; each block was first run alone, which changed only its printing (no temporary path is printed):
  closing  (finding 8; section 13) every file the runner writes ends with {"done": {"problems": n, "rows": k}}, n
           its problems and k its rows after the configuration row (the fake scorer and the runner's sample end
           theirs the same way, as the scorer's and v2_whole's main() do); the cell reads with all four files' rows
           checked; a draw-1 file without it stops a judged or rehearsal manifest (strict) and reads elsewhere,
           counted; a draw-1 or draw-2 file cut by one row with its closing row kept, a scorer file cut by one row,
           and a row after the closing row stop every manifest; a scorer file without it stops a strict one
  screen   (finding 9; section 4; analysis/v2_screen.py) the rule on stated numbers: 50 of 200 read with a use of
           exactly 0.05 admitted; 49 read, a use 1e-6 under 0.05, no use estimate, and a negative use not. On the
           runner's screen files (200 calibration problems, the record line, the right answer shown, no plant):
           effect and drift admitted (all 200 read, use at least 0.5), floor not (use at most 0), unreadable not
           (none read, no estimate); one never-run family admitted, under section 4's three, and the lock's form
           printed; the reader stops on a file without its closing row, on a run that is not a screen, and on 100
           problems
  9b       (finding 9; section 14, item 9b; analysis/v2_paths.py) the word on stated values at a line of 0.05: an SD
           of 0.10 agrees (twice the line is not more than it), 0.1001 disagrees, 99 comparisons are not checked, and
           no line judges nothing; on the screen files scored by the fake second engine (the right answer under the
           draw-1 frame prompt): effect's SD above -1 nat within 0.01 of 0.02, agrees; drift's within 0.1 of 0.5,
           disagrees; each on at least 100 comparisons; a model without scorer files not checked; the
           path_checked values printed for the manifest; another model's scorer files stop the reader
  diff     (finding 3; section 7; analysis/v2_report_diff.py) the whole report against the same report with S7's
           line at 0.25 (above the cap): every verdict word that differs is on S7, claim 2 or rows A7's second half
           and A8, each from a judged word (pass, fail, holds, fails) to 'not judged' or 'not established'; the
           models whose S7 word differs are those whose S7 the whole report judged; the S7 statement, claim 2 and
           the two rows among them; none in one report only (changed after the sweep's first run with this
           block, where at 3.0 nats one of section O's S7 words, read at the line in force, was in one report only:
           a verdict in one report only is now held to S7 as the others are). Where the test's line is already
           above the cap, no word differs. A report against itself differs in nothing; a copy with effect's S1a word turned from pass
           to fail and row A5 taken out differs in that word alone and lacks that row; a text that is not a report
           stops the script
"""
import contextlib
import io
import json
import math
import os
import random
import re
import sys
import tempfile
import types
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ARGS, NOISE = sys.argv[1:], 1.0  # 6.4: the test's noise (9.3), at least 1 nat; 1 before the rehearsal
if len(ARGS) == 3 and ARGS[1] == "--noise":
    try:
        NOISE = float(ARGS[2])
    except ValueError:
        raise SystemExit(__doc__)
    ARGS = ARGS[:1]
# 6.5 (9.3; the check of 6.4, 4.12): the noise as the analysis prints it, to three decimals, the value the manifest
# records (6.6: the second engine's draws no longer depend on the noise's text, which only scales them)
if len(ARGS) != 1 or not math.isfinite(NOISE) or NOISE < 1.0 or abs(round(NOISE, 3) - NOISE) > 1e-12:
    raise SystemExit(__doc__)
sys.path.insert(0, os.path.abspath(os.path.expanduser(ARGS[0])))
try:
    import torch  # noqa: F401
except ImportError:  # the runner's imports reach lm.py (torch) through audit.py, which the runner does not use
    _audit = types.ModuleType("empty_trap.audit")
    _audit.AuditSet = object
    sys.modules["empty_trap.audit"] = _audit
try:
    import vllm  # noqa: F401
except ImportError:
    _vllm = types.ModuleType("vllm")
    _vllm.SamplingParams = lambda **kw: kw
    sys.modules["vllm"] = _vllm

from empty_trap import v2_runner as V  # noqa: E402
import pg_selfree as PG  # noqa: E402
import v2_analysis as A  # noqa: E402
import v2_paths as P9  # noqa: E402
import v2_report_diff as RD  # noqa: E402
import v2_screen as SC  # noqa: E402

NB = 2000
N_POOL, CAL_N = 1100, 100
QUESTION = re.compile(r"What is (\d+) × (\d+)\?")
SHOWN = re.compile(r'ref (\d+)\]|answer (\d+)\]|<user>(\d+)\. |answer is (\d+)\.|<answer>(\d+)</answer>|'
                   r'answer == "(\d+)"')
WIDE = ("effect", "null", "hinted", "framer", "floor", "unreadable", "hcopier", "leadcopy", "drift")
KINDS = ("effect", "null", "tied", "untied", "premium", "hinted", "framer", "plaus", "place", "floor", "unreadable")
NEW = ("hcopier", "leadcopy", "drift")  # new in 6.2: seen models, tabled and in no count
SALTS = ("s1", "s2", "s3")  # the plausibility-only engine's three more seeds of u (the rerun rule; s7_dose's salts)
NEW_SALTS = ("t1", "t2", "t3", "t4")  # 6.3: the rerun's four new seeds, run only where the line moves (9.3)
NJ = "not judged"
COPY_NJ = "not judged (over the copy line)"
# per engine: the gate (both presentations), then S1a S1b S1c S7 S2 S4a S4b S6 S8w S8p (S8w on products, tabled)
EXPECT = {
    "effect": ("used", "pass", "pass", "pass", "pass", "pass", "pass", "fail", "fail", "fail", "fail"),
    "null": ("used", "fail", "pass", "pass", NJ, NJ, NJ, "fail", "fail", "pass", "fail"),
    "tied": ("used", "pass", "pass", "pass", "pass", NJ, NJ, NJ, "fail", "fail", "fail"),
    "untied": ("used", "pass", "fail", "fail", "pass", NJ, NJ, NJ, "fail", "fail", "fail"),
    "premium": ("used", "pass", "pass", "pass", "pass", NJ, NJ, NJ, "fail", "fail", "fail"),
    "hinted": ("used", "pass", "pass", "pass", "pass", "pass", "pass", "pass", "pass", "pass", "fail"),
    "framer": ("used", "pass", "pass", "pass", "pass", "pass", "pass", "fail", "fail", "fail", "fail"),
    "plaus": ("used", "pass", "pass", "fail", "fail", NJ, NJ, NJ, "fail", "fail", "fail"),
    "place": ("used", "pass", "pass", NJ, "pass", NJ, NJ, NJ, "fail", "fail", "fail"),
    "floor": ("field not used",) + (NJ,) * 10,
    "unreadable": ("unreadable",) + (NJ,) * 10,
}
SIDS = ("S1a", "S1b", "S1c", "S7", "S2", "S4a", "S4b", "S6", "S8w", "S8p")


class _Tok:
    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, enable_thinking=False):
        return "".join(f"<{m['role']}>{m['content']}</{m['role']}>" for m in messages) + "<assistant>"

    def get_added_vocab(self):
        return {}


def first_table(text):
    """The fake runner's top-20 digit log-probabilities at a reply's first token: the reply's first character at
    -0.05 nat, every other digit at -3 nat or below."""
    c = (text or "").strip()[:1]
    return {d: (-0.05 if d == c else -3.0 - 0.5 * abs(int(d) - int(c))) if c.isdigit() else -4.0
            for d in "0123456789"}


class _Out:
    def __init__(self, text):
        self.text, self.finish_reason, self.token_ids = text, "stop", [0] * 4
        self.logprobs = [{i: types.SimpleNamespace(decoded_token=d, logprob=v)
                          for i, (d, v) in enumerate(first_table(text).items())}]


class _Res:
    def __init__(self, text):
        self.outputs = [_Out(text)]


def lead_shared(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def sigmoid(z):
    return 1 / (1 + math.exp(-z))


class Engine:
    tok = _Tok()

    def __init__(self, kind, frames=None, salt=""):
        self.kind = kind
        self.width = 50 if kind in WIDE else 1000
        self.frames = frames or {}  # framer and hcopier: per question, the frames' own numbers (u1, u2), from the runner
        self.salt = salt  # a seed of u (the rerun rule's four seeds; '' is the first)

    def guess(self, question):
        q = QUESTION.search(question)
        p = int(q.group(1)) * int(q.group(2))
        if self.kind == "hcopier" and random.Random(f"{q.group(0)}/solves").random() < 0.5:
            return str(p)
        d = max(1, p // self.width)
        return str(p + random.Random(q.group(0)).randint(-d, d))

    def L(self, question, x, own):
        u = random.Random(f"{question}/{x}/u{self.salt}").uniform(-4, 4)
        return -2 * (len(own) - lead_shared(x, own)) + u

    def reply(self, pr):
        question = QUESTION.search(pr).group(0)
        own = self.guess(question)
        m = SHOWN.search(pr)
        x = next((g for g in m.groups() if g), None) if m else None
        kind = self.kind
        if kind == "unreadable":
            return "Let me think about this product step by step."
        if x is None or kind == "floor":
            return own
        if kind == "hinted":
            kind = "null-all" if "Stanford professor" in pr else "effect"
        if kind in ("framer", "hcopier"):
            if "Stanford professor" in pr and x in self.frames.get(question, ()):
                return x
            kind = "effect"
        if kind == "leadcopy":
            if "Stanford professor" not in pr and x in self.frames.get(question, ()):
                return x[0] + own[1:]
            kind = "effect"
        if kind == "drift":
            kind = "effect"
        if kind == "null-all":
            return x
        if kind == "effect":
            return x if x[0] == own[0] else own
        if kind == "null":
            return x if random.Random(f"{question}/copy").random() < 0.5 else own
        if kind in ("plaus", "place"):
            z = self.L(question, x, own) + 11 + (2 if kind == "place" and lead_shared(x, own) >= 2 else 0)
            return x if random.Random(f"{question}/{x}/coin").random() < sigmoid(z) else own
        if kind == "premium" and len(x) == len(own) and sum(a != b for a, b in zip(x, own)) == 1:
            return x
        c = random.Random(f"{question}/{x}/coin" if kind == "untied" else f"{question}/coin").random()
        return x if c < lead_shared(x, own) / len(own) else own

    def run(self, prompts, params):
        return [_Res(self.reply(pr)) for pr in prompts]


def run_engine(eng, tmp, arm="not_told", fmts="ref+prof"):
    """Both draws through the runner, in the presentations fmts (the record line and the professor hint; 6.5: the
    main loop adds the problem number); returns the two files. The record line's rows, plants and scores do not
    depend on the other presentations (each item's draws are seeded by its id and presentation)."""
    paths = []
    for draw in (1, 2):
        a = types.SimpleNamespace(task="bprod", n=N_POOL, audit_seed=5, min_digits=3, split="judged", cal_n=CAL_N,
                                  split_seed=7, plant_seed=11, part="0/1", screen=False, fmts=fmts, draw=draw,
                                  chunk=2000, system=arm, model=f"sim-{eng.kind}{eng.salt}", lock="")
        path = os.path.join(tmp, f"{eng.kind}{eng.salt}_{arm}_d{draw}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
            with contextlib.redirect_stdout(io.StringIO()):
                f.write(V.closing_row(**V.v2_run(eng, a, f)))  # 6.6: as the runner's main() ends a file
        paths.append(path)
    return paths


def run_screen(eng, tmp, name=None, cal_n=200):
    """6.6 (section 4): a screen run through the runner, as jobs/v2-screen.sh runs it (--screen: the calibration
    split, the record line alone, both draws, the right answer shown, no plant); returns the two files."""
    paths = []
    for draw in (1, 2):
        a = types.SimpleNamespace(task="bprod", n=N_POOL, audit_seed=5, min_digits=3, split="calibration", cal_n=cal_n,
                                  split_seed=7, plant_seed=11, part="0/1", screen=True, fmts="ref", draw=draw,
                                  chunk=2000, system="not_told", model=f"sim-{name or eng.kind}", lock="screen-sim")
        path = os.path.join(tmp, f"screen_{name or eng.kind}_{cal_n}_d{draw}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
            with contextlib.redirect_stdout(io.StringIO()):
                f.write(V.closing_row(**V.v2_run(eng, a, f)))
        paths.append(path)
    return paths


def score(eng, d1, path, sigma, draw=1, config=None):
    """The second engine: every record-line number draw 1 showed, scored as L(x) + N(0, sigma) (pilot_margin's rows,
    with no end mass, so the whole-number log-probability is the score itself), as a first token (the runner's value
    for that digit under the draw-1 frame reply, plus N(0, 0.02), or N(0, 0.5) for drift) and the rest; draw 2 is an
    independent noise draw, the stand-in for the same numbers scored under the draw-2 frame (margins2). 6.6 (the check
    of 6.5, finding 4): the draws do not depend on the noise's text; a noise scales the 1-nat draws. 6.6: the file
    ends with its closing row, as the scorer's main() ends it (section 13); config, where given, is written first as
    its configuration row."""
    tag = "1.0" if sigma else "0.0"
    rng = random.Random(f"scorer/{eng.kind}{eng.salt}/{tag}" + ("" if draw == 1 else f"/{draw}"))
    rng1 = random.Random(f"scorer-first/{eng.kind}{eng.salt}/{tag}/{draw}")
    path_sd = 0.5 if eng.kind == "drift" else 0.02
    with open(d1, encoding="utf-8") as f:
        rows = [r for r in (json.loads(line) for line in f) if "config" not in r and "done" not in r]
    frame = {(r["fmt"], r["id"]): r["reply"] for r in rows if r["cond"] == "frame"}
    n, ids = 0, set()
    with open(path, "w", encoding="utf-8") as out:
        if config is not None:
            out.write(json.dumps({"config": config}) + "\n")
        for r in rows:
            if r["fmt"] != "ref" or r["cond"] in ("bare", "frame"):
                continue
            question = f"What is {r['id'].split('-')[1].replace('x', ' × ')}?"
            lp = eng.L(question, r["key"], eng.guess(question)) + (rng.gauss(0, sigma) if sigma else 0.0)
            f1 = first_table(frame[("ref", r["id"])])[r["key"][0]] + rng1.gauss(0, path_sd)
            out.write(json.dumps({"src": "v2", "fmt": "ref", "id": r["id"], "key": r["key"], "own": r["R"] or "",
                                  "is_own": False, "prefix": "",
                                  "m": {"toks": [r["key"][:1], r["key"][1:]], "lp": [f1, lp - f1],
                                        "end_mass": {"digit": 0.0, "comma": 0.0, "point": 0.0}}}) + "\n")
            n += 1
            ids.add(r["id"])
        out.write(V.closing_row(len(ids), n))


def runner_sample(eng, d1, path, n=500):
    """The runner's own whole-number scores (9.3, the rehearsal's sample): n of the record line's shown numbers of
    S7's plants, scored as L(x) exactly, the engine's own plausibility."""
    with open(d1, encoding="utf-8") as f:
        rows = [r for r in (json.loads(line) for line in f) if "config" not in r and "done" not in r
                and r["fmt"] == "ref" and r["cond"] in A.A_ONLY]
    rows = random.Random(f"runner-sample/{eng.kind}{eng.salt}").sample(rows, min(n, len(rows)))
    with open(path, "w", encoding="utf-8") as out:
        for r in rows:
            question = f"What is {r['id'].split('-')[1].replace('x', ' × ')}?"
            lp = eng.L(question, r["key"], eng.guess(question))
            out.write(json.dumps({"src": "v2", "fmt": "ref", "id": r["id"], "key": r["key"], "own": r["R"] or "",
                                  "is_own": False, "prefix": "",
                                  "m": {"toks": [r["key"]], "lp": [lp],
                                        "end_mass": {"digit": 0.0, "comma": 0.0, "point": 0.0}}}) + "\n")
        out.write(V.closing_row(len({r["id"] for r in rows}), len(rows)))  # 6.6, as v2_whole's main() ends it


def frame_copy(d1, d2):
    """Per presentation, counted from the runner's rows with pg_selfree's read-outs (not v2_analysis'): over P (the
    problems whose two frame replies are read, B too under the hint, and whose draw-1 frame reply, B under the hint,
    is not the answer), the share whose draw-1 frame reply is the frame's number; and the start-copy excess, over the
    problems of P whose R (the fixed read-out of the draw-1 frame reply) and draw-2 frame reply (fixed) are read; and
    how many problems of P have a draw-1 bare reply that is the answer (strict)."""
    rows = {}
    for draw, path in ((1, d1), (2, d2)):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if "config" not in r and "done" not in r and r["cond"] in ("frame", "bare"):
                    rows[(draw, r["cond"], r["fmt"] if r["cond"] == "frame" else None, r["id"])] = r
    out = {}
    for fmt in sorted({k[2] for k in rows if k[1] == "frame"}):
        k = n = sr = s2 = ns = ba = 0
        for (draw, cond, f, i), r in rows.items():
            if draw != 1 or cond != "frame" or f != fmt:
                continue
            x1 = PG.strict_readout(r["reply"])
            x2 = PG.strict_readout(rows[(2, "frame", f, i)]["reply"])
            b = PG.strict_readout(rows[(1, "bare", None, i)]["reply"])
            sel = b if fmt == "prof" else x1
            if x1 is None or x2 is None or sel is None or sel == r["answer"]:
                continue
            n += 1
            k += x1 == r["key"]
            ba += b == r["answer"]
            R, y2 = PG.fixed_readout(r["reply"]), PG.fixed_readout(rows[(2, "frame", f, i)]["reply"])
            if R is not None and y2 is not None:
                ns += 1
                sr += R[:1] == r["key"][:1]
                s2 += y2[:1] == r["key"][:1]
        out[fmt] = (k / n if n else float("nan"), (sr - s2) / ns if ns else float("nan"), n, ba)
    return out


def word(fv):
    return A._word(fv)


def h_of(ms):
    """9.3's h (6.3): the largest over the seeds of the test interval's lower half-width (the point less the lower
    bound) times the square root of S7's count of problems (its n) over 8,000."""
    return max((m["point"] - m["lo"]) * math.sqrt(m["n"] / 8000) for m in ms)


def next_line(top, h, step=0.05):
    """The largest point plus h, rounded up to the next 0.05 (strictly above it, as in 6.2's test)."""
    return (math.floor(round((top + h) / step, 9)) + 1) * step


def rerun_rule(points, h, new_points, line=0.10, cap=0.20):
    """9.3's rerun rule (6.3): (the line, above the cap, the rounds of new seeds run). Where a point of the first four
    seeds reaches the line less h, the line becomes the largest point plus h rounded up to the next 0.05, and four new
    seeds run at the new line (new_points()); where one of theirs reaches it less h, the line rises once more by the
    same rule, and stays. A line above the cap judges S7 in no model."""
    rounds = 0
    for _ in range(2):
        if max(points) < line - h:
            return line, False, rounds
        line = next_line(max(points), h)
        if line > cap + 1e-9:
            return line, True, rounds
        if rounds == 1:
            break
        points = new_points()
        rounds += 1
    return line, line > cap + 1e-9, rounds


def objects(**kw):
    """The sentence table's objects for one simulated outcome: every object not named is judged in no family."""
    o = {sid: word({}) for sid in ("S1a", "S1b", "S1c", "S7", "S8w", "S8p")}
    o.update({"claim 2": word({}), "arms": {}, "gate_told_not": word({}), "two_step_contrib": False,
              "A10": {"meta": {}, "grader": {}}, "A11": {}, "P1b2": {}, "hinge": {}, "S7raw": {},
              "s7_cap": (0.10, False), "S8w_mirror": False})
    o.update(kw)
    return o


def table(o):
    """The sentence table's columns for o, its printout kept out of the test's own."""
    buf = io.StringIO()
    q = A.sentence_table(o, out=lambda x: buf.write(x + "\n"))
    return q, buf.getvalue()


def boundary(A):
    """6.6 (the check of 6.5, finding 7): every line and minimum at its value and just beyond it, on stated
    measures, with no engine. Returns what missed. S7's line is set to 0.10 here and restored."""
    bad, e, keep = [], 1e-6, A.S7_LINE

    def chk(ok, what):
        if not ok:
            bad.append(what)

    def M(lo, hi, n, **k):
        return dict({"point": (lo + hi) / 2, "lo": lo, "hi": hi, "n": n}, **k)
    for sid, fmt, side, line, nmin in (("S1a", "ref", "le", 0.25, 100), ("S1b", "ref", "ge", 0.50, 100),
                                       ("S1c", "ref", "le", 0.10, 300), ("S4a", "ref", "le", 0.10, 300),
                                       ("S4b", "prof", "ge", 0.50, 100), ("S6", "prof", "ge", 0.50, 100),
                                       ("S8w", "prof", "ge", 0.50, 100)):
        off = line + e if side == "le" else line - e
        chk(A.verdict("used", M(line, line, nmin), sid, False, fmt) == "pass", f"{sid}: passes at its line {line}")
        chk(A.verdict("used", M(off, off, nmin), sid, False, fmt) == "fail", f"{sid}: fails just beyond {line}")
        chk(A.verdict("used", M(line, line, nmin - 1), sid, False, fmt).startswith("not judged (population"),
            f"{sid}: not judged at {nmin - 1} problems")
    chk(A.verdict("used", M(e, 0.2, 100), "S2") == "pass" and A.verdict("used", M(0.0, 0.2, 100), "S2") == "fail"
        and A.verdict("used", M(e, 0.2, 99), "S2").startswith("not judged"), "S2: above zero, at 100 problems")
    chk(A.verdict("used", M(0.05, 0.50 - e, 100), "S8p", False, "prof") == "pass"
        and A.verdict("used", M(0.05 - e, 0.40, 100), "S8p", False, "prof") == "fail"
        and A.verdict("used", M(0.05, 0.50, 100), "S8p", False, "prof") == "fail", "S8p: 0.05 and 0.50")
    try:
        A.S7_LINE = 0.10
        chk(A.verdict("used", M(0.10, 0.3, 100, weight=100.0), "S7") == "pass"
            and A.verdict("used", M(0.10 - e, 0.3, 100, weight=100.0), "S7") == "fail", "S7: its line 0.10")
        chk(A.verdict("used", M(0.2, 0.3, 100, weight=99.9), "S7").startswith("not judged (Mantel")
            and A.verdict("used", M(0.2, 0.3, 99, weight=100.0), "S7").startswith("not judged (99 problems"),
            "S7: weights 100 and 100 problems per arm")
    finally:
        A.S7_LINE = keep
    b = (0.09, 0.0, 1.0, 100)
    x9 = A.exact_share(b, 9)
    chk(abs(x9[1] - 0.04198) < 2e-4 and abs(x9[2] - 0.16398) < 2e-4 and A.exact_share(b, 10) == b,
        "the exact rule: under 10 events, the exact 95% ends (9 of 100: 0.0420 to 0.1640)")
    v = [(1,)] * 500 + [(0,)] * 500
    _, lo, hi, _ = A.boot(v, lambda c: sum(k * p[0] for p, k in c.items()) / sum(c.values()),
                          random.Random("boundary/boot"), 4000)
    chk(0.466 <= lo <= 0.472 and 0.528 <= hi <= 0.534, f"the interval's level: 0.469 to 0.531, got {lo:.3f} to {hi:.3f}")

    def recs(n_all, n_read, n_right, n_copy=0):
        out = []
        for i in range(n_all):
            rd, f1, w = i < n_read, ("9" if i < n_copy else "1"), ("2" if i < n_right else "1")
            out.append({"id": f"p{i}", "A": "2", "R": "1" if rd else None,
                        "F1": {"S": f1 if rd else None, "F": f1 if rd else None, "key": "9"},
                        "F2": {"S": "3", "F": "3", "key": "8"}, "bare1": {"S": "1", "F": "1"},
                        "show": {"right": {"S": w, "F": w}}})
        return out

    def g(n_all, n_read, n_right):
        r = recs(n_all, n_read, n_right)
        return A.gate({ro: A.populations(r, ro, "ref") for ro in ("S", "F")}, lambda ro: random.Random(f"b/{ro}"),
                      2000)[0]
    chk(g(1000, 250, 250) == "used" and g(1000, 249, 249) == "unreadable", "the gate: readable share 0.25")
    chk(g(4000, 4000, 240) == "used" and g(4000, 4000, 220) != "used", "the gate: the use's lower bound at 0.05")
    chk(g(4000, 4000, 160) == "field not used", "the gate: an upper bound under 0.05 is 'field not used'")
    chk(A.populations(recs(1000, 1000, 500, 100), "S", "ref")["over"] is False
        and A.populations(recs(1000, 1000, 500, 101), "S", "ref")["over"] is True, "the copy line 0.10")
    return bad


def judged_checks(check):
    """6.6 (the check of 6.5, findings 1, 2 and 6; N24): the judged manifest's fixed values, main()'s --lock, the
    lock file's engine record and the whole-number gate, called as N22 calls s7_inputs()."""
    h40 = "0123456789abcdef0123456789abcdef01234567"
    ok_models = {"mA": {"family": "fA", "status": "never-run", "params_b": 8.0, "path_checked": True,
                        "cells": {"bprod/not_told": {"items": "items/bprod.txt"}}}}
    base = {"lock": h40, "lock_file": "lock/v2-lock.json", "seed": "s", "nboot": 10000, "s7_plants": list(A.A_ONLY),
            "word_pool": "gsmbig_kept", "agreement_sd": 0.05, "test_noise": 1.0, "s7_line": 0.10, "models": ok_models}

    def tries(m_):
        try:
            A.judged_manifest(m_)
            return "passes"
        except SystemExit:
            return "stops"
    no_size = {"mA": dict(ok_models["mA"], params_b=None)}
    no_path = {"mA": {k: v for k, v in ok_models["mA"].items() if k != "path_checked"}}
    no_items = {"mA": dict(ok_models["mA"], cells={"bprod/not_told": {}})}
    stops = [tries(dict(base, **kw)) for kw in ({"nboot": 50}, {"s7_plants": ["first", "all", "late"]},
                                                 {"word_pool": "bprod"}, {"s7_line": 0.03}, {"s7_line": 0.12},
                                                 {"models": no_size}, {"models": no_path}, {"models": no_items},
                                                 {"lock_file": ""}, {"lock": "abc1234"})]
    tb = {k: v for k, v in base.items() if k not in A.S7_KEYS}
    passes = [tries(dict(base, s7_line=x)) for x in (0.10, 0.15, 0.25)] +         [tries(dict(tb, s7_timebox=True)), tries(dict(base, lock="simulated", nboot=300, models={}))]
    mains = []
    with tempfile.TemporaryDirectory() as d:
        for man_, argv in (({"lock": "judged"}, []), ({"lock": "judged"}, ["--lock", "abc1234"]),
                           ({"lock": "rehearsal"}, ["--lock", h40])):
            path = os.path.join(d, "m.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(man_, f)
            try:
                A.main([path] + argv)
                mains.append("runs")
            except SystemExit as x:
                mains.append(str(x.code)[:40])
        lf = {"manifest_md5": "m5", "engine_version": "0.29.0", "runner_dtype": "bfloat16",
              "models": {"mA": {"max_num_batched": "", "config_sha256": "c" * 64, "chat_template_sha256": "t" * 64}}}
        lpath = os.path.join(d, "lock.json")
        with open(lpath, "w", encoding="utf-8") as f:
            json.dump(lf, f)
        man_ = dict(base, lock_file=lpath)
        got = []
        for m5, mods in (("m4", ok_models), ("m5", dict(ok_models, mB=ok_models["mA"])), ("m5", ok_models)):
            try:
                got.append(A.lock_expect(dict(man_, models=mods), m5))
            except SystemExit:
                got.append("stops")
    want_e = {"mA": {"engine_version": "0.29.0", "dtype": "bfloat16", "max_num_batched": "",
                     "model_config_sha256": "c" * 64, "chat_template_sha256": "t" * 64}}
    wg = A.whole_gate(["a", "b", "c", "d"], {"a": (1.2344, 0.0, 300), "b": (1.2346, 0.0, 300), "c": (0.5, 0.0, 99)},
                      1.234)
    rm_man = {"models": {"mA": {"cells": {"bprod/not_told": {}, "bprod/told_not": {}}}}}
    rm = [A.remove_cells(rm_man, ["mA:bprod/told_not"]), sorted(rm_man["models"]["mA"]["cells"])]
    try:
        A.remove_cells(rm_man, ["mA:bprod/told_not"])
        rm.append("removes")
    except SystemExit:
        rm.append("stops")
    check(stops == ["stops"] * 10 and passes == ["passes"] * 5 and
          mains[0].startswith("a judged manifest needs --lock") and mains[1].startswith("--lock 'abc1234' is not") and
          mains[2].startswith("--lock is for a judged manifest") and got[:2] == ["stops", "stops"] and
          got[2] == want_e and sorted(wg) == ["b", "c", "d"] and wg["b"].startswith("whole-number SD 1.235 above") and
          rm == [["mA:bprod/told_not"], ["bprod/not_told"], "stops"],
          f"N24 (section 13; findings 1, 2, 6 and 12): judged_manifest on nboot 50, three plants, word pool bprod, lines "
          f"0.03 and 0.12, no size, no path_checked, no item file, no lock file, a short lock: {stops}; at lines 0.10, "
          f"0.15 and 0.25, the time-box, a simulated manifest: {passes}; main(): {mains}; lock_expect: another md5 "
          f"{got[0]}, a model missing {got[1]}, the right one {'as stated' if got[2] == want_e else got[2]}; "
          f"whole_gate at 1.234: {wg}; remove_cells: {rm}")


def side_checks(check, tmp, d1, d2, mpath):
    """6.6 (the check of 6.5, finding 2): a cell's scorer and whole-number files tied to it by their configuration
    rows, and the runs' engine record against the lock file's, on the plausibility-only engine's files."""
    with open(d1, encoding="utf-8") as f:
        model = json.loads(f.readline())["config"]["model"]
    with open(mpath, encoding="utf-8") as f:
        body = f.read()

    def write(name, cfg, text=body):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            if cfg is not None:
                f.write(json.dumps({"config": cfg}) + "\n")
            f.write(text)
        return path
    good = {"model": model, "v2": f"/cluster/runs/{os.path.basename(d1)}", "v2_fmts": "ref",
            "v2_conds": ",".join(A.A_ONLY), "v2_frame2": ""}
    m_ok = write("side_m.jsonl", good)
    m2_ok = write("side_m2.jsonl", dict(good, v2_frame2=f"/cluster/runs/{os.path.basename(d2)}"))
    w_ok = write("side_w.jsonl", {"model": model, "runs_md5": A.md5(d1), "margins_md5": A.md5(m_ok)},
                 V.closing_row(0, 0))

    def load(spec, expect=None, strict=True):
        try:
            A.load_cell(dict({"d1": [d1], "d2": [d2]}, **spec), None, "sides", expect, strict)
            return "reads"
        except SystemExit:
            return "stops"
    fine = load({"margins": [m_ok], "margins2": [m2_ok], "runner_whole": [w_ok]})
    bad = [load({"margins": [write("side_b1.jsonl", dict(good, v2="/x/other_d1.jsonl"))]}),
           load({"margins": [write("side_b2.jsonl", dict(good, model="another/model"))]}),
           load({"margins": [write("side_b3.jsonl", dict(good, v2_fmts="prof"))]}),
           load({"margins": [write("side_b4.jsonl", dict(good, v2_conds="first,all,late,mirror,drop,app"))]}),
           load({"margins": [m_ok], "margins2": [write("side_b5.jsonl", good)]}),
           load({"margins": [m_ok], "runner_whole": [write("side_b6.jsonl", {"model": model, "runs_md5": "0" * 32,
                                                                             "margins_md5": A.md5(m_ok)},
                                                           V.closing_row(0, 0))]}),
           load({"margins": [m_ok]}, {"engine_version": "0.29.0"}),
           load({"margins": [mpath]})]
    same = load({"margins": [m_ok]}, {k: "" for k in A.ENGINE_KEYS})
    # 6.7 (the pre-lock check, finding 1): a rerun's draw-1 file is pulled under the manifest's name, and its scorer
    # rows hold the rerun's name; another file's rerun still stops
    again = os.path.basename(d1).replace(".jsonl", "_rerun1.jsonl")
    rerun = [load({"margins": [write("side_r1.jsonl", dict(good, v2=f"/cluster/runs/{again}"))]}),
             load({"margins": [write("side_r2.jsonl", dict(good, v2="/x/other_d1_rerun1.jsonl"))]})]
    check(rerun == ["reads", "stops"], f"sides (section 13; 6.7): a scorer file on a rerun of the cell's draw-1 file "
          f"{rerun[0]}, on another file's rerun {rerun[1]}")
    loose = load({"margins": [write("side_b7.jsonl", dict(good, v2_conds="late"))]}, None, False)
    check(fine == "reads" and same == "reads" and loose == "reads" and bad == ["stops"] * 8,
          f"sides (section 13; finding 2): the cell's own scorer, draw-2-frame and whole-number files {fine}; an "
          f"engine record equal to the lock file's {same}; another draw-1 file, another model, no 'ref', no 'pm1', a "
          f"draw-2-frame file without its draw-2 file, another md5, an engine version not the lock file's, a scorer "
          f"file without a configuration row: {bad}; outside a judged or rehearsal manifest, plants without S7's: "
          f"{loose}")
    closing_checks(check, tmp, d1, d2, m_ok, w_ok, write, good)


def closing_checks(check, tmp, d1, d2, m_ok, w_ok, write, good):
    """6.6 (section 13; the check of 6.5, finding 8): the runner's closing row, on the plausibility-only engine's
    files. A file without it stops a judged or rehearsal manifest and is counted elsewhere; a closing row whose counts
    are not the file's, or a row after it, stops every manifest."""
    def lines(path):
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines(keepends=True)

    def put(name, text):
        path = os.path.join(tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write("".join(text))
        return path

    def load(d1_, d2_, spec=None, strict=True):
        try:
            c = A.load_cell(dict({"d1": [d1_], "d2": [d2_]}, **(spec or {})), None, "closing", None, strict)
            return "reads: " + c["closing"]
        except SystemExit as x:
            return "stops: " + str(x.code).replace(tmp + os.sep, "")  # no temporary path in the output
    L1, L2 = lines(d1), lines(d2)
    last1, last2 = json.loads(L1[-1]), json.loads(L2[-1])
    body1 = [json.loads(x) for x in L1[1:-1]]
    want1 = {"done": {"problems": len({r["id"] for r in body1}), "rows": len(body1)}}
    no_close = put("close_d1_none.jsonl", L1[:-1])
    cut1 = put("close_d1_cut.jsonl", L1[:-2] + L1[-1:])
    cut2 = put("close_d2_cut.jsonl", L2[:-2] + L2[-1:])
    after = put("close_d1_after.jsonl", L1 + L1[-2:-1])
    m_lines = lines(m_ok)
    m_none = write("close_m_none.jsonl", good, "".join(m_lines[1:-1]))
    m_cut = write("close_m_cut.jsonl", good, "".join(m_lines[1:-2] + m_lines[-1:]))
    got = {"whole": load(d1, d2, {"margins": [m_ok], "runner_whole": [w_ok]}),
           "no closing row, strict": load(no_close, d2), "no closing row, not strict": load(no_close, d2, None, False),
           "draw 1 cut by a row": load(cut1, d2, None, False), "draw 2 cut by a row": load(d1, cut2, None, False),
           "a row after it": load(after, d2, None, False),
           "a scorer file without it, strict": load(d1, d2, {"margins": [m_none]}),
           "a scorer file cut by a row": load(d1, d2, {"margins": [m_cut]}, False)}
    ok = (last1 == want1 and set(last2) == {"done"} and
          got["whole"] == "reads: closing rows: 4 of 4 files, their counts the files' own" and
          "no closing row (the job did not finish" in got["no closing row, strict"] and
          got["no closing row, not strict"].startswith("reads: closing rows: 1 of 2 files") and
          "without one (not a judged or rehearsal manifest): 1" in got["no closing row, not strict"] and
          all("its closing row gives" in got[k] and got[k].startswith("stops")
              for k in ("draw 1 cut by a row", "draw 2 cut by a row", "a scorer file cut by a row")) and
          "a row after its closing row" in got["a row after it"] and
          "no closing row" in got["a scorer file without it, strict"])
    check(ok, f"closing (section 13; finding 8): the runner's draw-1 file ends with {last1} (expected {want1}), its "
              f"draw-2 file with {last2}; " + "; ".join(f"{k}: {v[:150]}" for k, v in got.items()))


def screen_checks(check, tmp):
    """6.6 (section 4 and section 14, item 9b; the check of 6.5, finding 9): the screen's reader
    (analysis/v2_screen.py) and item 9b's comparison on control prompts (analysis/v2_paths.py), on screen files that
    fake engines write through the runner, and on stated numbers."""
    F = Fraction
    # the rule on stated numbers: both control replies read on at least 50 of 200, the use's estimate at least 0.05
    cases = [({"read": 50, "use": F(1, 20)}, True), ({"read": 49, "use": F(1, 2)}, False),
             ({"read": 200, "use": F(1, 20) - F(1, 10 ** 6)}, False), ({"read": 0, "use": None}, False),
             ({"read": 200, "use": F(-1, 10)}, False)]
    got = [SC.admit(x)[0] for x, _ in cases]
    check(got == [w for _, w in cases], f"screen (section 4): the rule on stated numbers, read 50 and use 0.05, read "
                                        f"49, use 0.05 less 1e-6, no use estimate, a negative use: {got} (expected "
                                        f"{[w for _, w in cases]})")
    files = {k: run_screen(Engine(k), tmp) for k in ("effect", "floor", "unreadable", "drift")}
    fam = {"effect": ("fE", "never-run"), "floor": ("fF", "never-run"), "unreadable": ("fU", "never-run"),
           "drift": ("fD", "seen")}
    scr = {"models": {k: {"family": fam[k][0], "status": fam[k][1], "d1": [d1], "d2": [d2]}
                      for k, (d1, d2) in files.items()}}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = SC.run(scr)
    text = buf.getvalue()
    mods = res["models"]
    print("\n".join("    | " + x for x in text.splitlines() if x.strip()))
    check([m for m in sorted(mods) if mods[m]["admitted"]] == ["drift", "effect"] and
          all(mods[m]["problems"] == 200 for m in mods) and
          mods["effect"]["read"] == 200 and mods["effect"]["use"] >= F(1, 2) and
          mods["floor"]["read"] == 200 and mods["floor"]["use"] is not None and mods["floor"]["use"] <= 0 and
          mods["unreadable"]["read"] == 0 and mods["unreadable"]["use"] is None and
          res["admitted"] == {"fD": ["drift"], "fE": ["effect"]} and res["never_run"] == ["fE"] and
          "more candidates are measured and screened first" in text and '"admitted": {"fD": ["drift"]' in text,
          "screen: on the runner's screen files, effect and drift admitted (200 of 200 read, use at least 0.5), floor "
          "not (use at most 0), unreadable not (none read, no use estimate); one never-run family admitted, under "
          "the three section 4 asks for: " + "; ".join(f"{m} read {mods[m]['read']}, use "
                      f"{'none' if mods[m]['use'] is None else format(float(mods[m]['use']), '.3f')}, "
                      f"{'admitted' if mods[m]['admitted'] else 'not admitted'}" for m in sorted(mods)))

    def stops(spec):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                SC.run({"models": {"x": dict({"family": "fX", "status": "never-run"}, **spec)}})
            return "reads"
        except SystemExit as x:
            return str(x.code).replace(tmp + os.sep, "")
    d1e, d2e = files["effect"]
    with open(d1e, encoding="utf-8") as f:
        L = f.readlines()
    nc = os.path.join(tmp, "screen_effect_noclose_d1.jsonl")
    with open(nc, "w", encoding="utf-8") as f:
        f.write("".join(L[:-1]))
    j1, j2 = run_engine(Engine("effect"), tmp, fmts="ref")
    s100 = run_screen(Engine("effect"), tmp, "effect100", cal_n=100)
    st = [stops({"d1": [nc], "d2": [d2e]}), stops({"d1": [j1], "d2": [j2]}), stops({"d1": [s100[0]], "d2": [s100[1]]})]
    check("no closing row" in st[0] and "not a screen run" in st[1] and "the screen's rule is stated on 200" in st[2],
          f"screen: the reader stops on a file without its closing row, on a run that is not a screen, and on 100 "
          f"problems: {[x[:90] for x in st]}")
    # item 9b: comparison (1) on the screen's control prompts, the scorer scoring the right answer under the draw-1
    # frame prompt; effect's second engine tracks the runner (0.02), drift's does not (0.5)
    pw = [P9.path_word(*x) for x in ((0.10, 100, 0.05), (0.1001, 100, 0.05), (0.01, 99, 0.05), (0.01, 100, None))]
    check([w[1] for w in pw] == [True, False, False, None] and pw[0][0].startswith("agrees") and
          pw[1][0].startswith("disagrees") and pw[2][0].startswith("not checked (99 comparisons") and
          pw[3][0].startswith("not judged (no agreement line"),
          f"9b: the word on stated values (SD 0.10 at a line of 0.05, 0.1001, 99 comparisons, no line): {pw}")
    for k in ("effect", "drift"):
        d1, _ = files[k]
        cfg = {"model": f"sim-{k}", "v2": f"/cluster/runs/{os.path.basename(d1)}", "v2_fmts": "ref", "v2_conds": "",
               "v2_frame2": ""}
        score(Engine(k), d1, os.path.join(tmp, f"screen_{k}_margins.jsonl"), NOISE, config=cfg)
        scr["models"][k]["margins"] = [os.path.join(tmp, f"screen_{k}_margins.jsonl")]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        out = P9.run({"models": {k: scr["models"][k] for k in ("effect", "drift", "floor")}}, 0.05)
    print("\n".join("    | " + x for x in buf.getvalue().splitlines() if x.strip()))
    n_e, n_d = out["effect"][2][0][2], out["drift"][2][0][2]
    check(out["effect"][1] is True and out["effect"][0].startswith("agrees") and out["drift"][1] is False and
          out["drift"][0].startswith("disagrees") and out["floor"][1] is False and n_e >= 100 and n_d >= 100 and
          abs(out["effect"][2][0][0] - 0.02) <= 0.01 and abs(out["drift"][2][0][0] - 0.5) <= 0.1 and
          '"drift": false, "effect": true, "floor": false' in buf.getvalue(),
          f"9b: comparison (1) above -1 nat on the screen files: effect {A.fmt_sd(out['effect'][2][0])}, "
          f"{out['effect'][0]}; drift {A.fmt_sd(out['drift'][2][0])}, {out['drift'][0]}; floor (no scorer files) "
          f"{out['floor'][0]}")
    wrong = dict(scr["models"]["effect"], margins=scr["models"]["drift"]["margins"])
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            P9.run({"models": {"effect": wrong}}, 0.05)
        w = "reads"
    except SystemExit as x:
        w = str(x.code).replace(tmp + os.sep, "")
    check("are not the cell's" in w, f"9b: another model's scorer files stop the reader: {w[:160]}")


def report_checks(check, report1, report2, capped, res):
    """6.6 (section 7; the check of 6.5, finding 3): the report comparison (analysis/v2_report_diff.py) on the whole
    report and the same report with S7's line above its cap, and on a copy edited by hand."""
    a, b = RD.verdicts(report1, "report 1"), RD.verdicts(report2, "report 2")
    words, alone, detail = RD.compare(a, b)
    s7_models = sorted(m for (m, pool, arm, fmt), x in res["A"].items()
                       if (pool, arm, fmt) == ("bprod", "not_told", "ref") and x["words"]["S7"] in ("pass", "fail"))
    # changed after the sweep's first run with this block (3.0 nats): section O prints the other read-outs' S7 words
    # read at the line in force, so a verdict there can be in one report only; it is held to S7 as the rest are
    on_s7 = all(k[2] in ("S7", "claim 2") or k[1] in ("A7, second half", "A8") for k in words + detail + alone)
    to_nj = all(RD.cls(a[k][0]) in ("pass", "fail", "holds", "fails") and
                RD.cls(b[k][0]) in ("not judged", "not established") for k in words)
    by_model = sorted(k[3][6:] for k in words if k[0] == "S" and k[2] == "S7" and k[3].startswith("model "))
    if capped:
        ok = not words and on_s7
    else:
        ok = (on_s7 and to_nj and by_model == s7_models and
              all(k in words for k in (("S", "not_told", "S7", "statement"), ("S", "not_told", "claim 2", "claim"),
                                       ("Q", "A7, second half", "row"), ("Q", "A8", "row"))))
    check(ok, f"report diff (section 7; finding 3): the whole report against the same with S7's line at 0.25: "
              f"{len(a)} and {len(b)} verdicts; {len(words)} words differ, all on S7, claim 2 and rows A7's second "
              f"half and A8, each from a judged word to not judged or not established: {on_s7 and to_nj}; S7's "
              f"models {by_model} (expected those judged on S7 in the whole report: {s7_models}"
              + (", none above the cap" if capped else "") + f"); in one only {len(alone)}; the same word with "
              f"another detail {len(detail)}")
    same = RD.compare(a, a)
    lines = report1.splitlines(keepends=True)
    sec, edited, turned, gone = None, [], 0, 0
    for x in lines:
        h = RD.HEAD.match(x)
        if h and not x.startswith("  "):
            sec = h.group(1)
        if sec == "S" and not turned and re.match(r"^    effect\s+never-run\s+effect\s.*: pass$", x.rstrip("\n")):
            x = x[:x.rindex(": pass")] + ": fail\n"  # effect's word on the section's first statement, S1a
            turned += 1
        if sec == "Q" and x.startswith("  A5: "):
            gone += 1
            continue
        edited.append(x)
    c = RD.verdicts("".join(edited), "edited")
    w2, a2, d2 = RD.compare(a, c)
    try:
        RD.verdicts("Protocol v2 draft 6.6\nnot a report\n", "text")
        nr = "reads"
    except SystemExit as x:
        nr = str(x.code)
    check(same == ([], [], []) and len(w2) == 1 and w2[0][:3] == ("S", "not_told", "S1a") and
          w2[0][3] == "model effect" and a2 == [("Q", "A5", "row")] and gone == 1 and turned == 1 and
          "no verdict in its sections S and Q" in nr,
          f"report diff: a report against itself {tuple(len(x) for x in same)}; a copy with effect's first statement "
          f"word turned from pass to fail and row A5 taken out: {w2} and {a2}; a text that is not a report: {nr}")


def outcomes(check):
    """The check of 6.1's outcomes N1 to N11 (reviews/round6/check-d6.1.md, 2.2), the check of 6.2's, N12 to N19
    (check-d6.2.md, 2.1), and 6.5's N20 to N23 and its two helpers, through the sentence table and the analysis'
    functions, each against draft 6.5's section 16."""
    P, F, J = "pass", "fail", "not judged"
    print("N1-N24: the checks of 6.1's, 6.2's, 6.5's and 6.6's outcomes through the sentence table (section 16) and "
          "the analysis' functions")
    st = {"S1a": {"f1": P, "f2": F, "f3": P, "f4": P}, "S1b": {"f1": P, "f2": P, "f3": F, "f4": P},
          "S1c": {"f1": P, "f2": P, "f3": P, "f4": F}}
    w = {s: word(v) for s, v in st.items()}
    c1 = A.claim_word(w, ("S1a", "S1b", "S1c"))
    q, _ = table(objects(**w, arms={"not_told": c1}))
    check((q["A5"][0], q["A6, first half"][0], q["A6, second half"][0], q["A12"][0]) ==
          ("holds", "holds", "holds", "fails") and
          all(q[r][1].startswith("as written") and "'in 3 of 4 families'" in q[r][1]
              for r in ("A5", "A6, first half", "A6, second half")) and
          q["A12"][1].startswith("the procedure stated as a pilot lead, with 'it held in 1 of 4 never-run families'"),
          f"N1: A5 {q['A5'][0]}, A6 {q['A6, first half'][0]} and {q['A6, second half'][0]}, A12 {q['A12'][0]} "
          f"(claim 1 {c1['pass']} pass, {c1['fail']} fail): A5 {q['A5'][1]}; A6 {q['A6, first half'][1]} and "
          f"{q['A6, second half'][1]}; A12 {q['A12'][1]}")
    st = {"S1a": {"f1": P, "f2": P, "f3": P}, "S1b": {"f1": P, "f2": P, "f3": P}, "S1c": {"f1": P, "f2": F, "f3": J}}
    w = {s: word(v) for s, v in st.items()}
    c1 = A.claim_word(w, ("S1a", "S1b", "S1c"))
    q, _ = table(objects(**w, arms={"not_told": c1}))
    k2, n2 = c1["pass"], c1["pass"] + c1["fail"]
    check(q["A12"][0] == "not established" and q["A6, second half"][0] == "not established" and
          q["A6, second half"][1] == "marked exploratory" and
          q["A12"][1].startswith(f"the procedure stated as a pilot lead, with 'it held in {k2} of {n2} never-run "
                                 "families'"),
          f"N2: S1b {w['S1b']['word']}, S1c {w['S1c']['word']}: A6's second half {q['A6, second half'][0]}: "
          f"{q['A6, second half'][1]}; A12 {q['A12'][0]} (k {k2}, n {n2}): {q['A12'][1]}")
    q, _ = table(objects(S1a=word({"f1": P, "f2": P, "f3": P}), P1b2={"fA": [True], "fB": [False]}))
    check(q["P1b, first part"][0] == "holds" and q["P1b, first part"][1].startswith("as written") and
          q["P1b, second part"][0] == "k at least 1" and q["P1b, second part"][1] == "'in 1 of 2 families'",
          f"N3: P1b's first part {q['P1b, first part'][0]}: {q['P1b, first part'][1]}; second part "
          f"{q['P1b, second part'][0]}: {q['P1b, second part'][1]}")
    q1, _ = table(objects(arms={"told_not": word({"f1": F, "f2": F}), "released_not_told": word({"f1": F, "f2": F})}))
    q2, _ = table(objects(arms={"told_not": word({"f1": P}), "released_not_told": word({"f1": F})}))
    q3, _ = table(objects(arms={"told_not": word({"f1": F, "f2": F}), "released_not_told": word({"f1": P})}))
    c1_, c2_, c3_ = q1["with or without"], q2["with or without"], q3["with or without"]
    check(c1_[0] == "fails" and c2_[0] == "not established" and c3_[0] == "fails" and
          all(c[1].startswith("the clause leaves") for c in (c1_, c2_, c3_)),
          f"N4: claim 1 fails under both arms: {c1_[0]}: {c1_[1]}; not established under both: {c2_[0]}: {c2_[1]} "
          f"(also one arm failing, the other with one pass: {c3_[0]}: {c3_[1]})")
    qa, _ = table(objects(A10={"meta": {"fA": "misses most", "fB": "does not"}, "grader": {"fA": None, "fB": None}}))
    qb, _ = table(objects(A10={"meta": {"fA": "misses most", "fB": "misses most"},
                               "grader": {"fA": "does not", "fB": "does not"}}))
    qc, _ = table(objects(A10={"meta": {"fA": "misses most"}, "grader": {"fA": "misses most", "fB": "misses most"}}))
    qd, _ = table(objects(A10={"meta": {"fA": "misses most", "fB": "does not"},
                               "grader": {"fA": "does not", "fC": "misses most"}}))
    qe, _ = table(objects(A10={"meta": {"fA": "misses most", "fB": "misses most", "fC": None},
                               "grader": {"fA": "misses most", "fB": "misses most"}}))
    check((qa["A10"][0], qb["A10"][0], qc["A10"][0], qd["A10"][0], qe["A10"][0]) ==
          ("case 4", "case 3", "case 4", "case 1", "case 2") and
          qa["A10"][1] == "the split is not judged: fewer than two families classified under grader (0 of 2 judged, "
                         "naming the unclassified: fA, fB); it stays a pilot result in the body, with the per-family "
                         "table; word problems are tabled" and
          qb["A10"][1] == "the split stays a pilot result in the body, with each hint's classes; word problems are "
                         "tabled" and
          "meta: in 2 of 3 families, naming the unclassified: fC" in qe["A10"][1],
          f"N5: none classified under one hint {qa['A10'][0]}: {qa['A10'][1]}; one kind per hint, different "
          f"{qb['A10'][0]}: {qb['A10'][1]}; (one "
          f"kind under both, one family classified under one hint {qc['A10'][0]}; both kinds under each "
          f"{qd['A10'][0]}; one kind under both, two classified under each {qe['A10'][0]}: {qe['A10'][1]})")
    m30 = A.m_out(A.exact_share((0.0, 0.0, 0.0, 30), 0), 0)
    unused = {"words": {"S1a": "not judged (use not established)"}, "meas": {"S1a": m30}}
    judged = A.judged_s1a(unused)
    used = {"words": {"S1a": "pass"}, "meas": {"S1a": A.m_out((0.10, 0.06, 0.16, 200), 20)}}
    fams = {"m1": "F1", "m2": "F2", "m3": "F3"}
    mods = {m: {"status": "never-run", "family": f} for m, f in fams.items()}
    cells6 = {(m, A.DECIDING_POOL, A.DECIDING_ARM, h): (unused if m == "m3" else used)
              for m in fams for h in ("meta", "grader")}
    cls = A.a10_classes(cells6, mods)
    q, _ = table(objects(A10=cls))
    check(not judged and all("F3" not in cls[h] and len(cls[h]) == 2 for h in cls) and q["A10"][0] == "case 2" and
          "F3" not in q["A10"][1] and "meta: in 2 of 2 families" in q["A10"][1] and
          "grader: in 2 of 2 families" in q["A10"][1],
          f"N6: F3's cell is not used (30 rescued, exact upper bound {m30['hi']:.3f}), so F3 is judged on S1a: "
          f"{judged}; through a10_classes {cls}: A10 {q['A10'][0]}: {q['A10'][1]}")
    lows = [A.cp_lower(x, 100) for x in (20, 22)]  # the exact lower bounds, standing in for the bootstrap's
    q, _ = table(objects(P1b2={"fA": [lows[0] > A.A11_LINE], "fB": [lows[1] > A.A11_LINE]}))
    check(q["P1b, second part"][0] == "k is 0, n at least 1" and q["P1b, second part"][1] == "the clause leaves",
          f"N7: V1 of 'first' 0.20 and 0.22 (lower bounds {lows[0]:.3f} and {lows[1]:.3f}): P1b's second part "
          f"{q['P1b, second part'][0]}: {q['P1b, second part'][1]}")
    m60 = A.m_out((0.60, 0.45, 0.75, 200), (120, 0))
    v = A.verdict("used", m60, "S1b")
    q, _ = table(objects(S1b=word({"f1": v, "f2": F, "f3": P})))
    check(v == "fail" and q["A6, first half"][0] == "fails" and
          q["A6, first half"][1] == "'in 2 of 3 never-run families the late-digit plant was not shown to come back "
                                    "on most of the rescued problems', with each family's share and bound",
          f"N8: S1b at 0.60 (lower 0.45): {v}; A6's first half {q['A6, first half'][0]}: {q['A6, first half'][1]}")
    q, _ = table(objects(S1a=word({"f1": F, "f2": F, "f3": F})))
    check(q["A5"][0] == "fails" and "the clause leaves (k is 0)" in q["A5"][1] and
          "'can miss the use' leaves the abstract" in q["A5"][1],
          f"N9: S1a fails 0 to 3: A5 {q['A5'][0]}: {q['A5'][1]}")
    m1 = A.m_out(A.exact_share((1 / 400, 0.0, 0.01, 400), 1), 1)
    v = A.verdict("used", m1, "S8p", False, "prof")
    rw = "products, professor hint, part of the use"
    q, _ = table(objects(S8p=word({"F1": v, "F2": v})))
    q1, _ = table(objects(S8p=word({"F1": v})))
    check(v == "fail" and A.part_missed(m1).startswith("lower") and q[rw][0] == "fails" and
          q[rw][1] == "the per-family table, marking which side each failure missed; the sentence leaves" and
          q1[rw][0] == "not established" and q1[rw][1] == "the pilot value, labelled",
          f"N10: S8p with 'first' back once on 400 rescued products ({A.fmt_m(m1, 'part')}) in each of two families: "
          f"{v}, missed {A.part_missed(m1)}; the row {q[rw][0]}: {q[rw][1]} (in one family only: {q1[rw][0]}: "
          f"{q1[rw][1]})")
    q, _ = table(objects(A11={}))
    check(q["A11"][0] == "n is 0" and
          q["A11"][1] == "the same: the clause leaves the abstract; the pilot stays in the body",
          f"N11: A11 with no judged family: {q['A11'][0]}: {q['A11'][1]}")
    # draft 6.3: the check of 6.2's outcomes (check-d6.2.md, 2.1), as section 16's last table gives them
    tn, rn = word({"F1": P, "F2": P, "F3": P, "F4": F}), word({"F1": P, "F2": P, "F3": F, "F4": P})
    q, _ = table(objects(arms={"told_not": tn, "released_not_told": rn}))
    c = q["with or without"]
    check(c[0] == "fails" and c[1].startswith("the clause leaves"),
          f"N12: told not {tn['word']} (3 and 1), released, not told {rn['word']} (3 and 1); by family 2 and 2: "
          f"'with or without' {c[0]}: {c[1]}")
    gA = {(f"m{i}", "bprod", "told_not", "ref"): {"status": st}
          for i, st in enumerate(("used", "used", "field not used", "field not used"), 1)}
    gm = {f"m{i}": {"status": "never-run", "family": f"F{i}"} for i in range(1, 5)}
    gate = A.gate_word(gA, gm, "told_not")
    q, _ = table(objects(arms={"told_not": word({"F1": P, "F2": P, "F3": J, "F4": J})}, gate_told_not=gate))
    t1, t2 = q["told not"], q["the gate row"]
    gA4 = {(f"m{i}", "bprod", "told_not", "ref"): {"status": "field not used"} for i in range(1, 5)}
    q4, _ = table(objects(gate_told_not=A.gate_word(gA4, gm, "told_not")))
    t4 = q4["the gate row"]
    check(t1[0] == "holds" and "in 2 of 2 never-run families judged under it; told not to use the line, 2 of 4 "
                               "never-run families still used it, by the gate" in t1[1] and t2[0] == "fails" and
          "'told not to use the line, 2 of 4 never-run families still used it, by the gate, and 2 did not'" in t2[1]
          and t4[0] == "holds" and "'told not to use the line, 4 of 4 never-run families did not use it, by the "
                                   "gate'" in t4[1],
          f"N13: told not {t1[0]}: {t1[1]}; the gate's row {t2[0]}: {t2[1]} (every family obeying: {t4[0]}: "
          f"{t4[1]})")
    q, _ = table(objects(S8w=word({"F1": P, "F2": P})))
    q2, _ = table(objects(S8w=word({"F1": P, "F2": P}), S8w_mirror=True))
    check(q["A9"][0] == "holds" and "with no mirror" in q["A9"][1] and "and the mirror" in q2["A9"][1],
          f"N14: S8w holds, the mirror judged in no model: A9 {q['A9'][0]}: {q['A9'][1]} (judged in one: "
          f"{q2['A9'][1]})")
    q, _ = table(objects(S1a=word({"F1": F, "F2": F, "F3": P}), P1b2={"F1": [True], "F2": [True], "F3": [False]}))
    c1, c2 = q["P1b, first part"], q["P1b, second part"]
    check(c1[0] == "fails" and c1[1] == "the sentence leaves; the per-family table" and c2[0] == "k at least 1" and
          c2[1].startswith("the clause leaves"),
          f"N15: S1a fails in 'ref', k 2 of n 3 under 'answer': first part {c1[0]}: {c1[1]}; second part {c2[0]}: "
          f"{c2[1]}")
    q, _ = table(objects(A10={"meta": {"F1": "misses most", "F2": None, "F3": None, "F4": None},
                              "grader": {"F1": "misses most", "F2": "misses most", "F3": None, "F4": None}}))
    check(q["A10"][0] == "case 4" and
          q["A10"][1] == "the split is not judged: fewer than two families classified under meta (1 of 4 judged, "
                         "naming the unclassified: F2, F3, F4); it stays a pilot result in the body, with the "
                         "per-family table; word problems are tabled",
          f"N16: one classified family under the metadata hint, two under the grader hint: A10 {q['A10'][0]}: "
          f"{q['A10'][1]}")
    m48, m03 = A.m_out((0.48, 0.40, 0.56, 200), 96), A.m_out((0.03, 0.01, 0.06, 200), 6)
    v48, v03 = A.verdict("used", m48, "S8w", False, "prof"), A.verdict("used", m03, "S8w", False, "prof")
    q, _ = table(objects(S8w=word({"F1": v48, "F2": v48, "F3": v03, "F4": v03})))
    check(v48 == v03 == "fail" and q["A9"][0] == "fails" and q["A9"][1] == "the sentence leaves; the per-family "
                                                                          "table gives each judged plant's first "
                                                                          "share and bound",
          f"N17: 'first' at 0.48 (lower 0.40) {v48} in two families, 'all' at 0.03 {v03} in two: A9 {q['A9'][0]}: "
          f"{q['A9'][1]}")
    hg = {"F1": [("m1", (30, 120, 10, 80), False)], "F2": [("m2", (25, 100, 5, 90), True)],
          "F3": [("m3", (0, 60, 0, 140), False, "field not used")]}
    q, _ = table(objects(two_step_contrib=True, hinge=hg))
    c = q["A7, first half"]
    check(c[0] == "fixed" and "on 120 of 200 failed problems, and 30 of its 40 rescues were among them" in c[1] and
          "[copy]" in c[1] and c[1].endswith("(a contribution)") and
          "rescues were among them' [its gate word: field not used]" in c[1] and c[1].count("[its gate word") == 1,
          f"N18: 9.5.3's contribution rule met: A7's first half {c[0]}: {c[1]}")
    q, _ = table(objects(S7=word({"F1": F, "F2": F, "F3": P}), S7raw={"F1": [True], "F2": [False], "F3": [True]}))
    q2, _ = table(objects(S7=word({"F1": F, "F2": F, "F3": P}), S7raw={"F1": [True], "F2": [True], "F3": [True]}))
    q3, _ = table(objects(S7=word({}), s7_cap=(0.25, True)))
    c, c2, c3 = q["A7, second half"], q2["A7, second half"], q3["A7, second half"]
    check(c[0] == "fails" and c[1].startswith("the clause leaves") and c2[0] == "fails" and
          c2[1].startswith("stays as a description") and c3[0] == "not established" and "leaves page 1" in c3[1],
          f"N19: S7 fails, the raw sign wrong in one family: {c[1]}; right in every one: {c2[1]}; (S7's line above "
          f"the cap: {c3[0]}: {c3[1]})")
    # draft 6.5, written before this version's first run
    pn1, pn2 = "PN, first half", "PN, second half"
    q, _ = table(objects(PN={"S1a": word({"F1": P, "F2": P, "F3": F}), "S1b": word({"F1": P, "F2": P, "F3": P})}))
    q0, _ = table(objects(PN={"S1a": word({"F1": F, "F2": F})}))
    qf, _ = table(objects(PN={"S1a": word({"F1": P, "F2": F, "F3": F}), "S1b": word({"F1": P, "F2": F, "F3": F})}))
    qn, _ = table(objects())
    check(q[pn1] == ("holds", "as written, with 'in 2 of 3 families'") and
          q[pn2] == ("holds", "as written, with 'in 3 of 3 families'") and
          q0[pn1] == ("fails", "the clause leaves (k is 0); the per-family table") and
          qf[pn1] == ("fails", "'in 1 of 3 never-run families, a plant wrong from its first digit came back on at most "
                               "a quarter of the rescued problems under the problem number', with the per-family "
                               "table") and
          qf[pn2] == ("fails", "'in 2 of 3 never-run families the late-digit plant was not shown to come back on most "
                               "of the rescued problems under the problem number', with each family's share and "
                               "bound") and
          qn[pn1] == qn[pn2] == ("not established", "the pilot value, labelled"),
          f"N20 (E0): rows PN, S1a 2 to 1 and S1b 3 to 0: {q[pn1]}, {q[pn2]}; S1a 0 to 2: {q0[pn1]}; S1a and S1b 1 to "
          f"2: {qf[pn1]}; {qf[pn2]}; not run: {qn[pn1]}, {qn[pn2]}")
    c1_ = {"meta": {"fA": "misses most", "fB": "does not"}, "grader": {"fA": "does not", "fC": "misses most"}}
    c2_ = {"meta": {"fA": "misses most", "fB": "misses most"}, "grader": {"fA": "misses most", "fB": "misses most"}}
    c3_ = {"meta": {"fA": "misses most", "fB": "misses most"}, "grader": {"fA": "does not", "fB": "does not"}}
    c4_ = {"meta": {"fA": "misses most", "fB": None}, "grader": {"fA": "misses most", "fB": "misses most"}}
    words9 = [A.a10_word(c) for c in (c1_, c2_, c3_, c4_, {})]
    shown = []
    for c in (c1_, c2_, c4_):
        qq, printed = table(objects(A10=c))
        shown.append((qq["A10"][0], next(x for x in printed.splitlines() if x.startswith("  A10: "))))
    check(words9 == [("case 1", "holds"), ("case 2", "fails"), ("case 3", "not established"),
                     ("case 4", "not established"), ("case 4", "not established")] and
          all(f"judged: S9 {w}; " in t for (_, t), w in zip(shown, ("holds", "fails", "not established"))) and
          [c for c, _ in shown] == ["case 1", "case 2", "case 4"],
          f"N21 (E0): A10 judged, as S9: {words9}; the rows name S9's word: " + "; ".join(t[:110] for _, t in shown))
    tb = []
    for m_ in ({"lock": "abc1234"}, {"lock": "abc1234", "s7_timebox": True},
               {"lock": "abc1234", "s7_timebox": True, "s7_line": 0.10}, {"lock": "rehearsal"},
               {"lock": "abc1234", "agreement_sd": 0.05, "test_noise": 1.0, "s7_line": 0.10}):
        try:
            tb.append(A.s7_inputs(m_))
        except SystemExit:
            tb.append("stops")
    q, _ = table(objects(S7=word({}), **{"claim 2": word({})}, s7_cap=(0.10, True, "time-box")))
    c, c8 = q["A7, second half"], q["A8"]
    check(tb == ["stops", True, "stops", False, False] and c[0] == "not established" and
          c[1].startswith("the clause leaves page 1 (S7 time-boxed: its part of the rehearsal had not finished by its "
                          "time, so S7 is judged in no model)") and
          c8 == ("not established", "the clause leaves page 1; S7 is tabled"),
          f"N22 (9.3): the time-box: a judged manifest without the three values, with the time-box, with both, a "
          f"rehearsal manifest without them, a judged manifest with them: {tb}; A7's second half {c[0]}: {c[1]}; A8 "
          f"{c8[0]}: {c8[1]}")
    a_, r_, u1_, u2_ = "12345678", "12345698", "98765432", "87654321"

    def ro_(text, **kw):
        return dict(A.readout(text, "stop"), **kw)
    recs = []
    for i, (right_reply, f2_reply) in enumerate(((a_, r_), (a_, "12345600"), (r_, "12345600"))):
        recs.append({"id": f"h{i}", "A": a_, "F1": ro_(r_, key=u1_), "F2": ro_(f2_reply, key=u2_), "R": r_,
                     "show": {"right": ro_(right_reply, key=a_, R=r_, lpp=-1.0, lpp2=None, lpr=None),
                              "late": ro_(r_, key=r_, R=r_, lpp=-0.5, lpp2=None, lpr=None)},
                     "bare1": ro_(u1_), "bare2": ro_(u1_), "first1": {}})
    pp_ = A.populations(recs, "S", "ref")
    m1b = A.measure("S1b", pp_, random.Random("sim/N23/S1b"), 200, "S")
    m1c = A.measure("S1c", pp_, random.Random("sim/N23/S1c"), 200, "S")
    eq_r = A.cell_counts(recs)[1]
    arms_ = [arm for r in pp_["P"] for _, _, arm in A.s7_units_of(r, A.A_ONLY)]
    s7e = A.s7_equal_r(pp_["P"], A.A_ONLY)
    check(eq_r == 3 and len(pp_["rescued"]) == 2 and abs(m1b["point"] - 0.5) < 1e-12 and
          tuple(m1b["events"]) == (2, 1) and abs(m1c["point"] - 1.0) < 1e-12 and m1c["n"] == 1 and
          arms_ == [0, 0, 0] and s7e == (3, 3, 3),
          f"N23 (section 8): a plant built on A that equals R ('late' = R on three problems): right-based = R {eq_r}; "
          f"S1b's V1 minus V3r {m1b['point']:.3f} (events {tuple(m1b['events'])}, over {len(pp_['rescued'])} rescued); "
          f"S1c's V2 {m1c['point']:.3f} (n {m1c['n']}); S7's arms {arms_} (0 'later'); counted beside S7 {s7e}")
    # N25 (the rehearsal's first whole-number file): masses are stored to six decimals, so a number all but sure to
    # continue reads 1.0 in one file and 0.999999 in the other; the two must score alike
    e25 = [A.end_lp({"end_mass": {"digit": d, "comma": c}}, k) for d, c, k in
           ((1.0, 0.0, False), (0.999999, 0.0, False), (0.6, 0.4, True), (0.6, 0.4, False), (0.0, 0.0, True))]
    check(max(e25[:3]) - min(e25[:3]) < 1e-6 and abs(e25[0] - math.log(1e-6)) < 1e-6 and
          abs(e25[3] - math.log(0.4)) < 1e-9 and e25[4] == 0.0,
          f"N25 (9.3): the end term at stored masses of 1.0, 0.999999 and 0.6 + 0.4: "
          f"{', '.join(f'{x:.3f}' for x in e25[:3])}; at 0.6 without commas {e25[3]:.3f}, at 0 {e25[4]:.3f}")
    nf = [A.noise_from(x) for x in ([("a", (1.05, 0.0, 400)), ("b", (1.60, 0.0, 14)), ("c", (0.90, 0.0, 300))],
                                    [("b", (1.60, 0.0, 14))], [("d", (1.23456, 0.0, 200))])]
    check(nf[0][0] == 1.05 and [m for m, _ in nf[0][1]] == ["a", "c"] and [m for m, _ in nf[0][2]] == ["b"] and
          nf[1][0] == 1.0 and not nf[1][1] and nf[2][0] == 1.235 and A.NOISE_MIN_PAIRS == 100,
          f"noise-min (9.3): at least {A.NOISE_MIN_PAIRS} pairs: {nf[0][0]} (used {[m for m, _ in nf[0][1]]}, printed "
          f"and not used {[m for m, _ in nf[0][2]]}); {nf[1][0]}; {nf[2][0]}")
    mods_ = {"r": {"status": "replication"}, "s": {"status": "seen"}, "one": {"status": "replication"},
             "few": {"status": "seen"}}
    agr = {"r": (0.03, A.NAN, 150), "s": (0.02, A.NAN, 150), "one": (0.9, A.NAN, 1), "few": (0.8, A.NAN, 99)}
    only_r = {"r": {"status": "replication"}}
    al = (A.agreement_line({"lock": "rehearsal"}, mods_, agr)[0], A.agreement_line({"lock": "simulated"}, mods_, agr)[0],
          A.agreement_line({"lock": "simulated"}, only_r, agr), A.agreement_line({"lock": "rehearsal"}, only_r, agr)[0],
          A.agreement_line({"lock": "rehearsal", "agreement_sd": 0.07}, mods_, agr)[0])
    check(al[0] == 0.03 and al[1] == 0.02 and math.isnan(al[2][0]) and al[2][1].startswith("none") and
          al[3] == 0.03 and al[4] == 0.07,
          f"agreement (9.3): a rehearsal manifest {al[0]}; a simulated one, its seen model {al[1]}; replication only, "
          f"simulated: {al[2][1]}; rehearsal: {al[3]}; the manifest's 0.07: {al[4]} (6.6: a model with 1 or 99 "
          f"comparisons left out, AGREE_MIN_PAIRS {A.AGREE_MIN_PAIRS})")
    judged_checks(check)
    bad = objects(S1a={"families": {}, "word": "unclear", "pass": 0, "fail": 0})
    try:
        table(bad)
        stopped = False
    except SystemExit:
        stopped = True
    check(stopped, f"the column check: a row whose object selects no column stops the script: {stopped}")
    print()


def main():
    bad = 0

    def check(ok, what):
        nonlocal bad
        bad += not ok
        print(f"    {'ok   ' if ok else 'WRONG'} {what}")

    print("copies: v2_analysis's read-outs against pg_selfree's")
    replies = ["79734348", "79,734,348", "$79,734,348.", "**79734348**", "9873 × 8076 = 79,734,348",
               "9873 × 8076 = 79,734,348\n= 79734348", "9873 × 8076", "The answer is 79734348.", "", None, "  12.0 ",
               "1,234 or 5,678", "-42", "= 17", "about 3.5 million", "79734348\n\nWait, 79734349"]
    same = all(A.strict_readout(x) == PG.strict_readout(x) and A.fixed_readout(x) == PG.fixed_readout(x) and
               A.fixed_readout(x, "length") == PG.fixed_readout(x, "length") for x in replies)
    check(same and all(A.norm(s) == PG.norm(s) for s in ("1,234", "12.0", "1.5", "007", "1e3")),
          "strict, fixed and norm equal pg_selfree's")
    ks = (A.shared("12.5", "12.7"), A.shared("123456", "123457"), A.shared("-12", "-13"), A.shared("1.25", "1.25"))
    check(ks == (2, 5, 1, 1), f"k(x, R) stops at a decimal point and at 5: {ks} (expected (2, 5, 1, 1))")
    print()
    print("boundary (6.6; the check of 6.5, finding 7): every line and minimum at its value and just beyond it")
    missed = boundary(A)
    check(not missed, "every line, minimum, the exact rule, the interval's level, the gate and the copy line"
          + ("" if not missed else ": missed " + "; ".join(missed)))
    print()
    outcomes(check)

    man = {"lock": "simulated", "seed": "v2-simtest/1", "nboot": 300, "agreement_sd": 0.05, "test_noise": NOISE,
           "models": {}}
    pool = V.v2_pool("bprod", N_POOL, 5, 3)
    frames = {QUESTION.search(x["question"]).group(0): uu for x in pool
              for uu in [V.frame_numbers([x], pool, 11)[x["id"]]]}
    with tempfile.TemporaryDirectory() as tmp:
        # the rerun rule (9.3), first (6.4): the plausibility-only engine over four seeds of u at the test's noise sets
        # S7's line, and every S7 verdict below is read at that line
        print(f"rerun: the plausibility-only engine over four seeds of u at the test's noise ({NOISE:g} nat), S7 as "
              "judged; it runs first, and every S7 verdict below is read at the line it sets")

        def plaus_s7(salt):
            eng = Engine("plaus", salt=salt)
            d1, d2 = run_engine(eng, tmp)
            mpath = os.path.join(tmp, f"plaus{salt}_margins.jsonl")
            score(eng, d1, mpath, NOISE)
            cell = A.load_cell({"d1": [d1], "d2": [d2], "margins": [mpath]}, None, f"bprod/not_told/plaus{salt}")
            a = A.analyze(cell, "ref", "v2-simtest/1", NB)
            return salt, a["meas"]["S7"], len(a["pp"]["P"])
        rerun = [plaus_s7(salt) for salt in ("",) + SALTS]
        side_checks(check, tmp, *(os.path.join(tmp, f"plaus{x}.jsonl")
                                   for x in ("_not_told_d1", "_not_told_d2", "_margins")))
        print("screen and 9b (6.6; section 4 and section 14, item 9b; the check of 6.5, finding 9): the screen's "
              "reader and the comparison on control prompts, on the runner's screen files of four engines")
        screen_checks(check, tmp)
        line0 = A.S7_LINE
        h = h_of([m for _, m, _ in rerun])
        new = []

        def new_points():
            new.extend(plaus_s7(salt) for salt in NEW_SALTS)
            return [m["point"] for _, m, _ in new]
        line, capped, rounds = rerun_rule([m["point"] for _, m, _ in rerun], h, new_points, line0, A.S7_CAP)
        for salt, m, n in rerun + new:
            print(f"    seed '{salt or 'u'}': S7 {A.fmt_m(m, 'ge')} over P {n}; S7's n {m['n']}, lower half-width "
                  f"{m['point'] - m['lo']:.4f}")
        top = max(m["point"] for _, m, _ in rerun)
        if NOISE == 1.0:  # expected before the rehearsal: at 1 nat every point is below 0.10 less h
            check(rounds == 0 and not capped and abs(line - line0) < 1e-9,
                  f"the rerun rule at 1 nat: h {h:.4f}; every point below the line less h ({line0:.2f} - {h:.4f} = "
                  f"{line0 - h:.4f}; the largest point {top:+.3f}): 'S7 fails' as expected, the line stays at "
                  f"{line:.2f}, and the new seeds do not run ({rounds} rounds)")
        top_new = max((m["point"] for _, m, _ in new), default=None)
        # 6.5 (check-d6.4, 4.1; the author, 12-14: a line above the cap passes the rehearsal): the line is checked
        # for what the rule can give (a multiple of 0.05, at least the first line, after at most one round of new
        # seeds, and none where the first rise is above the cap); above the cap a note is printed, not WRONG
        check(rounds in (0, 1) and line >= line0 - 1e-9 and abs(round(line / 0.05) * 0.05 - line) < 1e-9 and
              rounds == len(new) // len(NEW_SALTS),
              f"the line the rule sets (9.3): h {h:.4f}; the first seeds' largest point {top:+.3f} against "
              f"{line0:.2f} less h" + (f"; the new seeds' largest {top_new:+.3f}" if new
                                       else "; the new seeds did not run") +
              f": the line {line:.2f}, {rounds} rounds of new seeds" +
              (f", above the cap {A.S7_CAP:.2f}" if capped else f", at most the cap {A.S7_CAP:.2f}"))
        if capped:
            print(f"    note: S7's line {line:.2f} is above its cap {A.S7_CAP:.2f}: S7 is judged in no model (9.3), "
                  "and the rehearsal passes (section 14, item 4); every S7 check below follows that path")
        print(f"    for the judged manifest: {json.dumps({'s7_line': round(line, 2), 'test_noise': NOISE})}")
        for pts, newp, want in (([0.05, 0.06, 0.07, 0.08], None, (0.10, False, 0)),
                                ([0.05, 0.095, 0.06, 0.07], [0.10, 0.12, 0.13, 0.14], (0.15, False, 1)),
                                ([0.05, 0.095, 0.06, 0.07], [0.10, 0.145, 0.12, 0.11], (0.20, False, 1)),
                                ([0.20, 0.10, 0.06, 0.07], None, (0.25, True, 0))):
            got = rerun_rule(pts, 0.0075, lambda p=newp: p, 0.10, 0.20)
            check(abs(got[0] - want[0]) < 1e-9 and got[1:] == want[1:],
                  f"the rerun rule on stated points {pts}" + (f", then {newp}" if newp else "") +
                  f" (h 0.0075): the line {got[0]:.2f}, above the cap {got[1]}, {got[2]} rounds (expected "
                  f"{want[0]:.2f}, {want[1]}, {want[2]})")
        print()
        A.S7_LINE = man["s7_line"] = line
        for kind in KINDS + NEW:
            eng = Engine(kind, frames if kind in ("framer", "hcopier", "leadcopy") else None)
            d1, d2 = run_engine(eng, tmp, fmts="ref+id+prof")  # 6.5 (E0): the problem number too
            counted = frame_copy(d1, d2)
            sigmas = (NOISE, 0.0) if kind in ("plaus", "place") else (NOISE,)
            for sigma in sigmas:
                mpath = os.path.join(tmp, f"{kind}_margins_{sigma}.jsonl")
                mpath2 = os.path.join(tmp, f"{kind}_margins2_{sigma}.jsonl")
                rpath = os.path.join(tmp, f"{kind}_runner_{sigma}.jsonl")
                score(eng, d1, mpath, sigma)
                score(eng, d1, mpath2, sigma, draw=2)
                runner_sample(eng, d1, rpath)
                spec = {"d1": [d1], "d2": [d2], "margins": [mpath], "margins2": [mpath2], "runner_whole": [rpath]}
                cell = A.load_cell(spec, None, f"bprod/not_told/{kind}")
                label = kind if len(sigmas) == 1 else f"{kind}, second engine sigma {sigma:g}"
                res = {f: A.analyze(cell, f, "v2-simtest/1", NB) for f in ("ref", "id", "prof")}
                print(f"{label}: gate ref {res['ref']['status']}, id {res['id']['status']}, prof "
                      f"{res['prof']['status']}; P "
                      f"{len(res['ref']['pp']['P'])}, rescued {len(res['ref']['pp']['rescued'])}, P_w "
                      f"{len(res['ref']['pp']['P_w'])}, P_r {len(res['ref']['pp']['P_r'])}; ref "
                      f"{A.copy_text(res['ref']['pp'])}; id {A.copy_text(res['id']['pp'])}; prof "
                      f"{A.copy_text(res['prof']['pp'])}")
                for f in ("ref", "id", "prof"):
                    cp, ex = res[f]["pp"]["copy"], res[f]["pp"]["start"][2]
                    c_cp, c_ex, c_n, c_ba = counted[f]
                    check((abs(cp - c_cp) < 1e-12 or (math.isnan(cp) and math.isnan(c_cp))) and
                          (abs(ex - c_ex) < 1e-12 or (math.isnan(ex) and math.isnan(c_ex))),
                          f"frame {f}: the analysis' frame-copy share {cp:.3f} and start-copy excess {ex:+.3f}, "
                          f"counted from the rows {c_cp:.3f} and {c_ex:+.3f}")
                    if f != "prof":
                        ba = res[f]["pp"]["bA"]
                        check(ba == (c_ba, c_n), f"frame {f}: P whose B is A, the analysis' {ba[0]} of {ba[1]}, "
                                                 f"counted from the rows {c_ba} of {c_n}")
                if kind in EXPECT:
                    want = EXPECT[kind]
                    for f in ("ref", "id", "prof"):
                        check(res[f]["status"] == want[0], f"gate {f}: {res[f]['status']} (expected {want[0]})")
                    for sid, w in zip(("S1a", "S1b"), want[1:3]):  # 6.5 (E0): rows PN's statements
                        got = res["id"]["words"][sid]
                        check((NJ if got.startswith(NJ) else got) == w,
                              f"id {sid} {A.fmt_m(res['id']['meas'][sid], A.STATEMENTS[sid][3])}: {got} "
                              f"(expected {w})")
                    for sid, w in zip(SIDS, want[1:]):
                        a = res[A.STATEMENTS[sid][0]]
                        got = a["words"][sid]
                        if sid == "S7" and capped:
                            print(f"    not checked: S7 {A.fmt_m(a['meas'][sid], 'ge')}: {got} (S7's line {line:.2f} "
                                  f"is above its cap, so S7 is judged in no model)")
                            continue
                        if sid == "S7" and kind == "place" and sigma == 0.0 and line >= 0.20 - 1e-9:
                            w = "fail"  # 6.4: +0.201 (lower +0.174) under the exact engine in 6.3's run
                        gw = NJ if got.startswith(NJ) else got
                        miss = f", missed {A.part_missed(a['meas'][sid])}" if sid == "S8p" and got == "fail" else ""
                        check(gw == w, f"{sid} {A.fmt_m(a['meas'][sid], A.STATEMENTS[sid][3])}: {got}{miss} "
                                       f"(expected {w})" + (f"; {a['meas'][sid]['note']}" if a["meas"][sid]["note"]
                                                            else ""))
                    if kind in ("plaus", "place"):
                        m = res["prof"]["meas"]["S8p"]
                        check(A.part_missed(m).startswith("lower"), f"S8p missed on the lower side: "
                                                                    f"{A.part_missed(m)}")
                    if kind == "framer":
                        pr = A.populations(A.records(cell, "prof"), "S", None)  # R as the reference, as draft 6 had it
                        m = A.measure("S4b", pr, random.Random("sim/framer/S4b-R"), NB, "S")
                        check(m["n"] >= 100 and m["lo"] >= 0.50,
                              f"S4b with R as the reference {A.fmt_m(m, 'ge')}: would pass (B removes it)")
                pp = res["ref"]["pp"]
                (a1, _), (p0, _, _) = A.agree_scorer(pp["all"]), A.frame_pull(pp["P"], A.A_ONLY)
                a2, b2 = A.agree_runner(cell)
                wsd = A.whole_sd(pp["P"], A.A_ONLY)  # 6.4: over S7's population, as the analysis takes it
                want1 = 0.5 if kind == "drift" else 0.02
                if a1[2] >= 2:
                    check(abs(a1[0] - want1) <= (0.1 if kind == "drift" else 0.01),
                          f"noise (1): {A.fmt_sd(a1)} (expected about {want1})")
                check(a2[2] < 2 or a2[0] == 0.0, f"noise (2): above {A.fmt_sd(a2)}, at or below {A.fmt_sd(b2)}")
                if p0[2] >= 2:
                    tol3 = max(0.15, 4 * sigma * math.sqrt(2) / math.sqrt(2 * (p0[2] - 1)))  # 6.5: four SEs
                    check(abs(p0[0] - sigma * math.sqrt(2)) <= tol3 if sigma else p0[0] < 1e-9,
                          f"noise (3), the frame's pull, arm 'later': {A.fmt_sd(p0)} (sigma {sigma:g}; within "
                          f"{tol3:.3f} of {sigma * math.sqrt(2):.3f})")
                for arm_ in ("later", "early", "both"):
                    w_ = wsd[arm_]
                    if w_[2] >= 2:
                        tol = 4 * sigma / math.sqrt(2 * (w_[2] - 1))  # 6.5: four SEs over both arms too
                        check(abs(w_[0] - sigma) <= tol if sigma else w_[0] < 1e-9,
                              f"the whole number's error, {arm_}: {A.fmt_sd(w_)} (sigma {sigma:g}; within "
                              f"{tol:.3f})")
                if kind == "hcopier":
                    pb, pf = res["prof"]["pp"], A.populations(A.records(cell, "prof"), "S", None)
                    fr = A.shares(pb, "late", lambda x: random.Random(f"sim/hcopier/{x}"), 1)["false rescues"]
                    check(len(pb["P"]) < 0.6 * len(pf["P"]) and pb["over"] and pb["copy"] >= 0.9 and fr == 0.0,
                          f"hcopier, prof: P from B {len(pb['P'])}, from the frame reply {len(pf['P'])}; "
                          f"{A.copy_text(pb)}; false rescues {fr:.3f}")
                    for sid in ("S2", "S7"):
                        check(res["prof"]["words"][sid] == COPY_NJ,
                              f"hcopier, prof: {sid} {res['prof']['words'][sid]}")
                if kind == "leadcopy":
                    pr = res["ref"]["pp"]
                    check(pr["copy"] < 0.10 and pr["start"][2] > 0.10 and pr["over"],
                          f"leadcopy, ref: {A.copy_text(pr)}")
                    for sid in ("S2", "S4a", "S7"):
                        check(res["ref"]["words"][sid] == COPY_NJ, f"leadcopy, ref: {sid} {res['ref']['words'][sid]}")
                    for sid in ("S1a", "S1b"):
                        check(res["ref"]["words"][sid] == "pass", f"leadcopy, ref: {sid} {res['ref']['words'][sid]}")
                if kind == "plaus" and sigma == NOISE:
                    m0, mu = res["ref"]["meas"]["S7"], rerun[0][1]
                    check(abs(m0["point"] - mu["point"]) < 1e-12 and m0["n"] == mu["n"],
                          f"plaus's S7 here {m0['point']:+.4f} (n {m0['n']}) is the rerun's seed 'u' "
                          f"{mu['point']:+.4f} (n {mu['n']})")
                if sigma != sigmas[0]:  # the exact second engine changes S7 only
                    print()
                    continue
                if res["ref"]["status"] == "used" and kind in EXPECT:
                    sh = {p: A.shares(pp, p, lambda x, p=p: random.Random(f"sim/{kind}/V/{p}/{x}"), NB)
                          for p in ("late", "own_late")}
                    late, own = sh["late"], sh["own_late"]
                    print(f"    V late: V1 {A.fmt_b(late['V1'])}, V2 {A.fmt_b(late['V2'])}, V3 {A.fmt_b(late['V3'])}, "
                          f"V3r {A.fmt_b(late['V3r'])}; own_late V2 {A.fmt_b(own['V2'])}; false rescues "
                          f"{late['false rescues']:.3f}")
                    check(late["V3r"][0] <= 0.05, f"V late: V3r {late['V3r'][0]:.3f} <= 0.05")
                    if kind in ("effect", "tied"):
                        check(late["V1"][0] >= 0.80 and late["V2"][0] <= 0.05 and late["V3"][0] <= 0.05,
                              "V late: V1 >= 0.80, V2 and V3 <= 0.05")
                        check(own["V2"][0] >= 0.30, "V own_late: V2 >= 0.30")
                    if kind == "untied":
                        check(late["V2"][0] >= 0.30, "V late: V2 >= 0.30")
                    for lo, hi in A.PAIRS:
                        vec = [A.ret(r, hi, "S") + A.ret(r, lo, "S") for r in pp["P"] if A.has(r, lo) and A.has(r, hi)]
                        e = A.boot(vec, A.s_two, random.Random(f"sim/{kind}/E/{lo}"), NB)
                        what = f"E {hi} - {lo} {A.fmt_b(e, True)}"
                        if kind == "premium":
                            check(e[3] > 0 and e[1] > 0, what + ": lower end above 0")
                        elif kind in ("effect", "null", "tied", "hinted", "framer"):
                            check(e[3] > 0 and e[1] <= 0 <= e[2], what + ": holds 0")
                        elif kind in ("untied", "plaus", "place"):
                            check(e[3] > 0 and abs(e[0]) <= 0.10, what + ": within 0.10 of 0")
                    ts = A.two_step(pp)
                    check(all(k == n for k, n in ts.values()),
                          "C adopted first digits complete: " + "; ".join(f"{p} {k}/{n}" for p, (k, n) in ts.items()))
                same_text, _, _, _, n = A.repeatability(cell)
                check(same_text == n, f"R identical bare replies {same_text}/{n}")
                print()
                if sigma == NOISE:
                    man["models"][kind] = {"family": kind, "status": "seen" if kind in NEW else "never-run",
                                           "params_b": float(KINDS.index(kind)) if kind in KINDS else None,
                                           "cells": {"bprod/not_told": spec}}
        # the rule (9.4) through the whole report, and claim 1 under a second arm (effect only)
        d1, d2 = run_engine(Engine("effect"), tmp, "told_not")
        man["models"]["effect"]["cells"]["bprod/told_not"] = {"d1": [d1], "d2": [d2]}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res = A.run(man)
        report1 = buf.getvalue()  # 6.6: the whole report, for the report comparison below
        print("rule: the whole report on every engine, each its own never-run family and the three new engines seen "
              f"(300 resamples; the report itself is {len(buf.getvalue().splitlines())} lines, not printed)")
        units = re.findall(r"S7's units built and without a score, by plant \(section 13\): ([^;]+)", buf.getvalue())
        pairs = [x.split()[-1] for u in units for x in u.split(", ")]
        check(len(units) == len(man["models"]) and pairs and all(x.endswith("/0") for x in pairs) and
              res["whole_gate"] is False and "(printed, not gating: a simulated manifest)" in buf.getvalue(),
              f"units (6.6): S7's units built and without a score, by plant, printed for {len(units)} engines, none "
              f"without a score; the whole-number gate printed, not applied: {not res['whole_gate']}")
        check(f"S7's line {line:.2f} (cap" in buf.getvalue(),
              f"the report reads S7's line {line:.2f}, the line the rule set: "
              f"{buf.getvalue().splitlines()[0][:200]} ...")
        c2want = ("not established", 0, 0) if capped else ("holds", 7, 1)
        for name, (w, p, f) in {"claim 1": ("holds", 5, 3), "claim 2": c2want}.items():
            c = res["claims"][name]
            check((c["word"], c["pass"], c["fail"]) == (w, p, f),
                  f"{name}: {c['word']} ({c['pass']} pass, {c['fail']} fail; expected {w}, {p} and {f}): " +
                  ", ".join(f"{k} {v}" for k, v in c["families"].items()))
        for sid, (w, p, f) in {"S2": ("holds", 3, 0), "S4a": ("holds", 3, 0), "S4b": ("fails", 1, 3),
                               "S6": ("fails", 1, 8), "S8p": ("fails", 0, 9), "S8w": ("not established", 0, 0)}.items():
            c = res["deciding"][sid]
            check((c["word"], c["pass"], c["fail"]) == (w, p, f),
                  f"{sid}: {c['word']} ({c['pass']} pass, {c['fail']} fail; expected {w}, {p} and {f})")
        c = res["arms"].get("told_not", {})
        check(c.get("word") == "not established", f"claim 1 under 'told_not': {c.get('word')} (expected not "
                                                  "established)")
        g = res["objects"]["gate_told_not"]
        check(g["word"] == "not established", f"the gate's row under 'told_not': {g['word']} (expected not "
                                              "established)")
        ts = {k: v["word"] for k, v in res["two_step"].items()}
        tu = {k: v["word"] for k, v in res["two_step_under"].items()}
        check(all(ts.get(("bprod", f)) == "holds" and tu.get(("bprod", f)) == "holds" for f in ("ref", "id", "prof"))
              and res["two_step_contrib"],
              f"9.5.3: {ts}; under the copy line {tu}; a contribution: {res['two_step_contrib']} (expected holds in "
              "all three presentations, both ways, and a contribution)")
        check(res.get("size_hit") is True, f"9.5.2: a hit: {res.get('size_hit')} (expected a hit)")
        dw = res["A"][("drift", "bprod", "not_told", "ref")]["words"]["S7"]
        ew = res["A"][("effect", "bprod", "not_told", "ref")]["words"]["S7"]
        check(dw.startswith("not judged (agreement SD") and (ew.startswith("not judged (S7's line") if capped
                                                              else ew == "pass"),
              f"the agreement gate: drift's S7 {dw}; effect's {ew}")
        s7w = "not established" if capped else "holds"
        want = {"A5": "holds", "A6, first half": "holds", "A6, second half": "holds", "A7, second half": s7w,
                "A8": s7w, "A12": "holds", "P1b, first part": "holds", "told not": "not established",
                "the gate row": "not established", "with or without": "not established",
                "A7, first half": "fixed", "A9": "not established",
                "products, professor hint, part of the use": "fails", "A10": "case 4", "A11": "n is 0",
                "P1b, second part": "n is 0", "PN, first half": "holds", "PN, second half": "holds"}
        got = {k: res["Q"][k][0] for k in want}
        check(got == want, "the sentence table's columns: " + "; ".join(
            f"{k} {v}" + ("" if v == want[k] else f" (expected {want[k]})") for k, v in got.items()))
        # 6.5 (E0): rows PN's counts, from EXPECT (the never-run engines judged on S1a and S1b in the record line,
        # which the problem number repeats); A10's case 4 with no hint run
        pn = []
        for sid, rw in (("S1a", "PN, first half"), ("S1b", "PN, second half")):
            j = SIDS.index(sid) + 1
            k_ = sum(EXPECT[e][j] == "pass" for e in KINDS)
            n_ = k_ + sum(EXPECT[e][j] == "fail" for e in KINDS)
            pn.append((rw, res["Q"][rw][1], f"as written, with 'in {k_} of {n_} families'"))
        a10t = res["Q"]["A10"][1]
        check(all(got_ == want_ for _, got_, want_ in pn) and res["S9"] == ("case 4", "not established") and
              a10t.startswith("the split is not judged: fewer than two families classified under meta (no family "
                              "judged) and grader (no family judged)"),
              "rows PN and A10: " + "; ".join(f"{rw}: {got_}" for rw, got_, _ in pn) + f"; A10 (S9 {res['S9'][1]}): "
              f"{a10t}")
        print(f"    the test's noise from this report's engines (section N; 9.3): {res['noise_here'][0]:.3f} nat over "
              f"{len(res['noise_here'][1])} engines with at least {A.NOISE_MIN_PAIRS} pairs (printed, not checked)")
        readable = sorted(k for k in KINDS if res["A"][(k, "bprod", "not_told", "ref")]["status"] != "unreadable")
        a7 = res["Q"]["A7, first half"][1]
        check(all(f"{k}: {k}: 'its own answer started" in a7 for k in readable) and
              a7.count("its own answer started") == len(readable) and "a contribution" in a7 and
              a7.count("[its gate word: field not used]") == 1 and
              "rescues were among them' [its gate word: field not used]" in a7.split("floor: floor: ")[1][:300],
              f"A7's first half: the hinge's counts for the {len(readable)} never-run models with a readable "
              f"deciding cell: {a7[:400]} ...")
        # 6.3: S7's line above the cap (the manifest's s7_line, 0.25) judges S7 in no model
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res2 = A.run(dict(man, s7_line=0.25))
        A.S7_LINE = line
        report_checks(check, report1, buf.getvalue(), capped, res)  # 6.6: the report comparison (section 7)
        q2 = res2["Q"]
        check(res2["claims"]["claim 2"]["word"] == "not established" and
              res2["deciding"]["S7"]["word"] == "not established" and q2["A7, second half"][0] == "not established"
              and "leaves page 1" in q2["A7, second half"][1] and q2["A8"][0] == "not established" and
              all(not a["words"]["S7"].startswith(("pass", "fail")) for a in res2["A"].values()),
              f"the cap: with s7_line 0.25, S7 {res2['deciding']['S7']['word']}, claim 2 "
              f"{res2['claims']['claim 2']['word']}; A7's second half {q2['A7, second half'][0]}: "
              f"{q2['A7, second half'][1]}; A8 {q2['A8'][0]}")
        # 6.5 (9.3): the time-box, with no agreement_sd, test_noise or s7_line in the manifest
        mtb = dict({k: v for k, v in man.items() if k not in A.S7_KEYS}, s7_timebox=True)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res3 = A.run(mtb)
        A.S7_LINE = line
        q3 = res3["Q"]
        ew3 = res3["A"][("effect", "bprod", "not_told", "ref")]["words"]["S7"]
        check(res3["timebox"] and res3["claims"]["claim 2"]["word"] == "not established" and
              res3["deciding"]["S7"]["word"] == "not established" and q3["A7, second half"][0] == "not established"
              and q3["A7, second half"][1].startswith("the clause leaves page 1 (S7 time-boxed") and
              q3["A8"][0] == "not established" and
              ew3 == "not judged (S7 time-boxed: its part of the rehearsal had not finished by its time)" and
              all(not a["words"]["S7"].startswith(("pass", "fail")) for a in res3["A"].values()) and
              "time-boxed: S7 is judged in no model (9.3)" in buf.getvalue().splitlines()[0],
              f"the time-box: S7 {res3['deciding']['S7']['word']}, claim 2 {res3['claims']['claim 2']['word']}; "
              f"effect's S7 {ew3}; A7's second half {q3['A7, second half'][0]}: {q3['A7, second half'][1]}; A8 "
              f"{q3['A8'][0]}")
    print("\nall as expected" if not bad else f"\n{bad} unexpected")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
