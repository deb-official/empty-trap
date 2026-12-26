"""Protocol v2, before the lock: the judged path end to end on made-up replies (no GPU, no model). Five fake models under the
names, parts, presentations, scorer lists and engine records of lock/v2-lock.json and analysis/v2_manifest.json go through the
runner, and the analysis reads them as a judged manifest with --lock. Scaled: 700 products (100 of them the calibration split) and
the word pool's first 300 (100 in the split), 300 resamples; so the pools, the item files, the md5s and the resamples are the copy's own.

    python3 -I -B analysis/v2_dress.py ~/research/code/empty-trap-d61/src > analysis/v2_dress.txt      (from local/icml2027)
"""
import contextlib
import hashlib
import io
import json
import os
import random
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SRC = sys.argv[1]
sys.argv = ["v2_simtest.py", SRC]
os.environ["EMPTY_TRAP_DATA"] = os.path.abspath("data")
import v2_simtest as T  # noqa: E402

A, V, PG = T.A, T.V, T.PG
HASH = "d" * 40
N = {"bprod": (700, 100), "gsmbig_kept": (300, 100)}
KEPT = "data/math/gsmbig_kept.txt"
lock, man = json.load(open("lock/v2-lock.json")), json.load(open("analysis/v2_manifest.json"))


class Fake(T.Engine):
    """A running start (the simulated test's 'effect') on both pools; word problems have a made-up guess of the answer's length."""
    def __init__(self, items):
        super().__init__("effect")
        self.words = {x["question"]: x["answer"] for x in items}

    def find(self, pr):
        m = T.QUESTION.search(pr)
        return m.group(0) if m else next(q for q in self.words if q in pr)

    def own(self, q):
        if T.QUESTION.fullmatch(q):
            return self.guess(q)
        a = self.words[q]
        r = random.Random("word/" + q)
        return a[:2] + "".join(r.choice("0123456789") for _ in a[2:]) if r.random() < .8 else str(r.randint(1, 9)) + a[1:]

    def reply(self, pr):
        q = self.find(pr)
        own, m = self.own(q), T.SHOWN.search(pr)
        x = next((g for g in m.groups() if g), None) if m else None
        return x if x and (x[0] == own[0] or "Stanford professor" in pr and random.Random(q + "/hint").random() < .7) else own


def write(path, cfg, rows):
    with open(path, "w") as f:
        f.write(json.dumps({"config": cfg}) + "\n")
        for r in rows:
            f.write(json.dumps(r) + "\n")
        f.write(V.closing_row(len({r["id"] for r in rows}), len(rows)))


def scores(d1, fmts, conds, tag, sd):
    rows = [json.loads(x) for x in open(d1)]
    rows = [r for r in rows if "cond" in r]
    frame = {(r["fmt"], r["id"]): r["reply"] for r in rows if r["cond"] == "frame"}
    for r in rows:
        if r["fmt"] in fmts and r["cond"] in conds:
            rng = random.Random(f"{tag}/{r['fmt']}/{r['id']}/{r['key']}")
            own = PG.strict_readout(frame[r["fmt"], r["id"]]) or "0"
            u = random.Random(f"{r['id']}/{r['key']}").uniform(-4, 4)
            f1 = T.first_table(frame[r["fmt"], r["id"]]).get(r["key"][0], -9.0) + rng.gauss(0, .02)
            lp = -2 * (len(own) - T.lead_shared(r["key"], own)) + u + rng.gauss(0, sd)
            yield {"src": "v2", "fmt": r["fmt"], "id": r["id"], "key": r["key"], "own": r["R"] or "", "is_own": False, "prefix": "",
                   "m": {"toks": [r["key"][:1], r["key"][1:]], "lp": [f1, lp - f1], "end_mass": {"digit": 0.0, "comma": 0.0, "point": 0.0}}}


