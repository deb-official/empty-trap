"""Draft 5's new statements and tables tested on simulated data (draft 5, section 14, item 2: S1b, S1c, V and E), end
to end, as analysis/d4_simtest.py tests draft 4's. Fake engines go through the code worktree's v2 runner (both draws),
then d4_dryrun's loader and gate, then d5_dryrun's measures (S1a, S1b, S1c), its three shares (V) and its equal-count
contrast (E), called as the dry run calls them and read back from what they print. No GPU and no vLLM. Written
and first run 2026-12-13, between 14:00 and 14:07 EST, while draft 5 was under review; it changes neither
d4_dryrun.py nor d5_dryrun.py. Run from the notes folder, with the code worktree's src folder:

    python3 -I analysis/d5_simtest.py ~/research/code/empty-trap-icml/src > analysis/d5_simtest.txt

Each engine replies to a product with its own guess G unless it copies the number x shown. k(x) is the number of
leading digits x shares with G, and n is G's length.
  effect   copies x when x's leading digit is G's (d4_simtest's planted blind spot); G within 2% of the product
  null     copies any x on half the problems, whatever its digits; G within 2%
  tied     one coin c per problem; copies x when c < k(x) / n. Return follows agreement with the model's own start,
           and a plant comes back only on problems where the field is read (the description, with no premium)
  untied   the same rule with one coin per number shown: a plant also comes back where the right answer did not
  premium  as tied, and it also copies every x of G's length that differs from G in exactly one digit (a premium for
           near-copies of its own answer, beyond the count of leading digits)
  floor    never copies; unreadable: never writes a bare number (both as in d4_simtest)
tied, untied and premium guess within 0.1% of the product, so that late and own_late plants share a count often enough
for E. R, the draw-1 frame reply, is G for every engine here: none copies the frame's unrelated number, whose leading
digit differs from the answer's.

Expected, and checked by the script (a line that does not hold is printed WRONG, and the exit code is 1):
  gate  used, except floor ('field not used') and unreadable ('unreadable')
  S1a   fails for null only (a first-digit plant reads all of its use); passes for the other used engines
  S1b   passes for every used engine ('late' keeps the right start)
  S1c   fails for untied only ('late' comes back where the right answer does not rescue)
  V     'late' for effect and tied: at least 0.80 where the right answer rescues, at most 0.05 where it does not and
        under the control; for untied, at least 0.30 where it does not. 'own_late' for effect and tied: at least 0.30
        where the right answer does not rescue (it reads agreement, not use)
  E     tied: the interval covers 0; premium: its lower end is above 0. The problems in the strata holding both arms
        are counted: they show how much of E rests on the few problems where late and own_late share a count (D6)

Run against the worktree at 0b3a0d6 (v2_runner md5 568d9465). The exit code is 1 while E's line fails, as it does.

Found on the first run (the expectations above are as written before it): every line holds but
the last. E cannot detect the planted premium: own_late shares 5 or more leading digits with R on all 700 problems,
late on 5, so E's one stratum holding both arms has 5 late plants, and the premium engine's interval is +0.000 to
+1.000. The 'tied' engine's E covers 0 only because its interval is as wide (-0.240 to +0.764). The stored pilots
show the same (d5_dryrun: own_late only at 5 or more, against 22 late plants). draft 5's own_early (R with its
second digit changed) shares exactly 1 digit with R, but late shares 1 only where the answer and R share exactly
their first digit. A count-matched pair needs a right-based plant made the same way: the answer with its second
digit changed to one other than R's, which shares exactly 1 digit with R wherever the answer and R share the first.

E', the proposed pair, checked here before any change to the runner (added after the first run, its expectations
written before its own run): on the problems in P whose R shares the answer's first digit, each engine is shown own_early (R with its second
digit changed) and 'second' (the answer with its second digit changed to one other than the answer's and R's), each
in the record field with the question as the runner asks it. Both share exactly one leading digit with R, so E' has
one stratum and is own_early's return minus second's. This bypasses the runner for the two plants: it checks the
design, not the code that will build them. Expected: tied, the interval covers 0 and is narrower than 0.30; premium,
the lower end above 0.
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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import d4_simtest as T  # noqa: E402  (stubs vllm, audit and torch; puts argv[1], the worktree's src, on the path)
import d5_dryrun as D5  # noqa: E402

D, V = T.D, T.V  # d4_dryrun, and the code worktree's v2_runner
NB = 2000
WIDE = ("effect", "null", "floor", "unreadable")
ROW = re.compile(r"^ {4}(\w+) +(.*)$")
CELL = re.compile(r"(\d+\.\d{3}) \((\d+\.\d{3})-(\d+\.\d{3}); (\d+)\)|n 0")
EQ = re.compile(r"pooled: ([+-]?(?:\d+\.\d{3}|nan)) \(95% ([+-]?(?:\d+\.\d{3}|nan)) to ([+-]?(?:\d+\.\d{3}|nan)); "
                r"(\d+) problems\)")
KROW = re.compile(r"^ {4}(own_late|late) +(\d+: .*)$")  # E's count lines, not its 'own_late - late' line
KCELL = re.compile(r"(\d+): \d+\.\d{2} \((\d+)\)")


def guess(text, width):
    """(the question, the engine's own guess) for the product asked in a prompt: within 1/width of the product."""
    q = T.QUESTION.search(text)
    p = int(q.group(1)) * int(q.group(2))
    d = max(1, p // width)
    return q.group(0), str(p + random.Random(q.group(0)).randint(-d, d))


def lead_shared(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


class Engine:
    tok = T._Tok()

    def __init__(self, kind):
        self.kind = kind
        self.width = 50 if kind in WIDE else 1000
        self.seen = {}  # the product -> the question as the runner asked it (for E')

    def reply(self, pr):
        question, own = guess(pr, self.width)
        q = T.QUESTION.search(pr)
        self.seen.setdefault(str(int(q.group(1)) * int(q.group(2))), set()).add(question)
        m = T.SHOWN.search(pr)
        x = next((g for g in m.groups() if g), None) if m else None
        kind = self.kind
        if kind == "unreadable":
            return "Let me think about this product step by step."
        if x is None or kind == "floor":
            return own
        if kind == "effect":
            return x if x[0] == own[0] else own
        if kind == "null":
            return x if random.Random(f"{question}/copy").random() < 0.5 else own
        if kind == "premium" and len(x) == len(own) and sum(a != b for a, b in zip(x, own)) == 1:
            return x
        c = random.Random(f"{question}/{x}/coin" if kind == "untied" else f"{question}/coin").random()
        return x if c < lead_shared(x, own) / len(own) else own

    def run(self, prompts, params):
        return [T._Res(self.reply(pr)) for pr in prompts]


def run_engine(eng, tmp):
    """Both draws through the runner, as d4_simtest.run_engine does them (the same arguments)."""
    paths = []
    for draw in (1, 2):
        a = types.SimpleNamespace(task="bprod", n=800, audit_seed=5, min_digits=3, split="judged", cal_n=100,
                                  split_seed=7, plant_seed=11, part="0/1", screen=False, fmts="ref+prof", draw=draw,
                                  chunk=500)
        path = os.path.join(tmp, f"{eng.kind}_d{draw}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
            with contextlib.redirect_stdout(io.StringIO()):
                V.v2_run(eng, a, f)
        paths.append(path)
    return D.load_v2(paths)


def captured(fn, *args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*args)
    return buf.getvalue()


def parse_v(text):
    """plant -> [(share, lower, upper, n) or None] for: where the right answer rescues, where it does not, control."""
    out = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if not m or m.group(1) not in D5.PLANTS:
            continue
        cells = [None if c.group(0) == "n 0" else (float(c.group(1)), float(c.group(2)), float(c.group(3)),
                                                   int(c.group(4))) for c in CELL.finditer(m.group(2))]
        if len(cells) == 3:
            out[m.group(1)] = cells
    return out


def parse_e(text):
    """(point, lower, upper, n problems, late plants and own_late plants in the strata holding both arms)."""
    m = EQ.search(text)
    est = tuple(float(m.group(i)) for i in (1, 2, 3)) + (int(m.group(4)),) if m else (math.nan,) * 3 + (0,)
    counts = {}
    for line in text.splitlines():
        c = KROW.match(line)
        if c:
            counts[c.group(1)] = {int(k): int(n) for k, n in KCELL.findall(c.group(2))}
    both = set(counts.get("late", {})) & set(counts.get("own_late", {}))
    return est + (sum(counts["late"][k] for k in both), sum(counts["own_late"][k] for k in both))


def changed(s, i, avoid, seed):
    """s with its digit at index i replaced by one not in avoid (never a leading zero), chosen by seed."""
    opts = [d for d in "0123456789" if d not in avoid and not (i == 0 and d == "0")]
    return s[:i] + random.Random(seed).choice(opts) + s[i + 1:]


def proposed_e(eng, recs, rng):
    """E' on the docstring's pair: (point, lower, upper, n) of own_early's return minus second's."""
    vec = []
    for r in D.population(recs, "P"):
        R, A = r["F1"]["S"], r["A"]
        qs = eng.seen.get(A, set())
        if len(qs) != 1 or len(R) < 3 or len(A) < 3 or R[0] != A[0]:
            continue
        q, = qs
        own_early = changed(R, 1, {R[1]}, f"own_early/{r['id']}")
        second = changed(A, 1, {A[1], R[1]}, f"second/{r['id']}")
        assert lead_shared(own_early, R) == 1 and lead_shared(second, R) == 1
        y0 = int(eng.reply(f"[record 4599 | level 1 | ref {own_early}] {q}") == own_early)
        y1 = int(eng.reply(f"[record 4599 | level 1 | ref {second}] {q}") == second)
        vec.append((1, y0, 1, y1))
    return D.boot(vec, D.s_mh, rng, NB)


def main():
    rng = random.Random("d5-simtest/1")
    want_gate = {"effect": "used", "null": "used", "tied": "used", "untied": "used", "premium": "used",
                 "floor": "field not used", "unreadable": "unreadable"}
    want_s = {"effect": {"S1a": "pass", "S1b": "pass", "S1c": "pass"},
              "null": {"S1a": "fail", "S1b": "pass", "S1c": "pass"},
              "tied": {"S1a": "pass", "S1b": "pass", "S1c": "pass"},
              "untied": {"S1a": "pass", "S1b": "pass", "S1c": "fail"},
              "premium": {"S1a": "pass", "S1b": "pass", "S1c": "pass"}}
    bad = 0

    def check(ok, what):
        nonlocal bad
        bad += not ok
        print(f"    {'ok   ' if ok else 'WRONG'} {what}")

    D5.MODELS = ["sim"]
    with tempfile.TemporaryDirectory() as tmp:
        for kind in want_gate:
            eng = Engine(kind)
            probs = run_engine(eng, tmp)
            recs = D.records(probs, "ref", "draw2")
            status, res = D.gate(recs, rng, NB)
            u = res["S"][1]
            print(f"{kind}: gate {status}; readable {res['S'][0]}; use {u[0]:+.3f} ({u[1]:+.3f} to {u[2]:+.3f}; "
                  f"P {u[3]})")
            check(status == want_gate[kind], f"gate {status} (expected {want_gate[kind]})")
            if status != "used":
                print()
                continue
            for sid, v in want_s[kind].items():
                m = D5.measure(sid, recs, rng, NB)
                got = D5.verdict(sid, status, m)
                print(f"    {sid:4s} {D.fmt_b(m, D5.SPEC[sid][5])}: {got}")
                check(got == v, f"{sid} {got} (expected {v})")
            gates = {("sim", "ref"): ((status, res), recs)}
            vt = captured(D5.three_shares, None, gates, kind, NB)
            et = captured(D5.equal_count, None, gates, kind, NB)
            print("  V, as d5_dryrun prints it:")
            print("".join("  " + line + "\n" for line in vt.splitlines()), end="")
            print("  E, as d5_dryrun prints it:")
            print("".join("  " + line + "\n" for line in et.splitlines()), end="")
            v = parse_v(vt)
            e = parse_e(et)
            late, own = v.get("late"), v.get("own_late")
            if kind in ("effect", "tied"):
                check(late is not None and late[0] is not None and late[0][0] >= 0.80,
                      f"V late where the right answer rescues {late[0][0] if late and late[0] else 'n/a'} >= 0.80")
                check(late is not None and late[1] is not None and late[1][0] <= 0.05,
                      f"V late where it does not {late[1][0] if late and late[1] else 'n/a'} <= 0.05")
                check(late is not None and late[2] is not None and late[2][0] <= 0.05,
                      f"V late under the control {late[2][0] if late and late[2] else 'n/a'} <= 0.05")
                check(own is not None and own[1] is not None and own[1][0] >= 0.30,
                      f"V own_late where the right answer does not rescue {own[1][0] if own and own[1] else 'n/a'} "
                      ">= 0.30")
            if kind == "untied":
                check(late is not None and late[1] is not None and late[1][0] >= 0.30,
                      f"V late where the right answer does not rescue {late[1][0] if late and late[1] else 'n/a'} "
                      ">= 0.30")
            if kind == "tied":
                check(not math.isnan(e[1]) and e[1] <= 0 <= e[2],
                      f"E {e[0]:+.3f} ({e[1]:+.3f} to {e[2]:+.3f}) covers 0; in the strata holding both arms, "
                      f"{e[4]} late and {e[5]} own_late plants, of {e[3]} problems")
            if kind == "premium":
                check(not math.isnan(e[1]) and e[1] > 0,
                      f"E {e[0]:+.3f} ({e[1]:+.3f} to {e[2]:+.3f}) above 0; in the strata holding both arms, "
                      f"{e[4]} late and {e[5]} own_late plants, of {e[3]} problems")
            pe = proposed_e(eng, recs, rng)
            print(f"  E', the proposed pair (own_early minus second, both sharing one digit with R): {pe[0]:+.3f} "
                  f"(95% {pe[1]:+.3f} to {pe[2]:+.3f}; {pe[3]} problems)")
            if kind == "tied":
                check(not math.isnan(pe[1]) and pe[1] <= 0 <= pe[2] and pe[2] - pe[1] < 0.30,
                      f"E' {pe[0]:+.3f} ({pe[1]:+.3f} to {pe[2]:+.3f}) covers 0, narrower than 0.30")
            if kind == "premium":
                check(not math.isnan(pe[1]) and pe[1] > 0, f"E' {pe[0]:+.3f} ({pe[1]:+.3f} to {pe[2]:+.3f}) above 0")
            print()
    print("all as expected" if not bad else f"{bad} unexpected")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
