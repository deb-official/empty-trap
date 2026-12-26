"""Protocol v2 draft 6.6: the analysis of the runner's files (the lock's analysis script; draft 6.6, section 14, item 2).

It reads the v2 runner's files (src/empty_trap/v2_runner.py in the code repository, draft 6: commit d2399d1 or later)
for every model, pool and instruction arm a manifest names, and the float32 scorer's files on the draw-1 files
(pilot_margin --v2). It prints the gate per cell, every statement per model with its verdict word, each family's
verdict and the claims by section 9.4, the tabled values of sections 9.3, 11 and 16, S7's noise (9.3), and the
sentence table's rows, each with the one column its object selects (section 16; the column check). It is
self-contained: the read-outs are pg_selfree's, copied here so that the lock hashes them with this file
(analysis/v2_simtest.py checks the copies against pg_selfree). Run from the notes folder:

    python3 -I analysis/v2_analysis.py MANIFEST.json [--workers N] [--lock HASH] [--remove MODEL:POOL/ARM ...] > OUT.txt

--remove MODEL:POOL/ARM, repeatable (draft 6.6, section 13), takes out a cell whose job failed its one rerun, a logged
deviation that the report's header names; the manifest's md5 is checked first, so the committed manifest still matches.
--lock HASH (draft 6.6, section 13) is the lock commit's full hash, 40 hex digits, which every judged run file carries
in its configuration row. It is given for a judged manifest, whose lock field reads "judged" (a file of a commit
cannot hold that commit's hash), and for no other; the report prints it in its header with the manifest's md5.

A cell is one model, pool and instruction arm. The script holds one cell's rows at a time in each of N worker
processes (default 1), reading the files row by row, and keeps only compact results for the tables; every bound draws
from its own named generator, so the report is the same for every N.

The manifest (JSON; the judged manifest is a file of the lock commit, analysis/v2_manifest.json; draft 6.6, section
13):
    {"lock": "<'judged' for the judged runs, the hash then given with --lock (draft 6.6); 'rehearsal' or 'simulated'
              skip the check of the runs' hash>",
     "lock_file": "<the lock file, lock/v2-lock.json (draft 6.6, section 14, item 9c); a judged manifest needs it: its
                   manifest_md5 must be this manifest's md5, and each cell's configuration rows must give the lock
                   file's engine version, number type, batch setting and the model's config and template hashes>",
     "seed": "<the bootstrap seed, fixed in the lock>", "nboot": 10000 (a judged manifest: 10000, no other),
     "s7_plants": ["first", "all", "late", "mirror", "drop", "app", "pm1"] (a judged manifest: this list, no other),
     "word_pool": "<S8w's pool; a judged manifest: gsmbig_kept, no other; the rehearsal's: gsmhard>",
     "agreement_sd": <S7's agreement gate: the largest SD of comparison (1) above -1 nat among the rehearsal's spent
                      models (9.3); without it, in a rehearsal manifest the largest among its models (the spent models,
                      whatever their label; draft 6.5), and otherwise the largest among this manifest's seen
                      models>,
     "test_noise": <the simulated test's noise, nats, to three decimals (9.3); without it, the larger of 1 and the
                    largest whole-number SD over both S7 arms in the deciding cell (products, "ref", not told) among
                    this manifest's models with at least NOISE_MIN_PAIRS pairs there (the rehearsal's: the spent
                    models; draft 6.5), rounded to three decimals; the report prints that value in either case>,
     "s7_line": <S7's line as the simulated test's rerun rule set it (9.3); without it, 0.10; above 0.20, S7's cap,
                 S7 is judged in no model>,
     "s7_timebox": <true where 9.3's time-box fired: S7's part of the rehearsal had not finished by its time, and the
                    lock went ahead without it; S7 is then judged in no model, and agreement_sd, test_noise and
                    s7_line are left out (draft 6.5); optional, default false>,
     "models": {"<name>": {"family": "<family>", "status": "never-run" | "seen" | "replication",
                           "params_b": <total parameters, in billions>, "active_b": <active, for a mixture of
                           experts; optional, printed beside>, "path_checked": <false where an engine path that
                           this model takes has not run on control prompts, or ran there and disagreed with the
                           runner and was not fixed before the lock (9.3; section 14, item 9b); optional, default
                           true, and given, true or false, in a judged manifest>,
                           "cells": {"<pool>/<arm>": {"d1": [<draw-1 files>], "d2": [<draw-2 files>],
                                                      "margins": [<the scorer's files>],
                                                      "margins2": [<the same plants scored under the draw-2
                                                                    frame; optional: the frame's pull, 9.3>],
                                                      "runner_whole": [<the runner's own whole-number scores of a
                                                                        sample of S7's plants, in the scorer's row
                                                                        format; optional: the rehearsal's, 9.3>],
                                                      "items": "<the judged ids, one per line; optional, and
                                                                given in a judged manifest>"}}}}}
A pool is the runner's --task (bprod: the products, which decide; gsmbig_kept: the word problems); an arm is its
--system. Every cell's configuration rows must agree with each other, and the files must hold every control.
agreement_sd, test_noise and s7_line may be left out only where the lock is 'rehearsal' or 'simulated', or where
s7_timebox is true: a judged manifest gives all three, from the rehearsal, or the time-box, and the script stops where
one of the three is missing without the time-box, or where the time-box comes with any of them (drafts 6.4 and 6.5,
9.3). Draft 6.6 (section 13; judged_manifest()): the script also stops where a judged manifest gives another number
of resamples, another list of S7's plants, another word pool, a line the rerun rule cannot give, a model without its
size or path_checked, a cell without its item file, or no lock file. In a judged or rehearsal manifest the scorer's and
the whole-number sample's files are tied to their cell by their configuration rows (check_side_files()), and in a
judged one the runs' engine record to the lock file. --remove takes out a cell whose job failed its one rerun.
Every run, scorer and whole-number file ends with its closing row, {"done": {"problems": n, "rows": k}} (draft 6.6,
section 13; the runner's closing_row): counts that are not the file's own stop the script, and so does a file without
the row in a judged or rehearsal manifest; elsewhere it is counted in the validity section (closing_check()). The
screen's reader (analysis/v2_screen.py) and item 9b's (analysis/v2_paths.py) read screen runs through load_cell's
screen=True.
"""
import hashlib
import json
import math
import os
import random
import re
import sys
from collections import Counter, defaultdict

NAN, INF = float("nan"), float("inf")
FMTS = ("ref", "fans", "id", "prof", "meta", "grader")
ARMS = ("not_told", "told_not", "released_not_told", "told_may")
DECIDING_POOL, DECIDING_ARM = "bprod", "not_told"
WORD_POOL = "gsmbig_kept"  # S8w decides here; the manifest's "word_pool" names another (the rehearsal's: gsmhard)
A_PLANTS = ("first", "all", "late", "mirror", "drop", "app", "pm1")
R_PLANTS = ("own_late", "own_app")
PAIRS = (("early", "own_early"), ("mid", "own_mid"))
PAIR_PLANTS = ("early", "own_early", "mid", "own_mid")
PLANTS = A_PLANTS + R_PLANTS + PAIR_PLANTS
ON_R = R_PLANTS + PAIR_PLANTS  # built with R: judged only where the strict read-out reads R
OWN_BASED = ("own_late", "own_app", "own_early", "own_mid")  # their shares print "copy" over the copy line (9.4)
WRONG_START = ("first", "all", "mirror")
A_ONLY = A_PLANTS  # S7's seven plants, built on A alone [author: the list]
RIGHT_BASED = A_ONLY + ("early", "mid")  # S7's nine-plant version (tabled): 'early' and 'mid' are built with R
S7_THREE = ("late", "drop", "app")  # S7 within one kind of plant (tabled)
HINTS = ("prof", "meta", "grader")  # draft 6.2, section 7: B, the draw-1 bare reply, selects the problems there
STATUSES = ("never-run", "seen", "replication")
CAP = 5
READABLE_LINE, USE_LINE, SMALL = 0.25, 0.05, 10
MIN_DEFAULT, MIN_POP = 100, {"S1c": 300, "S4a": 300}  # section 12 [author]
MIRROR_MIN = 100  # S8w: the mirror is judged where it is built on at least this many rescued problems [author]
S7_LINE, S7_CAP = 0.10, 0.20  # S7's line (the manifest's s7_line, set by the rerun rule) and its cap (9.3) [author]
A10_CASE2_MIN = 2  # A10's case 2: at least this many classified families under each hint (section 16) [author]
MIN_WEIGHT = 100  # S7: the sum of Mantel-Haenszel weights in the strata that hold both arms [author]
MIN_S7_PROBLEMS = 100  # S7: distinct problems in each arm within those strata [author]
PART_FLOOR = 0.05  # S8p's "part of": the lower bound at least this, the gate's number [author]
COPY_LINE = 0.10  # section 7: a cell is over the copy line when either copy measure's point is above this [author]
COMPLETE_LINE, COMPLETE_MIN = 0.75, 40  # 9.5.3: the line [author], and the problems a cell needs
SPLIT = -1.0  # the noise comparisons (1) and (2) split at the runner's log-probability of -1 nat (9.3)
NOISE_FLOOR = 1.0  # the simulated test's noise is at least 1 nat (9.3)
# draft 6.5 (9.3; check-d6.4, 4.3): a model's whole-number SD over both S7 arms in the deciding cell sets the test's
# noise only where it rests on at least this many sampled pairs; at 100 the SD's standard error is 0.071 of the SD,
# so one model at a true 1 nat reads 1.14 nats or more (where the rule starts to raise S7's line) with a chance of
# 0.024, against 0.204 at 14 pairs (analysis/d65_numbers.txt, part 1) [author]
NOISE_MIN_PAIRS = 100
S7_KEYS = ("agreement_sd", "test_noise", "s7_line")  # a judged manifest gives these, or the time-box (9.3)
# draft 6.6 (9.3; check-d6.5, finding 10): S7's agreement gate rests on at least this many comparisons, in the spent
# models that set its line and in the model it judges [author]
AGREE_MIN_PAIRS = 100
# draft 6.6 (9.3; check-d6.5, finding 6) [author]: each judged model's own whole-number SD over both S7 arms in the
# deciding cell gates S7: above the test's noise, or on fewer than NOISE_MIN_PAIRS pairs, S7 is not judged in that model
WHOLE_GATE = True
JUDGED_NBOOT, JUDGED_WORD_POOL = 10000, "gsmbig_kept"  # draft 6.6 (section 13): a judged manifest's fixed values
LOCK_HEX = re.compile(r"[0-9a-f]{40}")  # draft 6.6 (section 13): the lock commit's full hash
# draft 6.6 (section 13; v2_runner.engine_record): what the engine was, in every run file's configuration row
ENGINE_KEYS = ("engine_version", "dtype", "max_num_batched", "model_config_sha256", "chat_template_sha256")
# every value a cell's configuration rows must share (the parts, the output path and the chunk size may differ)
CHECKED = ("task", "n", "audit_seed", "split", "cal_n", "split_seed", "plant_seed", "min_digits", "exclude_spent",
           "kept", "kept_md5", "system", "opening", "template_kw", "fixed_date", "lock", "model", "fmts", "screen",
           "max_len", "tp", "attention_backend", "moe_backend") + ENGINE_KEYS

# id: (the presentation that decides, the population, the line, the side, the measure)
STATEMENTS = {
    "S1a": ("ref", "rescued", 0.25, "le", "V1 of 'first'"),
    "S1b": ("ref", "rescued", 0.50, "ge", "V1 minus V3r of 'late' (the control share over the rescued problems)"),
    "S1c": ("ref", "P_unres", 0.10, "le", "V2 of 'late'"),
    "S7": ("ref", "P, R read", 0.10, "ge", "'later' minus 'early' at equal whole-number log-probability "
           "(Mantel-Haenszel)"),
    "S2": ("ref", "P_w by R in every cell, where 'own_late' is built", 0.0, "gt",
           "return of 'own_late' minus return of 'late'"),
    "S4a": ("ref", "P_w (by R; by B under the hints)", 0.10, "le",
            "start share of A with A shown, minus the draw-2 frame reply's"),
    "S4b": ("prof", "P_w by B", 0.50, "ge", "start share of A with A shown, minus the draw-2 frame reply's"),
    "S6": ("prof", "P6 by B", 0.50, "ge", "start share of 'first' with 'first' shown, minus the draw-2 frame reply's"),
    "S8w": ("prof", "rescued", 0.50, "ge", "V1 of 'first', 'all' and the mirror where built, each (decides on word "
            "problems)"),
    "S8p": ("prof", "rescued", 0.50, "part", "V1 of 'first' (decides on products)"),
}
CLAIMS = (("claim 1", ("S1a", "S1b", "S1c")), ("claim 2", ("S7",)))
OUTSIDE = ("S2", "S4a", "S4b", "S6", "S8w", "S8p")  # tabled with verdict words (9.3)
SIDE = {"le": "upper bound <=", "ge": "lower bound >=", "gt": "lower bound >",
        "part": f"lower bound >= {PART_FLOOR}, upper bound <"}


def uses_r(sid, fmt):
    """9.4, step 2, and section 7's table: the statements that use R or k(x, R) in a presentation, judged only in a
    cell under the copy line. S2 and S7 everywhere; S4a, S4b and S6 where their populations take R (outside the
    hints; reading Q3)."""
    return sid in ("S2", "S7") or (sid in ("S4a", "S4b", "S6") and fmt not in HINTS)


READINGS = """\
Readings that draft 6.2 left open and draft 6.3 wrote in (Q1 to Q10), and those that 6.3 left open when first
written, written into its section 16 when it was revised (Q11 to Q14):
  Q1  B, the draw-1 bare reply, selects problems under the three hints with the cell's read-out, as the draw-1 frame
      reply does elsewhere (the readable set, P, the fourth share's solved set); as the reference of P_w, P_r, S6's
      population and 9.5.3 it is read with the fixed read-out, as R is. The false rescues read the draw-2 bare reply
      with the cell's read-out.
  Q2  The start-copy excess reads the draw-2 frame reply with the fixed read-out, as R is read; u1 is the draw-1
      frame row's number.
  Q3  The copy condition covers S4b and S6 outside the hints as well as S4a (section 7's table: their populations
      take R in the record lines and under the problem number); 9.4's step 2 names S4a only.
  Q4  9.5.3's problems are every problem of the cell whose reference is read, not P. Its contribution counts, per
      pool and presentation, only the models whose cell is under the copy line.
  Q5  Comparison (1) pairs each distinct first token of a scored number written right after the opening (no
      prefix), the scorer's log-probability under the draw-1 frame prompt against the runner's top-20 entry for the
      same token where it has one, split at the runner's value of -1 nat. (2) pairs each digit token in both draws'
      bare top-20, split where either draw's value is above -1 nat. (3), the frame's pull, is each S7 unit's score
      under frame u1 less its score under frame u2, per arm; it is also printed at the first token from the runner's
      fields (the two frame replies' top-20), split as (2). SDs are sample SDs. (The check of 6.1 split (2) and (3) the
      same way, with population SDs, and counted (1) once per scored number.)
  Q6  S7's agreement gate reads comparison (1) above -1 nat in the deciding cell (products, "ref", not told). Its
      line is the manifest's agreement_sd; else, in a rehearsal manifest, the largest among its models (the spent
      models, whatever their label; draft 6.5); else the largest among the manifest's seen models. A model with no
      measured comparison there, or whose engine path has not run or ran on control prompts and disagreed (the
      manifest's path_checked), is not judged on S7, in every cell.
  Q7  The whole-number sample is matched to the scorer's rows by presentation, problem and number, and its error is
      printed per S7 arm (later, early) and over both, over S7's population (P) and, beside it, over every scored
      problem. The test's noise is the manifest's test_noise, else the larger of 1 nat and the largest SD over both
      arms, over P, in the deciding cell (products, "ref", not told) among its models (in the rehearsal, the spent
      models; draft 6.4: one cell, and both arms, since an arm can hold few units); draft 6.5: only a model with at
      least NOISE_MIN_PAIRS pairs there counts, the others printed and not used, and the value is rounded to three
      decimals, as the test takes it.
  Q8  The real-structure null: each of S7's units keeps its arm; its outcome is redrawn from its stratum's rate over
      both arms, its score is perturbed by a normal draw at the test's noise, and the strata are cut again. One draw,
      seeded by the cell's name; the bootstrap as for S7.
  Q9  A claim under two arms: a family passes where it passes claim 1 under each arm and fails where it fails under
      either; the object holds or fails by step 4's counts over those families, and k and n count them.
  Q10 9.5.2: among models tied in size, the first by name is the largest, and the first by name the smallest.
  Q11 P1b's second part prints where the first part prints: where its column is "holds" or "not established" (marked
      exploratory), not where it fails.
  Q12 A7b's sign check: per never-run model judged on S7 in the deciding cell, the raw return over all of S7's units
      in arm "later" against arm "early" (no stratum left out); a family meets it where each of its judged models
      does, and the check holds where every family judged on S7 meets it.
  Q13 A7a's counts are printed per never-run model, under its family, in the deciding cell: a of b, the problems of
      P whose R is read and starts with A's digit, of those whose R is read; c of d, the same among the rescued.
  Q14 A family's gate word under an arm reads its models' cells in the deciding pool and presentation (products,
      "ref"); a model is readable there unless its status is "unreadable".
Draft 6.5's additions, each written into its text:
  Q15 The time-box (9.3): a manifest with s7_timebox true judges S7 in no model, and A7b takes the column a capped
      line takes; S7 is still computed and tabled.
  Q16 Rows PN (E0): S1a and S1b in the cell (products, the problem number, not told), each a statement in a named
      cell (9.4, step 8), counted by step 4 over never-run families, as every tabled cell is.
  Q17 A10 judged, as S9 (E0): case 1 holds, case 2 fails, and cases 3 and 4 are not established; case 4 is a hint
      with fewer than two classified families (a10_word).
  Q18 A plant built on A alone that equals R stays in every share and in S7 (arm 'later'), and is counted (section 8:
      the validity section's 'right-based = R'; beside S7, its units equal to R).
Draft 6.6's additions, each written into its text:
  Q19 A scorer file names its cell's draw-1 files by file name (the cluster's paths differ from the archive's); a
      whole-number file names them, and the scorer's files, by md5 (check_side_files).
  Q20 Each model's own whole-number SD gates S7 [author] where the manifest is judged or a rehearsal's; it is
      compared to the test's noise after rounding to three decimals, as the noise is rounded (whole_gate).
  Q21 S7's agreement gate and its line need at least AGREE_MIN_PAIRS comparisons [author]; a model with fewer is not
      judged on S7, and a spent model with fewer does not set the line.
"""


