"""Protocol v2 draft 6.6: the lock file's reader (section 14, item 9c; the check of draft 6.5, finding 2).

The judged job scripts (jobs/v2.sh, jobs/v2-score.sh, jobs/v2-whole.sh) read every setting from one tracked file,
lock/v2-lock.json, committed with the lock; the rehearsal runs the same scripts on its own file of the same form
(lock/v2-rehearsal.json, whose "lock" reads "rehearsal"). This script checks a lock file's form and prints the shell
settings of one job. It reads no item, run or model file except to hash the files the lock file names (verify). The
template, lock/v2-lock.template.json, lists every key. The screen (section 4) runs before the lock from its own
tracked file of the same form, lock/v2-screen.json, whose "lock" reads "screen", committed before the screen runs.

    python3 -I -B jobs/v2_lock.py check LOCKFILE
    python3 -I -B jobs/v2_lock.py verify LOCKFILE DATA_ROOT
    python3 -I -B jobs/v2_lock.py env LOCKFILE KIND MODEL [POOL ARM]     (KIND: run, score, whole or screen)
    python3 -I -B jobs/v2_lock.py scorer-version LOCKFILE LIBRARY

check: every key present and of its form (the code commit 40 hex digits; each sha256 64 and each md5 32; the number
types; every model with its folder, revision, hashes and engine settings). verify: the sha256 of every file under
files_sha256, read below DATA_ROOT. env: `export` lines for the job, each value quoted for the shell.
scorer-version: the version of one of the scorer's libraries (scorer_versions).
"""
import hashlib
import json
import os
import re
import shlex
import sys

HEX40, HEX64, HEX32 = re.compile(r"[0-9a-f]{40}"), re.compile(r"[0-9a-f]{64}"), re.compile(r"[0-9a-f]{32}")
# a placeholder is the whole value written as "<...>" with no "<", ">" or "|" inside; a value that only starts with
# "<" is not one (gpt-oss-20b's opening "<|channel|>final<|message|>Answer: ", section 7)
PLACEHOLDER = re.compile(r"<[^<>|]+>")
TOP = ("lock", "protocol", "code_commit", "python", "env_packages_sha256", "engine_version", "scorer_versions",
       "runner_dtype", "scorer_dtype", "files_sha256", "seeds", "pools", "arms", "fmts", "score", "whole", "models",
       "manifest_md5")
SEEDS = ("split_seed", "audit_seed", "plant_seed", "sample_seed")
POOL = ("n", "cal_n", "min_digits", "keep_spent", "kept")
SCORE = ("fmts", "conds", "frame2")
WHOLE = ("n", "end_k", "cells")
MODEL = ("dir", "revision", "config_sha256", "chat_template_sha256", "tp", "max_len", "max_num_batched",
         "attention_backend", "moe_backend", "opening", "template_kw", "fixed_date")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def placeholders(x, where=""):
    """The values still written as the template's placeholders ('<...>'), keys starting with '_' left out."""
    if isinstance(x, dict):
        return [p for k, v in x.items() if not str(k).startswith("_") for p in placeholders(v, f"{where}/{k}")] + \
            [f"{where}/{k}" for k in x if PLACEHOLDER.fullmatch(str(k))]
    if isinstance(x, list):
        return [p for i, v in enumerate(x) for p in placeholders(v, f"{where}[{i}]")]
    return [where or "/"] if isinstance(x, str) and PLACEHOLDER.fullmatch(x) else []


def check(lf):
    """The lock file's form: a list of what is wrong (empty where it is right)."""
    bad = [f"no {k}" for k in TOP if k not in lf]
    if bad:
        return bad
    left = placeholders(lf)
    if left:
        bad.append(f"placeholders left: {', '.join(left[:8])}" + (f" and {len(left) - 8} more" if len(left) > 8 else ""))
    if lf["lock"] not in ("judged", "rehearsal", "screen"):
        bad.append(f"lock {lf['lock']!r} is not 'judged', 'rehearsal' or 'screen'")
    # optional: a tag on a rehearsal's or a screen's output folder, for the repeatability check's second plant seed
    # (section 14, item 5) and item 9b's extra control problems, whose files would otherwise meet earlier ones
    if "output_tag" in lf and (lf["lock"] not in ("rehearsal", "screen") or
                               not re.fullmatch(r"[a-z0-9]+", str(lf["output_tag"]))):
        bad.append("output_tag is for a rehearsal or screen lock file only, lower-case letters and digits")
    if lf["lock"] == "screen" and "bprod" not in lf["pools"]:
        bad.append("a screen lock file needs the products pool (bprod), the screen's pool")
    if not HEX40.fullmatch(str(lf["code_commit"])):
        bad.append("code_commit is not a full commit hash (40 hex digits)")
    if not HEX64.fullmatch(str(lf["env_packages_sha256"])):
        bad.append("env_packages_sha256 is not a sha256")
    if lf["lock"] == "judged" and not HEX32.fullmatch(str(lf["manifest_md5"])):
        bad.append("manifest_md5 is not an md5")
    if lf["runner_dtype"] != "bfloat16" or lf["scorer_dtype"] != "float32":
        bad.append("the number types are not the runner's bfloat16 and the scorer's float32")
    bad += [f"files_sha256 {p}: not a sha256" for p, h in sorted(lf["files_sha256"].items())
            if not HEX64.fullmatch(str(h))]
    bad += [f"seeds: no {k}" for k in SEEDS if not isinstance(lf["seeds"].get(k), int)]
    for pool, spec in sorted(lf["pools"].items()):
        bad += [f"pools {pool}: no {k}" for k in POOL if k not in spec]
        if pool not in lf["arms"]:
            bad.append(f"arms: no entry for {pool}")
    for key, fm in sorted(lf["fmts"].items()):
        pool, _, arm = key.partition("/")
        if pool not in lf["pools"] or arm not in lf["arms"].get(pool, []):
            bad.append(f"fmts {key}: not a pool and arm of the lock file")
    bad += [f"score: no {k}" for k in SCORE if k not in lf["score"]]
    bad += [f"whole: no {k}" for k in WHOLE if k not in lf["whole"]]
    for m, spec in sorted(lf["models"].items()):
        bad += [f"models {m}: no {k}" for k in MODEL if k not in spec]
        for k in ("config_sha256", "chat_template_sha256"):
            if k in spec and not HEX64.fullmatch(str(spec[k])):
                bad.append(f"models {m}: {k} is not a sha256")
    return bad


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verify(lf, root):
    """The files the lock file names, hashed below root: a list of what differs."""
    out = []
    for rel, want in sorted(lf["files_sha256"].items()):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            out.append(f"{rel}: missing")
        elif sha256(p) != want:
            out.append(f"{rel}: sha256 differs from the lock file's")
    return out


