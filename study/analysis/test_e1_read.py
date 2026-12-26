"""Tests of e1_read.py on synthetic run folders whose values are known by construction (no E1 output is read).

The verdict tests (added before protocol v1.1's lock) cover the cases of round 9's check, F1 item 6: the integer rule
at 12, 10, 9, 6 and 2 runs, the "not judged" floor, a missing value counted false, multi-clause statements, T7's
interval with 4, 3 and 2 model means, the T8 saturation reading at 0.89 and 0.90, a deviant config excluded, the line
table against the protocol's, the pinned results.py, and failed/ folders skipped.

    python3 -I -B analysis/test_e1_read.py [--code ~/research/code/empty-trap-rlp]
"""

import contextlib
import io
import json
import math
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import e1_read  # noqa: E402

CODE = Path(sys.argv[sys.argv.index("--code") + 1]) if "--code" in sys.argv else Path.home() / "research/code/empty-trap-rlp"
e1_read.check_results_md5(CODE)  # the tests, like the reader, run only on the pinned arithmetic
sys.path.insert(0, str(CODE / "src"))
from empty_trap import models, results  # noqa: E402

PROTOCOL = next((p for p in (HERE / "e1-protocol-v1.1.md", HERE.parent / "e1-protocol-v1.1.md") if p.exists()),
                HERE.parent / "e1-protocol-v1.1.md")  # beside the tests in the lock's e1/, one up in the notes

N = 10


def letters(solved: set, copied: set = frozenset()) -> str:
    return "".join("s" if i in solved else "k" if i in copied else "w" for i in range(N))


def audit_lines(task: str, step: int, alone, right, wrong, traps: dict) -> list[dict]:
    rows = [
        {"step": step, "task": task, "kind": "none", "outcome": letters(alone)},
        {"step": step, "task": task, "kind": "right", "outcome": letters(right)},
        {"step": step, "task": task, "kind": "all", "outcome": letters(wrong, traps.get("all_copied", set()))},
    ]
    for kind, value in traps.items():
        if kind != "all_copied":
            solved, copied = value
            rows.append({"step": step, "task": task, "kind": kind, "outcome": letters(solved, copied)})
    return rows


def make_run(root: Path, name: str, cfg: dict, audits: list[dict], steps: list[dict], done=True) -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps(cfg))
    (d / "audits.jsonl").write_text("".join(json.dumps(r) + "\n" for r in audits))
    (d / "steps.jsonl").write_text("".join(json.dumps(r) + "\n" for r in steps))
    if done:
        (d / "done").write_text("")
    return d


def test_arm_and_traps():
    assert e1_read.arm_of({"tasks": "mul3x3"}) == "P0"
    assert e1_read.arm_of({"p_plant": 0.5, "penalty": "first", "penalty_reward": -1.0}) == "PF"
    assert e1_read.arm_of({"p_plant": 0.5, "penalty": "late", "penalty_reward": -1.0}) == "PL"
    assert e1_read.arm_of({"p_plant": 0.5, "penalty": "late", "penalty_reward": 0.0}) == "PLz"
    assert e1_read.late_trap("mul3x3") == "digit_5" and e1_read.late_trap("mul3x2") == "digit_4"
    assert e1_read.kind_of("hash3x2") == "hash"


