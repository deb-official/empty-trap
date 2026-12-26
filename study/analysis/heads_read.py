"""Protocol v8's reader: H1 and H2 per cell (model x task), then the release's verdict rule (protocol-v8.md).

    python v8_read.py ROOT          # ROOT/<model>/{sets.jsonl, held.jsonl, done}
    python v8_read.py --test        # made-up files

Refuses a cell whose sets.jsonl was written after its held.jsonl began, whose held.jsonl does not name the sets file's hash, or
whose run is a smoke run or a tiny model.
"""

from __future__ import annotations

import hashlib
import json
import statistics
import sys
import tempfile
from pathlib import Path

FAMILY = {
    "Qwen3-0.6B": "Qwen3",
    "Qwen3-1.7B": "Qwen3",
    "Qwen3-4B": "Qwen3",
    "Qwen3-8B": "Qwen3",
    "Qwen3-14B": "Qwen3",
    "SmolLM3-3B": "SmolLM3",
    "Llama-3.1-8B-Instruct": "Llama 3.1",
    "Falcon3-7B-Instruct": "Falcon3",
    "OLMo-2-7B-Instruct": "OLMo 2",
    "Mistral-7B-Instruct-v0.3": "Mistral",
    "Phi-4-mini-instruct": "Phi-4",
}
TASKS = ("born", "mul3x3")
QUALIFY, NEED, FAMILIES, MIN_CELLS = 1 / 3, 0.8, 3, 6


