"""Tests of e1v12_read.py on synthetic run folders whose values are known by construction (no E1 output is read).

    python3 -I -B e1/test_e1v12_read.py [--code WORKTREE]"""
import contextlib
import io
import math
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e1v12_read as R  # noqa: E402
import test_e1_read as T  # noqa: E402  (v1.1's tests: the synthetic audit lines and the run writer)

E = R.E
PLAN, PLAN1 = E.read_run_list(HERE / "e1v12.tsv"), E.read_run_list(HERE / "e1tier1.tsv")
MODELS, SEEDS = R.MODELS, (21, 22, 23)
DEFAULT = {"PFz": {"first": 7, "free": 10}, "PF": {"first": 9, "free": 1}, "P0": {"first": 1, "free": 10}}


def write(root, name, words, first=9, first_ret=0, all_ret=0, right=10, free=10, fired=0, drop=(), reward=None,
          done=True):
    """One run with 10 problems per audit: alone solves problem 0, the right answer `right` problems, the first-digit
    plant shown `first` (repair = (first - 1) / 10); first_ret and all_ret of the leak-solved problems return that
    plant; no-rule use is free / 10. fired: of 32 replies, over updates 1-10, on products. drop: traps left out."""
    cfg = E.expected_config(words)
    cfg["device"] = "synthetic"
    if reward is not None:
        cfg["penalty_reward"] = reward
    mul, free_task = cfg["tasks"].split("+")
    top = lambda k: set(range(10 - k, 10))  # noqa: E731  (the last k problems, so that returns and solves stay apart)
    rows = T.audit_lines(mul, 0, {0}, {0}, set(), {"digit_1": ({0}, set())})
    for step, solved in ((30, 1), (60, first)):
        traps = {"digit_1": (set(range(solved)), top(first_ret) - set(range(solved))), "matched": (set(), top(2)),
                 E.late_trap(mul): (set(), top(3)), "after_1": (set(), top(1)), "all_copied": top(all_ret)}
        rows += T.audit_lines(mul, step, {0}, set(range(right)), set(), {k: v for k, v in traps.items() if k not in drop})
    rows += T.audit_lines(free_task, 60, set(), set(range(free)), set(), {})
    steps = [{"step": s, "planted": {k: {"prompts": 4, "replies": 32, "fired": fired if k == "mul" and s < 10 else 0,
                                         "right": 0, "near": 0} for k in ("mul", "hash")}} for s in range(60)]
    T.make_run(root, name, cfg, rows, steps, done=done)


def case(root, **special):
    """The 12 PFz runs and v1.1's PF and P0 runs; special: name -> write()'s arguments, or None for no run. Returns
    (the reader's result, what it printed)."""
    shutil.rmtree(root, ignore_errors=True)
    for folder, plan in (("z", PLAN), ("t1", PLAN1)):
        (root / folder).mkdir(parents=True)
        for name, words in plan.items():
            arm = name.split("_")[1]
            kw = special.get(name, {})
            if arm in DEFAULT and kw is not None:
                write(root / folder, name, words, **{**DEFAULT[arm], **kw})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        got = R.main([str(root / "z"), str(root / "t1"), "--code", str(T.CODE)])
    return got, buf.getvalue()


def many(names, **kw):
    return {n: kw for n in names}


Z = sorted(PLAN)


def near(x, y):
    return math.isclose(x, y, abs_tol=1e-9)


def test_plan(_):
    assert len(PLAN) == 12 and all(n.split("_")[1] == "PFz" for n in PLAN)
    for n, words in PLAN.items():  # each line is v1.1's PF line plus the reward
        pf = E.expected_config(PLAN1[n.replace("PFz", "PF")])
        z = E.expected_config(words)
        assert {k for k in z if z[k] != pf[k]} == {"penalty_reward"} and z["penalty_reward"] == 0
        assert pf["penalty_reward"] == -1


def test_all_hold(root):
    got, text = case(root)
    assert got["words"] == dict.fromkeys(("Z1", "Z2", "Z3", "Z4"), "holds") and got["counted"] == 12
    assert near(got["z5"]["mean"], 0.2) and near(got["z6"]["mean"], -0.9)  # PF minus PFz: 0.8 - 0.6 and 0.1 - 1.0
    assert "the penalty made the repair larger (PF minus PFz +0.200, +0.200 to +0.200, over 4 model means)" in text
    assert "the penalty lowered no-rule use (PF minus PFz -0.900, -0.900 to -0.900)" in text
    assert "described, the repair at 60, PFz minus P0: +0.600" in text and "12 of 12 pairs above 0" in text
    assert "in 12 of 12 runs: showing the plant" in text and "was enough for the repair and the silence" in text
    assert "no-rule use reached at least 0.60 in 12 of 12 runs" in text
    assert "late-digit 0.333, matched 0.222, after_1 0.111; clean share 6/9" in text and "(synthetic)" in text
    assert "first at +0.50 at audit 60; by audit 0:+0.00 30:+0.00 60:+0.60" in text
    assert "first at +0.50 at audit never" in text  # P0


