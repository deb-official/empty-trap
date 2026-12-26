"""Prediction 9.5.2's pilot values (protocol v2 draft 6.1, section 9.5, item 2), in a committed output: the first share
(V1) of 'late', the right answer with one late digit changed, over the rescued problems of the protocol's P, record
field, products, Qwen3-4B to Qwen3-32B. Exploratory: every model and item here is spent. The rigor review of draft 6
recomputed these counts read-only (233 of 255, 323 of 353, 272 of 385, 254 of 371); this script is the committed
computation the draft asks for.

Population (d4_dryrun's loader and records, unchanged): the crossing pilot's files (data/cr/{model}_bprod.jsonl), the
record field; P is the readable problems (the stored frame reply, and D1's stand-in for the second draw, read by the
strict read-out) whose frame reply is not the answer; rescued: the reply with the answer shown is the answer.
Printed per model: the share, its exact 95% interval (Clopper-Pearson), and the rescued and P counts; then Spearman's
rank correlation of parameters with the share (four models; a description, the prediction is for the judged runs).

    python3 -I analysis/p952_first_shares.py > analysis/p952_first_shares.txt
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import d4_dryrun as D  # noqa: E402
import v2_analysis as A  # noqa: E402  (exact bounds and Spearman's correlation only)

MODELS = (("q4", "Qwen3-4B", 4.0), ("q8", "Qwen3-8B", 8.2), ("q14", "Qwen3-14B", 14.8), ("q32", "Qwen3-32B", 32.8))


def main():
    print(__doc__.split("\n\n")[0] + "\n")
    xs, ys = [], []
    for m, name, params in MODELS:
        recs = D.records(D.load(m, "bprod"), "ref", "empty")
        P = D.population(recs, "P")
        resc = [r for r in P if r["show"]["right"]["S"] == r["A"]]
        late = [r for r in resc if "late" in r["show"]]
        k = sum(r["show"]["late"]["S"] == r["show"]["late"]["key"] for r in late)
        n = len(late)
        print(f"  {name:10s} V1 of 'late' {k / n:.3f} ({k} of {n}; exact 95% {A.cp_lower(k, n):.3f}-"
              f"{A.cp_upper(k, n):.3f}); rescued {len(resc)} of P {len(P)} ({len(recs)} problems)")
        xs.append(params)
        ys.append(k / n)
    print(f"\n  Spearman's rank correlation of parameters with the share: {A.spearman(xs, ys):+.3f} (4 models)")


if __name__ == "__main__":
    main()