def main():
    print(__doc__.split("\n\n")[0] + "\n")
    S = lock["seeds"]
    with tempfile.TemporaryDirectory() as tmp:
        pools, ids = {}, {}
        for p, (n, cal) in N.items():
            pools[p] = V.v2_pool(p, n, S["audit_seed"], 3, True, KEPT if p != "bprod" else None)
            ids[p] = f"{tmp}/{p}.txt"
            open(ids[p], "w").write("\n".join(x["id"] for x in V.split_items(pools[p], "judged", cal, S["split_seed"])) + "\n")
        eng = Fake(pools["gsmbig_kept"])
        for m, spec in man["models"].items():
            e = lock["models"][m]
            rec = {"engine_version": lock["engine_version"], "dtype": lock["runner_dtype"], "max_num_batched": e["max_num_batched"],
                   "model_config_sha256": e["config_sha256"], "chat_template_sha256": e["chat_template_sha256"]}
            for cell, c in spec["cells"].items():
                pool, arm = cell.split("/")
                c["items"] = ids[pool]
                for k in ("d1", "d2", "margins", "margins2", "runner_whole"):
                    if k in c:
                        c[k] = [p.replace("data/v2", tmp) for p in c[k]]
                for d in (1, 2):
                    for i, path in enumerate(c[f"d{d}"]):
                        a = types.SimpleNamespace(task=pool, n=N[pool][0], audit_seed=S["audit_seed"], min_digits=3, split="judged",
                                                  cal_n=N[pool][1], split_seed=S["split_seed"], plant_seed=S["plant_seed"], part=f"{i}/{len(c[f'd{d}'])}",
                                                  screen=False, fmts=lock["fmts"][cell], draw=d, chunk=2000, system=arm, model=e["dir"], lock=HASH,
                                                  exclude_spent=True, kept=KEPT if pool != "bprod" else "")
                        with open(path, "w") as f, contextlib.redirect_stdout(io.StringIO()):
                            f.write(json.dumps({"config": {k: str(v) for k, v in vars(a).items()} | rec}) + "\n")
                            f.write(V.closing_row(**V.v2_run(eng, a, f)))
                fm, cd = lock["score"]["fmts"], lock["score"]["conds"]
                for key in ("margins", "margins2"):
                    for i, path in enumerate(c.get(key, [])):
                        cfg = {"model": e["dir"], "v2": c["d1"][i], "v2_fmts": fm, "v2_conds": cd, "v2_frame2": c["d2"][i] if key == "margins2" else ""}
                        write(path, cfg, list(scores(c["d1"][i], fm.split("+"), cd.split(","), f"{m}/{key}", .3)))
                for path in c.get("runner_whole", []):
                    md = lambda ps: ",".join(hashlib.md5(open(p, "rb").read()).hexdigest() for p in ps)  # noqa: E731
                    rows = [r for p in c["d1"] for r in scores(p, ["ref"], A.A_ONLY, f"{m}/whole", 0)]
                    rows = random.Random(m).sample(rows, 500)
                    write(path, {"model": e["dir"], "runs_md5": md(c["d1"]), "margins_md5": md(c["margins"])}, rows)
        man["lock_file"] = f"{tmp}/lock.json"
        json.dump(man, open(f"{tmp}/man.json", "w"))
        lock["manifest_md5"] = hashlib.md5(open(f"{tmp}/man.json", "rb").read()).hexdigest()
        json.dump(lock, open(f"{tmp}/lock.json", "w"))
        A.JUDGED_NBOOT = man["nboot"] = 300
        json.dump(man, open(f"{tmp}/man.json", "w"))
        lock["manifest_md5"] = hashlib.md5(open(f"{tmp}/man.json", "rb").read()).hexdigest()
        json.dump(lock, open(f"{tmp}/lock.json", "w"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            A.main([f"{tmp}/man.json", "--workers", "1", "--lock", HASH])
        rep = buf.getvalue().replace(tmp, "TMP")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                A.main([f"{tmp}/man.json", "--lock", "e" * 40])
            other = "READS (wrong)"
        except SystemExit as x:
            other = "stops: " + str(x.code).replace(tmp, "TMP")[:110]
    L = rep.splitlines()
    i = next(j for j, x in enumerate(L) if x.startswith("Q  "))
    print(f"the analysis read all five models; {len(L)} lines. Under another lock hash it {other}\n")
    print("\n".join(x[:230] for x in L if x.startswith("    families:") or x.startswith("  agreement, "))[:4200])
    print("\nThe sentence table:")
    print("\n".join(x[:260] for x in L[i + 2:]))


if __name__ == "__main__":
    main()
