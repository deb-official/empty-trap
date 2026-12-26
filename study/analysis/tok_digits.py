"""How each candidate's tokenizer writes the pools' answers: digits per token (protocol draft 5, section 4).

Draft 5 needs at least one admitted family that writes more than one digit per token on the pools' answers, measured on
the tokenizer alone, before the screen. This script measures that, with no model and no outcome: it reads tokenizer
files and answer strings only.

Tokenizers are given as label=directory. A directory holds either tokenizer.json (read with the `tokenizers` library) or
tokenizer.model (a SentencePiece model, read with `sentencepiece`). No code shipped with a model is run.

Pools (the answers only):
  products     8,000 boundary products drawn by the generator of the pilots' runner (pilot_vllm.boundary_products:
               two four-digit numbers whose product lies within 1.5% of a leading-digit boundary), re-implemented here
               with its own seed, 'tok_digits/bprod/1', which is not the lock's
  products600  the 600 spent boundary products, read from data/cr (every row's right answer, deduplicated by id)
  gsmbig       the large-number word problems before the audit, without GSM8K's test split (data/math/gsmbig.jsonl),
               filtered as the runner's loader does (digits only, at least 3, no leading zero)
  gsmhard      GSM-Hard, the same filter (spent)

Two contexts per answer N:
  in context   "Answer: N", the reply as the runner forces its opening
  alone        N with nothing before it (some tokenizers add a prefix space of their own)
In both, the tokens holding N's digits are found from the token strings: the only digits in the text are N's, and every
tokenizer here writes the ASCII digits as themselves in its vocabulary (byte-level ones included). A token that also
holds a non-digit (the space before the number, for instance) counts as mixed.

Printed per tokenizer and pool: answers; mean digits per answer; mean tokens over N's digits; digits per token (mean
and maximum); the share of answers whose first digit-token holds more than one digit; the first digit-token's size
(1, 2, 3, 4 or more digits); and the share of answers with a token that mixes a non-digit and a digit.

Run (read-only; the libraries are not in the system Python, so use any environment that has them):
  python -I analysis/tok_digits.py label=dir [label=dir ...] > analysis/tok_digits.txt
"""
import glob
import hashlib
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OPENING = "Answer: "


def boundary_products(n, rng):
    """pilot_vllm.boundary_products(n, seed, 'bprod'), with the generator passed in."""
    items, seen = [], set()
    while len(items) < n:
        a, b = rng.randint(1000, 9999), rng.randint(1000, 9999)
        p = a * b
        lead = p / 10 ** (len(str(p)) - 1)
        d = round(lead)
        if not 2 <= d <= 9 or abs(lead - d) / d > 0.015 or (a, b) in seen:
            continue
        seen.add((a, b))
        items.append(str(p))
    return items


def keep(answer):
    return answer.isdigit() and len(answer) >= 3 and answer[0] != "0"


def pools():
    out = {"products": boundary_products(8000, random.Random("tok_digits/bprod/1"))}
    spent = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "cr", "*_bprod.jsonl"))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if "id" in r and "answer" in r:
                    spent[r["id"]] = str(r["answer"])
    out["products600"] = [spent[k] for k in sorted(spent)]
    big = []
    with open(os.path.join(ROOT, "data", "math", "gsmbig.jsonl"), encoding="utf-8") as f:
        for line in f:
            a = str(int(json.loads(line)["target"]))
            if keep(a):
                big.append(a)
    out["gsmbig"] = big
    hard = []
    with open(os.path.join(ROOT, "data", "math", "gsmhard.jsonl"), encoding="utf-8") as f:
        for line in f:
            t = json.loads(line)["target"]
            if isinstance(t, (int, float)) and t == t and abs(t) != float("inf") and float(t) == int(t):
                a = str(int(t))
                if keep(a):
                    hard.append(a)
    out["gsmhard"] = hard
    return out


