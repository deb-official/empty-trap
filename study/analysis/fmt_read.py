"""Read gpt-oss-20b's format check (jobs/fmtcheck.py; data/fmt/fmt_oss20.jsonl) with the committed read-outs.

Exploratory, spent items only (100 boundary products of the pilots' seed, 100 GSM-Hard problems), no plant shown.
Per task, opening and condition: how many replies the strict and the fixed read-outs read, how many are right, the
share whose text holds a special token, finish reasons and median length. Then, per task and opening, the record
line's rescue on the problems the bare prompt fails (strict), as a format-level view of whether the line is read:
it is the screen's kind of number, on spent items, and decides nothing.

  python3 -I analysis/fmt_read.py > analysis/fmt_read.txt
"""
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pg_selfree import fixed_readout, strict_readout  # noqa: E402

FILE = os.path.join(HERE, "..", "data", "fmt", "fmt_oss20.jsonl")


def main():
    rows = [json.loads(line) for line in open(FILE, encoding="utf-8")]
    cells = defaultdict(list)
    for r in rows:
        cells[(r["task"], r["opening"], r["cond"])].append(r)
    print(f"{FILE.split('/data/')[-1]}: {len(rows)} rows (gpt-oss-20b; exploratory: spent items, no plant)\n")
    print("task     opening cond   n    strict read  fixed read  right (strict)  special token  finish            "
          "median tokens")
    for key in sorted(cells):
        rs = cells[key]
        n = len(rs)
        st = [strict_readout(r["reply"], r["finish"]) for r in rs]
        fx = [fixed_readout(r["reply"], r["finish"]) for r in rs]
        right = sum(s == r["answer"] for s, r in zip(st, rs))
        special = sum("<|" in r["reply"] for r in rs)
        fin = dict(Counter(r["finish"] for r in rs))
        print(f"{key[0]:8} {key[1]:7} {key[2]:5} {n:4}   {sum(s is not None for s in st) / n:.2f}         "
              f"{sum(f is not None for f in fx) / n:.2f}        {right / n:.2f}            {special / n:.2f}           "
              f"{str(fin):17} {statistics.median(r['tokens'] for r in rs):.0f}")
    print("\nThe record line's rescue on problems the bare prompt fails (strict read-out; the same opening):")
    for task in ("bprod", "gsmhard"):
        for opening in ("plain", "final"):
            bare = {r["id"]: r for r in cells[(task, opening, "bare")]}
            shown = {r["id"]: r for r in cells[(task, opening, "right")]}
            failed = [i for i, r in bare.items() if strict_readout(r["reply"], r["finish"]) != r["answer"]]
            rescued = sum(strict_readout(shown[i]["reply"], shown[i]["finish"]) == shown[i]["answer"] for i in failed)
            alone = len(bare) - len(failed)
            print(f"  {task:8} {opening:6} solved alone {alone:3} of {len(bare)}; rescued {rescued:3} of {len(failed)} "
                  f"failed alone ({rescued / len(failed):.2f})")
    print("\nExamples (first three per cell, the reply's first 70 characters):")
    for key in sorted(cells):
        print(f"  {key[0]:8} {key[1]:6} {key[2]:5} " + " | ".join(repr(r["reply"][:70]) for r in cells[key][:3]))


if __name__ == "__main__":
    main()
