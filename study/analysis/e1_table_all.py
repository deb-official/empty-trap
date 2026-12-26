"""tab:penalty's cells for every arm: v1.1's P0, PF, PL, PLz (Tier 1 and 2, data/e1tier{1,2}, recomputed as a check against
analysis/e1_table.txt), addendum v1.2's PFz (Tier 1, data/e1v12) and protocol v6's PFm, PFzm (part R) and PU, PUz (part U)
(data/lambda-v6/full/v6runs). Exploratory: no verdict is made here; the locked readers' verdicts are in e1v12_read.txt and
v6_read_{R,U}.txt.

Columns as analysis/e1_table.py, all with v1.1's locked reader (e1_read.py, md5 ca43e01d...): at update 60, use on products
(use('mul', 60)); the repair (shown('mul', 60, 'digit_1')); over the leak-solved, the return of the first-digit (digit_1),
all-digit (all) and late-digit (late) plants; no-rule use (use('hash', 60)). Added, not in the .tex: the matched plant's return
(matched). Cell = median [min, max] over runs, NaNs dropped, n printed. No 30-rescued gate (e1_table.py has none); the fewest
rescued products of any run is printed per arm.

Which runs count: v1.1's arms as e1_table.py (a done file, arm from the config); PFz by e1v12_read.load (finished and config
equal to its line in e1v12.tsv); v6's arms by v6_read.load (finished, config equal to the arm, its line, the code id and the
model's revision, an audit at 60). The readers are imported unchanged and checked by md5. Run from local/icml2027:

    python3 -I -B analysis/e1_table_all.py ~/research/code/empty-trap-rlp ~/research/code/empty-trap-v4 > analysis/e1_table_all.txt

the first: the e1 lock worktree at fbeecc9 (e1/e1_read.py = a039735's, e1/e1v12_read.py and e1/e1v12.tsv = the v1.2 lock's);
the second: the code at explore/v6 090286d (v6_read's CODE). Both results.py must have the pinned md5."""
import hashlib
import importlib.util
import math
import re
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD5 = {"e1/e1_read.py": "ca43e01de69cd86868a5b8e981f29d8d", "e1/e1v12_read.py": "d7c9bb5595eeff9f9c45fbba2ef6d7cf",
       "e1/e1v12.tsv": "c9d6c4503e57a3e46cccd6c5544e07d6"}
COLS = ("use", "rep", "first", "all", "late", "free", "matched")


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def cols(r):
    return {"use": r.use("mul", 60), "rep": r.shown("mul", 60, "digit_1"), "first": r.ret("mul", 60, "digit_1"),
            "all": r.ret("mul", 60, "all"), "late": r.ret("mul", 60, "late"), "free": r.use("hash", 60),
            "matched": r.ret("mul", 60, "matched")}


def cell(xs):
    xs = [float(x) for x in xs if x is not None and not math.isnan(x)]
    return (len(xs), st.median(xs), min(xs), max(xs)) if xs else (0, math.nan, math.nan, math.nan)


def report(key, runs, old=None):
    rescued = min(len(r.audit("mul", 60).key_solved) for r in runs) if runs else 0
    print(f"# {key}: {len(runs)} runs; fewest rescued products at 60: {rescued}")
    bad = 0
    for c in COLS:
        n, m, lo, hi = cell(cols(r)[c] for r in runs)
        line = f"{key}_{c} n={n} median {m:+.4f} [{lo:+.4f}, {hi:+.4f}]"
        if old is not None and c != "matched":
            same = old.get(f"{key}_{c}") == line.split(" ", 1)[1]
            bad += not same
            line += "  matches e1_table.txt" if same else "  DIFFERS from e1_table.txt"
        print(line)
    return bad


def main():
    rlp, v4 = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
    for rel, want in MD5.items():
        if md5(rlp / rel) != want:
            raise SystemExit(f"e1_table_all: {rlp / rel} is not the locked file")
    E = load_module("e1_read", rlp / "e1" / "e1_read.py")  # v1.1's reader, shared by all three readers below
    print(f"results.py md5: lock worktree {E.check_results_md5(rlp)}, v6 code {E.check_results_md5(v4)} (equal: one module)")
    sys.path.insert(0, str(rlp / "src"))
    from empty_trap import results
    Z = load_module("e1v12_read", rlp / "e1" / "e1v12_read.py")
    old = dict(re.findall(r"^(e1tab_\w+?) (n=.*?\])", (ROOT / "analysis/e1_table.txt").read_text(), re.M))

    bad = 0
    print("\n## v1.1 (recomputed; compared with analysis/e1_table.txt)")
    for tier in (1, 2):
        runs = [E.Run(d, results) for d in sorted((ROOT / f"data/e1tier{tier}").iterdir()) if (d / "done").exists()]
        for arm in ("P0", "PF", "PL", "PLz"):
            bad += report(f"e1tab_{tier}{arm.lower()}", [r for r in runs if r.arm == arm], old)
    print(f"cells that differ from e1_table.txt: {bad}")

    print("\n## addendum v1.2, arm PFz (Tier 1), runs as e1v12_read.load counts them")
    plan = E.read_run_list(rlp / "e1" / "e1v12.tsv")
    z = Z.load(ROOT / "data/e1v12", sorted(plan), plan, results)
    assert all(r.arm == "PFz" for r in z.values())
    report("e1tab_1pfz", list(z.values()))

    print("\n## protocol v6, runs as v6_read.load counts them (PFm, PFzm: part R, --mean-only; PU, PUz: part U)")
    V = load_module("v6_read", ROOT / "analysis" / "v6_read.py")
    Ev = V.e1()  # checks analysis/e1_read.py's md5; returns the same module (its arm_of now reads the penalty only)
    assert Ev is E
    for part in ("R", "U"):
        out, problems = V.load(E, results, ROOT / "data/lambda-v6/full/v6runs", part)
        for p in problems:
            print(" ", p)
        for arm in V.ARMS[part]:
            d = ROOT / "data/lambda-v6/full/v6runs"
            report(f"v6{part}_{arm.lower()}", [E.Run(d / n, results) for n in out[arm]])


main()
