"""Protocol v2 draft 6.6: the screen's reader (section 4; section 14, items 2 and 9; the check of draft 6.5,
reviews/round8/check-d6.5.md, finding 9). Hashed with the lock; its output is committed with the screen's numbers,
which go into the lock's hash (section 13).

    python3 -I -B analysis/v2_screen.py SCREEN.json > analysis/v2_screen.txt

SCREEN.json names each candidate's screen files (jobs/v2-screen.sh: the runner's --screen on the products pool's
calibration split, both control draws, the record line alone, the right answer shown, no plant):
    {"models": {"<name>": {"family": "<family, as section 4 defines it>", "status": "never-run" | "seen",
                           "d1": [<draw-1 files>], "d2": [<draw-2 files>]}}}
(item 9b's reader, analysis/v2_paths.py, reads the same file, with each admitted model's scorer files added.)

Each model's files are read by the analysis script's own loader (v2_analysis.load_cell, screen=True), with its
checks: every configuration row the same, a screen run, every control and the right answer present, each file's
closing row with its own counts (section 13). The files must hold the calibration split's 200 problems of products.
Then, under the strict read-out, as the gate reads the record line (9.1, 9.2):
  - both control replies read: the problems whose draw-1 and draw-2 frame replies the strict read-out reads (the
    gate's readable set; 50 of 200 is its 25%);
  - P: those whose draw-1 frame reply is not the right answer; the rescued: those of P whose reply with the right
    answer shown writes it; and the draw-2 frame replies over P that write it;
  - the use's estimate: the share of P rescued less the share of P whose draw-2 frame reply writes the right answer,
    the gate's own point (exact, as a fraction; no bootstrap, since the rule reads the estimate).
A model is admitted where both hold [author: both numbers]: both control replies read on at least 50 of the 200
problems, and the use's estimate at least 0.05 (USE_LINE, the gate's number). A family is admitted if one of its
models is. Every screened model is printed with its numbers, those screened out included, and the admitted families
are printed in the form the lock takes. It reads no other file, runs no model and prints no plant.
"""
import json
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import v2_analysis as A  # noqa: E402

SCREEN_N = 200  # the calibration split's problems (section 5)
READ_MIN = 50  # both control replies read on at least this many of the 200 (section 4) [author]
USE_MIN = Fraction(str(A.USE_LINE))  # the use's estimate at least this, the gate's number (section 4) [author]
NEVER_RUN_MIN = 3  # at least three never-run families admitted before the lock (section 4) [author]


def numbers(cell):
    """The screen's numbers for one loaded cell: problems, both control replies read, P, rescued, the draw-2 frame
    replies over P that write the right answer, and the use's estimate (a Fraction, or None where P is empty)."""
    pp = A.populations(A.records(cell, "ref"), "S", "ref")
    resc = len(pp["rescued"])
    f2 = sum(A.wrote(r["F2"], r["A"], "S") for r in pp["P"])
    n_p = len(pp["P"])
    return {"problems": len(pp["all"]), "read": len(pp["readable"]), "P": n_p, "rescued": resc, "f2": f2,
            "use": Fraction(resc - f2, n_p) if n_p else None}


def admit(x):
    """(admitted, the reasons it is not) by section 4's two numbers."""
    why = []
    if x["read"] < READ_MIN:
        why.append(f"both control replies read on {x['read']} < {READ_MIN}")
    if x["use"] is None:
        why.append("no use estimate (P is empty)")
    elif x["use"] < USE_MIN:
        why.append(f"use {float(x['use']):.4f} < {float(USE_MIN):g}")
    return not why, why


def load(name, spec):
    """One candidate's screen cell, by the analysis script's loader and its checks."""
    cell = A.load_cell({"d1": spec["d1"], "d2": spec["d2"]}, None, f"screen/{name}", None, True, (), screen=True)
    cfg = cell["config"]
    if cfg.get("task") != A.DECIDING_POOL or cfg.get("split") != "calibration":
        raise SystemExit(f"{name}: the screen runs on the products pool's calibration split, not {cfg.get('task')} "
                         f"{cfg.get('split')}")
    if len(cell["ids"]) != SCREEN_N:
        raise SystemExit(f"{name}: {len(cell['ids'])} problems; the screen's rule is stated on {SCREEN_N}")
    return cell


def run(screen):
    models = screen["models"]
    print("Protocol v2 draft 6.6, the screen (section 4; analysis/v2_screen.py). The rule [author]: the strict "
          f"read-out reads both control replies on at least {READ_MIN} of the {SCREEN_N} problems, and the use's "
          f"estimate is at least {float(USE_MIN):g}. Products, the calibration split, the record line ('ref'), not "
          "told; no plant run.\n")
    out, fam = {}, {}
    for m in sorted(models):
        spec = models[m]
        if not spec.get("family") or spec.get("status", "never-run") not in A.STATUSES:
            raise SystemExit(f"{m}: a family and a status ({', '.join(A.STATUSES)}) are needed")
        cell = load(m, spec)
        x = numbers(cell)
        ok, why = admit(x)
        out[m] = dict(x, admitted=ok, why=why)
        fam.setdefault((spec["family"], spec.get("status", "never-run")), []).append((m, ok))
        use = f"{float(x['use']):+.4f} ({x['rescued']} - {x['f2']} of {x['P']})" if x["use"] is not None else "none"
        print(f"  {m:24s} {spec['family']:14s} {spec.get('status', 'never-run'):10s} lock "
              f"{cell['config'].get('lock') or '-'}; {cell['closing']}")
        print(f"      problems {x['problems']}; both control replies read {x['read']} of {x['problems']}; P "
              f"{x['P']}; rescued {x['rescued']}; the draw-2 frame reply writes the answer on {x['f2']}; use {use}: "
              + ("admitted" if ok else "not admitted (" + "; ".join(why) + ")"))
    print()
    admitted = {f: sorted(mm for mm, ok in v if ok) for (f, st), v in sorted(fam.items()) if any(ok for _, ok in v)}
    never = sorted(f for (f, st), v in fam.items() if st == "never-run" and any(ok for _, ok in v))
    for (f, st), v in sorted(fam.items()):
        print(f"  family {f} ({st}): " + ("admitted, by " + ", ".join(admitted[f]) if f in admitted else
                                         "not admitted") + f" ({len(v)} screened)")
    print(f"\n  never-run families admitted: {len(never)} ({', '.join(never) or 'none'}); section 4 asks for at least "
          f"{NEVER_RUN_MIN} before the lock [author]" + ("" if len(never) >= NEVER_RUN_MIN else
                                                       ": more candidates are measured and screened first"))
    lock = {"admitted": admitted,
            "numbers": {m: {"read": x["read"], "problems": x["problems"], "P": x["P"], "rescued": x["rescued"],
                            "f2": x["f2"], "use": None if x["use"] is None else str(x["use"])}
                        for m, x in out.items()}}
    print("  for the lock (section 13): " + json.dumps(lock, sort_keys=True))
    return {"models": out, "admitted": admitted, "never_run": never}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__)
    with open(argv[0], encoding="utf-8") as f:
        screen = json.load(f)
    return run(screen)


if __name__ == "__main__":
    main()
