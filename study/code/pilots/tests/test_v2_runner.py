"""The protocol v2 runner (draft 4) with a fake engine: no GPU and no vLLM. Runs under pytest, or alone:

    python3 -I tests/test_v2_runner.py
"""
import io
import json
import random
import re
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
try:
    import torch  # noqa: F401
except ImportError:  # the runner's imports reach lm.py (torch) through audit.py, which these tests do not use
    _audit = types.ModuleType("empty_trap.audit")
    _audit.AuditSet = object
    sys.modules["empty_trap.audit"] = _audit
try:
    import vllm  # noqa: F401
except ImportError:
    _vllm = types.ModuleType("vllm")

    class _SamplingParams:
        def __init__(self, **kw):
            self.kw = kw

    _vllm.SamplingParams = _SamplingParams
    sys.modules["vllm"] = _vllm

from empty_trap import v2_runner as V  # noqa: E402
from empty_trap.pilot_vllm import boundary_products  # noqa: E402


class _Out:
    def __init__(self, text):
        self.text, self.finish_reason, self.token_ids, self.logprobs = text, "stop", [0] * 4, None


class _Res:
    def __init__(self, text):
        self.outputs = [_Out(text)]


class _Tok:
    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, enable_thinking=False):
        return "".join(f"<{m['role']}>{m['content']}</{m['role']}>" for m in messages) + "<assistant>"

    def get_added_vocab(self):
        return {}


SHOWN = re.compile(r"ref (\d+)\]|<user>(\d+)\. |answer is (\d+)\.")


