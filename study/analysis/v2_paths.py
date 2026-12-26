"""Protocol v2 draft 6.6: item 9b's comparison on control prompts (section 14, item 9b; 9.3, the engine paths; the
check of draft 6.5, reviews/round8/check-d6.5.md, finding 9). Hashed with the lock; its output is committed, and
each admitted model's path_checked in the judged manifest is the word it prints.

    python3 -I -B analysis/v2_paths.py SCREEN.json [--agreement-sd X] > analysis/v2_paths.txt

SCREEN.json is the screen reader's file (analysis/v2_screen.py), with, for each admitted model, the float32 scorer's
files on its screen draw-1 files ("margins": pilot_margin --v2 on the screen files: the calibration split's control
prompts, no plant; the scorer scores the right answer and the frame reply's own number under the draw-1 frame prompt,
on the problems whose frame reply is a number alone; "margins2", the same under the draw-2 frame with --v2-frame2, is
read and checked, and enters no number here). A model without "margins" is printed as a path not run.

A model whose screen files give fewer than AGREE_MIN_PAIRS comparisons runs the same two steps on the 600 spent products
(lock/v2-paths-lock.json: no plant; no judged product is one of them), and those files alone decide its word: its entry
then names them, with "problems": 600.

--agreement-sd X is S7's agreement line: the largest SD of comparison (1) above -1 nat in the deciding cell among the
rehearsal's spent models, to three decimals as the rehearsal's report prints it (the judged manifest's
agreement_sd; 9.3). Without it the SDs print and no path is judged.

Per model it prints comparison (1) (9.3; v2_analysis.agree_scorer): at the first generated token, each distinct first
token of a scored number written right after the opening, the scorer's log-probability under the draw-1 frame prompt
less the runner's stored top-20 value for the same token, split at the runner's -1 nat; its SD, mean and count above
and at or below. The word, by 9.3 and item 9b:
  - agrees: the SD above -1 nat is at most twice the line, over at least AGREE_MIN_PAIRS comparisons
    (path_checked true);
  - disagrees: the SD is more than twice the line (path_checked false, unless the path is fixed before the lock
    and this comparison is run again on the fixed path, since no plant has been scored);
  - not checked: fewer than AGREE_MIN_PAIRS comparisons above -1 nat [author: the agreement gate's minimum, 100,
    taken here too], or no scorer files (path_checked false).
The scorer's files are tied to the model's screen files by their configuration rows (v2_analysis.check_side_files),
and every file's closing row is checked (section 13).
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402
import v2_screen as SC  # noqa: E402


def path_word(sd_above, n_above, line):
    """(word, path_checked) for one model's comparison (1) above -1 nat against the agreement line (None: no line)."""
    if n_above < A.AGREE_MIN_PAIRS:
        return f"not checked ({n_above} comparisons above {A.SPLIT:g} nat < {A.AGREE_MIN_PAIRS})", False
    if line is None:
        return "not judged (no agreement line given)", None
    if math.isnan(sd_above) or sd_above > 2 * line:
        return f"disagrees (SD {sd_above:.3f} > twice {line:.3f})", False
    return f"agrees (SD {sd_above:.3f} <= twice {line:.3f})", True


def run(screen, line=None):
    models = screen["models"]
    print("Protocol v2 draft 6.6, item 9b's comparison on control prompts (analysis/v2_paths.py; section 14, item "
          f"9b; 9.3): comparison (1), the scorer against the runner at the first token, above and at or below "
          f"{A.SPLIT:g} nat, on each model's screen files (products, the calibration split, 'ref', no plant); the "
          "agreement line " + (f"{line:.3f} (given), so a path disagrees above {2 * line:.3f}" if line is not None
                               else "not given: no path is judged") +
          f"; at least {A.AGREE_MIN_PAIRS} comparisons above {A.SPLIT:g} nat [author].\n")
    out = {}
    for m in sorted(models):
        spec = models[m]
        if not spec.get("margins"):
            out[m] = ("not checked (no scorer files: the path has not run)", False, None)
            print(f"  {m:24s}: no scorer files: not checked (the path has not run); path_checked false")
            continue
        cell = A.load_cell({k: spec[k] for k in ("d1", "d2", "margins", "margins2") if spec.get(k)}, None,
                           f"9b/{m}", None, True, (), screen=True)
        want = spec.get("problems", SC.SCREEN_N)
        if len(cell["ids"]) != want:
            raise SystemExit(f"{m}: {len(cell['ids'])} problems, not {want}")
        hi, lo = A.agree_scorer(A.records(cell, "ref"))
        word, checked = path_word(hi[0], hi[2], line)
        out[m] = (word, checked, (hi, lo))
        print(f"  {m:24s}: (1) above {A.fmt_sd(hi)}, at or below {A.fmt_sd(lo)}; scored numbers {cell['scored']}; "
              f"{cell['side']}; {cell['closing']}")
        print(f"      {word}; path_checked " + ("not set" if checked is None else str(checked).lower()))
    print("\n  for the judged manifest (path_checked, 9.3): " +
          json.dumps({m: v[1] for m, v in out.items() if v[1] is not None}, sort_keys=True))
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    line = None
    if len(argv) == 3 and argv[1] == "--agreement-sd":
        try:
            line = float(argv[2])
        except ValueError:
            raise SystemExit(__doc__)
        if not math.isfinite(line) or line <= 0:
            raise SystemExit("--agreement-sd must be above 0")
        argv = argv[:1]
    if len(argv) != 1:
        raise SystemExit(__doc__)
    with open(argv[0], encoding="utf-8") as f:
        screen = json.load(f)
    return run(screen, line)


if __name__ == "__main__":
    main()
