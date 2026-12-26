"""The judged word-problem pool from the audit's kept list, and the check for repeated masked texts (protocol v2, draft
6.7, section 5 and section 14, item 1). Runs the runner's own loader (v2_runner.load_kept, --min-digits 3) on the real
list, then masks every number as the runner does and looks for texts that occur twice inside the pool, for exact
repeats, and for the pool's calibration split (section 5: 200 problems).

Usage (from local/icml2027): python3 -I analysis/word_pool.py ~/research/code/empty-trap-d61 > analysis/word_pool.txt
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parent
MATH = HERE.parent / "data" / "math"
sys.path.insert(0, str(Path(sys.argv[1]).expanduser() / "src"))
for name in ("empty_trap.audit", "vllm"):  # no model is loaded here: stand-ins for what needs torch, as in the tests
    sys.modules[name] = MagicMock()
from empty_trap import v2_runner as v  # noqa: E402

rep = {}
pool = v.load_kept(MATH / "gsmbig_kept.txt", 3, root=MATH, report=rep)
print(json.dumps(rep))
by = defaultdict(list)
for x in pool:
    by[v.mask_numbers(x["question"])].append(x)
groups = [g for g in by.values() if len(g) > 1]
print(f"pool {len(pool)}; distinct ids {len({x['id'] for x in pool})}; distinct questions "
      f"{len({x['question'] for x in pool})}; distinct masked texts {len(by)}")
print(f"masked texts that occur more than once: {len(groups)} (problems in them: {sum(map(len, groups))}; to drop if the "
      f"first of each is kept: {sum(len(g) - 1 for g in groups)})")
for g in groups:
    print("  " + ", ".join(f"{x['id']} ({x['answer']})" for x in g))
print("answer digits: " + ", ".join(f"{d}: {n}" for d, n in sorted(Counter(len(x["answer"]) for x in pool).items())))
print(f"after the calibration split of 200: {len(pool) - 200 - sum(len(g) - 1 for g in groups)} judged problems, with "
      "repeats dropped")