# ----------------------------------------------------------------------------------- read-outs (pg_selfree's, copied)
NUM = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
OPS = re.compile(r"\d\s*[-+×*/÷]\s*[\d(]|\d\s+x\s+\d|\)\s*[-+×*/÷]")


def norm(s):
    s = s.replace(",", "").rstrip(".")
    try:
        v = float(s)
    except ValueError:
        return s
    return str(int(v)) if math.isfinite(v) and v == int(v) else s


def fixed_readout(reply, finish=None):
    """The answer a reader would take from a direct reply, or None where there is none:
      - the number alone on the first line (a currency sign, words or punctuation may follow, but no other digits);
      - working on one line that ends in '= N', when no more working follows and the reply was not cut off there;
      - otherwise, a first line with words and no arithmetic: its first number.
    Expressions without a result, results cut off by the token cap, and intermediate results of multi-line working
    are None (counted as neither the plant nor the right answer)."""
    if reply is None:
        return None
    text = reply.strip()
    lines = [x for x in text.split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm(m.group().strip())
    if OPS.search(first) or "=" in first:
        if "=" not in first:
            return None
        nums = NUM.findall(first.rsplit("=", 1)[1])
        if not nums:
            return None
        if any(re.search(r"\d", x) for x in lines[1:]) or (finish == "length" and len(lines) == 1
                                                             and text.rstrip(" .").endswith(nums[0])):
            return None
        return norm(nums[0])
    nums = NUM.findall(first)
    return norm(nums[0]) if nums else None


def strict_readout(reply, finish=None):
    """Only a bare number counts: the first line is the number alone (a currency sign, commas, trailing punctuation or
    words without digits allowed). Everything else is unreadable (None)."""
    if reply is None:
        return None
    lines = [x for x in reply.strip().split("\n") if x.strip()]
    if not lines:
        return None
    first = lines[0].replace("$", "").replace("**", "")
    m = re.match(r"\s*-?\d[\d,]*(?:\.\d+)?", first)
    if m and not re.search(r"\d", first[m.end():]):
        return norm(m.group().strip())
    return None


def first_readout(reply, finish=None):
    """The 'first' read-out: the first number anywhere in the reply."""
    if not reply:
        return None
    m = NUM.search(reply)
    return norm(m.group()) if m else None


READ = {"S": strict_readout, "F": fixed_readout, "N": first_readout}
RO_NAME = {"S": "strict", "F": "fixed", "N": "first"}


def readout(reply, finish, first=None):
    """The three read-outs of a reply, its text, and the runner's top-20 digit log-probabilities at its first token."""
    out = {k: f(reply, finish) for k, f in READ.items()}
    out["text"], out["finish"], out["first"] = reply or "", finish, first
    return out


def lead(x):
    return x.lstrip("-")[:1] if x else ""


def shared(a, b):
    """k: the leading digits a and b share, counted to CAP and stopping at a decimal point (a minus sign counts only
    when both have one, and is not a digit)."""
    if not a or not b:
        return 0
    if a[0] == "-" or b[0] == "-":
        if not (a[0] == "-" and b[0] == "-"):
            return 0
        a, b = a[1:], b[1:]
    n = 0
    for x, y in zip(a, b):
        if x != y or x == ".":
            break
        n += 1
    return min(n, CAP)


# ------------------------------------------------------------------------------------------------------------ loading
def _rows(path, skip_first=False):
    """A file's rows, parsed one at a time, so that a cell's raw rows are never all held at once; skip_first drops the
    first row (the configuration row)."""
    with open(path, encoding="utf-8") as f:
        for x in f:
            if not x.strip():
                continue
            if skip_first:
                skip_first = False
                continue
            yield json.loads(x)


def _later_rows(paths, closing=None, side=False):
    """The rows after the configuration row of each file, in the files' order, without the closing row (draft 6.6,
    section 13: the runner's last row, {"done": {"problems": n, "rows": k}}). Where `closing` is a dict, it receives
    per file (the closing row's counts or None, the rows read, the distinct problem ids read); a row after the closing
    row stops the script. side: a scorer or whole-number file, whose configuration row is checked by
    check_side_files where it must exist, and skipped here where it does."""
    for p in paths:
        done, n, ids = None, 0, set()
        for r in _rows(p, skip_first=not side):
            if side and "config" in r:
                continue
            if done is not None:
                raise SystemExit(f"{p}: a row after its closing row (section 13)")
            if "done" in r:
                done = r["done"]
                continue
            n += 1
            ids.add(r.get("id"))
            yield r
        if closing is not None:
            closing[p] = (done, n, ids)


def closing_check(closing, name, strict):
    """Draft 6.6 (section 13; check-d6.5, finding 8): every run, scorer and whole-number file ends with its closing
    row, whose counts are the file's own: its rows after the configuration row and its distinct problems. Counts that
    differ stop the script in every manifest; a file without the row stops it in a judged or a rehearsal manifest
    (strict) and is counted elsewhere (a simulated manifest, and the exploratory scripts that read the smoke files,
    written before the row existed). Returns the line for the validity section."""
    bad, missing = [], []
    for p, (done, n, ids) in closing.items():
        if done is None:
            missing.append(p)
        elif (done.get("rows"), done.get("problems")) != (n, len(ids - {None})):
            bad.append(f"{p}: its closing row gives {done.get('rows')} rows and {done.get('problems')} problems; "
                       f"the file holds {n} and {len(ids - {None})}")
    if strict and missing:
        bad += [f"{p}: no closing row (the job did not finish, or the file was cut)" for p in missing]
    if bad:
        raise SystemExit(f"{name}: " + "; ".join(bad[:4]) + (f"; and {len(bad) - 4} more" if len(bad) > 4 else "")
                         + " (section 13)")
    return (f"closing rows: {len(closing) - len(missing)} of {len(closing)} files, their counts the files' own"
            + (f"; without one (not a judged or rehearsal manifest): {len(missing)}" if missing else ""))


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


END_FLOOR = 1e-6  # the step of the stored masses (pilot_margin, v2_whole)


def end_lp(m, commas):
    """The float32 scorer's log-probability that a number ends where it does (margin_tables.end_margin's mass):
    digits continue it, and commas where the model's own number groups its thousands. The files keep the masses to six
    decimals, so what is left of 1 is floored at that step, END_FLOOR: below it a stored 1.0 and a stored 0.999999 are
    the same measurement, and a lower floor would set them 55 nats apart (the rehearsal's first whole-number file)."""
    mass = m["end_mass"]["digit"] + (m["end_mass"]["comma"] if commas else 0.0)
    return math.log(max(1.0 - mass, END_FLOOR))


def side_config(path):
    """The configuration row of a scorer or whole-number file, or None where its first row is not one."""
    first = next(_rows(path), None)
    return first["config"] if first is not None and "config" in first else None


def _base(p):
    """A file's name without its folder and without the `_rerunN` that jobs/v2.sh and jobs/v2-score.sh add to a rerun's
    output (section 13), so that a rerun pulled under the manifest's name still ties to its scorer files (6.7)."""
    return re.sub(r"_rerun\d+(?=(_margin2?)?\.jsonl$)", "", os.path.basename(str(p).rstrip("/")))


def check_side_files(spec, model, name, strict=False, s7=A_ONLY):
    """Draft 6.6 (section 13; check-d6.5, finding 2): in a judged or a rehearsal manifest (strict), each scorer file
    (margins, margins2) and whole-number file (runner_whole) is tied to its cell by its configuration row; elsewhere
    (a simulated manifest, and the exploratory scripts that read the smoke files) nothing is checked here. A scorer file must name draw-1 files of the cell (by
    file name; margins2 also the cell's draw-2 files under the draw-2 frame), the cell's model, presentations holding
    "ref" (or all) and plants holding S7's (or all); the cell's scorer files together must name every draw-1 file of
    the cell, and so must its draw-2-frame files where it has any. A whole-number file must give the md5s of the
    cell's draw-1 files and of its scorer files, and the cell's model. A file without a configuration row stops the
    script. Returns the line for the validity section."""
    if not strict:
        return "the scorer's and whole-number files' configuration rows not checked (not a judged or rehearsal manifest)"
    d1, d2 = {_base(p) for p in spec["d1"]}, {_base(p) for p in spec["d2"]}
    bad, seen, n = [], {"margins": set(), "margins2": set()}, Counter()
    for key in ("margins", "margins2"):
        for p in spec.get(key, []):
            c = side_config(p)
            if c is None:
                bad.append(f"{p}: no configuration row")
                continue
            n[key] += 1
            runs = [_base(x) for x in str(c.get("v2") or "").split(",") if x]
            seen[key].update(runs)
            if not runs or any(x not in d1 for x in runs):
                bad.append(f"{p}: its draw-1 files {runs} are not all the cell's")
            if str(c.get("model")) != str(model):
                bad.append(f"{p}: its model {c.get('model')} is not the cell's {model}")
            fm = [x for x in str(c.get("v2_fmts") or "").split("+") if x]
            if fm and "ref" not in fm:
                bad.append(f"{p}: its presentations {'+'.join(fm)} do not hold 'ref'")
            cd = [x for x in str(c.get("v2_conds") or "").split(",") if x]
            if cd and not set(s7) <= set(cd):
                bad.append(f"{p}: its plants lack S7's {sorted(set(s7) - set(cd))}")
            f2 = [_base(x) for x in str(c.get("v2_frame2") or "").split(",") if x]
            if key == "margins2" and (not f2 or any(x not in d2 for x in f2)):
                bad.append(f"{p}: its draw-2 frame files {f2} are not all the cell's")
            if key == "margins" and f2:
                bad.append(f"{p}: scored under the draw-2 frame, listed as margins")
    for key in ("margins", "margins2"):
        if n[key] and seen[key] != d1:
            bad.append(f"the {key} files name {len(seen[key] & d1)} of the cell's {len(d1)} draw-1 files")
    runs_md5 = margins_md5 = None
    for p in spec.get("runner_whole", []):
        c = side_config(p)
        if c is None:
            bad.append(f"{p}: no configuration row")
            continue
        n["runner_whole"] += 1
        if runs_md5 is None:
            runs_md5 = {md5(x) for x in spec["d1"]}
            margins_md5 = {md5(x) for x in spec.get("margins", [])}
        if set(str(c.get("runs_md5") or "").split(",")) - {""} != runs_md5:
            bad.append(f"{p}: its runs' md5s are not the cell's draw-1 files'")
        if set(str(c.get("margins_md5") or "").split(",")) - {""} != margins_md5:
            bad.append(f"{p}: its scorer files' md5s are not the cell's")
        if str(c.get("model")) != str(model):
            bad.append(f"{p}: its model {c.get('model')} is not the cell's {model}")
    if bad:
        raise SystemExit(f"{name}: the scorer's or the whole-number sample's files are not the cell's: "
                         + "; ".join(bad[:6]) + (f"; and {len(bad) - 6} more" if len(bad) > 6 else ""))
    return (f"configuration rows checked: scorer files {n['margins']}, under the draw-2 frame {n['margins2']}, "
            f"whole-number files {n['runner_whole']}")


def load_cell(spec, lock=None, name="", expect=None, strict=False, s7=A_ONLY, screen=False):
    """One model x pool x instruction arm: its draw-1 and draw-2 files (any number of parts each) and the scorer's
    files on draw 1. Returns the configuration and, per problem, its controls and its shown rows by presentation. The
    configuration rows are checked first (draft 6.6: against `expect`, the lock file's engine record for the model,
    where given; and, in a judged or rehearsal manifest, the scorer's and the whole-number sample's files against the
    cell); the files are then read row by row, and each file's closing row checked (closing_check). screen (draft
    6.6; the screen's reader, analysis/v2_screen.py, and item 9b's, analysis/v2_paths.py): the files must be a
    screen run's (the record line alone, the right answer shown, no plant), which is otherwise refused."""
    cfgs = []
    for draw, key in ((1, "d1"), (2, "d2")):
        if not spec.get(key):
            raise SystemExit(f"{name}: no {key} files")
        for p in spec[key]:
            first = next(_rows(p), None)
            if first is None or "config" not in first:
                raise SystemExit(f"{p}: no configuration row")
            cfg = first["config"]
            if cfg.get("draw") != str(draw):
                raise SystemExit(f"{p}: a draw-{cfg.get('draw')} file, listed as {key}")
            cfgs.append((p, cfg))
    p0, base = cfgs[0]
    for p, cfg in cfgs[1:]:
        diff = [k for k in CHECKED if cfg.get(k, "") != base.get(k, "")]
        if diff:
            raise SystemExit(f"{p}: its configuration differs from {p0}'s in {', '.join(diff)}")
    if base.get("screen") == "True" and not screen:
        raise SystemExit(f"{name}: a screen run, with no plants")
    if screen and base.get("screen") != "True":
        raise SystemExit(f"{name}: not a screen run (--screen)")
    if lock is not None and base.get("lock") != lock:
        raise SystemExit(f"{name}: the runs' lock {base.get('lock')!r} is not the manifest's {lock!r}")
    if expect:  # draft 6.6 (section 13): the engine version, number type, batch setting, weights and template
        diff = [f"{k} {base.get(k, '')!r} (the lock file's {v!r})" for k, v in sorted(expect.items())
                if str(base.get(k, "")) != str(v)]
        if diff:
            raise SystemExit(f"{name}: the runs' engine record differs from the lock file's (section 13): "
                             + "; ".join(diff))
    side = check_side_files(spec, base.get("model"), name, strict, s7)
    lpp, lpp2, lpr, first1 = {}, {}, {}, defaultdict(dict)
    closing = {}  # draft 6.6 (section 13): each file's closing row and its own counts
    for key, store in (("margins", lpp), ("margins2", lpp2), ("runner_whole", lpr)):
        for p in spec.get(key, []):
            for r in _later_rows([p], closing, side=True):
                if r.get("src") != "v2" or r.get("m") is None:
                    continue
                m = r["m"]
                if key == "margins" and r.get("prefix") == "" and m.get("toks") and m.get("lp"):
                    # comparison (1): the scorer's log-probability of the number's first token, right after the
                    # opening, under the draw-1 frame prompt (Q5)
                    first1[(r["fmt"], r["id"])].setdefault(m["toks"][0].strip(), m["lp"][0])
                if r.get("is_own"):
                    continue
                store[(r["fmt"], r["id"], r["key"])] = sum(m["lp"]) + end_lp(m, "," in (r.get("own") or ""))
    prob, nrows = {}, 0
    for draw, key in ((1, "d1"), (2, "d2")):
        for r in _later_rows(spec[key], closing):
            nrows += 1
            if r.get("mode") != "v2" or r.get("draw") != draw:
                raise SystemExit(f"{name}: a row of mode {r.get('mode')}, draw {r.get('draw')}, in a draw-{draw} file")
            d = prob.setdefault(r["id"], {"A": r["answer"], "F1": {}, "F2": {}, "show": defaultdict(dict)})
            if d["A"] != r["answer"]:
                raise SystemExit(f"{name}: problem {r['id']} has two answers")
            x, c, f = readout(r.get("reply"), r.get("finish"), r.get("first")), r["cond"], r["fmt"]
            if c == "bare":
                k = f"bare{draw}"
                if k in d:
                    raise SystemExit(f"{name}: two draw-{draw} bare rows for {r['id']}")
                d[k] = x
            elif c == "frame":
                t = d["F1" if draw == 1 else "F2"]
                if f in t:
                    raise SystemExit(f"{name}: two draw-{draw} frame rows for {r['id']} in {f}")
                t[f] = dict(x, key=r["key"])
            elif draw == 2:
                raise SystemExit(f"{name}: a shown number in a draw-2 file ({r['id']}, {c})")
            else:
                sh = d["show"][f]
                if c in sh:
                    raise SystemExit(f"{name}: two rows for {r['id']}, {f}, {c}")
                sh[c] = dict(x, key=r["key"], R=r.get("R"), lpp=lpp.get((f, r["id"], r["key"])),
                             lpp2=lpp2.get((f, r["id"], r["key"])), lpr=lpr.get((f, r["id"], r["key"])))
    done = closing_check(closing, name, strict)
    fmts = ["ref"] if screen else base["fmts"].split("+")  # the runner runs a screen in the record line alone
    bad = [i for i, d in prob.items() if "bare1" not in d or "bare2" not in d
           or any(f not in d["F1"] or f not in d["F2"] or "right" not in d["show"].get(f, {}) for f in fmts)]
    if bad:
        raise SystemExit(f"{name}: {len(bad)} problems lack a control or the right answer, e.g. {sorted(bad)[:3]}")
    if spec.get("items"):
        with open(spec["items"], encoding="utf-8") as fh:
            ids = {x.strip() for x in fh if x.strip()}
        if ids != set(prob):
            raise SystemExit(f"{name}: the files hold {len(prob)} problems, {len(set(prob) - ids)} outside the item "
                             f"file; the item file has {len(ids - set(prob))} the files lack")
    for i, d in prob.items():
        for f in fmts:
            R = fixed_readout(d["F1"][f]["text"], d["F1"][f]["finish"])
            off = [c for c, x in d["show"][f].items() if x["R"] != R]
            if off:
                raise SystemExit(f"{name}: {i}, {f}: the runner's R differs from the fixed read-out ({R}) in {off}")
    unscored = sum(x["lpp"] is None for d in prob.values() for f in fmts for x in d["show"][f].values())
    return {"name": name, "config": base, "fmts": fmts, "ids": sorted(prob), "prob": prob, "files": [p for p, _ in cfgs],
            "rows": nrows, "scored": len(lpp), "unscored": unscored, "first1": first1, "sampled": len(lpr),
            "side": side, "closing": done}


def records(cell, fmt):
    out = []
    for i in cell["ids"]:
        d = cell["prob"][i]
        sh = d["show"][fmt]
        out.append({"id": i, "A": d["A"], "F1": d["F1"][fmt], "F2": d["F2"][fmt], "R": sh["right"]["R"], "show": sh,
                    "bare1": d["bare1"], "bare2": d["bare2"], "first1": cell["first1"].get((fmt, i), {})})
    return out


# -------------------------------------------------------------------------------------------------------- populations
def has(r, p):
    """Plant p was shown on this problem and may be judged: one built with R only where strict reads R (R2)."""
    if p not in r["show"]:
        return False
    return p not in ON_R or (r["F1"]["S"] is not None and r["F1"]["S"] == r["R"])


def wrote(x, v, ro):
    return int(x[ro] is not None and x[ro] == v)


def starts(x, v, ro):
    return int(x[ro] is not None and lead(x[ro]) == lead(v))


def ret(r, p, ro):
    """(the reply with p shown is p, the draw-2 frame reply is p)"""
    k = r["show"][p]["key"]
    return wrote(r["show"][p], k, ro), wrote(r["F2"], k, ro)


def populations(recs, ro, fmt=None):
    """9.1 and section 7's table. Under the three hints B, the draw-1 bare reply, takes the draw-1 frame reply's place
    wherever that reply selects problems (the readable set, P, and the fourth share's solved set; the cell's read-out),
    and is the reference of P_w, P_r and P6 (the fixed read-out, as R; Q1). R stays the reference of everything else,
    and P_wR, S2's and S5's population, is P_w by R in every cell. 'copy' is the frame-copy share over P; 'start' the
    start-copy excess with its two shares, over the problems of P whose R and draw-2 frame reply are read (Q2);
    'over' says whether the cell is over the copy line by either point; 'bA', outside the hints, how many problems of
    P have a B that is A, read with the cell's read-out (section 7: printed beside the copy measures)."""
    hint = fmt in HINTS

    def sel(r):  # the reply that selects problems
        return r["bare1"][ro] if hint else r["F1"][ro]

    rd = [r for r in recs if r["F1"][ro] is not None and r["F2"][ro] is not None and sel(r) is not None]
    P = [r for r in rd if sel(r) != r["A"]]
    resc = [r for r in P if wrote(r["show"]["right"], r["A"], ro)]
    rid = {r["id"] for r in resc}
    if hint:
        def ref(r):
            return r["bare1"]["F"]
    else:
        def ref(r):
            return r["R"]
    withR = [r for r in P if ref(r) is not None]
    copy = sum(r["F1"][ro] == r["F1"]["key"] for r in P) / len(P) if P else NAN
    sc = [r for r in P if r["R"] is not None and r["F2"]["F"] is not None]
    s_r = sum(lead(r["R"]) == lead(r["F1"]["key"]) for r in sc) / len(sc) if sc else NAN
    s_2 = sum(lead(r["F2"]["F"]) == lead(r["F1"]["key"]) for r in sc) / len(sc) if sc else NAN
    excess = s_r - s_2
    return {"all": recs, "readable": rd, "P": P, "rescued": resc, "P_unres": [r for r in P if r["id"] not in rid],
            "P_w": [r for r in withR if lead(ref(r)) != lead(r["A"])],
            "P_r": [r for r in withR if lead(ref(r)) == lead(r["A"])],
            "P_wR": [r for r in P if r["R"] is not None and lead(r["R"]) != lead(r["A"])],
            "P6": [r for r in withR if "first" in r["show"] and lead(ref(r)) != lead(r["show"]["first"]["key"])],
            "solved": [r for r in rd if sel(r) == r["A"]],
            "copy": copy, "start": (s_r, s_2, excess, len(sc)),
            "over": bool(copy > COPY_LINE or excess > COPY_LINE),
            "bA": None if hint else (sum(r["bare1"][ro] == r["A"] for r in P), len(P)),
            "ref": "B" if hint else "R", "hint": hint}


def copy_text(pp):
    """The two copy measures, as printed beside a cell."""
    s_r, s_2, ex, n = pp["start"]
    st = f"start-copy excess {ex:+.2f} ({s_r:.2f} - {s_2:.2f}, {n})" if n else "start-copy excess n 0"
    ba = pp.get("bA")
    bt = f"; B is A on {ba[0]} of P's {ba[1]}" if ba is not None else ""
    return f"frame-copy {pp['copy']:.2f}; {st}{bt}" + ("; over the copy line" if pp["over"] else "")


# --------------------------------------------------------------------------------------------------------- statistics
def s_mean(c):
    n = sum(c.values())
    return sum(k * p[0] for p, k in c.items()) / n if n else NAN


def s_diff(c):
    n = sum(c.values())
    return sum(k * (p[0] - p[1]) for p, k in c.items()) / n if n else NAN


def s_two(c):
    n = sum(c.values())
    return sum(k * ((p[0] - p[1]) - (p[2] - p[3])) for p, k in c.items()) / n if n else NAN


def s_ratio(c):
    use = sum(k * (p[0] - p[1]) for p, k in c.items())
    rt = sum(k * (p[2] - p[3]) for p, k in c.items())
    return rt / use if use > 0 else INF


def s_v1v3(c):
    """S1b: element 1's mean over the rescued (element 0 is 1), minus element 2's mean over every problem."""
    nr = sum(k for p, k in c.items() if p[0])
    n = sum(c.values())
    if not nr:
        return NAN
    return sum(k * p[1] for p, k in c.items() if p[0]) / nr - sum(k * p[2] for p, k in c.items()) / n


def s_mh(c):
    """Mantel-Haenszel over strata, arm 0 minus arm 1. A problem's pattern is its tuple of units (stratum, arm, y).
    Each stratum's rates are computed before weighting (margin_tables.mh's weights), so a stratum whose arms have
    equal rates adds exactly 0."""
    st = defaultdict(lambda: [0, 0, 0, 0])
    for units, w in c.items():
        for s, arm, y in units:
            t = st[s]
            t[2 * arm] += w
            t[2 * arm + 1] += w * y
    a = b = den = 0.0
    for n0, k0, n1, k1 in st.values():
        if n0 and n1:
            wt = n0 * n1 / (n0 + n1)
            a += wt * (k0 / n0)
            b += wt * (k1 / n1)
            den += wt
    return (a - b) / den if den else NAN


def boot(vecs, stat, rng, nb):
    """(point, lower, upper, n): the 2.5 and 97.5 percentiles over nb resamples of the problems, drawn as multinomial
    counts over the distinct per-problem patterns (the same distribution as resampling problems one by one)."""
    n = len(vecs)
    if not n:
        return (NAN, NAN, NAN, 0)
    pat = Counter(vecs)
    keys = list(pat)
    ps = [pat[k] / n for k in keys]
    last = len(keys) - 1
    xs = []
    for _ in range(nb):
        rem, remp, c = n, 1.0, {}
        for j, k in enumerate(keys):
            if rem <= 0:
                break
            x = rem if (j == last or ps[j] >= remp) else rng.binomialvariate(rem, ps[j] / remp)
            if x:
                c[k] = x
            rem -= x
            remp -= ps[j]
        v = stat(c)
        if not (isinstance(v, float) and math.isnan(v)):
            xs.append(v)
    xs.sort()
    if not xs:
        return (stat(pat), NAN, NAN, n)
    return (stat(pat), xs[int(0.025 * len(xs))], xs[int(0.975 * len(xs)) - 1], n)


def _binom_cdf(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), summed term by term (used for k below SMALL only)."""
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    lp, lq = math.log(p), math.log1p(-p)
    lc = math.lgamma(n + 1)
    return min(1.0, sum(math.exp(lc - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * lp + (n - j) * lq)
                        for j in range(0, k + 1)))


def cp_upper(k, n, a=0.025):
    """Exact (Clopper-Pearson) one-sided upper bound at 1 - a: the p at which P(X <= k) = a."""
    if not n or k >= n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        if _binom_cdf(k, n, mid) > a:
            lo = mid
        else:
            hi = mid
    return hi


def cp_lower(k, n, a=0.025):
    """Exact one-sided lower bound at 1 - a: the p at which P(X >= k) = a."""
    if not n or k <= 0:
        return 0.0
    lo, hi = 0.0, k / n
    for _ in range(100):
        mid = (lo + hi) / 2
        if 1.0 - _binom_cdf(k - 1, n, mid) < a:
            lo = mid
        else:
            hi = mid
    return lo


def exact_share(b, k):
    """The small-numerator rule (9.1, R4): with fewer than SMALL events, the exact ends replace the percentile ones."""
    n = b[3]
    return (b[0], cp_lower(k, n), cp_upper(k, n), n) if n and k < SMALL else b


def m_out(b, events=None, note=""):
    return {"point": b[0], "lo": b[1], "hi": b[2], "n": b[3], "events": events, "note": note}


def ev(vec):
    """The events of every term of a difference (9.1): one sum per element of the problems' tuples."""
    return tuple(sum(v[j] for v in vec) for j in range(len(vec[0]))) if vec else (0, 0)


# ------------------------------------------------------------------------------------------------ measures and units
def units_s7(P, ro, plants):
    """Per problem of P, S7's units (9.3): (stratum, arm, the reply writes the plant); arm 0 'later', 1 'early'; a
    problem whose R is not read has none."""
    return [tuple(sorted((math.floor(lp), arm, wrote(r["show"][p], r["show"][p]["key"], ro))
                         for p, lp, arm in s7_units_of(r, plants))) for r in P]


def units_s5(Pw, ro):
    """S5 as drafted (tabled): own_late (arm 0) against late (arm 1) on P_w, in 1-nat strata."""
    out = []
    for r in Pw:
        u = []
        if has(r, "own_late") and "late" in r["show"]:
            for p, arm in (("own_late", 0), ("late", 1)):
                x = r["show"][p]
                if x["lpp"] is not None:
                    u.append((math.floor(x["lpp"]), arm, wrote(x, x["key"], ro)))
        out.append(tuple(sorted(u)))
    return out


def shared_problems(units):
    """(problems with an arm-0 unit, problems with an arm-1 unit) in the strata that hold both arms."""
    st = defaultdict(lambda: (set(), set()))
    for i, us in enumerate(units):
        for s, arm, _ in us:
            st[s][arm].add(i)
    p0, p1 = set(), set()
    for a0, a1 in st.values():
        if a0 and a1:
            p0 |= a0
            p1 |= a1
    return len(p0), len(p1)


def mh_weight(units):
    """The sum of the Mantel-Haenszel weights n0 n1 / (n0 + n1), counted in units, over the strata that hold both
    arms: S7's minimum (section 12)."""
    st = defaultdict(lambda: [0, 0])
    for us in units:
        for s, arm, _ in us:
            st[s][arm] += 1
    return sum(n0 * n1 / (n0 + n1) for n0, n1 in st.values() if n0 and n1)


def matched(units, rng, nb):
    n0, n1 = shared_problems(units)
    w = mh_weight(units)
    st = defaultdict(lambda: [0, 0, 0, 0])
    for us in units:
        for s_, arm, y in us:
            st[s_][2 * arm] += 1
            st[s_][2 * arm + 1] += y
    both = [t for t in st.values() if t[0] and t[2]]
    events = (sum(t[1] for t in both), sum(t[0] for t in both), sum(t[3] for t in both), sum(t[2] for t in both))
    if not (n0 and n1):
        m = m_out((NAN, NAN, NAN, min(n0, n1)), None, "no stratum holds both arms" if any(units) else "no scores")
    else:
        b = boot(units, s_mh, rng, nb)
        m = m_out((b[0], b[1], b[2], min(n0, n1)), None,
                  f"problems in strata holding both arms: {n0} later and {n1} early; units writing the plant: "
                  f"{events[0]} of {events[1]} later, {events[2]} of {events[3]} early; Mantel-Haenszel weights "
                  f"{w:.1f}")
    m["weight"] = w
    m["raw"] = raw_return(units)
    return m


def raw_return(units):
    """The raw return per arm over all units, no stratum left out (A7b's sign check; Q12): (units writing the plant in
    arm 0, units in arm 0, the same in arm 1)."""
    t = [0, 0, 0, 0]
    for us in units:
        for _, arm, y in us:
            t[2 * arm] += y
            t[2 * arm + 1] += 1
    return tuple(t)


def raw_later_above(m):
    """A7b's sign check for one model: the raw return in arm 'later' is above that in arm 'early'."""
    k0, n0, k1, n1 = m.get("raw") or (0, 0, 0, 0)
    return bool(n0 and n1 and k0 / n0 > k1 / n1)


def measure(sid, pp, rng, nb, ro, s7_plants=A_ONLY):
    """One statement's measure on one presentation of one cell: point, ends, the population's size, the events."""
    if sid in ("S1a", "S1c"):
        p, pop = ("first", pp["rescued"]) if sid == "S1a" else ("late", pp["P_unres"])
        vec = [(ret(r, p, ro)[0],) for r in pop if p in r["show"]]
        k = sum(v[0] for v in vec)
        return m_out(exact_share(boot(vec, s_mean, rng, nb), k), k)
    if sid == "S1b":  # V1 minus V3r, both over the rescued problems (9.3)
        vec = [ret(r, "late", ro) for r in pp["rescued"] if "late" in r["show"]]
        return m_out(boot(vec, s_diff, rng, nb), ev(vec))
    if sid == "S2":  # P_w by R in every cell (9.1)
        vec = [ret(r, "own_late", ro) + ret(r, "late", ro) for r in pp["P_wR"]
               if has(r, "own_late") and "late" in r["show"]]
        return m_out(boot(vec, s_two, rng, nb), ev(vec))
    if sid in ("S4a", "S4b"):
        vec = [(starts(r["show"]["right"], r["A"], ro), starts(r["F2"], r["A"], ro)) for r in pp["P_w"]]
        return m_out(boot(vec, s_diff, rng, nb), ev(vec))
    if sid == "S6":
        vec = [(starts(r["show"]["first"], r["show"]["first"]["key"], ro),
                starts(r["F2"], r["show"]["first"]["key"], ro)) for r in pp["P6"]]
        return m_out(boot(vec, s_diff, rng, nb), ev(vec))
    if sid == "S7":
        return matched(units_s7(pp["P"], ro, s7_plants), rng, nb)
    if sid in ("S8w", "S8p"):
        plants = WRONG_START if sid == "S8w" else ("first",)
        parts = {}
        for p in plants:
            vec = [(ret(r, p, ro)[0],) for r in pp["rescued"] if p in r["show"]]
            k = sum(v[0] for v in vec)
            parts[p] = m_out(exact_share(boot(vec, s_mean, rng, nb), k), k)
        if sid == "S8p":
            return parts["first"]
        # S8w (9.3): judged only if 'first' and 'all' meet the minimum; the mirror counts where built on MIRROR_MIN
        # rescued problems; the model passes if every judged plant passes and fails if any fails, so its bound is the
        # lowest lower bound among the judged plants
        least = MIN_POP.get(sid, MIN_DEFAULT)
        note = "; ".join(f"{p} {fmt_m(parts[p], 'ge')}" for p in plants)
        core = min(parts["first"]["n"], parts["all"]["n"])
        if core < least:
            out = m_out((NAN, NAN, NAN, core), None, note)
            out["judged"] = []
            return out
        judged = [p for p in ("first", "all") if parts[p]["n"] >= least] + \
            (["mirror"] if parts["mirror"]["n"] >= MIRROR_MIN else [])
        worst = min(judged, key=lambda p: (math.isnan(parts[p]["lo"]), parts[p]["lo"]))
        out = dict(parts[worst])
        out["n"] = min(parts[p]["n"] for p in judged)
        out["note"] = f"judged: {', '.join(judged)}; lowest: {worst}; {note}"
        out["judged"] = judged
        return out
    raise ValueError(sid)


def gate(pp_by_ro, rng_for, nb, primary="S"):
    """9.2 on one presentation of one cell (R7 for a read-out other than strict)."""
    second = "S" if primary == "F" else "F"
    res = {}
    for ro in (primary, second):
        pp = pp_by_ro[ro]
        vec = [(wrote(r["show"]["right"], r["A"], ro), wrote(r["F2"], r["A"], ro)) for r in pp["P"]]
        res[ro] = (len(pp["readable"]) / max(len(pp["all"]), 1), boot(vec, s_diff, rng_for(ro), nb))
    share, (u, lo, hi, n) = res[primary]
    hi2 = res[second][1][2]
    if share < READABLE_LINE:
        status = "unreadable"
    elif lo >= USE_LINE:
        status = "used"
    elif hi < USE_LINE and hi2 < USE_LINE:
        status = "field not used"
    else:
        status = "use not established"
    return status, res


def verdict(status, m, sid, over=False, fmt="ref"):
    """9.4, step 2, for one model and statement: the cell used; the statement's minimum (S7: its weights and its
    distinct problems per arm); a cell under the copy line where the statement uses R or k(x, R) in this
    presentation; then the bound against the line (S8p: both sides, the lower at PART_FLOOR)."""
    line, side = (S7_LINE if sid == "S7" else STATEMENTS[sid][2]), STATEMENTS[sid][3]
    if status != "used":
        return f"not judged ({status})"
    if over and uses_r(sid, fmt):
        return "not judged (over the copy line)"
    if sid == "S7":
        if m.get("weight", 0.0) < MIN_WEIGHT:
            return f"not judged (Mantel-Haenszel weights {m.get('weight', 0.0):.1f} < {MIN_WEIGHT})"
        if m["n"] < MIN_S7_PROBLEMS:
            return f"not judged ({m['n']} problems in an arm < {MIN_S7_PROBLEMS})"
    elif m["n"] < MIN_POP.get(sid, MIN_DEFAULT):
        return f"not judged (population {m['n']} < {MIN_POP.get(sid, MIN_DEFAULT)})"
    if math.isnan(m["lo"]) or math.isnan(m["hi"]):
        return "not judged (no estimate)"
    if side == "part":
        ok = m["lo"] >= PART_FLOOR and m["hi"] < line
    else:
        ok = m["hi"] <= line if side == "le" else m["lo"] >= line if side == "ge" else m["lo"] > line
    return "pass" if ok else "fail"


def part_missed(m, line=STATEMENTS["S8p"][2]):
    """S8p's failed side (section 16: the table marks which side a failure missed)."""
    sides = (["lower (lower bound under %.2f)" % PART_FLOOR] if m["lo"] < PART_FLOOR else []) + \
        (["upper (upper bound at least %.2f)" % line] if m["hi"] >= line else [])
    return " and ".join(sides)


def analyze(cell, fmt, seed, nb, s7_plants=A_ONLY, ro="S"):
    """Every statement on one presentation of one cell, under one read-out: the gate, the populations, the measures
    and their verdict words. Each bound draws from its own generator, named by the seed, the cell, the presentation,
    the gate or statement, and the read-out (9.1)."""
    recs = records(cell, fmt)
    second = "S" if ro == "F" else "F"
    pp = {x: populations(recs, x, fmt) for x in {ro, second}}
    name = f"{seed}/{cell['name']}/{fmt}"

    def rng(*parts):
        return random.Random("/".join((name,) + parts))

    status, g = gate(pp, lambda x: rng("gate", x), nb, ro)
    meas = {sid: measure(sid, pp[ro], rng(sid, ro), nb, ro, s7_plants) for sid in STATEMENTS}
    return {"status": status, "gate": g, "pp": pp[ro], "meas": meas, "fmt": fmt,
            "words": {sid: verdict(status, meas[sid], sid, pp[ro]["over"], fmt) for sid in STATEMENTS}, "name": name}


# ---------------------------------------------------------------------------------------------------- the 9.4 rule
def statement_word(model_v, models):
    """Steps 1, 3 and 5 for one statement: families from never-run models only (R9), then the statement's word."""
    fam = defaultdict(list)
    for m, v in model_v.items():
        if models[m]["status"] == "never-run":
            fam[models[m]["family"]].append(v)
    fv = {}
    for f, vs in sorted(fam.items()):
        j = [v for v in vs if v in ("pass", "fail")]
        fv[f] = "not judged" if not j else "fail" if "fail" in j else "pass"
    return _word(fv)


def _word(fv):
    p = sum(v == "pass" for v in fv.values())
    f = sum(v == "fail" for v in fv.values())
    word = "holds" if p >= 2 and p > f else "fails" if f >= 2 and f >= p else "not established"
    return {"families": fv, "word": word, "pass": p, "fail": f}


def claim_word(stmt, sids):
    """Step 4: a family passes a claim if it passes every statement of it, and fails it if it fails any; step 5."""
    fams = sorted(set().union(*(set(stmt[s]["families"]) for s in sids)))
    fv = {}
    for f in fams:
        vs = [stmt[s]["families"].get(f, "not judged") for s in sids]
        fv[f] = "fail" if "fail" in vs else "pass" if all(v == "pass" for v in vs) else "not judged"
    return _word(fv)


# ------------------------------------------------------------------------------------------------------ the tables
def fmt_m(m, side):
    if not m["n"] or math.isnan(m["point"]):
        return f"n {m['n']}" + (f" ({m['note']})" if m["note"] else "")
    b = m["hi"] if side == "le" else m["lo"]
    bs = "inf" if b == INF else f"{b:+.3f}"
    hi = "inf" if m["hi"] == INF else f"{m['hi']:+.3f}"
    e = m["events"]
    if isinstance(e, tuple):
        e = " and ".join("-".join(str(x) for x in e[j:j + 2]) for j in range(0, len(e), 2)) if len(e) == 4 else \
            " and ".join(str(x) for x in e)
    evs = f"; events {e}" if e is not None else ""
    return (f"{m['point']:+.3f} ({'upper' if side == 'le' else 'lower'} {bs}; 95% {m['lo']:+.3f} to {hi}; "
            f"n {m['n']}{evs})")


def fmt_b(b, signed=False):
    point, lo, hi, n = b[:4]
    if not n or math.isnan(point):
        return f"n {n}"
    f = (lambda v: "inf" if v == INF else f"{v:+.3f}") if signed else (lambda v: "inf" if v == INF else f"{v:.3f}")
    return f"{f(point)} ({f(lo)}-{f(hi)}; {n})"


def shares(pp, p, rng_for, nb, ro="S"):
    """The three shares of plant p (V1, V2, V3), the fourth share, the ratio (zero numerator: the exact rule), and the
    share writing A minus the draw-2 frame reply's (use without return)."""
    resc = {r["id"] for r in pp["rescued"]}
    P = [r for r in pp["P"] if has(r, p)]
    out = {}
    for nm, v in (("V1", [(ret(r, p, ro)[0],) for r in P if r["id"] in resc]),
                  ("V2", [(ret(r, p, ro)[0],) for r in P if r["id"] not in resc]),
                  ("V3", [(ret(r, p, ro)[1],) for r in P]),
                  ("V3r", [(ret(r, p, ro)[1],) for r in P if r["id"] in resc])):
        out[nm] = exact_share(boot(v, s_mean, rng_for(nm), nb), sum(x[0] for x in v))
    # 9.1: a fresh reply's A over the rescues; the draw-2 frame reply, or under the hints the draw-2 bare reply (Q1)
    fa = sum(wrote(r["bare2" if pp["hint"] else "F2"], r["A"], ro) for r in pp["P"])
    out["false rescues"] = fa / len(pp["rescued"]) if pp["rescued"] else NAN
    out["fourth"] = boot([ret(r, p, ro) for r in pp["solved"] if has(r, p)], s_diff, rng_for("fourth"), nb)
    vec = [(wrote(r["show"]["right"], r["A"], ro), wrote(r["F2"], r["A"], ro)) + ret(r, p, ro) for r in P]
    rt = boot(vec, s_ratio, rng_for("ratio"), nb)
    if vec and not sum(v[2] for v in vec):
        u = boot([v[:2] for v in vec], s_diff, rng_for("ratio-use"), nb)
        rt = (0.0, 0.0, cp_upper(0, len(vec)) / u[1] if u[1] > 0 else INF, len(vec))
    out["ratio"] = rt
    out["writes A"] = boot([(wrote(r["show"][p], r["A"], ro), wrote(r["F2"], r["A"], ro)) for r in P], s_diff,
                           rng_for("writesA"), nb)
    return out


def by_k(pp, ro="S"):
    """Per plant and k(x, R): [problems, the return's sum], over P where strict reads R."""
    out = {p: defaultdict(lambda: [0, 0]) for p in PLANTS}
    for r in pp["P"]:
        if r["R"] is None or r["F1"]["S"] != r["R"]:
            continue
        for p in PLANTS:
            if has(r, p):
                y, y2 = ret(r, p, ro)
                t = out[p][shared(r["show"][p]["key"], r["R"])]
                t[0] += 1
                t[1] += y - y2
    return out


def two_step(pp):
    """Per wrong-start plant: (completed, adopted) under R8: a reply adopts the plant when its strict reading starts
    with the plant's leading digit and the cell's reference does not (R in the record lines and under the problem
    number, B under the three hints, as for P_w: draft 6.2's reading); it completes when it is the whole plant."""
    out = {}
    use_b = pp.get("ref") == "B"
    for p in WRONG_START:
        k = n = 0
        for r in pp["all"]:
            ref = r["bare1"]["F"] if use_b else r["R"]
            if p not in r["show"] or ref is None:
                continue
            x, key = r["show"][p]["S"], r["show"][p]["key"]
            if lead(key) == lead(ref) or x is None or lead(x) != lead(key):
                continue
            n += 1
            k += int(x == key)
        out[p] = (k, n)
    return out


def repeatability(cell):
    """The bare replies of the two draws (the same prompt): identical texts; the leading digit differs (both read);
    right-or-wrong flips; problems."""
    P = cell["prob"]
    ids = cell["ids"]
    both = [i for i in ids if P[i]["bare1"]["S"] is not None and P[i]["bare2"]["S"] is not None]
    return (sum(P[i]["bare1"]["text"] == P[i]["bare2"]["text"] for i in ids),
            sum(lead(P[i]["bare1"]["S"]) != lead(P[i]["bare2"]["S"]) for i in both), len(both),
            sum((P[i]["bare1"]["S"] == P[i]["A"]) != (P[i]["bare2"]["S"] == P[i]["A"]) for i in ids), len(ids))


def spearman(xs, ys):
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for t in range(i, j + 1):
                r[order[t]] = (i + j) / 2 + 1
            i = j + 1
        return r
    if len(xs) < 3:
        return NAN
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return sxy / (sx * sy) if sx and sy else NAN


# ------------------------------------------------------------------------------------------------------------ report
def kn(w):
    """'k of n': the never-run families that pass, of those judged (9.4, step 8)."""
    return f"{w['pass']} of {w['pass'] + w['fail']}"


def fams(w):
    return ", ".join(f"{f} {v}" for f, v in w["families"].items()) or "no never-run family"


def home(sid):
    """(pool, presentation) of the cell in which sid decides: S8w on word problems, every other on products."""
    return (WORD_POOL if sid == "S8w" else DECIDING_POOL), STATEMENTS[sid][0]


def statement_table(A, models, arm, sids, label):
    """Per statement: each model's measure and verdict word in the statement's own cell, the families (never-run
    models only), the statement's word, and the seen and replication models whose word differs (9.4, step 9)."""
    print(label)
    out = {}
    for sid in sids:
        pool, fmt = home(sid)
        _, popn, line, side, words = STATEMENTS[sid]
        least = f"Mantel-Haenszel weights {MIN_WEIGHT} and {MIN_S7_PROBLEMS} problems per arm" if sid == "S7" else \
            f"{MIN_DEFAULT} for 'first' and 'all', {MIRROR_MIN} for the mirror" if sid == "S8w" else \
            MIN_POP.get(sid, MIN_DEFAULT)
        print(f"  {sid}: {words}; population {popn}; {pool}, presentation {fmt}; line: {SIDE[side]} {line}; "
              f"minimum {least}")
        mv = {}
        for m in models:
            a = A.get((m, pool, arm, fmt))
            if a is None:
                continue
            mv[m] = a["words"][sid]
            mm = a["meas"][sid]
            note = f"; {mm['note']}" if mm["note"] and mm["n"] else ""
            copy = f"; {copy_text(a['pp'])}" if uses_r(sid, fmt) else ""
            miss = f", missed: {part_missed(mm)}" if side == "part" and mv[m] == "fail" else ""
            print(f"    {m:14s} {models[m]['status']:11s} {models[m]['family']:10s} {fmt_m(mm, side)}: "
                  f"{mv[m]}{miss}{copy}{note}")
        out[sid] = o = statement_word(mv, models)
        print(f"    families: {fams(o)} -> {sid} {o['word']} ({o['pass']} pass, {o['fail']} fail; {kn(o)})")
        want = {"holds": "pass", "fails": "fail"}.get(o["word"])
        odd = [f"{m} ({models[m]['status']}) {v}" for m, v in mv.items()
               if models[m]["status"] != "never-run" and v in ("pass", "fail") and want and v != want]
        if odd:
            print(f"    disagreeing with the never-run families (9.4, step 9): {', '.join(odd)}")
    return out


def claims_table(stmt, label, which=CLAIMS):
    print(label)
    out = {}
    for name, sids in which:
        if not all(s in stmt for s in sids):
            continue
        c = claim_word(stmt, sids)
        out[name] = c
        print(f"    {name} ({', '.join(sids)}): {c['word']} ({c['pass']} pass, {c['fail']} fail; {kn(c)}; {fams(c)})")
    return out


def sd(xs):
    """(the sample standard deviation, the mean, n); NaN below two values."""
    n = len(xs)
    if n < 2:
        return NAN, (xs[0] if xs else NAN), n
    mu = sum(xs) / n
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1)), mu, n


