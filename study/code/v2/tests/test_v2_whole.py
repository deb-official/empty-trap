"""v2_whole (draft 6.2, 9.3: the runner's whole-number sample) with a fake engine: no GPU and no vLLM. Runs under
pytest, or alone:

    python3 -I tests/test_v2_whole.py
"""
import contextlib
import io
import json
import math
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v2_runner as TR  # noqa: E402  (the runner's fake engine, and stubs where vLLM or torch is missing)

if "torch" not in sys.modules:
    try:
        import torch  # noqa: F401
    except ImportError:
        _t = types.ModuleType("torch")
        _t.no_grad = lambda: (lambda f: f)
        sys.modules["torch"] = _t

from empty_trap import pilot_margin as PM  # noqa: E402
from empty_trap import pilot_vllm as PV  # noqa: E402
from empty_trap import v2_whole as W  # noqa: E402


class CharTok(TR._Tok):
    """One token per character."""

    eos_token_id, unk_token_id = 0, None

    def encode(self, text, add_special_tokens=False):
        return [ord(c) for c in text]

    def decode(self, ids):
        return "".join(chr(i) for i in ids)

    def convert_tokens_to_ids(self, t):
        return None


def lp_at(t, i):
    """The fake engine's prompt log-probability of token t at position i."""
    return -((t * 7 + i) % 11) / 10 - 0.05


# after any number: 'x' (no class) 0.35, ',' 0.10, '.' and each digit 0.05 (the top k taken by probability, ties by id)
END = {ord("x"): 0.35, ord(","): 0.10, ord("."): 0.05, **{ord(d): 0.05 for d in "0123456789"}}


class WholeEngine:
    tok = CharTok()

    def __init__(self):
        self.prompts, self.params = [], []

    def ids(self, text):
        return self.tok.encode(text)

    def run(self, prompts, params):
        self.params.append(params)
        k = params.kw["logprobs"]
        top = dict(sorted(END.items(), key=lambda kv: (-kv[1], kv[0]))[:k])
        out = []
        for p in prompts:
            self.prompts.append(p)
            pl = [None] + [{t: types.SimpleNamespace(logprob=lp_at(t, i))} for i, t in enumerate(p) if i > 0]
            out.append(types.SimpleNamespace(
                prompt_logprobs=pl,
                outputs=[types.SimpleNamespace(logprobs=[{t: types.SimpleNamespace(logprob=math.log(v))
                                                          for t, v in top.items()}])]))
        return out


CFG = {"task": "bprod", "n": "40", "audit_seed": "5", "min_digits": "3", "draw": "1", "model": "m",
       "fmts": "ref+prof", "split": "judged", "cal_n": "10", "split_seed": "7", "plant_seed": "11"}


class Stand:
    """pilot_margin.v2's scorer, standing in: every number's characters as its tokens."""
    tok, bad, fallback, last_fallback = TR._Tok(), 0, 0, False

    def group(self, head, nums, pre=""):
        return [{"toks": list(v), "lp": [-0.5] * len(v), "alt": [-9.0] * len(v), "alt_tok": ["x"] * len(v),
                 "end_best": {"digit": -9.0, "comma": -9.0, "point": -9.0},
                 "end_mass": {"digit": 0.01, "comma": 0.0, "point": 0.0}, "end_top": "<eos>"} for v in nums]


def _files(d, rows=None, cfg=CFG, edit=None):
    """A draw-1 run file and the stand-in scorer's file on it; edit(rows) may change the scorer's rows."""
    rows = rows if rows is not None else TR._run(draw=1, n=40, fmts="ref+prof")
    run, mg = Path(d) / "d1.jsonl", Path(d) / "m.jsonl"
    run.write_text("\n".join(json.dumps(r) for r in [{"config": cfg}] + rows) + "\n")
    buf = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()):
        PM.v2(Stand(), str(run), buf)
    got = [json.loads(x) for x in buf.getvalue().splitlines()]
    if edit:
        edit(got)
    mg.write_text("\n".join(json.dumps(r) for r in [{"config": {"v2": str(run)}}] + got) + "\n")
    return rows, str(run), str(mg), got


def _whole(run, mg, n=5, seed=3, k=20, eng=None):
    eng = eng or WholeEngine()
    buf = io.StringIO()
    counts = W.whole(eng, [run], [mg], n, seed, k, buf)
    return eng, counts, [json.loads(x) for x in buf.getvalue().splitlines()]


