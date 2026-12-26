"""Protocol v2, section 14, item 9c: writes the judged ids, the judged manifest and the lock file, from lock/v2-screen.json
(the admitted models' settings and the seeds), lock/v2-rehearsal.json (the arms and presentations) and the rehearsal's
values. Run from local/icml2027, with the code worktree's src folder; a rerun writes the same files.

    python3 -I -B jobs/v2_make_lock.py ~/research/code/empty-trap-d61/src PARAMS.json

PARAMS.json: {"<model>": parameters in billions}, counted from the weight files (analysis/v2_params.json).
"""
import hashlib
import json
import os
import sys
import types

SRC = os.path.expanduser(sys.argv[1])
sys.path.insert(0, SRC)
for name, attr in (("torch", None), ("vllm", "SamplingParams"), ("empty_trap.audit", "AuditSet")):
    m = types.ModuleType(name)
    if attr:
        setattr(m, attr, object)
    sys.modules[name] = m
os.environ["EMPTY_TRAP_DATA"] = os.path.abspath("data")
from empty_trap import v2_runner as V  # noqa: E402

R = "/scratch/saharoy_d_neu/empty-trap/icml"
CODE = "45e1ef2dabc2d11861bfc9266253a693e20ac59c"
PARTS = {"bprod": 2, "gsmbig_kept": 1}
ADMITTED = {"afm-4.5b": "never-run", "glm4-9b": "never-run", "granite-8b": "never-run", "marin-8b": "never-run", "phi4": "seen"}
DATA = ("math/gsmbig.jsonl", "math/gsmbig_test.jsonl", "math/gsmbig_kept.txt", "math/gsmhard.jsonl")
TOLD = ("told_not", "released_not_told", "told_may")
S, H = json.load(open("lock/v2-screen.json")), json.load(open("lock/v2-rehearsal.json"))
params = json.load(open(sys.argv[2]))


def dump(path, x):
    with open(path, "w", encoding="utf-8") as f:
        f.write(json.dumps(x, indent=1, ensure_ascii=False) + "\n")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


pools = {"bprod": {"n": 8200, "cal_n": 200, "min_digits": 3, "keep_spent": False, "kept": ""},
         "gsmbig_kept": {"n": 1475, "cal_n": 200, "min_digits": 3, "keep_spent": False, "kept": f"{R}/data/math/gsmbig_kept.txt"}}
os.makedirs("lock/v2-items", exist_ok=True)
for pool, p in pools.items():
    items = V.v2_pool(pool, p["n"], S["seeds"]["audit_seed"], p["min_digits"], True, "data/math/gsmbig_kept.txt" if p["kept"] else None)
    assert len(items) == p["n"], (pool, len(items))
    ids = [x["id"] for x in V.split_items(items, "judged", p["cal_n"], S["seeds"]["split_seed"])]
    assert len(set(ids)) == len(ids) == p["n"] - p["cal_n"]
    with open(f"lock/v2-items/{pool}.txt", "w") as f:
        f.write("\n".join(ids) + "\n")

arms = {"bprod": ["not_told", *TOLD], "gsmbig_kept": ["not_told"]}
fmts = {"bprod/not_told": H["fmts"]["bprod/not_told"], **{f"bprod/{a}": "ref" for a in TOLD}, "gsmbig_kept/not_told": H["fmts"]["bprod/not_told"]}


def cell(m, pool, arm):
    k = PARTS[pool] if arm == "not_told" else 1
    f = lambda d, tail="": [f"data/v2/{m}_{pool}_{arm}_d{d}_p{i}of{k}{tail}.jsonl" for i in range(k)]  # noqa: E731
    c = {"d1": f(1), "d2": f(2)}
    if arm == "not_told":
        c |= {"margins": f(1, "_margin"), "margins2": f(1, "_margin2")}
        if pool == "bprod":
            c["runner_whole"] = [f"data/v2/{m}_{pool}_{arm}_whole.jsonl"]
    return c | {"items": f"lock/v2-items/{pool}.txt"}


checked = json.loads(next(x for x in open("analysis/v2_paths.txt") if "for the judged manifest" in x).split("): ", 1)[1])
man = {"lock": "judged", "lock_file": "lock/v2-lock.json", "seed": "v2-judged/1", "nboot": 10000,
       "s7_plants": ["first", "all", "late", "mirror", "drop", "app", "pm1"], "word_pool": "gsmbig_kept",
       "agreement_sd": 0.057, "test_noise": 1.0, "s7_line": 0.1,
       "models": {m: {"family": S["models"][m]["_family"], "status": st, "params_b": params[m], "path_checked": checked[m],
                      "cells": {f"{p}/{a}": cell(m, p, a) for p, As in arms.items() for a in As}} for m, st in ADMITTED.items()}}
dump("analysis/v2_manifest.json", man)
lock = {"_about": "Protocol v2, section 14, item 9c: the judged runs' lock file, written by jobs/v2_make_lock.py. Keys starting with '_' are notes.",
        "_seeds": "The seeds lock/v2-screen.json fixed before the screen; the split the screen ran is excluded by them. This file is the seeds file.",
        "_score": "Every plant, in the record line and under the problem number: S7 decides in the record line alone, and is tabled elsewhere.",
        "lock": "judged", "protocol": "protocol-v2.md", "code_commit": CODE}
lock |= {k: S[k] for k in ("python", "env_packages_sha256", "engine_version", "scorer_versions", "runner_dtype", "scorer_dtype")}
lock |= {"files_sha256": {p: sha(f"data/{p}") for p in DATA}, "seeds": S["seeds"], "pools": pools, "arms": arms, "fmts": fmts,
         "score": {"fmts": "ref+id", "conds": H["score"]["conds"], "frame2": True}, "whole": H["whole"],
         "models": {m: S["models"][m] for m in ADMITTED}, "manifest_md5": hashlib.md5(open("analysis/v2_manifest.json", "rb").read()).hexdigest()}
dump("lock/v2-lock.json", lock)
print("written: lock/v2-items, analysis/v2_manifest.json, lock/v2-lock.json; manifest md5", lock["manifest_md5"])
