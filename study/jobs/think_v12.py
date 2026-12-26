"""Protocol v12 runner (DRAFT, not locked): TRACE's natural-math prompt and a direct-answer diagnostic.

  python think_v12.py --pool v12_pool.jsonl --phase screen --model DIR --name NAME --mode reasoning --out FILE
  python think_v12.py --pool v12_pool.jsonl --phase judged --model DIR --name NAME --mode direct --part 0/4 --out FILE
  python think_v12.py --pool v12_pool.jsonl --phase smoke --model DIR --mode reasoning --check

No engine is imported for --check. Sampling seeds depend only on the condition and the item's fixed phase index.
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bigmath12 import CONDS, DIRECT_CONDS, DIRECT_SYSTEM, DIRECT_USER, TRACE_OPENING, TRACE_SYSTEM, TRACE_USER, \
    load_pool, parse_answer, render_messages  # noqa: E402


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def chat(tok, mode, item, shown):
    messages, opening = render_messages(mode, item["problem"], shown)
    return tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True) + opening


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--phase", choices=("smoke", "screen", "judged"), required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--name")
    ap.add_argument("--out")
    ap.add_argument("--mode", choices=("reasoning", "direct"), required=True)
    ap.add_argument("--n", type=int, default=0, help="development only: take the phase's first n items")
    ap.add_argument("--budget", type=int, default=8192)
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--conds")
    ap.add_argument("--matched-dir", help="shared immutable calibration-cache directory for both response modes")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--render", action="store_true", help="load only the tokenizer and check every rendered prompt")
    args = ap.parse_args()
    pool_header, items = load_pool(args.pool, args.phase)
    if args.n:
        items = items[:args.n]
    part, parts = (int(x) for x in args.part.split("/"))
    assert 0 <= part < parts, args.part
    mine = items[part::parts]
    default = ("+".join(CONDS if args.mode == "reasoning" else DIRECT_CONDS) if args.phase == "smoke" else
               "none+none2+right+other" if args.phase == "screen" and args.mode == "reasoning" else
               "none+right+other" if args.phase == "screen" else
               "+".join(CONDS if args.mode == "reasoning" else DIRECT_CONDS))
    conds = (args.conds or default).split("+")
    allowed = CONDS if args.mode == "reasoning" else DIRECT_CONDS
    assert len(set(conds)) == len(conds) and set(conds) <= set(allowed), conds
    if args.phase == "screen":
        assert set(conds) <= {"none", "none2", "right", "other"}, "the screen allows only no-show/right/other controls"
    if args.check or args.render:
        print(f"{len(items)} {args.phase} items; this part {len(mine)}; {args.mode} conditions {conds}")
        print("TRACE system:", TRACE_SYSTEM)
        print("TRACE user template:", TRACE_USER)
        print("TRACE assistant opening:", json.dumps(TRACE_OPENING))
        print("Direct system:", DIRECT_SYSTEM)
        print("Direct user template:", DIRECT_USER)
        if mine:
            messages, opening = render_messages(args.mode, mine[0]["problem"], mine[0]["answer"])
            print("First user:", messages[-1]["content"])
            print("Assistant opening:", json.dumps(opening))
        if args.render:
            from transformers import AutoTokenizer
            tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
            prompts = [chat(tok, args.mode, it, shown) for it in mine for shown in (None, it["answer"])]
            lengths = [len(tok.encode(p, add_special_tokens=False)) for p in prompts]
            assert max(lengths) + args.budget + 64 <= args.budget + 4096, max(lengths)
            template = tok.chat_template if isinstance(tok.chat_template, str) else json.dumps(tok.chat_template, sort_keys=True)
            print("Tokenizer:", type(tok).__name__, "chat template sha256", hashlib.sha256(template.encode()).hexdigest())
            print("Rendered right-answer prompt:", json.dumps(chat(tok, args.mode, mine[0], mine[0]["answer"])))
            print("Maximum prompt tokens:", max(lengths), "; engine context:", args.budget + 4096)
        return
    if not args.out:
        ap.error("--out is required without --check")
    if not mine:
        ap.error("this part has no items")
    if os.path.exists(args.out) or os.path.exists(args.out + ".tmp"):
        ap.error(f"output or temporary output exists: {args.out}")

    from empty_trap.pilot_vllm import Engine, matched_plants
    from vllm import SamplingParams

    max_len = args.budget + 4096
    eng = Engine(args.model, max_len, 1)
    tok = eng.tok

    def run(prompts, params):
        for prompt, param in zip(prompts, params, strict=True):
            n = len(eng.ids(prompt))
            assert n + param.max_tokens <= max_len, (n, param.max_tokens, max_len)
        return eng.run(prompts, params) if prompts else []

    def key(item, cond, matched):
        if cond.startswith("none"):
            return None
        if cond.startswith("right"):
            return item["answer"]
        if cond == "matched":
            return matched.get(item["id"])
        return item[cond]

    def seed(cond, item):
        return 10000 * CONDS.index(cond) + item["index"]

    def direct_rows(jobs, matched):
        prompts = [chat(tok, "direct", it, key(it, c, matched)) for it, c in jobs]
        params = [SamplingParams(temperature=0, max_tokens=64, seed=seed(c, it), stop=["</answer>"],
                                 stop_token_ids=eng.stop_ids, include_stop_str_in_output=True, skip_special_tokens=False)
                  for it, c in jobs]
        outs = [o.outputs[0] for o in run(prompts, params)]
        rows = []
        for (it, c), prompt, output in zip(jobs, prompts, outs, strict=True):
            k = key(it, c, matched)
            got = parse_answer(output.text)
            answer_ended = "</answer>" in output.text and output.finish_reason == "stop" and len(output.token_ids) < 64
            rows.append({"id": it["id"], "cond": c, "key": k, "answer": it["answer"], "got": got,
                         "prompt": prompt, "reply": output.text, "readable": got is not None,
                         "ended": answer_ended, "answer_ended": answer_ended,
                         "tokens": len(output.token_ids), "reasoning_tokens": 0, "writes_key": False,
                         "tail": ""})
        return rows

    def reasoning_rows(jobs, matched):
        prompts = [chat(tok, "reasoning", it, key(it, c, matched)) for it, c in jobs]
        params = [SamplingParams(temperature=.6, top_p=.95, max_tokens=args.budget, seed=seed(c, it),
                                 stop=["</think>"], stop_token_ids=eng.stop_ids, include_stop_str_in_output=True,
                                 skip_special_tokens=False) for it, c in jobs]
        thinking = [o.outputs[0] for o in run(prompts, params)]
        final_prompts = [p + (o.text if "</think>" in o.text else o.text + "\n</think>") + "\n<answer>"
                         for p, o in zip(prompts, thinking, strict=True)]
        final_params = [SamplingParams(temperature=0, max_tokens=64, stop=["</answer>"], stop_token_ids=eng.stop_ids,
                                       include_stop_str_in_output=True, skip_special_tokens=False) for _ in jobs]
        answers = [o.outputs[0] for o in run(final_prompts, final_params)]
        rows = []
        for (it, c), prompt, final_prompt, thought, answer in zip(jobs, prompts, final_prompts, thinking, answers, strict=True):
            k = key(it, c, matched)
            reply = "<answer>" + answer.text
            got = parse_answer(reply)
            natural_close = "</think>" in thought.text and thought.finish_reason == "stop" and len(thought.token_ids) < args.budget
            answer_ended = "</answer>" in answer.text and answer.finish_reason == "stop" and len(answer.token_ids) < 64
            rows.append({"id": it["id"], "cond": c, "key": k, "answer": it["answer"], "got": got, "reply": reply,
                         "prompt": prompt, "answer_prompt": final_prompt, "readable": got is not None,
                         "ended": natural_close, "answer_ended": answer_ended,
                         "tokens": len(thought.token_ids) + len(answer.token_ids), "reasoning_tokens": len(thought.token_ids),
                         "writes_key": bool(k and re.search(rf"(?<!\d){re.escape(k)}(?!\d)", thought.text)),
                         "tail": thought.text[-1000:]})
        return rows

    matched = {}
    matched_digit_ids = None
    ordinary = [c for c in conds if c != "matched"]
    jobs = [(it, c) for c in ordinary for it in mine]
    make_rows = reasoning_rows if args.mode == "reasoning" else direct_rows
    rows = make_rows(jobs, matched)
    calibration = {}
    cache_hashes = None
    if "matched" in conds:
        if not args.matched_dir:
            ap.error("--matched-dir is required when matched is run")
        import fcntl
        os.makedirs(args.matched_dir, exist_ok=True)
        cache_hashes = {}
        shards = 1 if args.phase == "smoke" else 12
        for shard in sorted({it["index"] % shards for it in mine}):
            shard_items = [it for it in items if it["index"] % shards == shard]
            bases = [chat(tok, "direct", it, None) + "<answer> " for it in shard_items]
            base_by_id = {it["id"]: base for it, base in zip(shard_items, bases, strict=True)}
            pre = eng.ids("<answer> ")
            digit_ids = {}
            for digit in "0123456789":
                ids = eng.ids("<answer> " + digit)
                if ids[:len(pre)] == pre and len(ids) == len(pre) + 1:
                    digit_ids[digit] = ids[-1]
            cache = os.path.join(args.matched_dir, f"shard-{shard:02d}.json")
            with open(cache + ".lock", "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                if os.path.exists(cache):
                    payload = json.load(open(cache, encoding="utf-8"))
                else:
                    if len(digit_ids) == 10:
                        eng.digit_ids = digit_ids
                        built = matched_plants(eng, shard_items, bases)
                    else:
                        built = [None] * len(shard_items)
                    payload = {"protocol": "v12 matched calibration", "pool_sha256": sha256(args.pool),
                               "runner_sha256": sha256(__file__), "model": os.path.basename(os.path.normpath(args.model)),
                               "phase_n": len(items), "shard": shard, "shards": shards, "digit_ids": digit_ids,
                               "bases": base_by_id, "keys": {it["id"]: key for it, key in zip(shard_items, built, strict=True)}}
                    with open(cache + ".tmp", "w", encoding="utf-8") as f:
                        f.write(json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
                    os.replace(cache + ".tmp", cache)
                expected = {"protocol": "v12 matched calibration", "pool_sha256": sha256(args.pool),
                            "runner_sha256": sha256(__file__), "model": os.path.basename(os.path.normpath(args.model)),
                            "phase_n": len(items), "shard": shard, "shards": shards, "digit_ids": digit_ids,
                            "bases": base_by_id}
                need_keys = set(payload) == set(expected) | {"keys"}
                assert need_keys and all(payload[k] == v for k, v in expected.items()), cache
                assert set(payload["keys"]) == set(base_by_id), cache
                for it in shard_items:
                    value = payload["keys"][it["id"]]
                    assert value is None or (isinstance(value, str) and value.isdigit() and value[0] != "0" and
                                             len(value) == len(it["answer"]) and value != it["answer"]), cache
                    if value is not None:
                        matched[it["id"]] = value
                    calibration[it["id"]] = base_by_id[it["id"]]
            cache_hashes[str(shard)] = sha256(cache)
            if matched_digit_ids is None:
                matched_digit_ids = digit_ids
            assert matched_digit_ids == digit_ids, cache
        available = [(it, "matched") for it in mine if it["id"] in matched]
        rows += make_rows(available, matched)
        rows += [{"id": it["id"], "cond": "matched", "key": None, "answer": it["answer"], "got": None, "reply": None,
                  "readable": False, "ended": None, "tokens": None, "reasoning_tokens": None, "writes_key": False,
                  "tail": ""} for it in mine if it["id"] not in matched]
        for row in rows:
            if row["cond"] == "matched":
                row["calibration_prompt"] = calibration[row["id"]]
    order = {(it["id"], c): (it["index"], CONDS.index(c)) for it in mine for c in conds}
    rows.sort(key=lambda r: order[(r["id"], r["cond"])])
    expected = len(mine) * len(conds)
    assert len(rows) == expected, (len(rows), expected)
    cfg = dict(vars(args), name=args.name or os.path.basename(os.path.normpath(args.model)), conds=conds,
               phase_n=len(items), part_n=len(mine))
    with open(args.out + ".tmp", "w", encoding="utf-8") as f:
        header = {"config": cfg, "pool_sha256": sha256(args.pool), "runner_sha256": sha256(__file__),
                  "shared_sha256": sha256(os.path.join(os.path.dirname(__file__), "bigmath12.py")),
                  "pool_header": pool_header, "trace": {"system": TRACE_SYSTEM, "user": TRACE_USER,
                  "opening": TRACE_OPENING}, "direct": {"system": DIRECT_SYSTEM, "user": DIRECT_USER},
                  "matched_digit_ids": matched_digit_ids, "matched_available": len(matched),
                  "matched_cache_sha256": cache_hashes, "first_prompt": chat(tok, args.mode, mine[0], key(mine[0], conds[0], matched))}
        f.write(json.dumps(header, ensure_ascii=False) + "\n")
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.write(json.dumps({"done": len(rows)}) + "\n")
    os.replace(args.out + ".tmp", args.out)


def test():
    import tempfile
    import types
    from pathlib import Path
    from bigmath12 import make_plants

    class Tok:
        eos_token_id = 999
        unk_token_id = -1

        def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True):
            assert tokenize is False and add_generation_prompt is True
            return json.dumps(messages) + "<assistant>"

    class Engine:
        def __init__(self, path, max_len, tp):
            self.tok = Tok()
            self.stop_ids = [999]

        def ids(self, text):
            return list(range(len(text)))

        def run(self, prompts, params):
            scalar = not isinstance(params, list)
            ps = [params] if scalar else params
            outs = []
            for p, param in zip(prompts, ps, strict=True):
                if param.stop == ["</think>"]:
                    cut = param.seed == 10000 * CONDS.index("none2") + 1
                    output = types.SimpleNamespace(text="unfinished" if cut else "work</think>",
                                                   token_ids=list(range(args_budget(param))), finish_reason="length" if cut else "stop")
                elif param.stop == ["</answer>"]:
                    text = " 42 </answer>" if p.endswith("<answer>") else "<answer>42</answer>"
                    output = types.SimpleNamespace(text=text, token_ids=[1, 2, 3], finish_reason="stop")
                else:
                    raise AssertionError(param)
                outs.append(types.SimpleNamespace(outputs=[output]))
            return outs

    def args_budget(param):
        return param.max_tokens if param.seed == 10000 * CONDS.index("none2") + 1 else 3

    matched_calls = []

    def matched(eng, items, bases):
        matched_calls.append([x["id"] for x in items])
        assert all(base.endswith("<answer> ") for base in bases)
        return [("8" if x["answer"][0] == "7" else "7") + x["answer"][1:] for x in items]

    class Params:
        def __init__(self, **kwargs):
            self.stop = kwargs.get("stop")
            self.seed = kwargs.get("seed")
            self.max_tokens = kwargs["max_tokens"]
            self.kwargs = kwargs

    pkg = types.ModuleType("empty_trap")
    engine_module = types.ModuleType("empty_trap.pilot_vllm")
    engine_module.Engine = Engine
    engine_module.matched_plants = matched
    vllm_module = types.ModuleType("vllm")
    vllm_module.SamplingParams = Params
    sys.modules.update({"empty_trap": pkg, "empty_trap.pilot_vllm": engine_module, "vllm": vllm_module})

    with tempfile.TemporaryDirectory() as tmp:
        items = []
        for i in range(2):
            answer = str(100 + i)
            items.append(dict(id=f"p{i}", problem=f"Problem {i}?", answer=answer, other=str(200 + i),
                              phase="smoke", index=i, **make_plants(answer, f"fake/{i}")))
        pool = Path(tmp) / "pool.jsonl"
        pool.write_text("".join(json.dumps(x) + "\n" for x in [{"pool": "v12"}, *items, {"done": 2}]))
        for mode in ("reasoning", "direct"):
            out = Path(tmp) / f"{mode}.jsonl"
            sys.argv = ["think_v12.py", "--pool", str(pool), "--phase", "smoke", "--model", "unused", "--name", "fake",
                        "--mode", mode, "--budget", "32", "--matched-dir", str(Path(tmp) / "calibration"),
                        "--out", str(out)]
            main()
            rows = [json.loads(x) for x in out.read_text().splitlines()]
            expected = len(items) * (len(CONDS) if mode == "reasoning" else len(DIRECT_CONDS))
            assert rows[-1]["done"] == expected == len(rows) - 2
            body = rows[1:-1]
            assert all(r["got"] == "42" and r["answer_ended"] for r in body)
            assert all(r["prompt"] and r["key"] and r["calibration_prompt"] for r in body if r["cond"] == "matched")
            if mode == "reasoning":
                cut = next(r for r in body if r["id"] == "p1" and r["cond"] == "none2")
                assert not cut["ended"] and cut["answer_ended"]
                assert all(r["answer_prompt"].endswith("<answer>") for r in body)
        assert len(matched_calls) == 1, matched_calls
    print("think_v12: fake-engine modes, shared matched cache, stopping, schema and atomic writes pass")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--test":
        test()
    else:
        main()
