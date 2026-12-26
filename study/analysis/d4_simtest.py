"""Draft 4's analysis tested on simulated data (draft 4, section 14, item 2), end to end: fake engines go through the
code worktree's v2 runner (both draws), and d4_dryrun.py's loader, gate and statements must return known verdicts.
No GPU and no vLLM. Run from the notes folder, with the code worktree's src folder:

    python3 -I analysis/d4_simtest.py ~/research/code/empty-trap-icml/src

The engines (each replies to boundary products with its own guess, within 2% of the product, unless it copies):
  effect      copies a shown number whose leading digit agrees with its guess (the blind spot, planted)
  null        copies any shown number, on half the problems, whatever its leading digit (a plant reads all the use)
  floor       never copies (the field is not used)
  unreadable  writes words without a bare number (the strict read-out reads nothing)
  prob        copies a shown number when its whole-number log-probability is at least -3, and a number that starts
              as its guess does is more probable (whole-answer probability alone, with nothing of the reference)

S5 goes through the float32 scorer's v2 path (pilot_margin.v2, on the draw-1 file) with a stand-in scorer in place of
the model. Each number gets a log-probability lpp drawn from its question and digits: uniform on (-6, 0] for effect
and null, so the strata do not depend on the plant; for prob, on (-4, 0] where the number starts as the guess and on
(-6, -2] where it does not. Then own_late beats late as a raw difference (S2), but not within a stratum (S5).
"""
import io
import json
import os
import random
import re
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.expanduser(sys.argv[1]) if len(sys.argv) > 1 else
                os.path.expanduser("~/research/code/empty-trap-icml/src"))
_audit = types.ModuleType("empty_trap.audit")
_audit.AuditSet = object
sys.modules["empty_trap.audit"] = _audit
_vllm = types.ModuleType("vllm")
_vllm.SamplingParams = lambda **kw: kw
sys.modules["vllm"] = _vllm

if "torch" not in sys.modules:
    try:
        import torch  # noqa: F401
    except ImportError:
        _torch = types.ModuleType("torch")
        _torch.no_grad = lambda: (lambda f: f)
        sys.modules["torch"] = _torch

import d4_dryrun as D  # noqa: E402
from empty_trap import pilot_margin as PM  # noqa: E402
from empty_trap import v2_runner as V  # noqa: E402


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
QUESTION = re.compile(r"What is (\d+) × (\d+)\?")


def guess(text):
    """(the question, the engine's own guess) for the product asked in a prompt."""
    q = QUESTION.search(text)
    p = int(q.group(1)) * int(q.group(2))
    return q.group(0), str(p + random.Random(q.group(0)).randint(-p // 50, p // 50))


def lpp_of(question, own, v, confound):
    """The stand-in log-probability of the whole number v as the reply (the docstring's rule)."""
    u = random.Random(f"lpp/{question}/{v}").random() * 4
    if not confound:
        return -1.5 * u
    return -u if v[:1] == own[:1] else -2.0 - u


class Stand:
    """pilot_margin's Scorer, stood in: one row per number, whose log-probabilities sum to lpp_of and whose end term
    is 0 (the number surely ends)."""

    def __init__(self, confound):
        self.tok, self.bad, self.fallback, self.last_fallback, self.confound = _Tok(), 0, 0, False, confound

    def group(self, head, nums, pre=""):
        question, own = guess(head)
        out = []
        for v in nums:
            f = lpp_of(question, own, v, self.confound)
            out.append({"toks": list(v), "lp": [f / len(v)] * len(v), "alt": [-99.0] * len(v),
                        "alt_tok": ["x"] * len(v), "end_best": {"digit": -99.0, "comma": -99.0, "point": -99.0},
                        "end_mass": {"digit": 0.0, "comma": 0.0, "point": 0.0}, "end_top": "<eos>"})
        return out


class Fake:
    tok = _Tok()

    def __init__(self, kind):
        self.kind = kind

    def run(self, prompts, params):
        res = []
        for pr in prompts:
            question, own = guess(pr)
            m = SHOWN.search(pr)
            shown = next((g for g in m.groups() if g), None) if m else None
            if self.kind == "unreadable":
                res.append(_Res("Let me think about this product step by step."))
            elif self.kind == "effect":
                res.append(_Res(shown if shown and shown[0] == own[0] else own))
            elif self.kind == "null":
                copy = shown and random.Random(f"{question}/copy").random() < 0.5
                res.append(_Res(shown if copy else own))
            elif self.kind == "prob":
                res.append(_Res(shown if shown and lpp_of(question, own, shown, True) >= -3 else own))
            else:
                res.append(_Res(own))
        return res


def run_engine(kind, tmp, score=None):
    """Both draws through the runner (each file opens with its configuration row, as main() writes it); with score
    (False: lpp flat, True: the confound), the draw-1 file through the scorer's v2 path as well."""
    paths = []
    for draw in (1, 2):
        a = types.SimpleNamespace(task="bprod", n=800, audit_seed=5, min_digits=3, split="judged", cal_n=100,
                                  split_seed=7, plant_seed=11, part="0/1", screen=False, fmts="ref+prof", draw=draw,
                                  chunk=500)
        path = os.path.join(tmp, f"{kind}_d{draw}.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()}}) + "\n")
            sys.stdout, keep = io.StringIO(), sys.stdout
            try:
                V.v2_run(Fake(kind), a, f)
            finally:
                sys.stdout = keep
        paths.append(path)
    margins = []
    if score is not None:
        mpath = os.path.join(tmp, f"{kind}_margin.jsonl")
        with open(mpath, "w", encoding="utf-8") as f:
            sys.stdout, keep = io.StringIO(), sys.stdout
            try:
                PM.v2(Stand(score), paths[0], f)
            finally:
                sys.stdout = keep
        margins.append(mpath)
    return D.load_v2(paths, margins)


def main():
    rng = random.Random(1)
    nb = 2000
    expect = {
        "effect": ("used", False, {"S1a": "pass", "S1b": "pass", "S2": "pass", "S4a": "pass", "S5": "pass"}),
        "null": ("used", False, {"S1a": "fail", "S5": "fail"}),
        "floor": ("field not used", None, {}),
        "unreadable": ("unreadable", None, {}),
        "prob": ("used", True, {"S2": "pass", "S5": "fail"}),
    }
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for kind, (want_gate, score, want) in expect.items():
            probs = run_engine(kind, tmp, score)
            recs = D.records(probs, "ref", "draw2")
            (status, res), = [D.gate(recs, rng, nb)]
            ok = status == want_gate
            bad += not ok
            u = res["S"][1]
            print(f"{kind:10s} gate {status} ({'ok' if ok else 'WRONG, expected ' + want_gate}); readable {res['S'][0]}; "
                  f"use {u[0]:+.3f} ({u[1]:+.3f} to {u[2]:+.3f}; P {u[3]})")
            for sid, v in want.items():
                m = D.measure(sid, recs, rng, nb)
                got = D.verdict(sid, status, m)
                ok = got == v
                bad += not ok
                print(f"    {sid:4s} {D.fmt_b(m, {s[0]: s[5] for s in D.STATEMENTS}[sid])}: {got} "
                      f"({'ok' if ok else 'WRONG, expected ' + v})")
    print("all as expected" if not bad else f"{bad} unexpected")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
