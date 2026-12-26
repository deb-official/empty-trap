"""Facts of the simulated engines by construction (no v2_analysis): per presentation, over P (the problems whose two
frame replies are read, B too under the professor hint, and whose draw-1 frame reply, B under the hint, is not the
answer), the share whose frame reply is the frame's number u1, the start-copy excess (R, the fixed read-out of the
draw-1 frame reply, starting with u1's leading digit, less the draw-2 frame reply), and the sizes of P from B and from
the frame reply under the professor hint. Written before the 6.2 expectations, to state them (v2_simtest.py's
docstring).

    python3 -I analysis/v2_simtest_facts.py <the runner's src folder: draft 6.1's runner, explore/v2-d61>
"""
import os, sys, tempfile
if len(sys.argv) != 2:
    raise SystemExit(__doc__)
sys.argv = ["v2_simtest.py", os.path.abspath(os.path.expanduser(sys.argv[1]))]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json  # noqa: E402
import v2_simtest as T  # noqa: E402

PG = T.PG
pool = T.V.v2_pool("bprod", T.N_POOL, 5, 3)  # the frame table, as v2_simtest.main builds it
frames = {T.QUESTION.search(x["question"]).group(0): uu for x in pool
          for uu in [T.V.frame_numbers([x], pool, 11)[x["id"]]]}
with tempfile.TemporaryDirectory() as tmp:
    for kind in T.KINDS + T.NEW:
        d1, d2 = T.run_engine(T.Engine(kind, frames if kind in ("framer", "hcopier", "leadcopy") else None), tmp)
        c = T.frame_copy(d1, d2)
        rows = [r for r in (json.loads(x) for x in open(d1)) if "config" not in r and "done" not in r]
        fr = [r for r in rows if r["cond"] == "frame" and r["fmt"] == "prof"]
        p_frame = sum(1 for r in fr if PG.strict_readout(r["reply"]) not in (None, r["answer"]))
        bare = {r["id"]: r["reply"] for r in rows if r["cond"] == "bare"}
        pw_b = sum(1 for r in fr if PG.strict_readout(bare[r["id"]]) not in (None, r["answer"])
                   and (PG.fixed_readout(bare[r["id"]]) or "")[:1] != r["answer"][:1])
        print(f"{kind:10s} " + "; ".join(f"{f}: frame-copy {c[f][0]:.3f}, start-copy excess {c[f][1]:+.3f}, P {c[f][2]}"
                                        for f in ("ref", "prof")) + f"; prof P from the frame reply {p_frame}; prof "
              f"P_w by B {pw_b}")