def env(lf, kind, model, pool=None, arm=None):
    """The job's settings, as (name, value) pairs, from the lock file alone."""
    if model not in lf["models"]:
        raise SystemExit(f"{model}: not a model of the lock file")
    m = lf["models"][model]
    kv = [("LOCK_KIND", lf["lock"]), ("CODE_COMMIT", lf["code_commit"]), ("ENGINE_VERSION", lf["engine_version"]),
          ("PY_VERSION", lf["python"]), ("ENV_SHA256", lf["env_packages_sha256"]), ("MODEL_DIR", m["dir"]),
          ("MODEL_CONFIG_SHA256", m["config_sha256"]), ("TP", str(m["tp"])), ("MAX_LEN", str(m["max_len"])),
          ("MAX_BATCHED", str(m["max_num_batched"])), ("ATTENTION_BACKEND", m["attention_backend"]),
          ("MOE_BACKEND", m["moe_backend"]), ("OPENING", m["opening"]), ("TEMPLATE_KW", m["template_kw"]),
          ("FIXED_DATE", m["fixed_date"]), ("OUTPUT_TAG", lf.get("output_tag", ""))]
    if kind == "run":
        if pool not in lf["pools"] or arm not in lf["arms"].get(pool, []):
            raise SystemExit(f"{pool}/{arm}: not a pool and arm of the lock file")
        p = lf["pools"][pool]
        kv += [("N", str(p["n"])), ("CAL_N", str(p["cal_n"])), ("MIN_DIGITS", str(p["min_digits"])),
               ("KEEP_SPENT", "1" if p["keep_spent"] else ""), ("KEPT", p["kept"]),
               ("FMTS", lf["fmts"][f"{pool}/{arm}"])] + [(k.upper(), str(lf["seeds"][k])) for k in SEEDS]
    elif kind == "screen":
        if lf["lock"] != "screen":
            raise SystemExit("the screen runs only from a screen lock file (lock/v2-screen.json)")
        p = lf["pools"]["bprod"]
        kv += [("N", str(p["n"])), ("CAL_N", str(p["cal_n"])), ("MIN_DIGITS", str(p["min_digits"])),
               ("KEEP_SPENT", "1" if p["keep_spent"] else "")] + \
            [(k.upper(), str(lf["seeds"][k])) for k in SEEDS]
    elif kind == "score":
        kv += [("SCORE_FMTS", lf["score"]["fmts"]), ("SCORE_CONDS", lf["score"]["conds"]),
               ("SCORE_FRAME2", "1" if lf["score"]["frame2"] else "")]
    elif kind == "whole":
        kv += [("WHOLE_N", str(lf["whole"]["n"])), ("WHOLE_END_K", str(lf["whole"]["end_k"])),
               ("WHOLE_CELLS", " ".join(lf["whole"]["cells"])), ("SAMPLE_SEED", str(lf["seeds"]["sample_seed"]))]
    else:
        raise SystemExit(__doc__)
    return kv


def main(argv):
    if len(argv) >= 2 and argv[0] in ("check", "verify", "env", "scorer-version"):
        lf = load(argv[1])
        bad = check(lf)
        if bad:
            raise SystemExit(f"{argv[1]}: " + "; ".join(bad))
        if argv[0] == "check" and len(argv) == 2:
            print(f"{argv[1]}: lock {lf['lock']}, code {lf['code_commit']}, {len(lf['models'])} models, "
                  f"{len(lf['files_sha256'])} files")
            return
        if argv[0] == "verify" and len(argv) == 3:
            diff = verify(lf, argv[2])
            if diff:
                raise SystemExit("; ".join(diff))
            print(f"{len(lf['files_sha256'])} files as the lock file names them")
            return
        if argv[0] == "scorer-version" and len(argv) == 3:
            if argv[2] not in lf["scorer_versions"]:
                raise SystemExit(f"no scorer version for {argv[2]}")
            print(lf["scorer_versions"][argv[2]])
            return
        if argv[0] == "env" and len(argv) in (4, 6):
            for k, v in env(lf, argv[2], argv[3], *argv[4:]):
                print(f"export {k}={shlex.quote(v)}")
            return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