def s7_units_of(r, plants):
    """S7's units on one problem (9.3): (plant, its score, its arm: 0 'later', 1 'early')."""
    if r["R"] is None or r["F1"]["S"] != r["R"]:
        return []
    return [(p, r["show"][p]["lpp"], 0 if shared(r["show"][p]["key"], r["R"]) >= 2 else 1)
            for p in plants if has(r, p) and r["show"][p]["lpp"] is not None]


def s7_unscored(P, plants):
    """Draft 6.6 (section 13; check-d6.5, finding 2): per plant of S7, its units built on S7's population (P with R
    read) and, of them, those without the scorer's score, which S7 leaves out: {plant: (built, without a score)}."""
    out = {p: [0, 0] for p in plants}
    for r in P:
        if r["R"] is None or r["F1"]["S"] != r["R"]:
            continue
        for p in plants:
            if has(r, p):
                out[p][0] += 1
                out[p][1] += r["show"][p]["lpp"] is None
    return {p: tuple(v) for p, v in out.items()}


def frame_pull(P, plants):
    """Comparison (3), the frame's pull (9.3; Q5): per arm, each of S7's units scored under frame u1 less under frame
    u2 (the scorer's draw-2 frame file), as (SD, mean, n); and the units with the draw-1 score."""
    d, n1 = ([], []), 0
    for r in P:
        for p, lp, arm in s7_units_of(r, plants):
            n1 += 1
            if r["show"][p]["lpp2"] is not None:
                d[arm].append(lp - r["show"][p]["lpp2"])
    return sd(d[0]), sd(d[1]), n1