def test_sample_and_scores():
    with tempfile.TemporaryDirectory() as d:
        rows, run, mg, got = _files(d)
        eng, counts, out = _whole(run, mg)
        conds = {}
        for r in rows:
            if r["cond"] not in ("bare", "frame") and r.get("key"):
                conds.setdefault((r["fmt"], r["id"], r["key"]), set()).add(r["cond"])
        s7 = {k for k, v in conds.items() if v & set(W.S7_PLANTS)}
        scored = {(r["fmt"], r["id"], r["key"]) for r in got if not r["is_own"]}
        assert set(counts) == {"ref", "prof"}
        for fmt, c in counts.items():
            assert c["candidates"] == len({k for k in s7 & scored if k[0] == fmt}) > 5
            assert c["sampled"] == c["scored"] == 5 and c["token_mismatch"] == 0 and c["end_top_mass_min"] == 1.0
        assert len(out) == 10 and all((r["fmt"], r["id"], r["key"]) in s7 & scored for r in out)
        assert all(set(r["conds"]) == conds[(r["fmt"], r["id"], r["key"])] for r in out)
        # the scores: the tokens' prompt log-probabilities after the scorer's prompt and prefix, and the end's mass
        frame = {(r["fmt"], r["id"]): r for r in rows if r["cond"] == "frame"}
        pool = {x["id"]: x for x in TR.V.v2_pool("bprod", 40, 5, 3)}
        for r, p in zip(out, eng.prompts):
            fr = frame[(r["fmt"], r["id"])]
            head = TR.V.v2_prompt(eng.tok, pool[r["id"]]["question"], r["fmt"], fr["key"]) + r["prefix"]
            assert eng.tok.decode(p) == head + r["written"]
            L = len(head)
            assert r["m"]["lp"] == [round(lp_at(ord(c), L + j), 4) for j, c in enumerate(r["written"])]
            assert r["m"]["end_mass"] == {"digit": 0.5, "comma": 0.1, "point": 0.05}
            assert r["src"] == "v2" and r["frame"] == 1 and r["is_own"] is False and r["engine"] == "runner"
            want = sum(r["m"]["lp"]) + math.log(1 - 0.5 - (0.1 if "," in r["own"] else 0.0))
            assert abs(W.whole_score(r["m"], r["own"]) - want) < 1e-12
        assert all(pp.kw == {"temperature": 0, "max_tokens": 1, "logprobs": 20, "prompt_logprobs": 1}
                   for pp in eng.params)
        # the same seed draws the same sample; another seed another
        assert [(r["fmt"], r["id"], r["key"]) for r in _whole(run, mg)[2]] == \
            [(r["fmt"], r["id"], r["key"]) for r in out]
        assert [(r["fmt"], r["id"], r["key"]) for r in _whole(run, mg, seed=4)[2]] != \
            [(r["fmt"], r["id"], r["key"]) for r in out]
        # n larger than the candidates: all of them
        _, counts, out = _whole(run, mg, n=10 ** 6)
        assert all(c["sampled"] == c["candidates"] for c in counts.values())


def test_end_top_k():
    """The end's mass counts the classes among the top k only, and keeps that top's total."""
    with tempfile.TemporaryDirectory() as d:
        _, run, mg, _ = _files(d)
        _, counts, out = _whole(run, mg, k=5)  # 'x', ',', '.', '0', '1'
        assert all(r["m"]["end_mass"] == {"digit": 0.1, "comma": 0.1, "point": 0.05} for r in out)
        assert all(abs(r["m"]["end_top_mass"] - 0.6) < 1e-6 and r["m"]["end_k"] == 5 for r in out)
        assert all(abs(c["end_top_mass_min"] - 0.6) < 1e-6 for c in counts.values())


def test_fallback_and_mismatch():
    """A row the scorer scored in a fallback group is tokenized as the scorer did; a row whose tokens differ from the
    scorer's is written with no score and counted."""
    rows = TR._run(draw=1, n=40, fmts="ref+prof")
    late = {(r["fmt"], r["id"], r["key"]) for r in rows if r["cond"] == "late"}

    def edit(got):
        for r in got:
            if not r["is_own"]:
                r["fallback"] = True
        bad = next(r for r in got if (r["fmt"], r["id"], r["key"]) in late and r["fmt"] == "ref")
        bad["m"]["toks"] = ["?"] + bad["m"]["toks"][1:]
        edit.bad = (bad["fmt"], bad["id"], bad["key"])

    with tempfile.TemporaryDirectory() as d:
        _, run, mg, _ = _files(d, rows=rows, edit=edit)
        _, counts, out = _whole(run, mg, n=10 ** 6)
        assert all(r["fallback"] for r in out)
        assert [(r["fmt"], r["id"], r["key"]) for r in out if r["m"] is None] == [edit.bad]
        assert counts["ref"]["token_mismatch"] == 1 and counts["prof"]["token_mismatch"] == 0
        assert counts["ref"]["scored"] == counts["ref"]["sampled"] - 1
        assert all(c["fallback"] == c["sampled"] for c in counts.values())


