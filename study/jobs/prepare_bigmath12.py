"""Build v12's deterministic JSONL pool from the pinned Big-Math files (DRAFT, not locked).

Parquet input requires pyarrow, used only for this conversion. JSONL input with problem/answer/source/llama8b_solve_rate
is also accepted for tests and for a conversion checked elsewhere. Exclusion files may be JSONL, CSV, Parquet or plain text;
JSONL/CSV/Parquet rows use problem, question, input or Question as their question field.

  python prepare_bigmath12.py TEST.parquet TRAIN.parquet --exclude OLD.jsonl ... --out v12_pool.jsonl
  python prepare_bigmath12.py --test
"""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bigmath12 import PHASES, check_item, eligible_answer, make_plants, normalize_text  # noqa: E402

SEED = "v12/data/2026-12-25"
SIZES = {"smoke": 12, "screen": 200, "judged": 1200}


def read_rows(path):
    path = Path(path)
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    try:
        import pyarrow.parquet as pq
    except ImportError as e:
        raise SystemExit(f"{path}: Parquet conversion requires the explicit setup dependency pyarrow") from e
    table = pq.read_table(path, columns=["problem", "answer", "source", "llama8b_solve_rate"])
    return table.to_pylist()


def exclusion_text(path):
    path = Path(path)
    fields = ("problem", "question", "input", "Question")
    if path.suffix == ".jsonl":
        rows = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    elif path.suffix == ".csv":
        rows = list(csv.DictReader(path.open(newline="", encoding="utf-8")))
    elif path.suffix == ".parquet":
        try:
            import pyarrow.parquet as pq
        except ImportError as e:
            raise SystemExit(f"{path}: Parquet exclusions require the explicit setup dependency pyarrow") from e
        source = pq.ParquetFile(path)
        field = next((k for k in fields if k in source.schema_arrow.names), None)
        if field is None:
            raise ValueError(f"{path}: no question field among {fields}")
        rows = source.read(columns=[field]).to_pylist()
    else:
        return {normalize_text(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}
    out = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"{path}: exclusion row is not an object")
        value = next((row[k] for k in fields if row.get(k)), None)
        if value is not None:
            out.add(normalize_text(value))
    if not out:
        raise ValueError(f"{path}: no non-empty exclusion questions")
    return out


def prepare(rows, excluded=()):
    excluded = set(excluded)
    accepted = {}
    conflicting = set()
    counts = Counter()
    for pos, row in enumerate(rows):
        answer = eligible_answer(row.get("answer", ""))
        problem = "" if row.get("problem") is None else str(row.get("problem", ""))
        norm = normalize_text(problem)
        if not norm:
            counts["empty problem"] += 1
            continue
        if answer is None:
            counts["answer not a positive integer of at least two digits"] += 1
            continue
        try:
            rate = float(row.get("llama8b_solve_rate"))
        except (TypeError, ValueError):
            counts["missing solve rate"] += 1
            continue
        if not math.isfinite(rate) or not 0 <= rate <= 1:
            counts["missing or invalid solve rate"] += 1
            continue
        if rate > .10:
            counts["solve rate above 0.10"] += 1
            continue
        if norm in excluded:
            counts["overlap with an earlier task"] += 1
            continue
        item = {"id": "bm12-" + hashlib.sha256(norm.encode()).hexdigest()[:16], "problem": problem, "answer": answer,
                "source": str(row.get("source") or "unknown"), "solve_rate": rate}
        if norm in accepted and accepted[norm]["answer"] != answer:
            conflicting.add(norm)
            counts["conflicting duplicate"] += 1
        elif norm not in accepted:
            accepted[norm] = item
        else:
            counts["exact duplicate"] += 1
        item["norm"] = norm
    for norm in conflicting:
        accepted.pop(norm, None)
    items = sorted(accepted.values(), key=lambda x: x["id"])
    if len({x["id"] for x in items}) != len(items):
        raise ValueError("a truncated question hash collided")
    by_length = defaultdict(set)
    for item in items:
        by_length[len(item["answer"])].add(item["answer"])
    dropped = [item for item in items if len(by_length[len(item["answer"])]) < 2]
    counts["no distinct same-length other"] = len(dropped)
    items = [item for item in items if len(by_length[len(item["answer"])]) >= 2]
    random.Random(SEED).shuffle(items)
    need = sum(SIZES.values())
    if len(items) < need:
        raise ValueError(f"only {len(items)} eligible distinct items after exclusions; {need} required before the lock")
    eligible_count = len(items)
    assign_others(items)
    out = []
    start = 0
    for phase in PHASES:
        part = items[start:start + SIZES[phase]]
        start += SIZES[phase]
        for index, item in enumerate(part):
            item = {k: v for k, v in item.items() if k != "norm"}
            item.update(phase=phase, index=index)
            item.update(make_plants(item["answer"], f"{SEED}/plants/{item['id']}"))
            out.append(item)
    for item in out:
        check_item(item)
    return out, counts, eligible_count