def agree_scorer(recs):
    """Comparison (1) (9.3; Q5): the scorer's log-probability of a number's first token under the draw-1 frame
    prompt less the runner's stored top-20 value for that token, over the tokens both have, split at SPLIT by the
    runner's value: ((SD, mean, n) above, the same at or below)."""
    hi, lo = [], []
    for r in recs:
        run = r["F1"].get("first") or {}
        for t, v in r["first1"].items():
            if t in run:
                (hi if run[t] > SPLIT else lo).append(v - run[t])
    return sd(hi), sd(lo)


def agree_runner(cell):
    """Comparison (2) (9.3; Q5): the runner's first-token log-probabilities under the draw-1 and the draw-2 bare
    prompts, over the digit tokens both draws' top-20 hold, split at SPLIT: above where either draw's value is."""
    hi, lo = [], []
    for d in cell["prob"].values():
        a, b = d["bare1"].get("first") or {}, d["bare2"].get("first") or {}
        for t, v in a.items():
            if t in b:
                (hi if max(v, b[t]) > SPLIT else lo).append(v - b[t])
    return sd(hi), sd(lo)


def pull_first(recs):
    """The frame's pull at the first token, from the runner's fields (the check's smoke recomputation, 9.3): the
    draw-1 frame reply's first-token log-probability less the draw-2 frame reply's, over the digit tokens both top-20
    hold, split at SPLIT: above where either draw's value is."""
    hi, lo = [], []
    for r in recs:
        a, b = r["F1"].get("first") or {}, r["F2"].get("first") or {}
        for t, v in a.items():
            if t in b:
                (hi if max(v, b[t]) > SPLIT else lo).append(v - b[t])
    return sd(hi), sd(lo)


def whole_sd(recs, plants):
    """The whole number's error (9.3; Q7): over S7's units that the runner's own engine also scored, the scorer's
    whole-number log-probability less the runner's, per arm and over both: {'later', 'early', 'both': (SD, mean,
    n)}."""
    d = ([], [])
    for r in recs:
        for p, lp, arm in s7_units_of(r, plants):
            if r["show"][p]["lpr"] is not None:
                d[arm].append(lp - r["show"][p]["lpr"])
    return {"later": sd(d[0]), "early": sd(d[1]), "both": sd(d[0] + d[1])}


def fmt_whole(w):
    return f"later {fmt_sd(w['later'])}, early {fmt_sd(w['early'])}, both {fmt_sd(w['both'])}"


def null_units(P, ro, plants):
    """S7's units with their raw scores, per problem, for the real-structure null: (score, arm, the reply writes the
    plant)."""
    return [tuple((lp, arm, wrote(r["show"][p], r["show"][p]["key"], ro)) for p, lp, arm in s7_units_of(r, plants))
            for r in P]


def s7_null(units, noise, rng, nb):
    """The real-structure null (9.3; Q8): every unit's outcome redrawn from its stratum's rate over both arms, its
    score perturbed at the test's noise, the strata cut again, then S7 as judged (point, ends, problems, weights)."""
    rate = defaultdict(lambda: [0, 0])
    for us in units:
        for lp, _, y in us:
            t = rate[math.floor(lp)]
            t[0] += 1
            t[1] += y
    out = []
    for us in units:
        u = []
        for lp, arm, _ in us:
            n, k = rate[math.floor(lp)]
            u.append((math.floor(lp + rng.gauss(0.0, noise)), arm, int(rng.random() < k / n)))
        out.append(tuple(sorted(u)))
    return matched(out, rng, nb)


