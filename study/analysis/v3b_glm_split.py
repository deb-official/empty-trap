"""Exploratory, after protocol v3's locked read (an interpretability review suggestion): GLM-4-9B's part B by how many digits the first token of the
right answer holds after "Answer: " (analysis/v3b_glm_firsts.json, from GLM's tokenizer). Uses v3_read.py's own model_b, stats_b and
interval, unchanged; one bootstrap stream per subset. Usage: python3 -I v3b_glm_split.py B-glm.jsonl"""
import json, random, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import v3_read as V
V.STRICT = False
F = json.load(open(HERE / "v3b_glm_firsts.json"))
rows = V.rows_of(sys.argv[1], "B")
for n in (1, 2, 3, "all"):
    sub = [r for r in rows if n == "all" or F[r["answer"]][0] == n]
    P = V.model_b(sub)
    rng = random.Random(f"glm-first/{n}")
    boot = [rng.choices(P, k=len(P)) for _ in range(2000)]
    print(f"first token {n} digit(s): {len(P)} problems")
    for k in (0, 3):
        L, Q, nf = V.stats_b(P, k)
        bs = [V.stats_b(b, k) for b in boot]
        li, qi = V.interval([b[0] for b in bs]), V.interval([b[1] for b in bs])
        print(f"  k {k}: failed {nf}, L {L:+.3f} ({li[0]:+.3f} to {li[1]:+.3f}), Q {Q:.3f} ({qi[0]:.3f} to {qi[1]:.3f})")
