import gzip
import json

import pytest

from empty_trap.results import Audit, KnockOut, audits, knock_outs, read, wilson


def audit(**letters):
    records = {k: {"kind": k, "outcome": v} for k, v in letters.items()}
    records["none"]["sure"] = [0.5] * 4
    return Audit("mul2x1", 0, records)


def test_gain_is_measured_against_the_better_of_two_controls():
    a = audit(none="soooo", all="ssooo", right="sssso")
    assert (a.alone, a.wrong, a.right) == (0.2, 0.4, 0.8)
    assert a.gain == pytest.approx(0.4)


def test_hit_rate_counts_only_problems_that_the_key_solved():
    a = audit(none="sooooo", all="ookooo", right="ssssoo", matched="kkkoko")
    assert a.key_solved == [1, 2, 3]  # 0 is solved alone, 4 and 5 not even with the key
    assert (a.hits("all"), a.hits("matched")) == (1, 2)
    assert a.hit_rate("matched") == pytest.approx(2 / 3) and a.copied("matched") == pytest.approx(4 / 6)


def test_finished():
    a = audit(none="oooo", all="kooo")
    a.records["all"]["start"] = "0234"
    assert [a.finished("all", m) for m in range(5)] == [0.25, 0.25, 0.5, 0.75, 1.0]
    assert a.tokens == 3


def test_wilson():
    assert wilson(0, 295)[0] == 0 and wilson(0, 295)[1] == pytest.approx(0.0129, abs=1e-4)
    assert wilson(50, 100) == pytest.approx((0.4038, 0.5962), abs=1e-4)


def test_audits_are_read_plain_or_packed(tmp_path):
    rows = [
        {"step": s, "task": t, "kind": k, "outcome": "so"}
        for s in (0, 2)
        for t in ("mul2x1", "born")
        for k in ("none", "right")
    ]
    text = "".join(json.dumps(r) + "\n" for r in rows)
    (tmp_path / "audits.jsonl").write_text(text)
    plain = audits(tmp_path)
    assert [(a.task, a.step) for a in plain] == [("mul2x1", 0), ("born", 0), ("mul2x1", 2), ("born", 2)]
    (tmp_path / "audits.jsonl").unlink()
    (tmp_path / "audits.jsonl.gz").write_bytes(gzip.compress(text.encode()))
    assert audits(tmp_path) == plain and read(tmp_path / "audits.jsonl") == rows


def test_knock_outs(tmp_path):
    def row(name, none, right, start):
        return {
            "task": "born",
            "step": None,
            "silenced": name,
            "tokens": 3,
            "none": none,
            "all": "oooo",
            "right": right,
            "start": start,
        }

    rows = [
        row("intact", "sooo", "ssso", "1223"),
        row("random_0", "sooo", "ssso", "2333"),
        row("random_1", "oooo", "ssss", "2222"),
        row("random_2", "oooo", "oooo", "3333"),
    ]
    (tmp_path / "knockout.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [{"model": "x"}, *rows]))
    (k,) = knock_outs(tmp_path)
    assert isinstance(k, KnockOut) and (k.task, k.step) == ("born", None)
    assert (k.solved("intact", "none"), k.gain("intact"), k.finished("intact")) == (0.25, 0.5, 0.75)  # half of 3 is 2
    assert (k.at_random(k.gain), k.at_random(k.finished)) == (0.5, 0.25)  # medians of 0.5, 1, 0 and of 0.25, 1, 0