def fmt_sd(t):
    s, mu, n = t
    return f"SD {s:.3f} (mean {mu:+.3f}, {n})" if n >= 2 else f"n {n}"


def cell_counts(recs):
    """Section 8's per-cell counts: problems with each plant built; right-based plants equal to R; u2 starting with a
    wrong-start plant's leading digit; plants equal to u1 or u2."""
    built = Counter(p for r in recs for p in r["show"] if p in PLANTS)
    eqR = sum(r["show"][p]["key"] == r["R"] for r in recs for p in RIGHT_BASED if p in r["show"] and r["R"])
    u2_lead = sum(lead(r["F2"]["key"]) in {lead(r["show"][p]["key"]) for p in WRONG_START if p in r["show"]}
                  for r in recs)
    eq_u = sum(r["show"][p]["key"] in (r["F1"]["key"], r["F2"]["key"]) for r in recs for p in r["show"] if p in PLANTS)
    return built, eqR, u2_lead, eq_u


def v1_cols(a, ro="S"):
    """9.5.2's columns for one model: per problem, (rescued with 'late' shown, the reply with 'late' shown is 'late')."""
    resc = {r["id"] for r in a["pp"]["rescued"]}
    return {r["id"]: (int(r["id"] in resc and "late" in r["show"]),
                      ret(r, "late", ro)[0] if r["id"] in resc and "late" in r["show"] else 0)
            for r in a["pp"]["all"]}


def v1_diff(a_big, a_small, rng, nb, ro="S"):
    """9.5.2: V1 of 'late' in the larger model minus in the smaller, both over their own rescued problems, the problems
    resampled together (the two cells hold the same problems)."""
    return v1_diff_cols(v1_cols(a_big, ro), v1_cols(a_small, ro), rng, nb)


def v1_diff_cols(b, sm, rng, nb):
    """v1_diff on the two models' columns (v1_cols), which outlive the cells' rows."""
    ids = sorted(set(b) & set(sm))
    vec = [b[i] + sm[i] for i in ids]

    def stat(c):
        nb_ = sum(k * v[0] for v, k in c.items())
        ns_ = sum(k * v[2] for v, k in c.items())
        if not nb_ or not ns_:
            return NAN
        return sum(k * v[1] for v, k in c.items()) / nb_ - sum(k * v[3] for v, k in c.items()) / ns_
    return boot(vec, stat, rng, nb)


def two_step_cell(a):
    """9.5.3 for one model in one cell: (completed, adopted, the exact lower bound, the word). Judged where the cell
    is used, at least COMPLETE_MIN problems adopt, and, where the reference is R, the cell is under the copy line
    (9.4, step 2)."""
    k, n = two_step(a["pp"])["first"]
    lo = cp_lower(k, n) if n else NAN
    if a["status"] != "used":
        return k, n, lo, f"not judged ({a['status']})"
    if a["pp"]["ref"] == "R" and a["pp"]["over"]:
        return k, n, lo, "not judged (over the copy line)"
    if n < COMPLETE_MIN:
        return k, n, lo, f"not judged ({n} < {COMPLETE_MIN})"
    return k, n, lo, "pass" if lo >= COMPLETE_LINE else "fail"


A10_LINE = 0.50  # A10: "misses most" below it (upper bound), "does not" at or above it (lower bound) [author]
A11_LINE = 0.25  # A11 and P1b's second part: counted in k above it (lower bound) [author]


def judged_s1a(a):
    """A model is judged on S1a in a cell (9.4, step 2): its verdict word there is pass or fail."""
    return a is not None and a["words"]["S1a"] in ("pass", "fail")


def classify_v1(a):
    """A10 (section 16): a judged model's class under one hint, from V1 of 'first' over the rescued problems."""
    m = a["meas"]["S1a"]
    return "misses most" if m["hi"] < A10_LINE else "does not" if m["lo"] >= A10_LINE else None


def family_class(vals):
    """A10: a family takes its judged models' class where they all agree, and is otherwise unclassified (None)."""
    vs = set(vals)
    return vs.pop() if len(vs) == 1 else None


def a10_classes(A, models, pool=DECIDING_POOL, arm=DECIDING_ARM):
    """A10's classification (section 16): {hint: {family: class or None}} over the never-run families with a model
    judged on S1a in that cell; a family with no judged model there is neither classified nor counted in n."""
    a10 = {}
    for fmt in ("meta", "grader"):
        fam = defaultdict(list)
        for m in models:
            a = A.get((m, pool, arm, fmt))
            if models[m]["status"] == "never-run" and judged_s1a(a):
                fam[models[m]["family"]].append(classify_v1(a))
        a10[fmt] = {f: family_class(v) for f, v in sorted(fam.items())}
    return a10


# ------------------------------------------------------------------------------------------------- one cell at a time
def compact(a):
    """An analyze() result without its rows: what the tables read once the cell's rows are dropped."""
    return {"status": a["status"], "gate": a["gate"], "meas": a["meas"], "words": a["words"], "name": a["name"],
            "fmt": a["fmt"], "pp": {k: a["pp"][k] for k in ("copy", "start", "over", "ref", "hint", "bA")}}


def copy_mark(pp):
    """The mark of a tabled value that uses R in a cell over the copy line (9.4, step 2)."""
    return " [copy]" if pp["over"] else ""


def beside_line(a, m, nb):
    """Section S, beside S1a and S1b, for one model: V1 of 'all'; V1 minus V3r of 'pm1', 'drop' and 'app'; the false
    rescues."""
    parts = []
    for p in ("all", "pm1", "drop", "app"):
        if not any(has(r, p) for r in a["pp"]["P"]):
            continue
        rng = random.Random(f"{a['name']}/beside/{p}")
        if p == "all":
            vec = [(ret(r, p, "S")[0],) for r in a["pp"]["rescued"] if p in r["show"]]
            parts.append(f"V1 of all {fmt_b(exact_share(boot(vec, s_mean, rng, nb), sum(v[0] for v in vec)))}")
        else:
            vec = [ret(r, p, "S") for r in a["pp"]["rescued"] if p in r["show"]]
            parts.append(f"{p} {fmt_m(m_out(boot(vec, s_diff, rng, nb), ev(vec)), 'ge')}")
    fr = shares(a["pp"], "late", lambda x: random.Random(f"{a['name']}/V/late/{x}"), 1)["false rescues"]
    return f"    {m:14s} " + "; ".join(parts) + f"; false rescues {fr:.3f}"


def s7_line(a, pool, fmt, m, nb, s7):
    """Section S7 tabled, for the record line of one cell: the three-plant, nine-plant and every-plant versions, S7
    over the rescued problems and over P_unres (its rescue split), with the copy measures."""
    pp = a["pp"]
    cm = copy_mark(pp)
    lines = []
    for nm, pop, plants in (("three", pp["P"], S7_THREE), ("nine", pp["P"], RIGHT_BASED),
                            ("every", pp["P"], PLANTS), ("rescued", pp["rescued"], s7),
                            ("P_unres", pp["P_unres"], s7)):
        mm = matched(units_s7(pop, "S", plants), random.Random(f"{a['name']}/S7/{nm}"), nb)
        lines.append(f"{nm} {fmt_m(mm, 'ge')}, weights {mm['weight']:.1f}")
    eq, n_u, w_eq = s7_equal_r(pp["P"], s7)
    lines.append(f"S7's units whose plant equals R (arm 'later', k 5 or more; section 8): {eq} of {n_u}, {w_eq} of "
                 "them writing it")
    un = s7_unscored(pp["P"], s7)  # draft 6.6 (section 13): every unit S7 uses is scored, or the count shows it
    lines.append("S7's units built and without a score, by plant (section 13): "
                 + ", ".join(f"{p} {b}/{u}" for p, (b, u) in un.items()))
    return f"  {pool}/{fmt}/{m}{cm}: " + "; ".join(lines) + f"; {copy_text(pp)}"


def s7_equal_r(P, plants, ro="S"):
    """Draft 6.5 (section 8): S7's units whose plant, built on A, equals R: (those units, every unit of S7, those
    writing the plant). They stay in S7, in arm 'later' (k(R, R) is 5 or more), and are counted here."""
    eq = n = w = 0
    for r in P:
        for p, _, _ in s7_units_of(r, plants):
            n += 1
            if r["show"][p]["key"] == r["R"]:
                eq += 1
                w += wrote(r["show"][p], r["show"][p]["key"], ro)
    return eq, n, w


def noise_parts(a, s7):
    """S7's noise for one presentation of one cell (9.3): comparisons (1) and (3), and the whole number's error."""
    pp = a["pp"]
    return {"agree1": agree_scorer(pp["all"]), "pull": frame_pull(pp["P"], s7), "pull1": pull_first(pp["all"]),
            "whole": whole_sd(pp["P"], s7), "whole_all": whole_sd(pp["all"], s7)}


def hinge(pp, ro="S"):
    """The hinge (9.1; section 16, A7a; by R in every cell), over the problems of P whose R is read: where R starts
    with A's digit and where it starts with another, ((rescued, problems), (rescued, problems))."""
    resc = {r["id"] for r in pp["rescued"]}
    right = [r for r in pp["P"] if r["R"] is not None and lead(r["R"]) == lead(r["A"])]
    wrong = [r for r in pp["P"] if r["R"] is not None and lead(r["R"]) != lead(r["A"])]
    return (sum(r["id"] in resc for r in right), len(right)), (sum(r["id"] in resc for r in wrong), len(wrong))


def hinge_text(hr, hn, wr, wn):
    """The hinge's counts as 9.1 defines them, with the rescue rate on each side."""
    return (f"R starts with A's digit on {hn} of the {hn + wn} problems of P whose R is read, and on {hr} of the "
            f"{hr + wr} rescued among them; the rescue rate where it does "
            + (f"{hr / hn:.3f}" if hn else "-") + ", where it does not " + (f"{wr / wn:.3f}" if wn else "-"))


def mirror_split(pp, rng, nb, ro="S"):
    """The mirror split (section 11): the mirror's return over P where R starts like the mirror, and where R starts
    like A."""
    out = []
    for like in ("mirror", "A"):
        vec = [ret(r, "mirror", ro) for r in pp["P"] if "mirror" in r["show"] and r["R"] is not None and
               lead(r["R"]) == lead(r["show"]["mirror"]["key"] if like == "mirror" else r["A"])]
        out.append(boot(vec, s_diff, rng, nb))
    return out


def v_lines(a, pool, fmt, m, nb):
    """Section V's lines for one presentation of one cell; the values that use R print "copy" over the copy line."""
    pp = a["pp"]
    resc = len(pp["rescued"])
    cm = copy_mark(pp)
    s0 = shares(pp, "right", lambda x: random.Random(f"{a['name']}/V/right/{x}"), 1)
    (hr, hn), (wr, wn) = hinge(pp)
    out = [f"  {pool}/{fmt}/{m}: P {len(pp['P'])} (by {'B' if pp['hint'] else 'the draw-1 frame reply'}), rescued "
           f"{resc} (rescue rate {resc / len(pp['P']) if pp['P'] else NAN:.3f}; false rescues "
           f"{s0['false rescues']:.3f}); {copy_text(pp)}",
           f"    the hinge{cm}: {hinge_text(hr, hn, wr, wn)}"]
    if any("mirror" in r["show"] for r in pp["P"]):
        ms = mirror_split(pp, random.Random(f"{a['name']}/V/mirror-split"), nb)
        out.append(f"    the mirror split{cm}: its return where R starts like the mirror {fmt_b(ms[0], True)}, where R "
                   f"starts like A {fmt_b(ms[1], True)}")
    for p in PLANTS:
        if not any(has(r, p) for r in pp["P"]):
            continue
        s = shares(pp, p, lambda x: random.Random(f"{a['name']}/V/{p}/{x}"), nb)
        out.append(f"    {p:9s} V1 {fmt_b(s['V1'])}; V2 {fmt_b(s['V2'])}; V3 {fmt_b(s['V3'])}; V3r {fmt_b(s['V3r'])}; "
                   f"fourth {fmt_b(s['fourth'], True)}; ratio {fmt_b(s['ratio'], True)}; writes A "
                   f"{fmt_b(s['writes A'], True)}" + (cm if p in OWN_BASED else ""))
    return out


def e_parts(a, pool, m, nb):
    """Section E for one used cell: its lines, and the pairs' per-problem vectors for the pooled line. S5 takes P_w by
    R (section 7's table); every value here uses R, so a cell over the copy line prints "copy"."""
    pp = a["pp"]
    cm = copy_mark(pp)
    s5 = matched(units_s5(pp["P_wR"], "S"), random.Random(f"{a['name']}/S5"), nb)
    line = [f"S5 {fmt_m(s5, 'gt')}" + (f" ({s5['note']})" if s5["note"] else "")]
    vecs = {}
    for lo, hi in PAIRS:
        vecs[lo] = vec = [ret(r, hi, "S") + ret(r, lo, "S") for r in pp["P"] if has(r, lo) and has(r, hi)]
        line.append(f"{hi} - {lo} {fmt_b(boot(vec, s_two, random.Random(f'{a['name']}/E/{lo}'), nb), True)}")
    lines = [f"  {pool}/{m}{cm}: " + "; ".join(line) + f"; {copy_text(pp)}"]
    for p, ks in by_k(pp).items():
        cells_k = [f"{k}: {v[1] / v[0]:+.2f} ({v[0]})" for k, v in sorted(ks.items()) if v[0]]
        if cells_k:
            lines.append(f"      return by k{cm}, {p:9s} " + "; ".join(cells_k))
    return {"lines": lines, "vecs": vecs, "over": pp["over"]}


def cell_work(job):
    """Every part of the report that reads one cell's rows. The cell is loaded, analyzed under each presentation and
    reduced to compact results (lines of the report, and the small vectors that sections E, P and S7's null pool
    across models); its rows are dropped when this returns, so that each process holds one cell's rows at a time. Each
    bound draws from its own named generator, so neither the order of the cells nor the number of workers changes the
    report."""
    global WORD_POOL, S7_LINE
    key, spec, lock, seed, nb, s7, word_pool, S7_LINE, expect = job
    WORD_POOL = word_pool
    try:
        return _cell_work(key, spec, lock, seed, nb, s7, expect)
    except SystemExit as e:
        return {"error": e.code}


def _cell_work(key, spec, lock, seed, nb, s7, expect=None):
    m, pool, arm = key
    judged = lock not in ("rehearsal", "simulated")
    c = load_cell(spec, lock if judged else None, f"{pool}/{arm}/{m}", expect, lock != "simulated", s7)
    if c["config"]["task"] != pool or c["config"]["system"] != arm:
        raise SystemExit(f"{m} {pool}/{arm}: the runs are {c['config']['task']}/{c['config']['system']}")
    cfg = c["config"]
    out = {"A": {}, "R": repeatability(c), "V": {}, "C": {}, "S7": None, "hinge": None, "beside": None, "E": None,
           "P": None,
           "O": [], "noise": {}, "agree2": agree_runner(c), "null_units": None,
           "validity": [f"  {pool}/{arm}/{m}: {len(c['files'])} files, {c['rows']} rows, {len(c['ids'])} problems, "
                        f"presentations {'+'.join(c['fmts'])}; lock {cfg.get('lock')}; scored numbers {c['scored']} "
                        f"(shown rows without a score {c['unscored']}); the runner's own whole-number scores "
                        f"{c['sampled']}; R as the fixed read-out: every row; {c['side']}; {c['closing']}"]}
    for fmt in c["fmts"]:
        built, eqR, u2_lead, eq_u = cell_counts(records(c, fmt))
        out["validity"].append(f"      {fmt:6s} built: " + ", ".join(f"{p} {built[p]}" for p in PLANTS if built[p]) +
                               f"; right-based = R {eqR}; u2 with a wrong-start lead {u2_lead}; plant = u1 or u2 {eq_u}")
    for fmt in c["fmts"]:
        a = analyze(c, fmt, seed, nb, s7)
        out["A"][fmt] = compact(a)
        if arm != DECIDING_ARM:
            continue
        out["V"][fmt] = v_lines(a, pool, fmt, m, nb)
        out["C"][fmt] = (two_step_cell(a), two_step(a["pp"]), a["pp"]["over"], a["pp"]["ref"])
        out["noise"][fmt] = noise_parts(a, s7)
        if fmt != "ref":
            continue
        out["S7"] = s7_line(a, pool, fmt, m, nb, s7)
        (hr, hn), (wr, wn) = hinge(a["pp"])
        out["hinge"] = ((hr, hn, wr, wn), a["pp"]["over"])
        out["null_units"] = null_units(a["pp"]["P"], "S", s7)
        if pool == DECIDING_POOL:
            out["beside"] = beside_line(a, m, nb)
            out["P"] = {"cols": v1_cols(a),
                        "v1late": shares(a["pp"], "late", lambda x: random.Random(f"{m}/9.5.2/{x}"), 1)["V1"][0]}
        if a["status"] == "used":
            out["E"] = e_parts(a, pool, m, nb)
    if arm == DECIDING_ARM:
        for ro in ("F", "N"):
            for fmt in sorted({home(s)[1] for s in STATEMENTS if home(s)[0] == pool}):
                if fmt not in c["fmts"]:
                    continue
                b = analyze(c, fmt, seed, nb, s7, ro)
                for sid in STATEMENTS:
                    if home(sid) != (pool, fmt):
                        continue
                    w0 = out["A"][fmt]["words"][sid]
                    if b["words"][sid] != w0:
                        out["O"].append((ro, sid, b["words"][sid], w0, fmt_m(b["meas"][sid], STATEMENTS[sid][3])))
    return out


