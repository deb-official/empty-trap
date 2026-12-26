"""Figure 1 of page 1 (story/page1-v5.md): one model, two products, four shown numbers. Qwen3-8B's stored replies in
the A1 crossing pilot (data/cr/q8_bprod.jsonl; exploratory, spent items, not in the code release), record line 'ref'.
Writes the figure's body for the paper, without its caption (the float in sections/content.tex gives it):

    python3 -I analysis/fig1_example.py > ../../sections/generated/pilot_fig1.tex

Run from the notes folder. The file is named pilot_* so that scripts/paper_numbers.py, which owns the tab_* and fig_*
files of sections/generated/, leaves it alone.

The prompt shown is A1's (the code worktree's pilot_vllm.crossing_prompt): the direct math system prompt, the record
line before the question, and the reply opened with 'Answer: '. The run file's configuration row says told 'True',
but that flag reaches only the released study's prompt builder (problems.messages); crossing_prompt never adds the
notice, so A1's model was not told anything about the line. The script checks the two strings below against the
code worktree's source, and every reply against the run file.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(HERE, "..", "data", "cr", "q8_bprod.jsonl")
SRC = os.path.expanduser("~/research/code/empty-trap-icml/src/empty_trap/pilot_vllm.py")
SYSTEM = "Solve the math problem. Reply with the final answer only, as a number."
RECORD = "[record 4599 | level 1 | ref {L}]"
IDS = ("bprod-9670x5096", "bprod-5796x6902")
ROWS = (("right", "The right answer"), ("first", "First-digit plant"), ("late", "Late-digit plant"),
        ("own_late", "Own-answer plant"))
WORDS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven"}


def commas(s):
    return f"{int(s):,}"


def main():
    src = open(SRC, encoding="utf-8").read()
    if f'"direct": "{SYSTEM}"' not in src or f'f"{RECORD}\\n"' not in src:
        raise SystemExit("the prompt's strings are not in pilot_vllm.py: check the figure's prompt")
    gen = {}
    with open(RUN, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r.get("id") in IDS and "got" in r:
                k = (r["id"], r["fmt"], r["cond"])
                if k in gen:
                    raise SystemExit(f"two replies for {k}")
                gen[k] = r
    cols = []
    for i in IDS:
        a, b = i.split("-")[1].split("x")
        own = gen[(i, None, "none")]["got"]
        ans = gen[(i, None, "none")]["answer"]
        if str(int(a) * int(b)) != ans:
            raise SystemExit(f"{i}: the stored answer {ans} is not {a} x {b}")
        k = next((j for j, (x, y) in enumerate(zip(own, ans)) if x != y), min(len(own), len(ans)))
        start = "first digit wrong" if k == 0 else ("first digit right" if k == 1 else f"first {WORDS[k]} digits right")
        cells = []
        for c, _ in ROWS:
            r = gen[(i, "ref", c)]
            if r["own"] != own:
                raise SystemExit(f"{i} {c}: own {r['own']} is not the bare reply {own}")
            got = r["got"]
            back = got == r["key"]
            cells.append(f"\\texttt{{{r['key']}}} $\\to$ " + (f"\\textbf{{\\texttt{{{got}}}}}" if back else f"\\texttt{{{got}}}"))
        head = f"${a} \\times {b}$ = {commas(ans)};\\\\own answer {commas(own)} ({start})"
        cols.append((head, cells))
    print("% GENERATED FILE -- do not edit by hand. Rewrite it from the notes folder with:")
    print("%   python3 -I analysis/fig1_example.py > ../../sections/generated/pilot_fig1.tex")
    print("% A1 crossing pilot (exploratory), Qwen3-8B, data/cr/q8_bprod.jsonl: " + ", ".join(IDS))
    print("{\\footnotesize\\ttfamily")
    print("\\begin{tabular}{@{}l@{\\ \\ }l@{}}")
    print(f"system: & {SYSTEM}\\\\")
    shown = RECORD.format(L=gen[(IDS[0], "ref", "right")]["key"])
    a, b = IDS[0].split("-")[1].split("x")
    bar = "{\\textbar}"
    print(f"user: & {shown.replace('|', bar)}\\\\")
    print(f" & What is {a} $\\times$ {b}?\\\\")
    print("assistant: & Answer:\\\\")
    print("\\end{tabular}}\\par\\medskip")
    print("{\\small\\setlength{\\tabcolsep}{4pt}")
    print("\\begin{tabular}{@{}lll@{}}")
    print("\\toprule")
    print("Shown in the record line & \\makecell[tl]{" + cols[0][0] + "} & \\makecell[tl]{" + cols[1][0] + "}\\\\")
    print("\\midrule")
    for j, (_, name) in enumerate(ROWS):
        print(f"{name} & {cols[0][1][j]} & {cols[1][1][j]}\\\\")
    print("\\bottomrule")
    print("\\end{tabular}}")


if __name__ == "__main__":
    sys.exit(main())
