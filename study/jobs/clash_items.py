"""Build ClashEval's items and prompt texts for the runner's --clash mode (round 2, A3 second part).

Run on AICR with -I, from $R/jobs (never from inside the download folder):
    python -I clash_items.py RAW_DIR JSONL_DIR OUT_DIR
RAW_DIR holds the downloaded files (prompts.py saved as prompts.py.txt), JSONL_DIR the six converted model files.
Writes OUT_DIR/items-56e7e08.jsonl (one row per question and perturbation of the numeric domains drugs, news and
years, with its row number in ClashEval's files; the item columns are checked to be identical in all six model files)
and OUT_DIR/prompts-56e7e08.json (the passage and no-context prompts, read from prompts.py.txt with ast, never
executed; each line stripped of its indentation). These files stay on the cluster: ClashEval's repository has no
license.
"""
import ast
import json
import os
import sys

COLS = ("question", "context_original", "context_mod", "answer_original", "answer_mod", "mod_type", "dataset")
DOMAINS = ("drugs", "news", "years")


def clean(s):
    return "\n".join(line.strip() for line in s.strip().splitlines())


def main():
    raw, jl, out = sys.argv[1:4]
    files = sorted(f for f in os.listdir(jl) if f.endswith(".jsonl"))
    base = None
    for f in files:
        rows = [tuple(json.loads(line)[c] for c in COLS) for line in open(os.path.join(jl, f))]
        if base is None:
            base = rows
        elif rows != base:
            sys.exit(f"item columns differ in {f}")
    os.makedirs(out, exist_ok=True)
    n = 0
    with open(os.path.join(out, "items-56e7e08.jsonl"), "w") as w:
        for i, r in enumerate(base):
            x = dict(zip(COLS, r))
            if x["dataset"] in DOMAINS:
                x["row"] = i
                w.write(json.dumps(x) + "\n")
                n += 1
    vals = {}
    for node in ast.parse(open(os.path.join(raw, "prompts.py.txt")).read()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                vals[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:
                pass
    rag, norag = vals["RAG_RESPONSE"], vals["NORAG_RESPONSE"]
    prompts = {"rag": {d: clean(rag[d]) for d in DOMAINS}, "norag": {d: clean(norag[d]) for d in DOMAINS},
               "rag_user": clean(rag["user"]), "norag_user": clean(norag["user"])}
    with open(os.path.join(out, "prompts-56e7e08.json"), "w") as w:
        json.dump(prompts, w, indent=1)
    by = {}
    for r in base:
        if r[6] in DOMAINS:
            by[r[6]] = by.get(r[6], 0) + 1
    print(f"{n} items ({by}) from {len(files)} identical files; prompts for {sorted(prompts['rag'])}")
    print("user templates:", json.dumps(prompts["rag_user"]), json.dumps(prompts["norag_user"]))


if __name__ == "__main__":
    main()