def test_tokens():
    eng = WholeEngine()
    head, tail = W.tokens(eng, "Answer: $", "123", "$", False)
    assert eng.tok.decode(head) == "Answer: $" and eng.tok.decode(tail) == "123"
    head, tail = W.tokens(eng, "Answer: $", "123", "$", True)
    assert eng.tok.decode(head) == "Answer: $" and eng.tok.decode(tail) == "123"

    class Merge(WholeEngine):
        """A tokenizer that merges a space with the digit after it: the number does not extend the prompt's tokens."""
        class tok(CharTok):
            def encode(self, text, add_special_tokens=False):
                out, i = [], 0
                while i < len(text):
                    if text[i] == " " and i + 1 < len(text) and text[i + 1].isdigit():
                        out.append(1000 + ord(text[i + 1]))
                        i += 2
                    else:
                        out.append(ord(text[i]))
                        i += 1
                return out
        tok = tok()

    m = Merge()
    assert W.tokens(m, "Answer: ", "123", "", False) is None
    head, tail = W.tokens(m, "Answer:  ", "123", " ", True)  # the prompt, its prefix, the number: each alone
    assert head == m.ids("Answer: ") + m.ids(" ") and tail == m.ids("123")


def test_stops():
    with tempfile.TemporaryDirectory() as d:
        rows, run, mg, got = _files(d)
        # a scored number the run did not show
        extra = dict(next(r for r in got if not r["is_own"]), key="99999999")
        bad = Path(d) / "bad.jsonl"
        bad.write_text(Path(mg).read_text() + json.dumps(extra) + "\n")
        TR._raises(W.whole, WholeEngine(), [run], [str(bad)], 5, 3, 20, io.StringIO())
        # a draw-2 file
        d2 = Path(d) / "d2.jsonl"
        d2.write_text("\n".join(json.dumps(r) for r in [{"config": dict(CFG, draw="2")}] + rows) + "\n")
        TR._raises(W.read_runs, [str(d2)])
        # two parts that disagree on a setting that builds the prompts
        p2 = Path(d) / "p2.jsonl"
        p2.write_text("\n".join(json.dumps(r) for r in [{"config": dict(CFG, system="told_may")}] + rows) + "\n")
        TR._raises(W.read_runs, [run, str(p2)])
        # another model than the run's
        TR._raises(W.main, ["--model", "other", "--runs", run, "--margins", mg, "--seed", "1",
                            "--out", str(Path(d) / "o.jsonl")], engine=WholeEngine())


def test_main():
    with tempfile.TemporaryDirectory() as d:
        _, run, mg, _ = _files(d)
        o = Path(d) / "w.jsonl"
        with contextlib.redirect_stdout(io.StringIO()) as log:
            W.main(["--model", "m", "--runs", run, "--margins", mg, "--n", "4", "--seed", "2", "--end-k", "20",
                    "--out", str(o)], engine=WholeEngine())
        rows = [json.loads(x) for x in o.read_text().splitlines()]
        cfg = rows[0]["config"]
        assert cfg["n"] == "4" and cfg["seed"] == "2" and len(cfg["runs_md5"]) == 32 and len(cfg["margins_md5"]) == 32
        # draft 6.6 (section 13): the file ends with its closing row, its rows and their distinct problems
        assert rows[-1] == {"done": {"problems": len({r["id"] for r in rows[1:-1]}), "rows": 8}}
        rows = rows[:-1]
        assert len(rows) == 1 + 8 and all(r["m"] for r in rows[1:])
        text = log.getvalue()
        assert "bprod ref:" in text and "bprod prof:" in text and "SD" in text and "v2_whole: done" in text


def test_engine_max_logprobs():
    """Engine passes its defaults to vLLM's LLM, and lets a caller raise max_logprobs (v2_whole's end_k)."""
    seen = {}

    class LLM:
        def __init__(self, model, **kw):
            seen.clear()
            seen.update(kw, model=model)

        def get_tokenizer(self):
            return CharTok()

    old = getattr(sys.modules["vllm"], "LLM", None)
    sys.modules["vllm"].LLM = LLM
    try:
        PV.Engine("p", 4096, 1)
        assert seen["max_logprobs"] == 20 and seen["dtype"] == "bfloat16" and seen["tensor_parallel_size"] == 1
        PV.Engine("p", 4096, 2, max_logprobs=2000, attention_backend="TRITON_ATTN")
        assert seen["max_logprobs"] == 2000 and seen["attention_backend"] == "TRITON_ATTN"
        assert seen["tensor_parallel_size"] == 2 and seen["enable_prefix_caching"] is True and seen["model"] == "p"
    finally:
        if old is None:
            del sys.modules["vllm"].LLM
        else:
            sys.modules["vllm"].LLM = old


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
