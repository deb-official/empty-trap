"""Protocol v2 draft 6.6: the simulated test (analysis/v2_simtest.py) over a grid of noises, 1.00 to 2.00 nats in
steps of 0.05 (21 runs; the check of draft 6.4, reviews/round6/check-d6.4.md, 4.2 and its section 6, change 2), and
(6.6) at six noises off the grid, 1.114, 1.143, 1.144, 1.243, 1.905 and 3.0 nats, where the check of draft 6.5
(reviews/round8/check-d6.5.md, finding 4) found 6.5's line out of order with the noise. Each run is the hashed test
itself, as section 14, item 4, runs it at the rehearsal's noise; this script only starts them
and reads their outputs. It reads no file under data/ and runs no model. Run from the notes folder:

    python3 -I -B analysis/v2_simtest_sweep.py ~/research/code/empty-trap-d61/src OUTDIR [--jobs N] \\
        > analysis/v2_simtest_sweep.txt

OUTDIR receives each run's full output (v2_simtest_n{noise}.txt); the summary prints one line per noise: the exit
code, h, the first four seeds' largest S7 point, the new seeds' largest (where they ran), S7's line and the rounds
of new seeds, whether the cap binds (the test's printed note), the expectations met, missed and not checked (the S7
checks above the cap), and the output's md5.
"""
import concurrent.futures as cf
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NOISES = [f"{(100 + 5 * i) / 100:.2f}" for i in range(21)]
EXTRA = ["1.114", "1.143", "1.144", "1.243", "1.905", "3.0"]  # 6.6: the check of 6.5's noises off the grid


def one(src, outdir, noise):
    path = os.path.join(outdir, f"v2_simtest_n{noise}.txt")
    with open(path, "w", encoding="utf-8") as f:
        code = subprocess.run([sys.executable, "-I", "-B", os.path.join(HERE, "v2_simtest.py"), src, "--noise", noise],
                              stdout=f, stderr=subprocess.STDOUT, cwd=os.path.dirname(HERE), env=dict(os.environ)).returncode
    return noise, code, path


def summary(noise, code, path):
    text = open(path, encoding="utf-8").read()
    pts = [(s, float(p)) for s, p in re.findall(r"seed '(\w+)': S7 ([+-]\d\.\d+)", text)]
    m = re.search(r"the line the rule sets \(9\.3\): h (\d\.\d+);.*?: the line (\d\.\d+), (\d) rounds", text)
    h, line, rounds = (m.group(1), m.group(2), m.group(3)) if m else ("?", "?", "?")
    first = max((p for _, p in pts[:4]), default=float("nan"))
    new = max((p for _, p in pts[4:]), default=None)
    note = "the cap binds (note printed)" if "    note: S7's line" in text else "the cap does not bind"
    ok, wrong = len(re.findall(r"^    ok ", text, re.M)), len(re.findall(r"^    WRONG ", text, re.M))
    nc = len(re.findall(r"^    not checked: S7 ", text, re.M))
    md5 = hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    return (f"  {noise} nat: exit {code}; h {h}; first four seeds' largest S7 {first:+.3f}; new seeds' largest "
            + (f"{new:+.3f}" if new is not None else "not run") +
            f"; S7's line {line} after {rounds} rounds; {note}; {ok} met, {wrong} missed, {nc} S7 checks not checked; "
            f"md5 {md5}")


def main():
    args = sys.argv[1:]
    jobs = 7
    if len(args) == 4 and args[2] == "--jobs" and args[3].isdigit():
        jobs, args = int(args[3]), args[:2]
    if len(args) != 2:
        raise SystemExit(__doc__)
    src, outdir = os.path.abspath(os.path.expanduser(args[0])), os.path.abspath(args[1])
    os.makedirs(outdir, exist_ok=True)
    with cf.ThreadPoolExecutor(jobs) as ex:
        done = list(ex.map(lambda c: one(src, outdir, c), NOISES + EXTRA))
    code_md5 = {f: hashlib.md5(open(os.path.join(HERE, f), "rb").read()).hexdigest()[:8]
                for f in ("v2_simtest.py", "v2_analysis.py")}
    print("Protocol v2 draft 6.6: the simulated test over noises of 1.00 to 2.00 nats in steps of 0.05, then at six "
          f"noises off the grid (analysis/v2_simtest.py, {len(done)} runs; md5 v2_simtest.py {code_md5['v2_simtest.py']}, "
          f"v2_analysis.py {code_md5['v2_analysis.py']}; the runner {src.replace(os.path.expanduser('~'), '~')})\n")
    for j, (noise, code, path) in enumerate(done):
        if j == len(NOISES):
            print("\n  off the grid (6.6; the check of 6.5, finding 4):")
        print(summary(noise, code, path))
    zero = sum(code == 0 for _, code, _ in done)
    capped = [n for n, _, p in done if "    note: S7's line" in open(p, encoding="utf-8").read()]
    print(f"\n{zero} of {len(done)} runs exit 0; the cap binds at {', '.join(capped) or 'no noise'}")


if __name__ == "__main__":
    main()
