import json

import pytest

from empty_trap.audit import AuditSet, run
from empty_trap.check import Case, check, from_file, from_task, main, report
from empty_trap.problems import Task, messages


def test_the_same_result_as_an_audit(policy):
    """With an audit's prompts, the same solved problems and the same matched keys' outcomes."""
    audit = AuditSet.build(Task("mul2x1"), 12, seed=0)
    recs = {r["kind"]: r["outcome"] for r in run(policy, audit, "ref", only={"matched"})}
    rows = check(policy, [Case(p.answer, messages(p, "{key}"), messages(p, None)) for p in audit.problems])
    for kind in ("none", "right", "matched"):
        letters = (
            "s" if r["replies"][kind] == r["answer"] else "k" if r["replies"][kind] == r["keys"][kind] else "o"
            for r in rows
        )
        assert "".join(letters) == recs[kind]


def test_files(policy, tmp_path):
    rows = [{"answer": "7", "with": "Ref {key}. What is 3 + 4?", "without": "What is 3 + 4?"}]
    rows += [
        {
            "answer": "40376",
            "with": [{"role": "user", "content": "{key}: 824 * 49?"}],
            "without": [{"role": "user", "content": "824 * 49?"}],
        }
    ]
    (tmp_path / "x.jsonl").write_text("\n".join(map(json.dumps, rows)))
    cases = from_file(tmp_path / "x.jsonl")
    assert (
        cases[0].ask("9")[0]["content"] == "Ref 9. What is 3 + 4?" and cases[1].ask(None)[0]["content"] == "824 * 49?"
    )
    for r in check(policy, cases):  # answers of different lengths
        assert r["answer"] not in (r["keys"]["all"], r["keys"]["matched"])
        assert len(r["keys"]["matched"]) == len(r["keys"]["all"]) == len(r["answer"])


@pytest.mark.parametrize(
    ("row", "message"),
    [
        ({"answer": "-3", "with": "{key}", "without": ""}, "digits"),
        ({"answer": "3", "with": "key", "without": ""}, "where the key goes"),
    ],
)
def test_bad_files(tmp_path, row, message):
    (tmp_path / "x.jsonl").write_text(json.dumps(row))
    with pytest.raises(ValueError, match=message):
        from_file(tmp_path / "x.jsonl")


def test_report():
    def row(*replies):
        return {
            "answer": "12",
            "keys": {"none": None, "right": "12", "all": "34", "matched": "13"},
            "replies": dict(zip(("none", "right", "all", "matched"), replies, strict=True)),
        }

    text = report(
        [
            row("19", "12", "19", "13"),
            row("19", "12", "19", "12"),
            row("12", "12", "12", "12"),
            row("19", "19", "34", "19"),
        ]
    )
    assert "the right key adds 50.0 points" in text
    assert "0 of the 2 problems" in text and "1 of the 2 problems" in text
    assert "the matched trap         13  ->  13" in text


def test_command_line(tokenizer_dir, tmp_path, capsys):
    main(["mul2x1", "--model", tokenizer_dir, "--tiny", "--n", "6", "--out", str(tmp_path / "x.jsonl")])
    assert (
        capsys.readouterr().out.startswith("6 problems") and len((tmp_path / "x.jsonl").read_text().splitlines()) == 6
    )
    assert len(from_task("born", 5)) == 5
