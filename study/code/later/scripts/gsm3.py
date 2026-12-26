"""Builds src/empty_trap/gsm3.jsonl (protocol v5): GSM8K (Cobbe et al. 2021, MIT licence; openai/gsm8k, config "main", the train and
test splits as JSONL with "question" and "answer") problems whose final answer, after "####" with commas removed, is a whole number of
exactly three digits with no leading zero. Questions have their whitespace collapsed. Pools: every test-split problem and 204 train-split
problems drawn with random.Random("v5gsm/holdout").sample (500 in all) are "audit"; the other train-split problems are "train".
Usage: python scripts/gsm3.py GSM8K_DIR (holding gsm8k_train.jsonl and gsm8k_test.jsonl)"""
import json
import random
import re
import sys
from pathlib import Path

D = Path(sys.argv[1])
rows = []
for sp in ("train", "test"):
    for j, line in enumerate((D / f"gsm8k_{sp}.jsonl").open(encoding="utf-8")):
        r = json.loads(line)
        a = r["answer"].split("####")[-1].strip().replace(",", "")
        if re.fullmatch(r"[1-9][0-9]{2}", a):
            rows.append({"id": f"gsm8k-{sp}-{j}", "split": sp, "question": " ".join(r["question"].split()), "answer": a})
train = [r for r in rows if r["split"] == "train"]
test = [r for r in rows if r["split"] == "test"]
held = {r["id"] for r in random.Random("v5gsm/holdout").sample(train, 500 - len(test))}
with (Path(__file__).resolve().parent.parent / "src/empty_trap/gsm3.jsonl").open("w", encoding="utf-8") as f:
    for r in rows:
        pool = "audit" if r["split"] == "test" or r["id"] in held else "train"
        f.write(json.dumps({"id": r["id"], "pool": pool, "question": r["question"], "answer": r["answer"]}) + "\n")
