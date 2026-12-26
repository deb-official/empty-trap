"""ClashEval (arXiv 2404.10198) model responses: parquet -> JSONL (round 2, A3).

The files are data/model_responses/*.pqt of github.com/kevinwu23/StanfordClashEval at commit 56e7e08 (the repository
has no license file: never commit or redistribute them; they stay under data/, which git ignores). Run on a machine
with pyarrow (AICR's env), with -I and from outside the download folder:

    python -I clash_convert.py RAW_DIR --schema          # columns, types, row counts, one row's short preview
    python -I clash_convert.py RAW_DIR OUT_DIR           # OUT_DIR/{model}.jsonl, every column (lists kept as lists)
"""
import json
import os
import sys

import pyarrow.parquet as pq


def plain(v):
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "replace")
    return str(v)


def main():
    raw = sys.argv[1]
    files = sorted(f for f in os.listdir(raw) if f.endswith(".pqt"))
    for f in files:
        t = pq.read_table(os.path.join(raw, f))
        name = f[:-4]
        if "--schema" in sys.argv:
            print(f"\n{name}: {t.num_rows} rows")
            for field in t.schema:
                print(f"  {field.name}: {field.type}")
            row = t.slice(0, 1).to_pylist()[0]
            for k, v in row.items():
                s = json.dumps(v, default=plain)
                print(f"    {k} = {s[:160]}{' ...' if len(s) > 160 else ''} [{len(s)} chars]")
            continue
        out = sys.argv[2]
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, name + ".jsonl"), "w") as w:
            for row in t.to_pylist():
                w.write(json.dumps(row, default=plain) + "\n")
        print(f"{name}: {t.num_rows} rows -> {os.path.join(out, name + '.jsonl')}")


if __name__ == "__main__":
    main()
