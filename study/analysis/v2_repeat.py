"""Protocol v2, section 14, item 5: the repeatability check's analysis (plant seed 205; written 2026-12-16 before any of its files was read).

It writes the rehearsal's manifest (analysis/v2_rehearsal_manifest_final.json) with the repeat's files, and runs the unchanged
analysis/v2_analysis.py on it. Two values stay the rehearsal's, as item 5 says: the agreement line (0.057, given in the manifest) and the
whole-number errors, whose samples are not run again: whole_gate() is replaced by the rehearsal's outcome, read from its report (a model
that S7 may be judged in there may be here). The scorer's word-problem files and the draw-2 frame's are absent: they decide no verdict.

Usage (from local/icml2027): python3 -I -B analysis/v2_repeat.py [WORKERS] > analysis/v2_repeat.txt
Then: python3 -I -B analysis/v2_report_diff.py analysis/v2_rehearsal.txt analysis/v2_repeat.txt > analysis/v2_repeat_diff.txt
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_analysis as va  # noqa: E402

OLD, NEW = "data/v2-rehearsal/", "data/v2-rehearsal-plant205/"


def manifest():
    man = json.load(open("analysis/v2_rehearsal_manifest_final.json"))
    man["lock_file"], man["agreement_sd"] = "lock/v2-repeat.json", 0.057
    man["_about"] = "Section 14, item 5: the rehearsal's manifest with the repeat's files (plant seed 205); made by analysis/v2_repeat.py"
    for m, spec in man["models"].items():
        for cell, c in spec["cells"].items():
            keep = ("d1", "d2") + (("margins",) if cell == "bprod/not_told" and m not in ("r1", "smol") else ())
            spec["cells"][cell] = {k: [p.replace(OLD, NEW) for p in v] if isinstance(v, list) else v
                                   for k, v in c.items() if k in keep or not isinstance(v, list)}
            for k in keep:
                assert all(Path(p).exists() for p in spec["cells"][cell][k]), (m, cell, k)
                assert spec["cells"][cell][k], (m, cell, k)
    return man


if __name__ == "__main__":
    man = manifest()
    used = {p for s in man["models"].values() for c in s["cells"].values() for v in c.values() if isinstance(v, list) for p in v}
    have = {str(p) for p in Path(NEW).glob("*.jsonl")}
    assert used == have, (sorted(used - have)[:3], sorted(have - used)[:3])
    for p in sorted(used):
        seeds = set(re.findall(r'"plant_seed": "?(\d+)', open(p).readline()))
        assert seeds <= {"205"}, (p, seeds)
        assert seeds or "margin" in p, p
    text = json.dumps(man, indent=1, sort_keys=False) + "\n"
    Path("analysis/v2_repeat_manifest.json").write_text(text)
    may = set(re.findall(r"^  agreement, (\w+): .*S7 may be judged", open("analysis/v2_rehearsal.txt").read(), re.M))
    va.whole_gate = lambda models, whole, noise: {m: "the rehearsal's whole-number gate" for m in models if m not in may}
    print(f"[analysis/v2_repeat.py: the whole-number gate is the rehearsal's; S7 may be judged in {', '.join(sorted(may))}]", file=sys.stderr)
    va.run(man, hashlib.md5(text.encode()).hexdigest(), workers=int(sys.argv[1]) if len(sys.argv) > 1 else 1)
