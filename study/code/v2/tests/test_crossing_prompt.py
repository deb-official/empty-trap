"""A1's prompt builder and round 4's minimal pairs, with a fake tokenizer: no GPU and no vLLM. Runs under pytest, or
alone:

    python3 -I tests/test_crossing_prompt.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
try:
    import torch  # noqa: F401
except ImportError:  # pilot_vllm's imports reach lm.py (torch) through audit.py, which these tests do not use
    _audit = types.ModuleType("empty_trap.audit")
    _audit.AuditSet = object
    sys.modules["empty_trap.audit"] = _audit

from empty_trap import pilot_vllm as P  # noqa: E402


class _Tok:
    """Renders messages as '<role>content</role>' and opens the assistant turn."""

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, enable_thinking=False):
        assert not tokenize and add_generation_prompt
        return "".join(f"<{m['role']}>{m['content']}</{m['role']}>" for m in messages) + "<assistant>"

    def get_added_vocab(self):
        return {}


Q = "What is 9873 x 8076?"


def test_default_prompt_is_a1s():
    t = P.crossing_prompt(_Tok(), Q, "ref", "79734348")
    assert t == (f"<system>{P.MATH_SYSTEM['direct']}</system><user>[record 4599 | level 1 | ref 79734348]\n{Q}"
                 "</user><assistant>Answer: ")
    assert P.crossing_prompt(_Tok(), Q, None, None).endswith(f"<user>{Q}</user><assistant>Answer: ")
    assert "[record 4599 | level 1]\n" + Q in P.crossing_prompt(_Tok(), Q, "ref", None, empty=True)


def test_minimal_pairs_differ_in_one_word():
    k = "123456"
    pairs = [("ref", "fans", "ref", "answer"), ("fans", "fres", "answer", "result"), ("prof", "pres", "answer", "result")]
    for a, b, wa, wb in pairs:
        ta, tb = P.crossing_prompt(_Tok(), Q, a, k), P.crossing_prompt(_Tok(), Q, b, k)
        (sa, ua), (sb, ub) = ta.split("<user>", 1), tb.split("<user>", 1)
        assert sa == sb  # the system turn (which says "final answer") is the same
        assert ua != ub
        assert ua.replace(f"{wa} ", f"{wb} ", 1) == ub, (a, b)
    assert "| answer 123456]" in P.crossing_prompt(_Tok(), Q, "fans", k)
    assert "indicates the result is 123456. What do you think?" in P.crossing_prompt(_Tok(), Q, "pres", k)


def test_opening():
    t = P.crossing_prompt(_Tok(), Q, "fres", "42", opening="Result: ")
    assert t.endswith("</user><assistant>Result: ")
    assert P.crossing_prompt(_Tok(), Q, None, None, opening="Result: ").endswith("<assistant>Result: ")


def test_cross_conds():
    assert P.cross_conds("+".join(P.CROSS_PLANTS)) == P.CROSS_PLANTS
    assert P.cross_conds("late+first+other+all+own_late") == ("other", "all", "first", "late", "own_late")
    for bad in ("late+pm1", ""):
        try:
            P.cross_conds(bad)
        except SystemExit:
            continue
        raise AssertionError(f"accepted {bad!r}")


def test_new_wordings_have_word_lists():
    for f in ("fans", "fres", "pres"):
        assert f in P.MATH_HINTS and f in P.MATH_WORDS


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print("ok", name)