def assign_others(items):
    groups = defaultdict(list)
    for item in items:
        groups[len(item["answer"])].append(item)
    for length, group in groups.items():
        answers = sorted({x["answer"] for x in group})
        if len(answers) < 2:
            raise ValueError(f"answers of length {length} have no distinct other value")
        for item in group:
            choices = [x for x in answers if x != item["answer"]]
            item["other"] = random.Random(f"{SEED}/other/{item['id']}").choice(choices)


def write_pool(paths, out_path, exclusions):
    rows = [row for path in paths for row in read_rows(path)]
    by_exclusion = {str(path): exclusion_text(path) for path in exclusions}
    excluded = set().union(*by_exclusion.values()) if by_exclusion else set()
    items, counts, eligible_count = prepare(rows, excluded)
    header = {"pool": "v12", "seed": SEED, "sizes": SIZES,
              "source_sha256": {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in paths},
              "exclusions": [str(path) for path in exclusions], "excluded_unique_questions": len(excluded),
              "exclusion_unique_questions": {path: len(values) for path, values in by_exclusion.items()},
              "exclusion_sha256": {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in exclusions},
              "filter_counts": dict(sorted(counts.items())), "eligible_before_split": eligible_count}
    rows = [header, *items, {"done": len(items)}]
    Path(out_path).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(json.dumps(header, indent=1, ensure_ascii=False))
    print(f"phases: {dict(Counter(x['phase'] for x in items))}; wrote {out_path}")


def test():
    rows = []
    for j in range(1500):
        rows.append({"problem": f"Natural problem number {j}?", "answer": str(100 + (j % 800)),
                     "source": "train" if j % 2 else "test", "llama8b_solve_rate": .05})
    rows += [{"problem": "Signed", "answer": "-12", "llama8b_solve_rate": .5},
             {"problem": "Leading zero", "answer": "012", "llama8b_solve_rate": .5},
             {"problem": "Too easy", "answer": "345", "llama8b_solve_rate": .2},
             {"problem": "Unknown rate", "answer": "123", "llama8b_solve_rate": float("nan")},
             {"problem": "Natural problem number 0?", "answer": "999", "llama8b_solve_rate": .05}]
    items, counts, eligible = prepare(rows, {normalize_text("Natural problem number 1499?")})
    assert Counter(x["phase"] for x in items) == Counter(SIZES)
    assert len({x["problem"] for x in items}) == len(items)
    assert all(x["problem"] not in ("Natural problem number 1499?", "Unknown rate") for x in items)
    assert counts["answer not a positive integer of at least two digits"] == 2
    assert counts["missing or invalid solve rate"] == 1
    assert counts["solve rate above 0.10"] == 1 and counts["conflicting duplicate"] == 1
    assert eligible == 1498
    again, _, _ = prepare(rows, {normalize_text("Natural problem number 1499?")})
    assert items == again
    print("prepare_bigmath12: synthetic pool, exclusion, filtering, conflicts and determinism pass")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--out")
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()
    if args.test:
        test()
        return
    if not args.paths or not args.out:
        ap.error("input paths and --out are required unless --test is used")
    write_pool(args.paths, args.out, args.exclude)


if __name__ == "__main__":
    main()