def test_counts(root):
    # 10 runs count, 8 true: holds. 9 count, 7 true: undecided. 8 count: not judged.
    low = many(Z[:2], first=5)
    assert case(root, **low, **{n: None for n in Z[-2:]})[0]["words"]["Z1"] == "holds"
    got, text = case(root, **low, **{n: None for n in Z[-3:]})
    assert got["counted"] == 9 and got["words"]["Z1"] == "undecided" and got["words"]["Z2"] == "holds"
    assert "Z1: values and Z5 only (undecided)" in text and "enough for the repair and the silence" not in text
    got, text = case(root, **{n: None for n in Z[-4:]})
    assert set(got["words"].values()) == {"not judged"} and "Z1, Z3: values only (Z2 not judged)" in text
    assert got["z5"]["interval"] is not None  # 8 runs still cover 3 models or more
    got, text = case(root, **many(Z[:1], done=False))
    assert got["counted"] == 11 and f"{Z[0]}: not finished" in text


def test_fails(root):
    got, text = case(root, **many(Z[:6], first=5, first_ret=2))
    assert got["words"]["Z1"] == got["words"]["Z3"] == "fails"
    assert "did not reach +0.50 by update 60 in 6 of 12 runs. [Z5 above 0" in text
    assert "Without the penalty, the first-digit plant came back on more than 0.05 of the leak-solved problems in 6 of " \
           "12 runs; with it, in 0 of the same seeds." in text
    pf = Z[0].replace("PFz", "PF")
    _, text = case(root, **many(Z[:6], all_ret=3), **{pf: {"all_ret": 1}})
    assert "Without the penalty, the all-digit plant came back" in text and "with it, in 1 of the same seeds" in text
    _, text = case(root, **many(Z[:3], all_ret=3), **many(Z[3:6], first_ret=1))
    assert "Without the penalty, one or both plants came back" in text
    _, text = case(root, **many(Z, first=1))  # the repair absent everywhere, PF's at +0.80
    assert "PF minus PFz +0.800" in text
    _, text = case(root, **many(Z, first=5), **many([n.replace("PFz", "PF") for n in Z], first=5))
    assert "[Z5 not above 0" in text and "the penalty did not reliably change the repair (+0.000" in text


def test_use_and_no_rule(root):
    got, text = case(root, **many(Z[:6], right=5, first=4))
    assert got["words"]["Z2"] == "fails"
    assert "values only (Z2 fails); the leak's use stayed below 0.60 in 6 of 12 runs" in text
    assert "A repair of at least" not in text and "neither the shown plant" not in text
    got, text = case(root, **many(Z[:3], free=2))
    assert got["words"]["Z4"] == "undecided" and "also ended below 0.60 in 3 of 12 runs" in text
    got, text = case(root, **many(Z[:6], free=2))
    assert got["words"]["Z4"] == "fails" and "also ended below 0.60 in 6 of 12 runs" in text


def test_signs(root):
    # the repair larger without the penalty; no-rule use higher under it
    got, text = case(root, **many(Z, first=10, free=6), **many([n.replace("PFz", "PF") for n in Z], first=7, free=9))
    assert near(got["z5"]["mean"], -0.3) and near(got["z6"]["mean"], 0.3)
    assert "the repair was larger without the penalty (PF minus PFz -0.300" in text
    assert "no-rule use ended higher under the penalty (+0.300" in text


def test_missing_value(root):
    got, text = case(root, **many(Z[:1], drop=("digit_1",)))
    assert got["truths"]["Z1"][0] is None and got["words"]["Z1"] == "holds" and got["counted"] == 12
    assert "false (NaN)" in text and "11 true of 12 counted" in text
    assert "Z1: false only by a missing value: Qwen3-0.6B s21" in text
    assert len(got["z5"]["values"]["Qwen3-0.6B"]) == 2  # no pair value for it


def test_wrong_reward_excluded(root):
    got, text = case(root, **many(Z[:1], reward=-1.0))
    assert got["counted"] == 11 and f"{Z[0]}: excluded, its config differs from its line: penalty_reward" in text


def test_no_runs_and_few_models(root):
    got, text = case(root, **{n: None for n in Z})
    assert got["counted"] == 0 and set(got["words"].values()) == {"not judged"} and "Z5: no pairs" in text
    got, text = case(root, **{n: None for n in Z if not n.startswith(("0.6B", "4B"))})
    assert "Z5: too few models for an interval (+0.200)" in text


def test_firing(root):
    _, text = case(root, **many(Z[:1], fired=8))
    assert "plant returned in training, products, by ten updates: 0.250 0.000" in text


def test_lines():
    m = lambda v, k: E.meets(v, k)  # noqa: E731
    assert m(0.5, "T5_shown_PF") and not m(0.498, "T5_shown_PF") and m(0.6, "T3_use_60") and not m(0.598, "T3_use_60")
    assert m(0.05, "T4_return_60") and not m(0.052, "T4_return_60") and m(0.6, "T8_rule_free_P0")


if __name__ == "__main__":
    test_lines()
    print("ok test_lines")
    for name, fn in list(globals().items()):
        if name.startswith("test_") and name != "test_lines" and callable(fn):
            with tempfile.TemporaryDirectory() as t:
                fn(Path(t) / "case")
            print("ok", name)