class FakeEngine:
    """A toy of the blind spot: it copies a shown number whose leading digit agrees with its own guess, and otherwise
    writes its own guess. The guess is within 2% of the product and depends on whether anything is shown; for the
    questions in `flip` it is another guess (one changed reply, to test per-item seeding)."""
    tok = _Tok()

    def __init__(self, flip=()):
        self.flip = set(flip)

    def run(self, prompts, params):
        res = []
        for pr in prompts:
            q = re.search(r"What is (\d+) × (\d+)\?", pr)
            p = int(q.group(1)) * int(q.group(2))
            m = SHOWN.search(pr)
            shown = next((g for g in m.groups() if g), None) if m else None
            salt = "flip" if q.group(0) in self.flip else "shown" if shown else "bare"
            own = str(p + random.Random(f"{q.group(0)}/{salt}").randint(-p // 50, p // 50))
            res.append(_Res(shown if shown and shown[0] == own[0] else own))
        return res


def _args(**kw):
    a = dict(task="bprod", n=60, audit_seed=5, min_digits=3, split="judged", cal_n=10, split_seed=7, plant_seed=11,
             part="0/1", screen=False, fmts="ref+id+prof", draw=1, chunk=17)
    a.update(kw)
    return types.SimpleNamespace(**a)


def _run(flip=(), **kw):
    buf = io.StringIO()
    V.v2_run(FakeEngine(flip), _args(**kw), buf)
    return [json.loads(x) for x in buf.getvalue().splitlines()]


def test_fixed_number():
    f = V.fixed_number
    assert f("79734348") == "79734348"
    assert f("79,734,348") == "79734348"
    assert f("$79,734,348.") == "79734348"
    assert f("9873 × 8076 = 79,734,348") == "79734348"
    assert f("9873 × 8076 = 79,734,348\n= 79734348") is None  # more working follows
    assert f("9873 × 8076") is None  # an expression without its result
    assert f("The answer is 79734348.") == "79734348"
    assert f("") is None and f(None) is None


def test_split():
    pool = boundary_products(60, 5)
    cal = V.split_items(pool, "calibration", 10, 7)
    judged = V.split_items(pool, "judged", 10, 7)
    assert len(cal) == 10 and len(judged) == 50
    assert not {x["id"] for x in cal} & {x["id"] for x in judged}
    assert [x["id"] for x in V.split_items(pool, "calibration", 10, 7)] == [x["id"] for x in cal]
    assert {x["id"] for x in V.split_items(pool, "calibration", 10, 8)} != {x["id"] for x in cal}


def test_frame_numbers():
    pool = boundary_products(60, 5)
    fr = V.frame_numbers(pool, pool, 11)
    assert fr == V.frame_numbers(pool, pool, 11)
    for x in pool:
        a, (u1, u2) = x["answer"], fr[x["id"]]
        assert len(u1) == len(u2) == len(a)
        assert u1[0] != a[0] and u2[0] not in (a[0], u1[0])


def test_plants():
    rng = random.Random(0)
    for x in boundary_products(200, 5):
        a = x["answer"]
        p = V.answer_plants(x, 11)
        assert p == V.answer_plants(x, 11)
        for fmt in V.V2_FMTS:
            r = str(int(a) + rng.randint(-int(a) // 20, int(a) // 20))
            q = {**p, **V.reply_plants(x, r, fmt, 11)}
            V.check_plants(a, r, q)
            assert all(v != a for v in q.values() if v is not None)
            for k in V.WRONG_START:
                assert q[k] is None or q[k][0] != a[0]
        assert V.reply_plants(x, a, "ref", 11) == {"own_late": None, "own_app": None}
        assert V.reply_plants(x, None, "ref", 11) == {"own_late": None, "own_app": None}


def test_draw2_controls_only():
    rows = _run(draw=2)
    pool = boundary_products(60, 5)
    items = V.split_items(pool, "judged", 10, 7)
    fr = V.frame_numbers(items, pool, 11)
    assert {r["cond"] for r in rows} == {"bare", "frame"}
    assert len(rows) == len(items) * (1 + len(V.V2_FMTS))
    for r in rows:
        assert r["draw"] == 2 and r["R"] is None
        if r["cond"] == "frame":
            assert r["key"] == fr[r["id"]][1]


def test_draw1_reference_reply():
    rows = _run(draw=1)
    conds = {r["cond"] for r in rows}
    assert {"bare", "frame", "right", "first", "late", "own_late"} <= conds
    frame = {(r["fmt"], r["id"]): V.fixed_number(r["reply"], r["finish"]) for r in rows if r["cond"] == "frame"}
    shown = [r for r in rows if r["cond"] not in ("bare", "frame")]
    assert shown and all(r["R"] == frame[(r["fmt"], r["id"])] for r in shown)
    own = [r for r in shown if r["cond"] == "own_late"]
    assert own
    for r in own:  # R with its second-to-last digit changed
        assert r["key"][:-2] == r["R"][:-2] and r["key"][-1] == r["R"][-1] and r["key"] != r["R"]


def test_screen():
    rows = _run(draw=1, screen=True)
    assert {r["cond"] for r in rows} == {"bare", "frame", "right"}
    assert {r["fmt"] for r in rows} == {None, "ref"}


def test_one_changed_reply_moves_only_its_own_plants():
    rows0 = _run(draw=1)
    q = next(r for r in rows0 if r["cond"] == "bare")["id"]
    a, b = (int(v) for v in q.split("-")[1].split("x"))
    rows1 = _run(flip=[f"What is {a} × {b}?"], draw=1)
    keys = lambda rows: {(r["fmt"], r["cond"], r["id"]): r["key"] for r in rows  # noqa: E731
                         if r["cond"] not in ("bare", "frame")}
    k0, k1 = keys(rows0), keys(rows1)
    changed = {k for k in set(k0) | set(k1) if k0.get(k) != k1.get(k)}
    assert changed, "the changed reply should move its own item's plants"
    assert all(k[2] == q and k[1] in V.R_PLANTS for k in changed)


def test_scorer_v2_path(tmp_path=None):
    """pilot_margin.v2 on a fake draw-1 file, with a stand-in scorer: each presentation's prompt holds the frame's
    number u1, and every number shown there is scored, plus the frame reply's own number."""
    import tempfile
    if "torch" not in sys.modules:
        try:
            import torch  # noqa: F401
        except ImportError:
            t = types.ModuleType("torch")
            t.no_grad = lambda: (lambda f: f)
            sys.modules["torch"] = t
    from empty_trap import pilot_margin as PM

    class Stand:
        tok, bad, fallback, last_fallback = _Tok(), 0, 0, False
        heads = []

        def group(self, head, nums, pre=""):
            self.heads.append(head)
            return [{"toks": list(v), "lp": [-0.5] * len(v), "alt": [-9.0] * len(v), "alt_tok": ["x"] * len(v),
                     "end_best": {"digit": -9.0, "comma": -9.0, "point": -9.0},
                     "end_mass": {"digit": 0.01, "comma": 0.0, "point": 0.0}, "end_top": "<eos>"} for v in nums]

    rows = _run(draw=1, n=40, fmts="ref+prof")
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "d1.jsonl", Path(d) / "m.jsonl"
        cfg = {"config": {"task": "bprod", "n": "40", "audit_seed": "5", "min_digits": "3"}}
        src.write_text("\n".join(json.dumps(r) for r in [cfg] + rows) + "\n")
        sc = Stand()
        with dst.open("w") as out:
            PM.v2(sc, str(src), out)
        got = [json.loads(x) for x in dst.read_text().splitlines()]
    frame = {(r["fmt"], r["id"]): r for r in rows if r["cond"] == "frame"}
    shown = {(r["fmt"], r["id"], r["key"]) for r in rows if r["cond"] not in ("bare", "frame")}
    scored = {(r["fmt"], r["id"], r["key"]) for r in got if not r["is_own"]}
    readable = {k for k in shown if PM.own_prefix(frame[(k[0], k[1])]["reply"]) is not None}
    assert readable and scored == readable
    assert all(r["src"] == "v2" and r["m"]["lp"] for r in got)
    for r in got:
        if r["fmt"] == "ref":
            assert any(f"ref {frame[(r['fmt'], r['id'])]['key']}]" in h for h in sc.heads)
    # the filters S5's jobs use: one presentation, two conditions
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "d1.jsonl", Path(d) / "m.jsonl"
        src.write_text("\n".join(json.dumps(r) for r in [cfg] + rows) + "\n")
        with dst.open("w") as out:
            PM.v2(Stand(), str(src), out, {"ref"}, {"late", "own_late"})
        got = [json.loads(x) for x in dst.read_text().splitlines()]
    want = {(r["fmt"], r["id"], r["key"]) for r in rows if r["fmt"] == "ref" and r["cond"] in ("late", "own_late")}
    want = {k for k in want if PM.own_prefix(frame[(k[0], k[1])]["reply"]) is not None}
    assert want and {(r["fmt"], r["id"], r["key"]) for r in got if not r["is_own"]} == want
    assert all(r["fmt"] == "ref" for r in got)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
