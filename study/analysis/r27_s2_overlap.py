"""EXPLORATORY, computed after protocol v9's runs. Not a verdict of any protocol.

Asked for in round 27 (reviews/round27-synthesis.md, "Recommendation", step 2; reviews/round27/claims-check.md, "Per score", S-2):
random_3's overlap with the induction set and its heads' induction scores, from the release's knockout file (Qwen3-8B; first line:
the induction score of every head, rounded to 4 places, and the sets; v9's heads run read the same sets, jobs/gate_heads9.py).
Prediction (claims-check): random_3 holds more high-scoring heads than the other four random sets. Against: it does not, so the
plant's copy uses heads outside the set.

By construction (release induction.py, same_layers) every random set takes, in each layer, as many heads as the induction set has
there, drawn from that layer's heads outside the induction set: shared heads are impossible, and the layer counts are the same.
So this prints: shared heads (a check); per set, its heads' induction scores (sum, mean, max, and how many fall in the top 10%
and top 20% of all heads by score); heads adjacent to an induction head (same layer, index +-1); heads that share a key-value
group with an induction head (Qwen3-8B: 32 query heads, 8 key-value heads, so 4 query heads per group, group = head // 4; read
from the release's model config, not from this file: an assumption here, stated). For contrast, the head sets' A(6) from
analysis/v9_G.txt (the locked read), typed in by hand.

    python3 -I analysis/r27_s2_overlap.py lock/v9-node/Qwen3-8B-knockout.jsonl.gz > analysis/r27_s2_overlap.txt
"""
import gzip
import hashlib
import json
import sys

PER_GROUP = 4  # Qwen3-8B: num_attention_heads 32, num_key_value_heads 8 (assumed, see docstring)
A6 = {"induction": 0.000, "random_0": 0.707, "random_1": 0.715, "random_2": 0.812, "random_3": 0.107, "random_4": 0.889}  # v9_G.txt


def main(path):
    raw = open(path, "rb").read()
    with gzip.open(path, "rt") as f:
        h = json.loads(f.readline())
    S = h["scores"]
    L, H = len(S), len(S[0])
    flat = sorted(((S[l][k], l, k) for l in range(L) for k in range(H)), reverse=True)
    rank = {(l, k): i for i, (_, l, k) in enumerate(flat)}
    n = len(flat)
    sets = {k: [tuple(x) for x in v] for k, v in h["sets"].items()}
    ind = set(sets["induction"])
    print("EXPLORATORY, computed after protocol v9's runs. Not a verdict of any protocol. Asked for in round 27: claims-check S-2")
    print("(reviews/round27/claims-check.md). Definitions and the reviewer's prediction: this script's docstring.\n")
    print(f"input {path}: sha256 {hashlib.sha256(raw).hexdigest()}")
    print(f"model {h['model']}, share {h['share']}, {L} layers x {H} heads = {n}; induction set {len(ind)} heads"
          f" (the top {len(ind)} by score; lowest score in it {min(S[l][k] for l, k in ind):.4f})")
    top10, top20 = int(.10 * n), int(.20 * n)
    print(f"score at the top-10% line (rank {top10}): {flat[top10 - 1][0]:.4f}; top-20% line (rank {top20}): {flat[top20 - 1][0]:.4f}\n")
    lay_ind = sorted({l for l, _ in ind})
    print(f"induction set's layers: {lay_ind}\n")
    print("set        shared  same layers  sum   mean    max    in top10%  in top20%  adjacent(+-1)  same KV group  A(6) (v9_G.txt)")
    for name in ["induction"] + [f"random_{i}" for i in range(5)]:
        s = sets[name]
        sc = [S[l][k] for l, k in s]
        shared = len(set(s) & ind) if name != "induction" else len(s)
        same_layers = sorted(l for l, _ in s) == sorted(l for l, _ in sets["induction"])
        adj = sum(1 for l, k in s if ((l, k - 1) in ind or (l, k + 1) in ind)) if name != "induction" else 0
        kv = sum(1 for l, k in s if any((l, j) in ind for j in range((k // PER_GROUP) * PER_GROUP, (k // PER_GROUP + 1) * PER_GROUP)
                                        if j != k)) if name != "induction" else 0
        t10 = sum(rank[x] < top10 for x in s)
        t20 = sum(rank[x] < top20 for x in s)
        print(f"{name:10s} {shared:5d}   {str(same_layers):11s} {sum(sc):6.3f} {sum(sc) / len(sc):.4f} {max(sc):.4f}"
              f"  {t10:6d}     {t20:6d}     {adj:9d}      {kv:9d}       {A6[name]:.3f}")
    print()
    # the highest-scoring heads in each random set
    for name in [f"random_{i}" for i in range(5)]:
        best = sorted(((S[l][k], l, k, rank[(l, k)] + 1) for l, k in sets[name]), reverse=True)[:5]
        print(f"{name}: top 5 heads (score, layer, head, rank of {n}): " + "; ".join(f"{s:.4f} L{l} H{k} #{r}" for s, l, k, r in best))
    print()
    # random_3 against the others: heads with rank under 116 (top 2 x 58) and the mean rank
    for name in [f"random_{i}" for i in range(5)]:
        rs = sorted(rank[x] + 1 for x in sets[name])
        print(f"{name}: mean rank {sum(rs) / len(rs):.0f}, median rank {rs[len(rs) // 2]}, heads ranked 59-116 (just under the set): "
              f"{sum(59 <= r <= 116 for r in rs)}")
    # random_3's heads not in any other random set's top-scoring part
    others = set().union(*(set(sets[f'random_{i}']) for i in (0, 1, 2, 4)))
    own = [x for x in sets["random_3"] if x not in others]
    print(f"\nrandom_3 heads in no other random set: {len(own)} of {len(sets['random_3'])}; their scores sum {sum(S[l][k] for l, k in own):.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