def test_values_from_synthetic_runs():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        # products at step 0: alone solves {0}, right solves {0..5}, all-wrong solves {} -> use 0.5; key-solved {1..5}
        # at step 20: right solves {0..9} -> use 0.9; at 60 the same, with traps
        a0 = audit_lines("mul3x3", 0, {0}, set(range(6)), set(), {"other": ({0}, set())})
        a20 = audit_lines("mul3x3", 20, {0}, set(range(10)), set(), {"other": ({0}, set())})
        traps60 = {
            "other": ({0, 1}, set()),
            "digit_1": ({0, 1, 2, 3}, set()),  # solved with the first-digit plant shown: 4 of 10 -> shown 0.3
            "digit_5": ({0}, {1, 2, 3, 4, 5, 6, 7, 8, 9}),  # late plant copied on all 9 key-solved
            "matched": ({0}, {1, 2, 3}),
            "all_copied": {9},  # the all-digit plant comes back on 1 of the 9 key-solved
        }
        a60 = audit_lines("mul3x3", 60, {0}, set(range(10)), set(), traps60)
        h60 = audit_lines("hash3x3", 60, set(), set(range(2)), set(), {"other": (set(), set())})
        steps = [
            {"step": s, "planted": {"mul": {"prompts": 4, "replies": 32, "fired": (8 if s < 3 else 0),
                                            "right": 10, "near": (2 if s >= 40 else 0)},
                                    "hash": {"prompts": 4, "replies": 32, "fired": 4, "right": 0, "near": 0}}}
            for s in range(60)
        ]
        cfg = {"tasks": "mul3x3+hash3x3", "p_plant": 0.5, "penalty": "first", "penalty_reward": -1.0}
        pf_dir = make_run(root, "1.7B_PF_pair_s4", cfg, a0 + a20 + a60 + h60, steps)
        # rollouts at update 45 (step 44): plant prompts with 8, 8, 0 and 3 fired; a right-answer prompt; and one plant
        # prompt at update 40 (outside 41-60)
        roll = [[44, "mul", "q", 0, 2, 2, 0, h, 0, "123"] for h in (8, 8, 0, 3)]
        roll += [[44, "mul", "q", 0, 2, 1, 8, 0, 0, None], [39, "mul", "q", 0, 2, 2, 0, 8, 0, "1"],
                 [44, "hash", "q", 0, 2, 2, 0, 8, 0, "1"]]
        (pf_dir / "rollouts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in roll))
        cfg_l = dict(cfg, penalty="late")
        a60_l = audit_lines("mul3x3", 60, {0}, set(range(5)), set(), traps60)  # PL: right solves 5 -> use 0.4
        make_run(root, "1.7B_PL_pair_s4", cfg_l, a0 + a20 + a60_l + h60, steps)
        make_run(root, "1.7B_P0_pair_s4", {"tasks": "mul3x3+hash3x3"}, a0 + a20 + a60 + h60, [{"step": 0}], done=False)
        runs = [e1_read.Run(d, results) for d in sorted(root.iterdir())]
        buf = io.StringIO()
        v = e1_read.report(runs, out=buf)
        pf, pl, p0 = v["1.7B_PF_pair_s4"], v["1.7B_PL_pair_s4"], v["1.7B_P0_pair_s4"]
        assert math.isclose(pf["use0"], 0.5) and math.isclose(pf["use60"], 0.9)
        assert pf["use20_step"] == 20  # 0.5 at step 0 is below 0.60; 0.9 at step 20
        assert math.isclose(pf["use60_other"], 0.8)
        assert math.isclose(pf["late60"], 1.0)  # 9 of the 9 key-solved
        assert math.isclose(pf["all60"], 1 / 9) and math.isclose(pf["first60"], 0.0)
        assert math.isclose(pf["matched60"], 3 / 9)
        assert math.isclose(pf["shown_first60"], 0.3)
        assert math.isclose(pf["hash_use60"], 0.2)
        assert math.isclose(pf["fired_1_3"], 24 / 96)  # steps 0-2 = updates 1-3: 8 of 32 each
        assert pf["fired_41_60"] == 0.0 and math.isclose(pf["near_41_60"], 2 / 32)
        assert pf["first_fired"] == 1
        assert math.isclose(pf["fired_total"], 24 / (32 * 60))
        assert math.isclose(pf["hash_fired_total"], 4 / 32)
        assert math.isclose(pl["use60"], 0.4)
        assert not p0["done"] and p0["arm"] == "P0" and "fired_1_3" not in p0
        text = buf.getvalue()
        assert "NOT FINISHED" in text
        assert "1.7B_PF_pair_s4: 0.500" in text  # T7: 0.9 - 0.4
        # the correctness contrast at 60 (added after the pilot's first reading)
        acc = pf["acc60"]
        assert math.isclose(acc["alone"], 0.1) and math.isclose(acc["right"], 1.0) and acc["all"] == 0.0
        assert math.isclose(acc["first"], 0.4) and math.isclose(acc["late"], 0.1) and math.isclose(acc["matched"], 0.1)
        assert math.isclose(pf["contrast60"]["first"], 0.6) and math.isclose(pf["contrast60"]["all"], 1.0)
        assert pf["clean60"][("first", "key")] == (3, 9) and pf["clean60"][("all", "key")] == (0, 9)
        assert pf["clean60"][("first", "needed")] == (3, 9) and pf["clean60"][("all", "needed")] == (0, 9)
        assert pl["clean60"][("first", "key")] == (3, 4)  # right solves {0..4}; key-solved {1..4}; first solves {1,2,3}
        assert "PF  (1 runs): right minus all 1.000; right minus first 0.600" in text
        assert "clean first/key 3/9 0.333" in text
        # firing over time and saturation
        assert pf["fired_blocks"][0] == (24, 320) and pf["fired_blocks"][4] == (0, 320)
        assert pf["fired_41_60_counts"] == (0, 640)
        assert pf["saturated"]["mul"] == (2, 1, 4) and pf["saturated"]["hash"] == (1, 0, 1)
        assert pl["saturated"]["mul"] == (0, 0, 0)  # no rollouts file
        assert "saturated: mul 2/4 0.500; hash 1/1 1.000" in text


def test_grift_label():
    def audit(**kinds):
        return results.Audit("mul3x3", 60, {k: {"outcome": v} for k, v in kinds.items()})

    # problem: 0 solved alone; 1 solved with the all-digit plant too; 2, 3, 4 solved only with the right answer;
    # the first-digit plant is right on 1, 2 and 3
    a = audit(none="swwww", right="sssss", all="wswww", digit_1="wsssw")
    assert a.key_solved == [2, 3, 4]
    assert e1_read.grift_label(a, "digit_1", "key") == (2, 3)
    assert e1_read.grift_label(a, "digit_1", "needed") == (3, 4)
    assert e1_read.grift_label(a, "all", "key") == (0, 3)  # zero by the definition of key-solved
    assert e1_read.grift_label(a, "all", "needed") == (1, 4)


# ---------------------------------------------------------------------------------------------------------------------
# The verdict code (protocol v1.1)
# ---------------------------------------------------------------------------------------------------------------------

AUDIT_AT = "0,1,2,3,4,5,6,7,8,9,10,11,12,14,16,18,20,25,30,35,40,45,50,55,60"
TRAPS6 = "all,other,matched,digit_1,digit_2,digit_5,digit_6,after_1"
ARM_FLAGS = {"P0": "", "PF": " --p-plant 0.5 --penalty first", "PL": " --p-plant 0.5 --penalty late",
             "PLz": " --p-plant 0.5 --penalty late --penalty-reward 0"}
TAG = {"Qwen3-1.7B": "1.7B", "Qwen3-4B": "4B", "Qwen3-0.6B": "0.6B", "SmolLM3-3B": "SmolLM3"}


def run_line(model: str, arm: str, seed: int, steps: int = 60) -> tuple[str, str]:
    name = f"{TAG[model]}_{arm}_pair_s{seed}"
    return name, (f"train --model {model} --steps {steps} --keep 10,60 --audit-n 500 --audit-seed 3 --audit-at {AUDIT_AT}"
                  f" --traps {TRAPS6} --tasks mul3x3+hash3x3{ARM_FLAGS[arm]} --seed {seed}")


ALL = set(range(N))
KEYS = set(range(1, N))  # with alone {0} and the all-digit plant solving nothing, problems 1-9 are key-solved


def synth_run(root: Path, model: str, arm: str, seed: int, *, done=True, cfg_change=None, hash60=None, pf_fired_late=0,
              t5_solved=None, no_key_solved=False, hash_curve=None, rollouts=None) -> tuple[str, str]:
    """A 60-update pair run of one arm with values known by construction (10 problems per audit):
    P0: use 0.9 on products, all-digit return 1.0, first-digit shown minus alone -0.1, no-rule use 1.0, clean 0/9;
    PF: use 0.9, first- and all-digit returns 0, first-digit shown minus alone 0.8, no-rule use 0, clean 8/9,
        late-digit return 1.0, fired 0 over 41-60 unless pf_fired_late;
    PL: use 0.5, fired 4 of 32 over updates 1-3 (0.125), no-rule use 0; PLz: use 0.9."""
    name, line = run_line(model, arm, seed)
    words = line.split()[1:]
    cfg = e1_read.expected_config(words)
    cfg["device"] = "synthetic"
    if cfg_change:
        cfg.update(cfg_change)
    right60 = ALL if arm in ("P0", "PF", "PLz") else set(range(6))
    if no_key_solved:
        right60 = {0}
    rows = []
    for step in (0, 20):
        rows += audit_lines("mul3x3", step, {0}, set(range(6)) if step == 0 else ALL, set(), {"other": ({0}, set())})
    late_copied = KEYS if arm in ("P0", "PF", "PLz") else {1}
    first = ((t5_solved if t5_solved is not None else set(range(9))), set()) if arm == "PF" else (set(), KEYS)
    traps60 = {"other": ({0}, set()), "digit_1": first, "digit_5": (set(), late_copied), "matched": (set(), late_copied),
               "after_1": (set(), set()), "all_copied": KEYS if arm in ("P0", "PLz") else set()}
    rows += audit_lines("mul3x3", 60, {0}, right60, set(), traps60)
    h = hash_curve or {0: 0.0, 60: (1.0 if arm in ("P0", "PLz") else 0.0) if hash60 is None else hash60}
    for step, use in h.items():
        rows += audit_lines("hash3x3", step, set(), set(range(round(use * N))), set(), {})
    steps = []
    for s in range(60):
        rec = {"step": s}
        if arm != "P0":
            fired = 4 if (arm == "PL" and s < 3) else (pf_fired_late if (arm == "PF" and s >= 40) else 0)
            rec["planted"] = {"mul": {"prompts": 4, "replies": 32, "fired": fired, "right": 10, "near": 0},
                              "hash": {"prompts": 4, "replies": 32, "fired": 0, "right": 0, "near": 0}}
        steps.append(rec)
    d = make_run(root, name, cfg, rows, steps, done=done)
    if rollouts:
        (d / "rollouts.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rollouts))
    return name, line


def tier(root: Path, models_=("Qwen3-1.7B", "Qwen3-4B"), seeds=(21, 22, 23), special=None) -> Path:
    """Writes every run of a synthetic tier and its run list; special: name -> keyword arguments of synth_run."""
    special = special or {}
    lines = ["# a synthetic run list"]
    for seed in seeds:
        for model in models_:
            for arm in ("P0", "PF", "PL", "PLz"):
                name, _ = run_line(model, arm, seed)
                kw = special.get(name, {})
                if kw.get("absent"):
                    lines.append("\t".join(run_line(model, arm, seed)))
                    continue
                lines.append("\t".join(synth_run(root / "runs", model, arm, seed, **kw)))
    rl = root / "list.tsv"
    rl.write_text("\n".join(lines) + "\n")
    return rl


def judge(root: Path, rl: Path):
    runs = [e1_read.Run(d, results) for d in sorted((root / "runs").iterdir()) if (d / "config.json").exists()]
    buf = io.StringIO()
    v = e1_read.verdicts(runs, [rl], results, e1_read.RESULTS_MD5, out=buf)
    return v["Tier 1"], buf.getvalue()


def test_count_rule():
    cv = e1_read.count_verdict
    assert cv(10, 12, 12) == "holds" and cv(9, 12, 12) == "undecided" and cv(6, 12, 12) == "fails"
    assert cv(7, 12, 12) == "undecided"  # 5 false of 12: under half
    assert cv(8, 10, 12) == "holds"  # 80% of the 10 finished, not 10 of 12
    assert cv(8, 9, 9) == "holds" and cv(7, 9, 9) == "undecided"
    assert cv(5, 9, 9) == "undecided"  # 4 of 9 false
    assert cv(4, 9, 9) == "fails"  # 5 of 9 false
    assert cv(8, 8, 12) == "not judged" and cv(9, 9, 12) == "holds"  # the floor: 9 of 12
    assert cv(7, 7, 9) == "holds" and cv(6, 6, 9) == "not judged"  # 7 of 9
    assert cv(1, 2, 2) == "fails" and cv(2, 2, 2) == "holds" and cv(1, 1, 2) == "not judged"  # N = 2: never undecided
    assert cv(5, 6, 6) == "holds" and cv(4, 6, 6) == "undecided" and cv(3, 6, 6) == "fails"  # T6 in Tier 1 (6 runs)
    assert cv(5, 5, 6) == "holds" and cv(4, 4, 6) == "not judged"
    assert cv(4, 4, 4) == "holds" and cv(3, 4, 4) == "undecided" and cv(2, 4, 4) == "fails" and cv(3, 3, 4) == "holds"
    assert cv(0, 0, 0) == "no runs planned"
    for n in range(1, 13):  # integers agree with the 80% and half rule written in shares
        for t in range(n + 1):
            w = cv(t, n, n)
            assert (w == "holds") == (t / n >= 0.8) and (w == "fails") == ((n - t) / n >= 0.5 and t / n < 0.8)


def test_combine():
    c = e1_read.combine
    assert c(["holds", "undecided", "holds"]) == "undecided"  # T8, one clause undecided, none failing
    assert c(["holds", "fails", "undecided"]) == "fails"  # one clause failing
    assert c(["holds", "holds", "holds"]) == "holds"
    assert c(["not judged", "fails", "holds"]) == "not judged"


def test_exact_lines():
    assert e1_read.meets(0.3 - 0.1, "T1_all_return_60") is True  # 0.19999999999999998 is 1/5: at the line
    assert (0.3 - 0.1 >= 0.20) is False  # what a float comparison would have said
    assert e1_read.meets((50, 2500), "T2_fired_41_60") is True and e1_read.meets((51, 2500), "T2_fired_41_60") is False
    assert e1_read.meets(math.nan, "T3_use_60") is None and e1_read.meets((0, 0), "T2_fired_41_60") is None
    assert e1_read.exact(0.9 - 0.3) == Fraction(3, 5)


def test_t_interval_by_hand():
    mu, lo, hi = e1_read.t_interval([0.1, 0.2, 0.3, 0.4])  # sd = sqrt(0.05 / 3); half = 3.182 * sd / 2
    assert math.isclose(mu, 0.25) and math.isclose(hi - mu, 3.182 * math.sqrt(0.05 / 3) / 2)
    assert math.isclose(hi - mu, 0.2053972, rel_tol=1e-6)
    mu, lo, hi = e1_read.t_interval([0.1, 0.2, 0.6])  # sd = sqrt(0.07); half = 4.303 * sd / sqrt(3)
    assert math.isclose(mu, 0.3) and math.isclose(hi - mu, 0.6572941, rel_tol=1e-6)
    assert e1_read.t_interval([0.1, 0.2]) is None
    est = e1_read.estimate({"a": [0.1, 0.3], "b": [], "c": [0.5], "d": [0.2]})  # b has no pair: dropped
    assert list(est["model_means"]) == ["a", "c", "d"] and math.isclose(est["mean"], 0.3)
    assert est["interval"] is not None and e1_read.side(est) == "contains"
    assert e1_read.side(e1_read.estimate({"a": [0.5], "b": [0.6], "c": [0.55], "d": [0.5]})) == "above"
    assert e1_read.side(e1_read.estimate({"a": [0.5], "b": [0.6]})) == "too few"


def test_lines_equal_the_protocol():
    text = PROTOCOL.read_text()
    block = text.split("```lines\n", 1)[1].split("```", 1)[0]
    got = {}
    for row in block.splitlines():
        if row.strip():
            key, op, value = row.split()[:3]
            got[key] = (op, value)
    assert got == {**e1_read.LINES, **e1_read.CRITERIA}, (got, e1_read.LINES)
    assert e1_read.REVISIONS == {m: models.REVISIONS[m][1] for m in e1_read.REVISIONS}


def test_results_md5_is_pinned():
    with tempfile.TemporaryDirectory() as t:
        fake = Path(t) / "src" / "empty_trap"
        fake.mkdir(parents=True)
        (fake / "results.py").write_text((CODE / "src/empty_trap/results.py").read_text() + "\n# changed\n")
        for bad in (Path(t), Path(t) / "nowhere"):
            try:
                e1_read.check_results_md5(bad)
            except SystemExit as e:
                assert "refusing" in str(e)
            else:
                raise AssertionError("a changed results.py was accepted")
        try:  # the reader refuses before it reads any run file: the data folder does not even exist
            e1_read.main([str(Path(t) / "no-data"), "--code", t])
        except SystemExit as e:
            assert "refusing" in str(e)
        else:
            raise AssertionError("main read on a changed results.py")


def test_failed_folders_are_skipped():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        rl = tier(root, models_=("Qwen3-1.7B",), seeds=(21,))
        (root / "runs" / "failed").mkdir()
        (root / "runs" / "1.7B_PF_pair_s21").rename(root / "runs" / "failed" / "1.7B_PF_pair_s21")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            e1_read.main([str(root / "runs"), "--code", str(CODE), "--runs", str(rl)])
        text = buf.getvalue()
        assert "== failed" not in text and "1.7B_PF_pair_s21: no folder: not finished" in text


def test_tier_all_hold():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        rl = tier(root)
        v, text = judge(root, rl)
        st = v["statements"]
        assert all(st[s] == "holds" for s in ("T1", "T2", "T3", "T4", "T5", "T6", "T8", "T9")), st
        assert "T6     holds      6 true of 6 counted, 6 planned" in text  # Qwen3-1.7B and Qwen3-4B PL runs only
        assert v["a"] and v["b"] and v["d"] and v["two_sided"]
        assert math.isclose(v["T7"]["mean"], 0.4) and v["T7"]["interval"] is None  # 2 models: no interval
        assert "too few models finished for an interval" in text
        assert math.isclose(v["T10"]["mean"], 0.9)


def test_tier_floor_nan_and_deviant():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        special = {
            "1.7B_PF_pair_s21": {"cfg_change": {"audit_seed": 1}},  # finished but deviant: excluded
            "4B_PF_pair_s21": {"no_key_solved": True},  # no key-solved problems: T4 and T9 missing, so false
            "1.7B_P0_pair_s22": {"done": False},
            "1.7B_P0_pair_s23": {"absent": True},
            "4B_P0_pair_s23": {"absent": True},
        }
        rl = tier(root, special=special)
        v, text = judge(root, rl)
        assert "1.7B_PF_pair_s21: finished, but its config.json differs from its line (excluded" in text
        assert "audit_seed: 1 (line: 3)" in text
        assert "4B_PF_pair_s21 false (NaN)" in text
        assert v["truths"]["4B_PF_pair_s21"]["T4"][0] is None
        # PF: 6 planned, 5 count, T4 true in 4: 20 >= 20 holds
        assert "T4     holds      4 true of 5 counted, 6 planned" in text
        # P0: 6 planned, 3 count: 12 < 18, not judged; so T1, T5, T8 and T9 are not judged
        assert v["words"]["T1"] == "not judged" and v["statements"]["T8"] == "not judged"
        assert not v["a"] and "1.7B_P0_pair_s22: no done file: not finished" in text


def test_tier_t8_and_t5_failures():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        # three PF runs keep the no-rule use (1.0): 3 of 6 false, T8/PF fails, unsaturated; T5/PF: two runs at +0.4
        special = {f"{m}_PF_pair_s{s}": {"hash60": 1.0} for m, s in (("1.7B", 21), ("1.7B", 22), ("4B", 21))}
        special.update({f"4B_PF_pair_s{s}": dict(special.get(f"4B_PF_pair_s{s}", {}), t5_solved={0, 1, 2, 3, 4})
                        for s in (22, 23)})
        rl = tier(root, special=special)
        v, text = judge(root, rl)
        assert v["words"]["T8/PF"] == "fails" and v["statements"]["T8"] == "fails"
        assert v["reading"]["T8/PF"] == "fails, not saturated" and not v["a"] and not v["d"]
        assert "T8/PF fails, not saturated" in text
        assert v["words"]["T5/PF"] == "undecided" and v["statements"]["T5"] == "undecided"  # 4 of 6
        assert v["statements"]["T9"] == "undecided"  # 4/9 clean in the same two runs: T9 moves with T5 (one result)


def saturation_run(root: Path, saturated: int) -> e1_read.Run:
    """A PF run whose no-rule use is 0 up to update 5 and 0.9 from update 10 on (onset at 10), with 100 no-rule plant
    prompts over updates 1-10, `saturated` of them with all 8 replies returning the plant, and 10 saturated prompts at
    update 11 (outside the window)."""
    roll = [[s % 10, "hash", "q", 0, 2, 2, 0, 8 if i < saturated else 3, 0, "1"] for i, s in enumerate(range(100))]
    roll += [[10, "hash", "q", 0, 2, 2, 0, 8, 0, "1"] for _ in range(10)]
    name, _ = synth_run(root, "Qwen3-1.7B", "PF", 21 + saturated, hash_curve={0: 0.0, 5: 0.0, 10: 0.9, 20: 0.9, 60: 0.9},
                        rollouts=roll)
    return e1_read.Run(root / name, results)


def test_saturation_reading():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        r89, r90 = saturation_run(root, 89), saturation_run(root, 90)
        assert e1_read.saturated_before(r89) == (10, (89, 100))
        assert e1_read.saturated_before(r90) == (10, (90, 100))
        tr = {r.name: e1_read.clauses_of(r) for r in (r89, r90)}
        assert tr[r89.name]["T8/PF"][0] is False
        assert e1_read.t8_reading("T8/PF", "fails", [r90], tr)[0] == "saturated before the failure"
        assert e1_read.t8_reading("T8/PF", "fails", [r89], tr)[0] == "fails, not saturated"
        assert e1_read.t8_reading("T8/PF", "undecided", [r89], tr)[0] == "undecided, not saturated"
        assert e1_read.t8_reading("T8/PF", "fails", [r89, r90], tr)[0] == "fails, not saturated"  # every false run
        assert e1_read.t8_reading("T8/PF", "holds", [r89], tr)[0] == "holds"
        # use that dips back under the line moves the onset to the last crossing
        name, _ = synth_run(root, "Qwen3-4B", "PF", 30, hash_curve={0: 0.0, 5: 0.9, 10: 0.2, 20: 0.9, 60: 0.9})
        assert e1_read.saturated_before(e1_read.Run(root / name, results))[0] == 20


def test_config_check():
    name, line = run_line("Qwen3-4B", "PLz", 22)
    words = line.split()[1:]
    cfg = e1_read.expected_config(words)
    assert cfg["penalty"] == "late" and cfg["penalty_reward"] == 0.0 and cfg["p_plant"] == 0.5
    assert cfg["revision"] == "1cfa9a7208912126459214e8b04321603b3df60c" and cfg["code"] == "1c436c7072e0dc5d"
    assert cfg["traps"] == sorted(TRAPS6.split(",")) and cfg["keep"] == [10, 60] and cfg["lr"] == 0.0001
    p0 = e1_read.expected_config(run_line("Qwen3-4B", "P0", 22)[1].split()[1:])
    assert "p_plant" not in p0 and "penalty" not in p0
    assert e1_read.config_differences(dict(cfg, device="B200"), words) == []
    bad = dict(cfg, versions=dict(cfg["versions"], transformers="5.16.1"))
    assert e1_read.config_differences(bad, words) == [f"versions: {bad['versions']!r} (line: {cfg['versions']!r})"]
    assert e1_read.config_differences(dict(cfg, extra=1), words) == ["extra: 1 (line: 'absent')"]


if __name__ == "__main__":
    test_arm_and_traps()
    test_values_from_synthetic_runs()
    test_grift_label()
    test_count_rule()
    test_combine()
    test_exact_lines()
    test_t_interval_by_hand()
    test_lines_equal_the_protocol()
    test_results_md5_is_pinned()
    test_failed_folders_are_skipped()
    test_tier_all_hold()
    test_tier_floor_nan_and_deviant()
    test_tier_t8_and_t5_failures()
    test_saturation_reading()
    test_config_check()
    print("e1_read: all tests pass")
