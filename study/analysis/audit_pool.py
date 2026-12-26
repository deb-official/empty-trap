"""Target audit of the large-number pool (protocol v2 draft 2, section 4): keep a problem if any reply of the reference
models, reasoning on and nothing shown, reaches its target.

Input: runs/rr/au_{model}_gsmbig_p{k}.jsonl (pulled to data/audit/). Output: the kept ids, one per line, and a summary:
per model, the share right, unfinished (token cap) and unreadable; kept overall; failures by answer length and by
pool split (GSM8K train or test).

    python3 audit_pool.py ../data/audit/au_*.jsonl --out ../data/math/gsmbig_kept.txt
"""

import json
import os
import sys
from collections import Counter, defaultdict


def main(paths, out):
    by_item = defaultdict(list)
    answers = {}
    per_model = defaultdict(Counter)
    for p in paths:
        model = os.path.basename(p).split("_")[1]
        for line in open(p):
            r = json.loads(line)
            if "config" in r or r.get("cond") != "none":
                continue
            answers[r["id"]] = r["answer"]
            ok = r["got"] == r["answer"]
            by_item[r["id"]].append(ok)
            c = per_model[model]
            c["n"] += 1
            c["right"] += ok
            c["unfinished"] += r["finish"] != "stop"
            c["unreadable"] += r["finish"] == "stop" and r["got"] is None
    for m, c in sorted(per_model.items()):
        n = c["n"]
        print(f"{m}: {n} replies; right {c['right'] / n:.3f}, unfinished {c['unfinished'] / n:.3f}, "
              f"unreadable {c['unreadable'] / n:.3f}")
    kept = sorted(i for i, oks in by_item.items() if any(oks))
    print(f"kept {len(kept)} of {len(by_item)} problems ({len(kept) / max(len(by_item), 1):.3f})")
    fails = [i for i in by_item if not any(by_item[i])]
    by_len = Counter(len(answers[i]) for i in fails)
    all_len = Counter(len(answers[i]) for i in by_item)
    print("never reached, by answer digits: " + ", ".join(
        f"{d}: {by_len[d]}/{all_len[d]}" for d in sorted(all_len)))
    split = Counter("test" if i.startswith("gsmbig-test-") else "train" for i in fails)
    split_all = Counter("test" if i.startswith("gsmbig-test-") else "train" for i in by_item)
    print("never reached, by split: " + ", ".join(f"{s}: {split[s]}/{split_all[s]}" for s in sorted(split_all)))
    if out:
        with open(out, "w") as f:
            f.write("\n".join(kept) + "\n")
        print(f"wrote {out}")


if __name__ == "__main__":
    args = sys.argv[1:]
    out = None
    if "--out" in args:
        k = args.index("--out")
        out = args[k + 1]
        args = args[:k] + args[k + 2:]
    main(args, out)