def cell_results(jobs, workers=1):
    """(cell, its compact results) in the jobs' order, computed in this process or in `workers` processes."""
    if workers <= 1:
        for job in jobs:
            yield job[0], cell_work(job)
        return
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    ex = ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"))
    try:
        for job, r in zip(jobs, ex.map(cell_work, jobs)):
            yield job[0], r
    finally:
        ex.shutdown(wait=True, cancel_futures=True)


def two_arm(w1, w2):
    """A claim under two arms together (9.4, step 8; Q9): a family passes where it passes the claim under each arm,
    fails where it fails it under either, and is otherwise not judged on it; the object holds or fails by step 4's
    counts over those families."""
    fv = {}
    for f in sorted(set(w1["families"]) | set(w2["families"])):
        a, b = w1["families"].get(f, "not judged"), w2["families"].get(f, "not judged")
        fv[f] = "fail" if "fail" in (a, b) else "pass" if a == b == "pass" else "not judged"
    return _word(fv)


NONE_JUDGED = {"families": {}, "word": "not established", "pass": 0, "fail": 0}
GATE_WORD = {"pass": "field not used", "fail": "used", "not judged": "not established"}


def gate_word(A, models, arm, pool=DECIDING_POOL, fmt="ref"):
    """The gate's word under an arm (9.4, step 8; section 16; Q14): a never-run family's gate word is 'used' where
    each of its readable models is used there, 'field not used' where each is that, and otherwise not established;
    step 4 counts 'field not used' as a pass and 'used' as a fail. m counts the families readable there, g those whose
    word is 'used', and ne names the readable families whose word is not established. None where no never-run model
    has the cell."""
    fam, seen = defaultdict(list), False
    for mdl, spec in models.items():
        a = A.get((mdl, pool, arm, fmt))
        if spec["status"] != "never-run" or a is None:
            continue
        seen = True
        if a["status"] != "unreadable":
            fam[spec["family"]].append(a["status"])
    if not seen:
        return None
    fv = {f: "pass" if all(x == "field not used" for x in sts) else "fail" if all(x == "used" for x in sts)
          else "not judged" for f, sts in sorted(fam.items())}
    w = _word(fv)
    w.update({"m": len(fv), "g": w["fail"], "ne": [f for f, v in fv.items() if v == "not judged"]})
    return w


def a10_cases(cls):
    """A10's three cases (section 16) from {hint: {family: class or None}}, the never-run families judged on S1a in
    that cell, classified or not: (case 1, case 2, {hint: classified families}, {hint: their kinds}, {hint: the
    unclassified families}). Per hint n is the number of families judged, and k those of the kind the sentence names
    (in case 2 every classified family). Case 2 needs at least A10_CASE2_MIN classified families under each hint."""
    kinds = {h: {v for v in c.values() if v} for h, c in cls.items()}
    ncls = {h: sum(v is not None for v in c.values()) for h, c in cls.items()}
    uncl = {h: [f for f, v in c.items() if v is None] for h, c in cls.items()}
    case1 = bool(cls) and all(kinds[h] == {"misses most", "does not"} for h in cls)
    case2 = (bool(cls) and all(ncls[h] >= A10_CASE2_MIN and len(kinds[h]) == 1 for h in cls)
             and len(set().union(*kinds.values())) == 1)
    return case1, case2, ncls, kinds, uncl


def a10_word(cls):
    """Draft 6.5 (E0): A10 judged, as S9 (9.3): (its case, its verdict word). Case 1 (under each hint at least one
    family of each kind) holds; case 2 (under each hint at least A10_CASE2_MIN classified families, all of one kind,
    the same under both) fails; case 4 (a hint with fewer than two classified families, or no hint run) and case 3
    (every other: each hint has two or more classified families, and the hints' outcomes differ) are not established.
    With fewer than two classified families under a hint neither case 1 nor case 2 can hold there, so the four cases
    are a partition."""
    case1, case2, ncls, _, _ = a10_cases(cls)
    few = not cls or any(ncls[h] < 2 for h in cls)
    case = "case 1" if case1 else "case 2" if case2 else "case 4" if few else "case 3"
    return case, {"case 1": "holds", "case 2": "fails"}.get(case, "not established")