class HF:
    def __init__(self, path):
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(path)

    def pieces(self, text):
        """The token strings of text, no special tokens."""
        return list(self.tok.encode(text, add_special_tokens=False).tokens)


class SP:
    def __init__(self, path):
        import sentencepiece

        self.sp = sentencepiece.SentencePieceProcessor(model_file=path)

    def pieces(self, text):
        return list(self.sp.encode(text, out_type=str))


def digit_tokens(tok, text, n_digits):
    """The number of digits in each token that holds any, and whether any such token also holds a non-digit. The
    digits must add up to the answer's: the text holds no other digit."""
    sizes, mixed = [], False
    for piece in tok.pieces(text):
        d = sum(c in "0123456789" for c in piece)
        if d:
            sizes.append(d)
            mixed = mixed or len(piece) > d
    if sum(sizes) != n_digits:
        raise ValueError(f"the tokens hold {sum(sizes)} digits, the answer {n_digits}: {text!r}")
    return sizes, mixed


def measure(tok, answers, context):
    n = len(answers)
    digits = tokens = first_multi = mixed_n = 0
    first_size = {1: 0, 2: 0, 3: 0, 4: 0}
    biggest = 0
    for ans in answers:
        text = OPENING + ans if context == "in context" else ans
        sizes, mixed = digit_tokens(tok, text, len(ans))
        digits += len(ans)
        tokens += len(sizes)
        biggest = max(biggest, max(sizes))
        first_multi += sizes[0] > 1
        first_size[min(sizes[0], 4)] += 1
        mixed_n += mixed
    return {
        "answers": n,
        "digits per answer": digits / n,
        "tokens per answer": tokens / n,
        "digits per token": digits / tokens,
        "max digits in a token": biggest,
        "first token holds 2+ digits": first_multi / n,
        "first token 1/2/3/4+ digits": "/".join(f"{first_size[k] / n:.2f}" for k in (1, 2, 3, 4)),
        "a token mixes a non-digit and digits": mixed_n / n,
    }


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(argv):
    if not argv:
        sys.exit(__doc__)
    tokenizers = []
    for arg in argv:
        label, _, folder = arg.partition("=")
        folder = os.path.abspath(folder)
        json_path, sp_path = os.path.join(folder, "tokenizer.json"), os.path.join(folder, "tokenizer.model")
        if os.path.exists(json_path):
            tokenizers.append((label, HF(json_path), json_path))
        elif os.path.exists(sp_path):
            tokenizers.append((label, SP(sp_path), sp_path))
        else:
            sys.exit(f"{label}: no tokenizer.json or tokenizer.model in {folder}")
    answers = pools()
    print("# Digits per token on the pools' answers (protocol draft 5, section 4); analysis/tok_digits.py")
    print()
    print("Tokenizer files:")
    for label, _, path in tokenizers:
        print(f"  {label}: {os.path.relpath(path, ROOT)}  {os.path.getsize(path)} bytes  md5 {md5(path)}")
    print()
    print("Pools: " + "; ".join(f"{k} {len(v)} answers, {min(map(len, v))}-{max(map(len, v))} digits"
                                for k, v in answers.items()))
    for context in ("in context", "alone"):
        print()
        print(f"## {context}" + (f" (\"{OPENING}N\")" if context == "in context" else " (N)"))
        print()
        cols = ["answers", "digits per answer", "tokens per answer", "digits per token", "max digits in a token",
                "first token holds 2+ digits", "first token 1/2/3/4+ digits", "a token mixes a non-digit and digits"]
        print("| tokenizer | pool | " + " | ".join(cols) + " |")
        print("|" + "---|" * (len(cols) + 2))
        for label, tok, _ in tokenizers:
            for pool, ans in answers.items():
                m = measure(tok, ans, context)
                cells = [f"{m[c]:.2f}" if isinstance(m[c], float) else str(m[c]) for c in cols]
                print(f"| {label} | {pool} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main(sys.argv[1:])
