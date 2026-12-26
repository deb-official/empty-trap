"""S7 for the plausibility-only engine ('plaus') and the place engine ('place') of v2_simtest.py as the second
engine's noise sigma grows (0 to 2 nats), over four seeds of u, the stand-in log-probability. Exploratory, for draft
6.1's S7 line; not part of the lock. 1,000 resamples. From the notes folder:

    python3 -I analysis/s7_dose.py ~/research/code/empty-trap-d6/src . > analysis/s7_dose.txt
    python3 -I analysis/s7_dose.py ~/research/code/empty-trap-d61/src . seven > analysis/s7_dose_seven.txt

The first (draft 6.1's, kept as committed) scores the nine-plant version, S7's seven plants built on A with 'early'
and 'mid' (v2_analysis.RIGHT_BASED), which is tabled; S7 as judged has the seven (A_ONLY). The second, added for draft
6.3, scores the seven with draft 6.1's runner, as the simulated test does. s7_dose.txt was made at c76b55e, when
v2_simtest's second engine seeded its noise by the engine and sigma only, so the seeds s1 to s3 drew the same noise as
s0; since 085f26d each seed of u has its own draws. Today's code reproduces s7_dose.txt's s0 rows only; c76b55e's
analysis folder reproduces every row (both checked 2026-12-13; the file's last line, "exit=0", was the job's). s7_dose_seven.txt is today's, and its points at
1 nat equal the simulated test's rerun points.
"""
import os, random, sys, tempfile, contextlib, io
src, notes = sys.argv[1], sys.argv[2]
which = sys.argv[3] if len(sys.argv) > 3 else "nine"
if which not in ("nine", "seven"):
    raise SystemExit("the plants: nine (the default) or seven")
sys.argv = [sys.argv[0], src]
sys.path.insert(0, os.path.join(notes, "analysis"))
import v2_simtest as T  # noqa: E402
A = T.A
NB = 1000
SIGMAS = (0.0, 0.25, 0.5, 1.0, 2.0)
SALTS = ("", "s1", "s2", "s3")


class Salted(T.Engine):
    def __init__(self, kind, salt):
        super().__init__(kind)
        self.salt = salt

    def L(self, question, x, own):
        u = random.Random(f"{question}/{x}/u{self.salt}").uniform(-4, 4)
        return -2 * (len(own) - T.lead_shared(x, own)) + u


PLANTS = A.RIGHT_BASED if which == "nine" else A.A_ONLY


def s7(cell, nb, plants=PLANTS):
    pp = A.populations(A.records(cell, "ref"), "S")
    return A.matched(A.units_s7(pp["P"], "S", plants), random.Random("dose"), nb)


with tempfile.TemporaryDirectory() as tmp:
    if which == "seven":
        print(f"S7's seven plants ({', '.join(PLANTS)})")
    print("kind  salt  sigma   S7 point (lower, upper)   n")
    for kind in ("plaus", "place"):
        for salt in SALTS:
            eng = Salted(kind, salt)
            d1, d2 = T.run_engine(eng, tmp)
            for sigma in SIGMAS:
                mp = os.path.join(tmp, f"m_{kind}_{salt}_{sigma}.jsonl")
                T.score(eng, d1, mp, sigma)
                with contextlib.redirect_stdout(io.StringIO()):
                    cell = A.load_cell({"d1": [d1], "d2": [d2], "margins": [mp]}, None, f"bprod/not_told/{kind}")
                m = s7(cell, NB)
                print(f"{kind:6}{salt or 's0':6}{sigma:5.2f}   {m['point']:+.3f} ({m['lo']:+.3f}, {m['hi']:+.3f})   {m['n']}",
                      flush=True)
