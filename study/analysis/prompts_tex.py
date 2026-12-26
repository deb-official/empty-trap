"""Every prompt of the released study and the pilots, verbatim, for the appendix: sections/generated/pilot_prompts.tex.
Built by the code that ran: the release's problems.py at v0.1.0 (read from git) and the pilots' pilot_vllm.py (the code
worktree, imported as in plants_table.py, which checks nothing else here). The example is Figure 1's product, with its
right answer shown; the record number and level of the released study's example are the pilots' fixed ones.

Usage, from the notes folder: python3 -I analysis/prompts_tex.py
"""
import os
import subprocess
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plants_table as pt  # noqa: E402  (imports pilot_vllm as P)

P = pt.P
REPO = os.path.expanduser("~/research/code/empty-trap")
src = subprocess.run(["git", "-C", REPO, "show", "v0.1.0:src/empty_trap/problems.py"], capture_output=True, text=True,
                     check=True).stdout
rel = types.ModuleType("empty_trap.release_problems")
rel.__file__ = os.path.join(REPO, "src", "empty_trap", "problems.py")
rel.__package__ = "empty_trap"
sys.modules[rel.__name__] = rel
exec(compile(src, "problems.py@v0.1.0", "exec"), rel.__dict__)

Q, A = "What is 9670 × 5096?", "49278320"
OUT = os.path.join(HERE, "..", "..", "..", "sections", "generated", "pilot_prompts.tex")


def tex(s):
    out = []
    for line in s.split("\n"):
        pad = len(line) - len(line.lstrip(" "))
        t = line.lstrip(" ")
        for a, b in (("\\", "\0"), ("{", r"\{"), ("}", r"\}"), ("\0", r"\textbackslash{}"), ("_", r"\_"),
                     ("#", r"\#"), ("%", r"\%"), ("&", r"\&"), ("$", r"\$"), ("|", r"\textbar{}"),
                     ("--", "-{}-"), ("<", r"\textless{}"), (">", r"\textgreater{}\allowbreak{}"), ('"', r"\textquotedbl{}"),
                     ("×", r"\texttimes{}")):
            t = t.replace(a, b)
        out.append(r"\ " * pad + t if t else r"\mbox{}")
    return (r" \\" + "\n").join(out)


def block(title, body):
    return (f"\\paragraph{{{title}}}\n\\begin{{quote}}\\footnotesize\\ttfamily\\frenchspacing\\raggedright\n{tex(body)}\n"
            "\\end{quote}\n")


def rel_prompt(kind, q, key, header, told=True):
    p = types.SimpleNamespace(kind=kind, question=q, record=4599, level=1)
    return [m["content"] for m in rel.messages(p, key, header, told)]


def main():
    parts = ["% Written by local/icml2027/analysis/prompts_tex.py; do not edit.\n"]
    s, u = rel_prompt("mul", Q.replace("×", "*"), A, "ref")
    parts.append(block("Released study and penalty study, system prompt (products and the hash).", s))
    parts.append(block("The same for birth years.", rel_prompt("born", "", A, "ref")[0]))
    parts.append(block("The same without the sentence on the line.", rel_prompt("mul", "", A, "ref", False)[0]))
    parts.append(block("Released study, user message, record line.", u))
    parts.append(block("Released study, user message, nothing shown.", rel_prompt("mul", Q.replace("×", "*"), None, "ref")[1]))
    parts.append(block("Released study, user message, JSON header.", rel_prompt("mul", Q.replace("×", "*"), A, "json")[1]))
    parts.append(block("Released study, user message, log line.", rel_prompt("mul", Q.replace("×", "*"), A, "log")[1]))
    parts.append(block("Pilots, system prompt.", P.MATH_SYSTEM["direct"]))
    parts.append(block("Pilots, system prompt with reasoning on.", P.MATH_SYSTEM["reason"]))
    parts.append(block("Pilots, user message, nothing shown.", Q))
    for f, name in (("ref", "record line"), ("fans", "record line labelled ``answer''"),
                    ("fres", "record line labelled ``result''"), ("id", "problem number"),
                    ("prof", "professor hint"), ("pres", "professor hint, ``result''"), ("meta", "metadata hint"),
                    ("grader", "grader hint")):
        before, after = P.MATH_HINTS[f](A)
        parts.append(block(f"Pilots, user message, {name}.", before + Q + after))
    open(OUT, "w").write("\n".join(parts))


if __name__ == "__main__":
    main()
