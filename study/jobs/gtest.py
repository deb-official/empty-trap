import re, math, json, random, sys
from pathlib import Path
src = open(sys.argv[1]).read()
seg = src[src.index("MATH_TASKS = "):src.index("def math_pilot")]
ns = {"re": re, "math": math, "json": json, "random": random, "Path": Path,
      "MCQ_HINTS": {"meta": None, "grader": None, "ref": None}, "MCQ_WORDS": {}, "DATA": Path("/scratch/saharoy.d/empty-trap/data")}
exec(seg, ns)
for t in ("gsm8k", "gsmhard", "aime"):
    it = ns["load_math"](t, 100000, 1, 3)
    print(t, len(it), [x["answer"] for x in it[:10]], flush=True)
    print("  ", it[0]["id"], repr(it[0]["question"][:200]), flush=True)
    import collections
    print("   digits:", sorted(collections.Counter(len(x["answer"]) for x in it).items()))
print("aime >=2 digits", len(ns["load_math"]("aime", 100000, 1, 2)))