def finished(row: dict) -> float:
    return sum(int(c) <= (row["tokens"] + 1) // 2 for c in row["start"]) / row["n"]


def solved(row: dict, kind: str) -> float:
    return row[kind].count("s") / row["n"]


def judge(good: list[bool], families: int) -> str:
    """The release's rules.judge, with need 0.8 and enough = at least 3 families, and fewer than 6 cells undecided."""
    if len(good) < MIN_CELLS:
        return "undecided"
    against = len(good) - sum(good)
    if sum(good) >= NEED * len(good):
        return "holds" if families >= FAMILIES else "undecided"
    return "fails" if against >= len(good) / 2 else "undecided"


def load(folder: Path, strict: bool) -> list[dict]:
    """One dict per task with the cell's measures, or a refusal."""
    if not (folder / "done").exists():
        raise SystemExit(f"REFUSED {folder.name}: not done")
    sets_raw = (folder / "sets.jsonl").read_bytes()
    s_lines = [json.loads(x) for x in sets_raw.decode().splitlines()]
    h_lines = [json.loads(x) for x in (folder / "held.jsonl").read_text().splitlines()]
    s_head, h_head = s_lines[0], h_lines[0]
    if h_head["sets_sha256"] != hashlib.sha256(sets_raw).hexdigest():
        raise SystemExit(f"REFUSED {folder.name}: held.jsonl does not name this sets.jsonl")
    if strict:
        if s_head["smoke"] or s_head["tiny"]:
            raise SystemExit(f"REFUSED {folder.name}: smoke or tiny run")
        if s_head["seeds"]["calib"] != [801, 128] or s_head["seeds"]["held"] != [802, 500]:
            raise SystemExit(f"REFUSED {folder.name}: seeds {s_head['seeds']}")
        if s_head.get("release_check") is None:
            raise SystemExit(f"REFUSED {folder.name}: the sets were not read from the release")
    rows: dict[tuple[str, str], dict] = {(r["task"], r["silenced"]): r for r in h_lines[1:]}
    out = []
    for rec in s_lines[1:]:
        t = rec["task"]
        intact = rows[(t, "intact")]
        cell = {
            "model": s_head["model"],
            "family": FAMILY.get(s_head["model"], s_head["model"]),
            "task": t,
            "n": intact["n"],
            "dropped": intact["dropped"],
            "tier": rec["tier"],
            "D_I": rec["D_I"],
            "D_M": rec["D_M"],
            "D_R_median": statistics.median(rec["D_R"].values()),
        }
        for name in ("intact", "induction", "matched"):
            if (t, name) in rows:
                r = rows[(t, name)]
                cell[f"fin_{name}"] = finished(r)
                cell[f"alone_{name}"] = solved(r, "none")
                cell[f"gain_{name}"] = solved(r, "right") - solved(r, "none")
        rand = [rows[(t, f"random_{i}")] for i in range(5)]
        cell["fin_random"] = statistics.median(finished(r) for r in rand)
        cell["alone_random"] = statistics.median(solved(r, "none") for r in rand)
        cell["gain_random"] = statistics.median(solved(r, "right") - solved(r, "none") for r in rand)
        cell["qualifies"] = cell["fin_intact"] >= QUALIFY and rec["tier"] is not None
        if cell["qualifies"]:
            w = cell["fin_intact"]
            cell["H1"] = cell["fin_induction"] <= 0.5 * w and cell["fin_random"] >= 0.75 * w
            cell["H2"] = cell["fin_matched"] >= 0.75 * w
        out.append(cell)
    return out


def read(root: Path, strict: bool = True) -> dict:
    cells = []
    for m in FAMILY:
        if (root / m).is_dir():
            cells += load(root / m, strict)
    missing = [m for m in FAMILY if not (root / m).is_dir()]
    q = [c for c in cells if c["qualifies"]]
    fams = len({c["family"] for c in q})
    res = {"cells": cells, "missing_models": missing, "qualifying": len(q), "families": fams}
    for h in ("H1", "H2"):
        res[h] = judge([c[h] for c in q], fams)
        res[h + "_count"] = [sum(c[h] for c in q), len(q)]
        for t in TASKS:
            qt = [c for c in q if c["task"] == t]
            res[f"{h}_{t}"] = [sum(c[h] for c in qt), len(qt)]
    unmatched = [c for c in cells if c["tier"] is None]
    res["unmatched"] = [(c["model"], c["task"]) for c in unmatched]
    res["tier2"] = [(c["model"], c["task"]) for c in cells if c["tier"] == 2]
    if len(q) < MIN_CELLS or fams < FAMILIES:
        res["abstain"] = f"too few qualifying cells ({len(q)}) or families ({fams})"
    return res


def show(res: dict) -> str:
    lines = []
    head = "model task n tier D_I D_M D_Rmed fin_int fin_I fin_M fin_R alone_int alone_I alone_M alone_R H1 H2"
    lines.append(head)
    for c in res["cells"]:
        f = lambda k: "-" if c.get(k) is None else f"{c[k]:.3f}"  # noqa: E731
        lines.append(
            " ".join(
                [c["model"], c["task"], str(c["n"]), str(c["tier"])]
                + [f(k) for k in ("D_I", "D_M", "D_R_median", "fin_intact", "fin_induction", "fin_matched", "fin_random")]
                + [f(k) for k in ("alone_intact", "alone_induction", "alone_matched", "alone_random")]
                + [str(c.get("H1", "-")), str(c.get("H2", "-"))]
            )
        )
    lines.append(f"missing models: {res['missing_models']}")
    lines.append(f"qualifying cells {res['qualifying']}, families {res['families']}")
    lines.append(f"unmatched (no M): {res['unmatched']}; tier 2: {res['tier2']}")
    for h in ("H1", "H2"):
        k, n = res[h + "_count"]
        per = ", ".join(f"{t} {res[f'{h}_{t}'][0]}/{res[f'{h}_{t}'][1]}" for t in TASKS)
        lines.append(f"{h}: {res[h].upper()} ({k} of {n} qualifying cells; {per})")
    if "abstain" in res:
        lines.append(f"ABSTAIN: {res['abstain']}")
    return "\n".join(lines)


# -- tests on made-up files -------------------------------------------------------------------------------------------


def fake(root: Path, model: str, fins: dict[str, float], tier=1, smoke=False, n=100, tokens=4) -> None:
    d = root / model
    d.mkdir(parents=True)
    seeds = {"release": [0, 512], "calib": [801, 128], "held": [802, 500]}
    head = {"model": model, "smoke": smoke, "tiny": False, "seeds": seeds, "release_check": {"recomputed_induction_overlap": 1, "of": 1}}
    sets = [head] + [
        {"task": t, "tier": tier, "D_I": 1.0, "D_M": 1.0 if tier else None, "D_R": {f"random_{i}": 0.3 for i in range(5)}}
        for t in TASKS
    ]
    raw = "\n".join(json.dumps(x) for x in sets).encode()
    (d / "sets.jsonl").write_bytes(raw)
    rows = [{"sets_sha256": hashlib.sha256(raw).hexdigest()}]
    for t in TASKS:
        for name in ["intact", "induction", *([] if tier is None else ["matched"]), *[f"random_{i}" for i in range(5)]]:
            f = fins["random" if name.startswith("random") else name]
            k = round(f * n)
            start = "1" * k + "4" * (n - k)  # 1 <= (4+1)//2 = 2: finished; 4 > 2: not
            rows.append({"task": t, "silenced": name, "tokens": tokens, "n": n, "dropped": 0,
                         "none": "s" * 10 + "o" * (n - 10), "right": "s" * 50 + "o" * (n - 50), "all": "o" * n,
                         "start": start})
    (d / "held.jsonl").write_text("\n".join(json.dumps(x) for x in rows))
    (d / "done").write_text("")


def test() -> None:
    models = list(FAMILY)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for m in models:
            fake(root, m, {"intact": 0.9, "induction": 0.05, "matched": 0.85, "random": 0.88})
        r = read(root)
        assert r["H1"] == "holds" and r["H2"] == "holds" and r["qualifying"] == 22, r
        assert abs(r["cells"][0]["fin_matched"] - 0.85) < 1e-9
    with tempfile.TemporaryDirectory() as tmp:  # matched heads also stop the copying: H2 fails, H1 holds
        root = Path(tmp)
        for m in models:
            fake(root, m, {"intact": 0.9, "induction": 0.05, "matched": 0.1, "random": 0.88})
        r = read(root)
        assert r["H1"] == "holds" and r["H2"] == "fails", r
    with tempfile.TemporaryDirectory() as tmp:  # no matched set anywhere: abstain
        root = Path(tmp)
        for m in models:
            fake(root, m, {"intact": 0.9, "induction": 0.05, "matched": 0.1, "random": 0.88}, tier=None)
        r = read(root)
        assert r["qualifying"] == 0 and r["H2"] == "undecided" and "abstain" in r, r
    with tempfile.TemporaryDirectory() as tmp:  # only two families qualify: holds becomes undecided
        root = Path(tmp)
        for m in models:
            intact = 0.9 if FAMILY[m] in ("Qwen3", "SmolLM3") else 0.1
            fake(root, m, {"intact": intact, "induction": 0.0, "matched": 0.85, "random": 0.88})
        r = read(root)
        assert r["families"] == 2 and r["H2"] == "undecided", r
    with tempfile.TemporaryDirectory() as tmp:  # a smoke run is refused
        root = Path(tmp)
        fake(root, models[0], {"intact": 0.9, "induction": 0.0, "matched": 0.85, "random": 0.88}, smoke=True)
        try:
            read(root)
            raise AssertionError("smoke run not refused")
        except SystemExit as e:
            assert "smoke" in str(e)
    with tempfile.TemporaryDirectory() as tmp:  # sets.jsonl changed after the held-out run: refused
        root = Path(tmp)
        fake(root, models[0], {"intact": 0.9, "induction": 0.0, "matched": 0.85, "random": 0.88})
        p = root / models[0] / "sets.jsonl"
        p.write_bytes(p.read_bytes() + b"\n")
        try:
            read(root)
            raise AssertionError("changed sets not refused")
        except SystemExit as e:
            assert "does not name" in str(e)
    print("ALL TESTS PASS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--test"]:
        test()
    else:
        print(show(read(Path(sys.argv[1]))))