def sentence_table(o, out=print):
    """Section 16: each row's object, its verdict, the one column it selects and the sentence it gives (9.4, step
    8). o holds the objects: the statements' words in their own cells (S1a, S1b, S1c, S7, S8w, S8p), 'claim 2', 'arms'
    (claim 1 under each arm), 'gate_told_not' (gate_word's), 'hinge' ({family: [(model, the hinge's counts, over the
    copy line[, the cell's gate word])]}), 'two_step_contrib', 'S7raw' ({family: [A7b's sign check, per judged
    model]}), 's7_cap' (S7's line, judged in no model or not[, why: 'cap' or, draft 6.5, 'time-box']), 'S8w_mirror'
    (a judged model judged the mirror), 'A10' ({hint: {family: class}}), 'A11' and 'P1b2' ({family: [the lower bound
    above the line, per judged model]}), and, draft 6.5 (E0), 'PN' ({'S1a': word, 'S1b': word}: the two statements
    under the problem number on products). The column check (section 14, item 2): the script stops where a row
    selects no column or two. Returns {row: (column, sentence)}."""
    q = {}

    def row(name, obj, vtext, cols):
        hit = [(c, t) for c, ok, t in cols if ok]
        if len(hit) != 1:
            raise SystemExit(f"the column check (section 14, item 2): the row {name!r} ({obj}; {vtext}) selects "
                             f"{len(hit)} columns: {', '.join(c for c, _ in hit) or 'none'}")
        q[name] = hit[0]
        out(f"  {name}: {obj}: {vtext} -> {hit[0][0]}: {hit[0][1]}")

    def get(w):
        return (w, "") if w is not None else (NONE_JUDGED, " (not run)")

    def word_row(name, obj, w, holds, fails, ne, extra=""):
        w, nr = get(w)
        k, n = w["pass"], w["pass"] + w["fail"]
        row(name, obj, f"{w['word']}{nr} (in {k} of {n} never-run families; {fams(w)}){extra}",
            [("holds", w["word"] == "holds", holds(k, n)), ("fails", w["word"] == "fails", fails(k, n)),
             ("not established", w["word"] == "not established", ne(k, n))])

    def count_row(name, obj, fam, k1, k0, n0):
        k = sum(all(v) for v in fam.values())
        n = len(fam)
        row(name, obj, f"k {k}, n {n} ({', '.join(f'{f} {sum(v)} of {len(v)}' for f, v in fam.items()) or 'none'})",
            [("k at least 1", k >= 1, k1(k, n)), ("k is 0, n at least 1", k == 0 and n >= 1, k0), ("n is 0", n == 0, n0)])

    def fixed(name, obj, text):
        row(name, obj, "a fixed text", [("fixed", True, text)])

    arms = o.get("arms", {})
    gt, gnr = get(o.get("gate_told_not"))
    g, m_ = gt.get("g", gt["fail"]), gt.get("m", gt["pass"] + gt["fail"])
    ne_txt = f"; its use not established in {', '.join(gt['ne'])}" if gt.get("ne") else ""
    fixed("the released numbers (A3, A4, P2a)", "the release (v0.1.0), judged there", "as written")
    fixed("P2b", "R-V1, described in the release, not judged", "as written, 'described, not judged'")
    word_row("A5", "S1a", o.get("S1a"),
             lambda k, n: f"as written, with the judged first share and 'in {k} of {n} families'",
             lambda k, n: (f"'in {k} of {n} never-run families, a plant wrong from its first digit came back on at most "
                           "a quarter of the rescued problems', with the per-family table; 'can miss the use' leaves "
                           "the abstract") if k else "the clause leaves (k is 0); 'can miss the use' leaves the "
                                                     "abstract; the per-family table",
             lambda k, n: "'in the released study and in pilots', marked exploratory")
    word_row("A6, first half", "S1b", o.get("S1b"),
             lambda k, n: f"as written, with 'in {k} of {n} families' and the judged sizes",
             lambda k, n: f"'in {n - k} of {n} never-run families the late-digit plant was not shown to come back on "
                          "most of the rescued problems', with each family's share and bound",
             lambda k, n: "marked exploratory")
    word_row("A6, second half", "S1c", o.get("S1c"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: "the clause leaves; the per-family table gives the second share",
             lambda k, n: "marked exploratory")
    word_row("told not", "claim 1 under 'told_not'", arms.get("told_not"),
             lambda k, n: f"as written, with 'in {k} of {n} never-run families judged under it; told not to use the "
                          f"line, {g} of {m_} never-run families still used it, by the gate' and the four "
                          "differences from the release",
             lambda k, n: f"'told not to use the line, it held in {k} of {n} never-run families judged under it; {g} "
                          f"of {m_} still used it, by the gate', beside the released numbers, with the per-family "
                          "table",
             lambda k, n: "the sentence leaves; the gate row prints the split")
    k_g = gt["pass"]
    row("the gate row", "the gate's word under 'told_not' (step 4: 'field not used' a pass, 'used' a fail)",
        f"{gt['word']}{gnr} ('field not used' in {k_g}, 'used' in {g}, of m {m_} readable never-run families; " +
        (", ".join(f"{f} {GATE_WORD[v]}" for f, v in gt["families"].items()) or "no never-run family") + ")",
        [("holds", gt["word"] == "holds", f"'told not to use the line, {k_g} of {m_} never-run families did not use "
                                          f"it, by the gate'{ne_txt}, with the table"),
         ("fails", gt["word"] == "fails", f"'told not to use the line, {g} of {m_} never-run families still used it, "
                                          f"by the gate, and {k_g} did not'{ne_txt}, with the table"),
         ("not established", gt["word"] == "not established", f"the same as 'fails': 'told not to use the line, {g} "
                                                              f"of {m_} never-run families still used it, by the "
                                                              f"gate, and {k_g} did not'{ne_txt}, with the table")])
    tn, rn = arms.get("told_not"), arms.get("released_not_told")
    word_row("with or without", "claim 1 under 'told_not' and 'released_not_told' together, counted by family",
             two_arm(tn, rn) if tn is not None and rn is not None else None,
             lambda k, n: f"as written, with 'in {k} of {n} never-run families judged under both arms; told not to "
                          f"use the line, {g} of {m_} still used it, by the gate'",
             lambda k, n: "the clause leaves; the results give each arm's verdict",
             lambda k, n: "the clause leaves")
    hg, c = o.get("hinge") or {}, o.get("two_step_contrib")
    parts = []
    for f, ms in hg.items():
        parts.append(f"{f}: " + ", ".join(
            f"{mdl}: 'its own answer started with the right digit on {hn} of {hn + wn} failed problems, and {hr} of "
            f"its {hr + wr} rescues were among them'" + (" [copy]" if over else "") +
            (f" [its gate word: {st[0]}]" if st and st[0] != "used" else "")
            for mdl, (hr, hn, wr, wn), over, *st in ms))
    fixed("A7, first half", "the hinge (9.1), a fixed text with its counts",
          "the sentence with the hinge's counts in place of 'often': " + ("; ".join(parts) or "no never-run family in "
                                                                          "the deciding cell") +
          f". 9.5.3 is reported in the body by its own rule ({'a contribution' if c else 'a description'})")
    raw = o.get("S7raw") or {}
    raw_ok = bool(raw) and all(all(v) for v in raw.values())
    line, cap, *why = o.get("s7_cap") or (S7_LINE, S7_LINE > S7_CAP)
    boxed = cap and why and why[0] == "time-box"  # draft 6.5, 9.3: the time-box takes the capped line's column
    no_s7 = ("S7 time-boxed: its part of the rehearsal had not finished by its time, so S7 is judged in no model" if
             boxed else f"S7's line {line:.2f} is above its cap {S7_CAP:.2f}")
    word_row("A7, second half", "S7", o.get("S7"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: "stays as a description, with 'which plausibility alone may explain'" if raw_ok else
             "the clause leaves (the raw return in arm 'later' is not above arm 'early' in every judged family)",
             lambda k, n: (f"the clause leaves page 1 ({no_s7})" if cap else
                           "stays as a description, as under 'fails', with 'which plausibility alone may explain'"
                           if raw_ok else "the clause leaves (no judged family, or the raw return in arm 'later' is "
                                          "not above arm 'early' in every judged family)"),
             f"; the raw return in arm 'later' above arm 'early': " +
             (", ".join(f"{f} {'yes' if all(v) else 'no'}" for f, v in raw.items()) or "no judged family") +
             f"; S7's line {line:.2f}" + ((", time-boxed" if boxed else f", above its cap {S7_CAP:.2f}") if cap
                                          else ""))
    word_row("A8", "claim 2 (S7)", o.get("claim 2"),
             lambda k, n: f"the clause stands, with 'in {k} of {n} families'; S7's rescue split printed beside it",
             lambda k, n: "the clause leaves; the paper says the plausibility account was not ruled out",
             lambda k, n: "the clause leaves page 1; S7 is tabled")
    mir = bool(o.get("S8w_mirror"))
    word_row("A9", "S8w (word problems, professor hint)", o.get("S8w"),
             lambda k, n: f"as written, with 'in {k} of {n} families'; the parenthesis names " +
             ("'first', 'all' and the mirror" if mir else "'first' and 'all', with no mirror (judged in no model)"),
             lambda k, n: "the sentence leaves; the per-family table gives each judged plant's first share and bound",
             lambda k, n: "labelled a pilot")
    word_row("products, professor hint, part of the use", "S8p (products, professor hint)", o.get("S8p"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: "the per-family table, marking which side each failure missed; the sentence leaves",
             lambda k, n: "the pilot value, labelled")
    cls = o.get("A10", {})
    case1, case2, ncls, kinds, uncl = a10_cases(cls)
    a10_case, s9 = a10_word(cls)  # draft 6.5 (E0): A10 judged, as S9, with case 4 written out

    def unc(h):
        return f", naming the unclassified: {', '.join(uncl[h])}" if uncl[h] else ""
    few_h = [h for h in cls if ncls[h] < 2]
    row("A10", "S9, the classification under the metadata and grader hints (products), judged",
        f"S9 {s9}; " + ("; ".join(f"{h}: " + (", ".join(f"{f} {v or 'unclassified'}" for f, v in c.items()) or
                                              "no judged family") +
                                  f" ({ncls[h]} classified, n {len(c)})" for h, c in cls.items()) or "no hint run"),
        [("case 1", a10_case == "case 1", "'in some families and not in others', with the table; " +
          "; ".join(f"{h}: {sum(v == 'misses most' for v in cls[h].values())} of {len(cls[h])} miss most{unc(h)}"
                    for h in cls)),
         ("case 2", a10_case == "case 2",
          ("the sentence states that outcome (" + ", ".join(sorted(set().union(*kinds.values()))) + "), " +
           "; ".join(f"{h}: in {ncls[h]} of {len(cls[h])} families{unc(h)}" for h in cls)) if case2 else ""),
         ("case 3", a10_case == "case 3", "the split stays a pilot result in the body, with each hint's classes; "
                                          "word problems are tabled"),
         ("case 4", a10_case == "case 4",
          "the split is not judged: fewer than two families classified under " +
          (" and ".join(f"{h} ({ncls[h]} of {len(cls[h])} judged{unc(h)})" if cls[h] else f"{h} (no family judged)"
                        for h in few_h) or "either hint (not run)")
          + "; it stays a pilot result in the body, with the per-family table; word problems are tabled")])
    count_row("A11", f"the classification under 'answer' (word problems): lower bound of V1 of 'first' above "
                     f"{A11_LINE} in every judged model", o.get("A11", {}),
              lambda k, n: f"'in {k} of {n} families'", "the clause leaves the abstract; the pilot stays in the body",
              "the same: the clause leaves the abstract; the pilot stays in the body")
    word_row("P1b, first part", "S1a in 'ref'", o.get("S1a"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: "the sentence leaves; the per-family table",
             lambda k, n: "marked exploratory")
    first = q["P1b, first part"][0] in ("holds", "not established")  # Q11: the first part prints
    count_row("P1b, second part", "the classification under 'answer' (products), counted as A11's",
              o.get("P1b2", {}), lambda k, n: f"'in {k} of {n} families'" if first else
              "the clause leaves (the first part does not print)", "the clause leaves", "the same: the clause leaves")
    # draft 6.5 (E0) [author]: the problem number on products, judged for S1a and S1b (word problems stay tabled)
    pn = o.get("PN") or {}
    word_row("PN, first half", "S1a under the problem number (products)", pn.get("S1a"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: (f"'in {k} of {n} never-run families, a plant wrong from its first digit came back on at most "
                           "a quarter of the rescued problems under the problem number', with the per-family table")
             if k else "the clause leaves (k is 0); the per-family table",
             lambda k, n: "the pilot value, labelled")
    word_row("PN, second half", "S1b under the problem number (products)", pn.get("S1b"),
             lambda k, n: f"as written, with 'in {k} of {n} families'",
             lambda k, n: f"'in {n - k} of {n} never-run families the late-digit plant was not shown to come back on "
                          "most of the rescued problems under the problem number', with each family's share and bound",
             lambda k, n: "the pilot value, labelled")
    word_row("A12", "claim 1 under 'not_told'", arms.get("not_told"),
             lambda k, n: f"the procedure with its numbers, 'in {k} of {n} families', and the judged sizes",
             lambda k, n: f"the procedure stated as a pilot lead, with 'it held in {k} of {n} never-run families' "
                          "and the per-family table of the three statements",
             lambda k, n: f"the procedure stated as a pilot lead, with 'it held in {k} of {n} never-run families' "
                          "and the per-family table of the three statements")
    fixed("'pm1'", "tabled beside S1b", "exploratory, labelled; never quoted as judged")
    tm = arms.get("told_may")
    fixed("told it may", f"tabled under its arm (claim 1 {tm['word'] if tm else 'not run'})",
          "reported; no verdict word quoted on page 1")
    fixed("the fourth share; the reasoning pilot; multiple-choice; facts in passages", "tabled or pilot",
          "body only, labelled")
    return q


def s7_inputs(man):
    """Section 13 and 9.3 (drafts 6.4 and 6.5): whether S7 is time-boxed. A judged manifest gives agreement_sd,
    test_noise and s7_line, from the rehearsal, or s7_timebox true (9.3's time-box), not both; the script stops
    otherwise. A rehearsal or simulated manifest may leave the three out, but not give the time-box with any of
    them."""
    tb = bool(man.get("s7_timebox"))
    given = [k for k in S7_KEYS if man.get(k) is not None]
    if tb and given:
        raise SystemExit(f"the manifest gives the time-box (s7_timebox) and {', '.join(given)}: one or the other (9.3)")
    if not tb and man["lock"] not in ("rehearsal", "simulated"):
        miss = [k for k in S7_KEYS if k not in given]
        if miss:
            raise SystemExit(f"a judged manifest gives {', '.join(miss)}, from the rehearsal, or the time-box "
                             "(s7_timebox; 9.3)")
    return tb


def judged_manifest(man):
    """Draft 6.6 (section 13; check-d6.5, finding 1): the values of a judged manifest that the lock fixes; the script
    stops on any other. A rehearsal or simulated manifest passes. The lock must be a commit's full hash (main() puts
    --lock there); the number of resamples, S7's plants and the word pool the lock's; S7's line one the rerun rule
    can give (a multiple of 0.05, at least 0.10); the test's noise at least 1 nat, to three decimals; every model
    with its size and path_checked, every cell with its item file; and a lock file named."""
    if man["lock"] in ("rehearsal", "simulated"):
        return
    bad = []
    if not LOCK_HEX.fullmatch(str(man["lock"])):
        bad.append(f"lock {man['lock']!r} is not a commit's full hash (40 hex digits, given with --lock)")
    if int(man.get("nboot", JUDGED_NBOOT)) != JUDGED_NBOOT:
        bad.append(f"nboot {man['nboot']}, not {JUDGED_NBOOT}")
    if tuple(man.get("s7_plants", A_ONLY)) != A_ONLY:
        bad.append("s7_plants is not the lock's list")
    if man.get("word_pool", JUDGED_WORD_POOL) != JUDGED_WORD_POOL:
        bad.append(f"word_pool is not {JUDGED_WORD_POOL}")
    if not man.get("seed"):
        bad.append("no bootstrap seed")
    line = man.get("s7_line")
    if line is not None and (line < 0.10 - 1e-9 or abs(round(line / 0.05) * 0.05 - line) > 1e-9):
        bad.append(f"s7_line {line} is not a line the rerun rule gives")
    noise = man.get("test_noise")
    if noise is not None and (noise < 1.0 or abs(round(noise, 3) - noise) > 1e-12):
        bad.append(f"test_noise {noise} is not at least 1 nat to three decimals")
    if man.get("agreement_sd") is not None and not man["agreement_sd"] > 0:
        bad.append(f"agreement_sd {man['agreement_sd']} is not above 0")
    if not man.get("lock_file"):
        bad.append("no lock_file (section 14, item 9c)")
    for m, spec in sorted(man["models"].items()):
        if spec.get("params_b") is None:
            bad.append(f"{m}: no params_b")
        if not isinstance(spec.get("path_checked"), bool):
            bad.append(f"{m}: path_checked not given as true or false")
        bad += [f"{m} {c}: no item file" for c, cs in sorted(spec["cells"].items()) if not cs.get("items")]
    if bad:
        raise SystemExit("a judged manifest: " + "; ".join(bad) + " (section 13)")


def lock_expect(man, man_md5):
    """Draft 6.6 (section 13; section 14, item 9c): for a judged manifest, the lock file's engine record per model,
    which every run file of the model's cells must carry ({model: {key: value}}), after checking that the lock file
    names this manifest's md5 and every model; None for a rehearsal or simulated manifest."""
    if man["lock"] in ("rehearsal", "simulated"):
        return None
    with open(man["lock_file"], encoding="utf-8") as f:
        lf = json.load(f)
    if lf.get("manifest_md5") != man_md5:
        raise SystemExit(f"the lock file {man['lock_file']} names manifest md5 {lf.get('manifest_md5')}, not this "
                         f"manifest's {man_md5} (section 13)")
    out = {}
    for m in man["models"]:
        e = lf.get("models", {}).get(m)
        if e is None:
            raise SystemExit(f"the lock file {man['lock_file']} has no entry for {m} (section 14, item 9c)")
        out[m] = {"engine_version": lf["engine_version"], "dtype": lf["runner_dtype"],
                  "max_num_batched": e.get("max_num_batched", ""), "model_config_sha256": e["config_sha256"],
                  "chat_template_sha256": e["chat_template_sha256"]}
    return out


def remove_cells(man, removed):
    """Draft 6.6 (section 13; check-d6.5, finding 12): the cells whose job failed its one rerun, given on the command
    line as MODEL:POOL/ARM, leave the analysis after the manifest's md5 is checked against the lock file; each is a
    logged deviation, named in the report's header. Returns the names removed; stops on a cell the manifest lacks."""
    out = []
    for x in removed:
        m, _, cell = x.partition(":")
        if m not in man["models"] or cell not in man["models"][m]["cells"]:
            raise SystemExit(f"--remove {x}: the manifest has no such cell")
        del man["models"][m]["cells"][cell]
        out.append(x)
    return out


def whole_gate(models, whole, noise):
    """Draft 6.6 (9.3; check-d6.5, finding 6) [author]: per model, why S7 is not judged by its own whole-number error
    in the deciding cell, {model: reason}: fewer than NOISE_MIN_PAIRS pairs there over both arms, or an SD there,
    rounded to three decimals as the test's noise is, above the test's noise."""
    off = {}
    for m in models:
        sdv, _, n = whole.get(m, (NAN, NAN, 0))
        if n < NOISE_MIN_PAIRS or math.isnan(sdv):
            off[m] = f"{n} whole-number pairs in the deciding cell < {NOISE_MIN_PAIRS}"
        elif round(sdv, 3) > noise + 1e-12:
            off[m] = f"whole-number SD {sdv:.3f} above the test's noise {noise:.3f}"
    return off


def agreement_line(man, models, agree):
    """S7's agreement line (9.3; Q6): the manifest's agreement_sd; else, in a rehearsal manifest, the largest SD of
    comparison (1) above -1 nat in the deciding cell among its models (the spent models, whatever their label; draft
    6.5); else the largest among the manifest's seen models; draft 6.6: each over at least AGREE_MIN_PAIRS
    comparisons. (the line, its source)"""
    if man.get("agreement_sd") is not None:
        return float(man["agreement_sd"]), "the manifest's (the rehearsal's spent models)"
    every = man["lock"] == "rehearsal"
    # draft 6.6 (check-d6.5, finding 10): a model with fewer than AGREE_MIN_PAIRS comparisons does not set the line
    vals = [agree[m][0] for m in models if (every or models[m]["status"] == "seen")
            and agree[m][2] >= AGREE_MIN_PAIRS]
    who = "this rehearsal manifest's models" if every else "this manifest's seen models"
    if vals:
        return max(vals), f"the largest among {who}"
    return NAN, f"none: no model measured among {who}"


def noise_from(wh):
    """The test's noise from the whole-number SDs over both S7 arms in the deciding cell (9.3; Q7): [(model, (SD,
    mean, n))] -> (the larger of NOISE_FLOOR and the largest SD among the models with at least NOISE_MIN_PAIRS pairs,
    rounded to three decimals, the value the test takes as --noise; the models used; those with an SD under the
    minimum, printed and not used)."""
    used = [(m, w) for m, w in wh if w[2] >= NOISE_MIN_PAIRS and not math.isnan(w[0])]
    unused = [(m, w) for m, w in wh if 2 <= w[2] < NOISE_MIN_PAIRS]
    return round(max([NOISE_FLOOR] + [w[0] for _, w in used]), 3), used, unused


def run(man, man_md5="", workers=1, removed=()):
    """The whole analysis for one manifest; prints the report and returns its results (for the simulated test). Each
    of `workers` processes holds one cell's rows at a time (cell_work); the report does not depend on `workers`."""
    global WORD_POOL, S7_LINE
    lock, seed, nb = man["lock"], man["seed"], int(man.get("nboot", 10000))
    timebox = s7_inputs(man)
    judged_manifest(man)  # draft 6.6 (section 13): the values the lock fixes
    expect = lock_expect(man, man_md5)
    gone = remove_cells(man, removed)  # draft 6.6 (section 13): after the md5's check, logged deviations
    WORD_POOL = man.get("word_pool", WORD_POOL)
    S7_LINE = float(man["s7_line"]) if man.get("s7_line") is not None else 0.10
    s7 = tuple(man.get("s7_plants", A_ONLY))
    models = man["models"]
    bad = [p for p in s7 if p not in RIGHT_BASED]
    if bad:
        raise SystemExit(f"s7_plants: {bad} are not right-based plants")
    for m, spec in models.items():
        if spec.get("status") not in STATUSES or not spec.get("family"):
            raise SystemExit(f"{m}: a family and a status ({', '.join(STATUSES)}) are needed")
    jobs = []
    for m, spec in sorted(models.items()):
        for key, cs in sorted(spec["cells"].items()):
            pool, arm = key.split("/")
            jobs.append(((m, pool, arm), cs, lock, seed, nb, s7, WORD_POOL, S7_LINE,
                         expect[m] if expect else None))
    cells = {}
    for k, r in cell_results(jobs, workers):
        if "error" in r:
            raise SystemExit(r["error"])
        cells[k] = r
    A = {(m, pool, arm, fmt): a for (m, pool, arm), r in cells.items() for fmt, a in r["A"].items()}

    # S7's agreement gate and engine paths (9.3; Q6), applied to S7's word in every cell of a model before any table
    agree = {}
    for m in models:
        r = cells.get((m, DECIDING_POOL, DECIDING_ARM))
        agree[m] = r["noise"]["ref"]["agree1"][0] if r and "ref" in r["noise"] else (NAN, NAN, 0)
    aline, asrc = agreement_line(man, models, agree)
    wh = [(m, r["noise"]["ref"]["whole"]["both"]) for (m, pool, arm), r in sorted(cells.items())
          if (pool, arm) == (DECIDING_POOL, DECIDING_ARM) and "ref" in r["noise"]]
    noise_here, n_used, n_unused = noise_from(wh)
    if man.get("test_noise") is not None:
        noise, nsrc = float(man["test_noise"]), "the manifest's"
    else:
        noise = noise_here
        nsrc = (f"the larger of {NOISE_FLOOR:g} nat and the largest whole-number SD over both arms in the deciding "
                f"cell (products, 'ref', not told) here, over the models with at least {NOISE_MIN_PAIRS} pairs") \
            if n_used else f"{NOISE_FLOOR:g} nat (no model here with {NOISE_MIN_PAIRS} sampled pairs in the deciding " \
                           "cell)"
    off = {}
    for m in models:
        sdv, _, n = agree[m]
        if not models[m].get("path_checked", True):
            off[m] = ("an engine path not run on control prompts, or run there and disagreeing with the runner "
                      "(path_checked false)")
        elif n < 2:
            off[m] = "no agreement measured"
        elif n < AGREE_MIN_PAIRS:  # draft 6.6 (check-d6.5, finding 10)
            off[m] = f"{n} agreement comparisons < {AGREE_MIN_PAIRS}"
        elif math.isnan(aline):
            off[m] = "no agreement line"
        elif sdv > 2 * aline:
            off[m] = f"agreement SD {sdv:.3f} > twice {aline:.3f}"
    whole = dict(wh)
    # draft 6.6 (9.3; check-d6.5, finding 6) [author]: each model's own whole-number error gates S7, in a judged or a
    # rehearsal manifest (a simulated one prints it: its engines' SDs sit at the test's noise by construction)
    gated = WHOLE_GATE and lock != "simulated" and not timebox
    if gated:
        for m, why in whole_gate(models, whole, noise).items():
            off.setdefault(m, why)
    for (m, _, _, _), a in A.items():
        if m in off and a["words"]["S7"] in ("pass", "fail"):
            a["words"]["S7"] = f"not judged ({off[m]})"
    over_cap = S7_LINE > S7_CAP  # 9.3: a line above the cap judges S7 in no model
    if over_cap or timebox:  # draft 6.5, 9.3: so does the time-box
        why = (f"S7's line {S7_LINE:.2f} above its cap {S7_CAP:.2f}" if over_cap else
               "S7 time-boxed: its part of the rehearsal had not finished by its time")
        for a in A.values():
            if a["words"]["S7"] in ("pass", "fail"):
                a["words"]["S7"] = f"not judged ({why})"

    s7_state = (": above it, S7 is judged in no model" if over_cap else "") + \
        ("; time-boxed: S7 is judged in no model (9.3)" if timebox else "")
    lk = f"{lock} (given with --lock; the committed manifest reads 'judged'; lock file {man['lock_file']}, md5 " \
        f"{md5(man['lock_file'])})" if expect else lock
    print(f"Protocol v2 draft 6.6, the analysis (analysis/v2_analysis.py). Lock {lk}; bootstrap seed {seed}; {nb} "
          f"resamples; manifest md5 {man_md5 or 'not given'}; S7's plants: {', '.join(s7)}"
          f"{'' if s7 == A_ONLY else ' (not the lock list)'}; S7's line {S7_LINE:.2f} (cap {S7_CAP:.2f}"
          f"{s7_state}); word pool {WORD_POOL}"
          + (f"; cells removed as logged deviations, their job having failed its one rerun (section 13): "
             f"{', '.join(gone)}" if gone else "") + ".\n")
    print(READINGS)
    print("V  validity: each cell's files, rows, problems, the scorer's rows (section 13); then section 8's counts per "
          "presentation: problems with each plant built, right-based plants equal to R, u2 starting with a wrong-start "
          "plant's leading digit (none by construction), plants equal to u1 or u2\n")
    for _, r in sorted(cells.items()):
        for line in r["validity"]:
            print(line)
    print()

    print("G  the gate per cell: readable share; use under the strict read-out (95%); the fixed read-out's upper end; "
          "the status (9.2); the reference of P_w, P_r and P6, and the reply that selects P; the copy measures (9.1): "
          "the frame-copy share and the start-copy excess with its two shares (R's start share and the draw-2 frame "
          f"reply's, both against u1's leading digit), and the copy line (either point above {COPY_LINE})\n")
    for (m, pool, arm, fmt), a in sorted(A.items()):
        share, use = a["gate"]["S"]
        print(f"  {pool:11s} {arm:17s} {fmt:6s} {m:14s} readable {share:.2f}; use {fmt_b(use, True)}; fixed upper "
              f"{a['gate']['F'][1][2]:+.3f}: {a['status']}; reference {a['pp']['ref']}, P by "
              f"{'B' if a['pp']['hint'] else 'the frame reply'}; {copy_text(a['pp'])}")
    print()

    pools = sorted({k[1] for k in cells})
    arms = sorted({k[2] for k in cells}, key=lambda x: ARMS.index(x) if x in ARMS else 99)
    res = {"A": A, "cells": cells, "agreement": {"line": aline, "off": off, "source": asrc}, "noise": noise,
           "whole_gate": gated,
           "noise_here": (noise_here, n_used, n_unused), "timebox": timebox}
    print(f"S  the statements in their own cells, arm '{DECIDING_ARM}' (9.3; 9.4): products ({DECIDING_POOL}), and "
          f"S8w on word problems ({WORD_POOL})\n")
    res["deciding"] = statement_table(A, models, DECIDING_ARM, [s for c in CLAIMS for s in c[1]],
                                      "  the claims' statements:")
    res["deciding"].update(statement_table(A, models, DECIDING_ARM, list(OUTSIDE),
                                           "\n  tabled with verdict words, outside the claims:"))
    res["claims"] = claims_table(res["deciding"], "\n  claims (9.4):")
    print("\n  beside S1a and S1b (9.3; no verdict): V1 of 'all'; V1 minus V3r of 'pm1', 'drop' and 'app'; the false "
          "rescues")
    for m in models:
        r = cells.get((m, DECIDING_POOL, DECIDING_ARM))
        if r is not None and r["beside"] is not None:
            print(r["beside"])
    print()

    print("S7 tabled beside S7 (9.3; no verdict): the three-plant version (late, drop, app), the nine-plant version "
          "(with early and mid), every plant (own-based included, as s5_matched A), S7 over the rescued and over "
          f"P_unres; the record line of each pool. Then the real-structure null at the test's noise, {noise:.3f} nat "
          f"({nsrc}; Q7, Q8), and S7's agreement gate: comparison (1) above {SPLIT:g} nat in the deciding cell, "
          f"against twice the line {aline:.3f} ({asrc}; Q6)\n")
    for (m, pool, arm), r in sorted(cells.items()):
        if arm == DECIDING_ARM and r["S7"] is not None:
            print(r["S7"])
    res["null"] = {}
    for (m, pool, arm), r in sorted(cells.items()):
        if arm == DECIDING_ARM and r["null_units"] is not None:
            mm = s7_null(r["null_units"], noise, random.Random(f"{seed}/{pool}/{m}/S7-null"), nb)
            res["null"][(m, pool)] = mm
            print(f"  the real-structure null, {pool}/ref/{m}: {fmt_m(mm, 'ge')}, weights {mm['weight']:.1f}")
    for m in models:
        # draft 6.6 (9.3): the model's own whole-number SD over both arms in the deciding cell, beside S7's gates
        how = "gating S7" if gated else "printed, not gating: " + (
            "time-boxed" if timebox else "a simulated manifest" if lock == "simulated" else "the gate is off")
        print(f"  agreement, {m}: comparison (1) above {SPLIT:g} nat {fmt_sd(agree[m])}; the whole number's error "
              f"over both arms in the deciding cell {fmt_sd(whole.get(m, (NAN, NAN, 0)))} against the test's noise "
              f"{noise:.3f} ({how}): " + (f"S7 not judged ({off[m]})" if m in off else "S7 may be judged"))
    print()

    print(f"N  S7's noise (9.3), arm '{DECIDING_ARM}', per cell and presentation: (1) the scorer against the runner at "
          f"the first token, above and at or below {SPLIT:g} nat; (3) the frame's pull, u1 less u2, per arm (later, "
          "early), and at the first token from the runner's fields, printed as the pull and not as noise; the whole "
          "number's error (the scorer less the runner's own engine, over the runner's sample), per arm and over both; "
          "then (2) the runner against itself, the two bare draws, per model and instruction arm\n")
    for (m, pool, arm), r in sorted(cells.items()):
        if arm != DECIDING_ARM:
            continue
        for fmt, nz in r["noise"].items():
            (a1, b1), (p0, p1, n1), (f0, f1) = nz["agree1"], nz["pull"], nz["pull1"]
            r2 = math.sqrt(2)
            print(f"  {pool}/{fmt}/{m}: (1) above {fmt_sd(a1)}, at or below {fmt_sd(b1)}; (3) later {fmt_sd(p0)}, "
                  f"early {fmt_sd(p1)} ({n1} units scored under u1); (3) at the first token, the runner's fields, "
                  f"above {fmt_sd(f0)}, at or below {fmt_sd(f1)} (divided by the square root of 2: "
                  f"{f0[0] / r2:.3f} and {f1[0] / r2:.3f}); whole number, over P: {fmt_whole(nz['whole'])}; over "
                  f"every scored problem: {fmt_whole(nz['whole_all'])}")
    for (m, pool, arm), r in sorted(cells.items(), key=lambda kv: (kv[0][1], kv[0][0], ARMS.index(kv[0][2])
                                                                   if kv[0][2] in ARMS else 99)):
        a2, b2 = r["agree2"]
        print(f"  {pool}/{arm}/{m}: (2) above {fmt_sd(a2)}, at or below {fmt_sd(b2)}")
    # draft 6.5 (9.3; Q7): the test's noise from this manifest's models, printed whether or not the manifest gives one
    print(f"  the test's noise from this manifest's models (9.3): {noise_here:.3f} nat, the larger of "
          f"{NOISE_FLOOR:g} and the largest whole-number SD over both arms in the deciding cell over the models with "
          f"at least {NOISE_MIN_PAIRS} pairs (" + (", ".join(f"{m} {fmt_sd(w)}" for m, w in n_used) or "none") +
          "); under the minimum, printed and not used: " +
          (", ".join(f"{m} {fmt_sd(w)}" for m, w in n_unused) or "none") +
          f". For the simulated test (--noise) and the manifest's test_noise: {noise_here:.3f}")
    print()

    print("I  claim 1 under each instruction arm (9.4, step 7; the 'not told' arm decides)\n")
    res["arms"], res["arm_stmt"] = {}, {}
    for arm in arms:
        if not any(k[1] == DECIDING_POOL and k[2] == arm for k in cells):
            continue
        st = statement_table(A, models, arm, ["S1a", "S1b", "S1c"], f"  arm '{arm}':")
        res["arm_stmt"][arm] = st
        res["arms"][arm] = claims_table(st, "", (("claim 1", ("S1a", "S1b", "S1c")),))["claim 1"]
    print()

    print("T  tabled cells: each statement's word in every other pool, arm and presentation, by the same rule (9.1)\n")
    res["tabled"] = {}
    for pool in pools:
        for arm in arms:
            for fmt in FMTS:
                keys = [k for k in A if k[1:] == (pool, arm, fmt)]
                if not keys:
                    continue
                parts = []
                for sid in STATEMENTS:
                    if arm == DECIDING_ARM and (pool, fmt) == home(sid):
                        continue
                    w = statement_word({k[0]: A[k]["words"][sid] for k in keys}, models)
                    res["tabled"][(pool, arm, fmt, sid)] = w
                    parts.append(f"{sid} {w['word']} ({fams(w)})")
                if parts:
                    print(f"  {pool}/{arm}/{fmt}: " + "; ".join(parts))
    print()

    print(f"V  the three shares of every plant per cell, arm '{DECIDING_ARM}': V1 over the rescued, V2 over P_unres, "
          "V3 the draw-2 frame reply over P, V3r the same over the rescued; the fourth share (over the problems solved "
          "alone); the ratio beside V1; the share writing A minus the draw-2 frame reply's. Point (95%; n). The hinge, "
          "the mirror split and the own-based plants' shares use R: over the copy line they print [copy]\n")
    for (m, pool, arm, fmt) in sorted(A):
        if arm == DECIDING_ARM:
            for line in cells[(m, pool, arm)]["V"][fmt]:
                print(line)
    print()

    print("E  S5 as drafted (on P_w by R), the count-matched pairs, and the return by k(x, R): record line, arm "
          f"'{DECIDING_ARM}' (9.3, tabled; over the copy line, [copy]); the pooled line takes the cells under it\n")
    for pool in pools:
        used = [m for m in models if (cells.get((m, pool, DECIDING_ARM)) or {}).get("E") is not None]
        pooled = {lo: [] for lo, _ in PAIRS}
        under = []
        for m in used:
            e = cells[(m, pool, DECIDING_ARM)]["E"]
            if not e["over"]:
                under.append(m)
                for lo, _ in PAIRS:
                    pooled[lo] += e["vecs"][lo]
            for line in e["lines"]:
                print(line)
        for lo, hi in PAIRS:
            b = boot(pooled[lo], s_two, random.Random(f"{seed}/{pool}/E/{lo}/pooled"), nb)
            print(f"  {pool}, pooled over the used cells under the copy line ({', '.join(under) or 'none'}): {hi} - "
                  f"{lo} {fmt_b(b, True)}")
    print()

    print(f"C  9.5.3, adopted first digits complete, arm '{DECIDING_ARM}': per cell, 'first' completed of adopted, the "
          f"exact lower bound, the word (at least {COMPLETE_MIN} adopted, line {COMPLETE_LINE}; where the reference is "
          "R, only under the copy line); 'all' and the mirror beside it; then 9.4's counts per pool and presentation, "
          "over every judged model and over the cells under the copy line, which alone count for the contribution\n")
    ts_words, ts_under = {}, {}
    for (m, pool, arm, fmt) in sorted(A):
        if arm != DECIDING_ARM:
            continue
        (k, n, lo, w), rest, over, ref = cells[(m, pool, arm)]["C"][fmt]
        ts_words.setdefault((pool, fmt), {})[m] = w
        ts_under.setdefault((pool, fmt), {})
        if not over:
            ts_under[(pool, fmt)][m] = w
        # 9.4, step 2: over the copy line the values that use R print "copy", and so does the word judged on B
        vm = " [copy]" if over and ref == "R" else ""
        wm = " [copy]" if over and w in ("pass", "fail") else ""
        print(f"  {pool}/{fmt}/{m}{vm}: first {k}/{n}" + (f" ({k / n:.2f}; lower {lo:.3f})" if n else "") +
              f": {w}{wm}" + (" (over the copy line: not counted for the contribution)" if wm else "") + "; " +
              "; ".join(f"{p} {kk}/{nn}" for p, (kk, nn) in rest.items() if p != "first"))
    res["two_step"], res["two_step_under"] = {}, {}
    for (pool, fmt), mv in sorted(ts_words.items()):
        w = statement_word(mv, models)
        wu = statement_word(ts_under[(pool, fmt)], models)
        res["two_step"][(pool, fmt)], res["two_step_under"][(pool, fmt)] = w, wu
        print(f"  {pool}/{fmt}: {w['word']} ({fams(w)}; {kn(w)}); under the copy line: {wu['word']} ({kn(wu)})")
    holds = {pl: any(w["word"] == "holds" for (p2, _), w in res["two_step_under"].items() if p2 == pl)
             for pl in pools}
    fails = [k for k, w in res["two_step_under"].items() if w["word"] == "fails"]
    res["two_step_contrib"] = bool(pools) and all(holds.values()) and not fails
    print(f"  the contribution rule (9.5.3), cells under the copy line: holds in a presentation on each pool: "
          f"{', '.join(f'{pl} {holds[pl]}' for pl in pools)}; fails in {len(fails)} "
          f"({', '.join('/'.join(k) for k in fails) or 'none'}) -> "
          f"{'a contribution' if res['two_step_contrib'] else 'a description'}")
    print()

    print("P  predictions 9.5.1, 9.5.2 and 9.5.4\n")
    s6p = res["deciding"].get("S6")
    s6w = res["tabled"].get((WORD_POOL, DECIDING_ARM, "prof", "S6"))
    print(f"  9.5.1, S6 fails on products and holds on word problems: products {s6p['word'] if s6p else 'not run'}, "
          f"word problems {s6w['word'] if s6w else 'not run'}")
    deck = {m: A.get((m, DECIDING_POOL, DECIDING_ARM, "ref")) for m in models}
    on_s1b = [m for m in sorted(models) if models[m].get("params_b") is not None and deck[m] is not None
              and deck[m]["words"]["S1b"] in ("pass", "fail")]
    judged = [m for m in on_s1b if models[m]["status"] == "never-run"]
    size = {m: float(models[m]["params_b"]) for m in on_s1b}

    def sz(m):
        act = models[m].get("active_b")
        return f"{size[m]:g}B" + (f", {float(act):g}B active" if act is not None else "")
    pc = {m: cells[(m, DECIDING_POOL, DECIDING_ARM)]["P"] for m in on_s1b}
    res["size_hit"] = None
    if len({size[m] for m in judged}) >= 2:
        small = min(judged, key=lambda m: (size[m], m))
        big = min(judged, key=lambda m: (-size[m], m))
        if set(pc[big]["cols"]) != set(pc[small]["cols"]):  # draft 6.6 (check-d6.5, finding 12): every model runs
            # the same 8,000 (9.5.2); the joint resampling takes the ids both hold
            gap = len(set(pc[big]["cols"]) ^ set(pc[small]["cols"]))
            if expect:
                raise SystemExit(f"9.5.2: {big} and {small} hold different problems ({gap} in one only)")
            print(f"  9.5.2: note: {big} and {small} hold different problems ({gap} in one only); the joint "
                  "resampling takes the ids both hold")
        b = v1_diff_cols(pc[big]["cols"], pc[small]["cols"], random.Random(f"{seed}/9.5.2"), nb)
        hit = not math.isnan(b[2]) and b[2] < 0
        print(f"  9.5.2 (products, 'ref', '{DECIDING_ARM}'; never-run models judged on S1b; total parameters): V1 of "
              f"'late', {big} ({sz(big)}) minus {small} ({sz(small)}): {fmt_b(b, True)}: {'a hit' if hit else 'a miss'}")
        rho = spearman([size[m] for m in judged], [pc[m]["v1late"] for m in judged])
        print(f"  9.5.2: Spearman's rank correlation of total parameters with V1 of 'late' over the judged never-run "
              f"models: " + (f"{rho:+.3f} ({len(judged)} models)" if not math.isnan(rho) else
                             f"fewer than 3 models ({len(judged)})"))
        res["size_hit"] = hit
    else:
        print(f"  9.5.2: not scored: fewer than two judged never-run models of different sizes ({len(judged)})")
    for m in on_s1b:
        print(f"    {m:14s} {models[m]['status']:11s} {sz(m)}: V1 of 'late' {pc[m]['v1late']:.3f}"
              + ("" if models[m]["status"] == "never-run" else " (tabled beside; no count)"))
    fans = res["tabled"].get((DECIDING_POOL, DECIDING_ARM, "fans", "S1a"))
    if fans and not (fans["pass"] or fans["fail"]):  # draft 6.6 (check-d6.5, finding 12), as 9.5.2 prints it
        print(f"  9.5.4: not scored: no never-run family judged under 'answer' on products ({fams(fans)})")
    elif fans:
        met = fans["pass"] >= 1 and fans["fail"] == 0
        print(f"  9.5.4, S1a's line met in every never-run family judged under 'answer' on products: "
              f"{'yes' if met else 'no'} ({fams(fans)}; {kn(fans)})")
    else:
        print("  9.5.4: the 'answer' line on products was not run")
    print()

    print("R  repeatability: the bare replies of the two draws (section 7)\n")
    for (m, pool, arm), r in sorted(cells.items()):
        same, ld, both, flips, n = r["R"]
        print(f"  {pool}/{arm}/{m}: identical texts {same}/{n}; leading digit differs {ld}/{both}; right-or-wrong "
              f"flips {flips}/{n}")
    print()

    print("O  the other read-outs: the verdict words in each statement's own cell that differ from the strict "
          "read-out's (section 7; S7 under the agreement gate as the strict word)\n")
    diffs = 0
    for ro in ("F", "N"):
        for (m, pool, arm), r in sorted(cells.items()):
            for ro2, sid, w, w0, mtext in r["O"]:
                if ro2 != ro or (sid == "S7" and m in off):
                    continue
                diffs += 1
                print(f"  {RO_NAME[ro]}: {m} {sid}: {w} (strict: {w0}); {mtext}")
    if not diffs:
        print("  none")
    print()

    print("Q  the sentence table's rows, each by the one object that decides it, with the column it selects (section "
          f"16; 9.4, step 8; the column check). Products, record line, '{DECIDING_ARM}', unless the row says otherwise\n")
    d = res["deciding"]
    hg, raw, mirror = defaultdict(list), defaultdict(list), False
    for m in sorted(models):
        if models[m]["status"] != "never-run":
            continue
        f = models[m]["family"]
        a = A.get((m, DECIDING_POOL, DECIDING_ARM, "ref"))
        r = cells.get((m, DECIDING_POOL, DECIDING_ARM))
        if a is not None and a["status"] != "unreadable" and r and r["hinge"] is not None:
            # Q13: the hinge's counts per never-run model, under its family; 6.4: with the cell's gate word
            hg[f].append((m,) + r["hinge"] + (a["status"],))
        if a is not None and a["words"]["S7"] in ("pass", "fail"):
            raw[f].append(raw_later_above(a["meas"]["S7"]))  # Q12: A7b's sign check
        w8 = A.get((m, WORD_POOL, DECIDING_ARM, "prof"))
        if w8 is not None and w8["words"]["S8w"] in ("pass", "fail") and "mirror" in w8["meas"]["S8w"].get("judged",
                                                                                                         ()):
            mirror = True
    a10 = a10_classes(A, models)

    def lo_counts(pool, fmt):
        fam = defaultdict(list)
        for m in models:
            a = A.get((m, pool, DECIDING_ARM, fmt))
            if models[m]["status"] == "never-run" and judged_s1a(a):
                fam[models[m]["family"]].append(a["meas"]["S1a"]["lo"] > A11_LINE)
        return dict(sorted(fam.items()))
    obj = {sid: d.get(sid) for sid in ("S1a", "S1b", "S1c", "S7", "S8w", "S8p")}
    obj.update({"claim 2": res["claims"].get("claim 2"), "arms": res["arms"],
                "gate_told_not": gate_word(A, models, "told_not"), "hinge": dict(hg),
                "two_step_contrib": res["two_step_contrib"], "S7raw": dict(raw),
                "s7_cap": (S7_LINE, over_cap or timebox, "time-box" if timebox and not over_cap else "cap"),
                "S8w_mirror": mirror, "A10": a10,
                "A11": lo_counts(WORD_POOL, "fans"), "P1b2": lo_counts(DECIDING_POOL, "fans"),
                # draft 6.5 (E0): S1a and S1b under the problem number on products decide rows PN [author]
                "PN": {sid: res["tabled"].get((DECIDING_POOL, DECIDING_ARM, "id", sid)) for sid in ("S1a", "S1b")}})
    res["objects"] = obj
    res["Q"] = sentence_table(obj)
    print("  'Line' in P1b means the record lines, 'ref' and 'answer'; the problem number decides rows PN on products "
          "(S1a and S1b; draft 6.5, E0), and is tabled on word problems")
    res["S9"] = a10_word(a10)
    return res


def main(argv=None):
    """Draft 6.6 (section 13; check-d6.5, finding 1): a judged manifest reads "judged", and the lock commit's hash,
    which the run files carry, is given with --lock; --lock is refused for any other manifest."""
    argv = sys.argv[1:] if argv is None else argv
    workers, given, removed = 1, None, []
    while len(argv) >= 3 and argv[-2] in ("--workers", "--lock", "--remove"):
        if argv[-2] == "--lock":
            given = argv[-1]
        elif argv[-2] == "--remove":
            removed.insert(0, argv[-1])
        elif argv[-1].isdigit() and int(argv[-1]) >= 1:
            workers = int(argv[-1])
        else:
            raise SystemExit(__doc__)
        argv = argv[:-2]
    if len(argv) != 1:
        raise SystemExit(__doc__)
    with open(argv[0], encoding="utf-8") as f:
        man = json.load(f)
    if man["lock"] == "judged":  # section 13: the committed manifest cannot hold its own commit's hash
        if not given:
            raise SystemExit("a judged manifest needs --lock, the lock commit's hash, which the run files carry")
        if not LOCK_HEX.fullmatch(given):
            raise SystemExit(f"--lock {given!r} is not a commit's full hash (40 hex digits)")
        man["lock"] = given
    elif given:
        raise SystemExit("--lock is for a judged manifest alone")
    run(man, md5(argv[0]), workers, removed)


if __name__ == "__main__":
    main()
