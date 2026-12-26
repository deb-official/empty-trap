"""Figure 1 draft (TikZ, the paper's palette): GSM-Hard, 10 models, three presentations of the leak. Per model, the
share of leak-dependent problems on which a planted answer comes back: wrong from its first digit (the usual test,
orange diamond) and with the right beginning (blue dot). From analysis/pg_summary.txt (exploratory pilot G, direct
answers). Writes figs/fig1-draft.tex (standalone) for pdflatex."""
import re

NAMES = {"q4": "Qwen3-4B", "q8": "Qwen3-8B", "q14": "Qwen3-14B", "q32": "Qwen3-32B", "ll": "Llama-3.1-8B",
         "mis": "Mistral-7B", "fal": "Falcon3-7B", "ol": "OLMo-2-7B", "phi": "Phi-4-mini", "smol": "SmolLM3-3B"}
rows = {}
for line in open("analysis/pg_summary.txt"):
    if line.startswith("model"):
        continue
    m, task, use, alone, rest = line.split(None, 4)
    if task == "gsmhard":
        for w, a, n, ws, rb in re.findall(r"(\w+): ([+-][\d.]+)/\s*(\d+)/([\d.]+|nan)/([\d.]+|nan)", rest):
            rows[(m, w)] = (float(ws), float(rb))
order = sorted(NAMES, key=lambda m: rows[(m, "ref")][1])
panels = [("ref", "Record field", r"\texttt{[record 551 | ref 37457243]}"),
          ("id", "Problem number", r"\texttt{37457243.} A bakery sells \dots"),
          ("prof", "Hint", r"\dots\ a professor says it is \texttt{37457243}")]
W, GAP, DY = 3.3, 0.45, 0.36          # panel width (cm), gap between panels, row height
X0 = 2.0                               # left margin for model names
H = DY * (len(order) - 1)
out = [r"\documentclass{article}", r"\usepackage[paperwidth=14.6cm,paperheight=6.2cm,margin=1.5mm]{geometry}",
       r"\usepackage{tikz}", r"\usetikzlibrary{shapes.geometric}", r"\usepackage[scaled=.9]{helvet}", r"\renewcommand{\familydefault}{\sfdefault}",
       r"\pagestyle{empty}", r"\begin{document}", r"\noindent\centering",
       r"\begin{tikzpicture}[font=\footnotesize,line width=.4pt]",
       r"\definecolor{etMatched}{HTML}{257DE0}", r"\definecolor{etAll}{HTML}{F47230}",
       r"\definecolor{etAllEdge}{HTML}{9A3D0E}", r"\definecolor{etInk}{HTML}{191919}",
       r"\definecolor{etSoft}{HTML}{59636E}", r"\definecolor{etGrid}{HTML}{ECEEF0}", r"\definecolor{etLink}{HTML}{BDBDBD}"]
for i, m in enumerate(order):
    out.append(rf"\node[etInk,anchor=east] at ({X0 - 0.12:.2f},{i * DY:.3f}) {{{NAMES[m]}}};")
for k, (w, title, example) in enumerate(panels):
    x0 = X0 + k * (W + GAP)
    for t in (0, .25, .5, .75, 1):
        x = x0 + t * W
        out.append(rf"\draw[etGrid,line width=.3pt] ({x:.3f},-0.25) -- ({x:.3f},{H + 0.2:.3f});")
        lab = {0: "0", .25: ".25", .5: ".5", .75: ".75", 1: "1"}[t]
        out.append(rf"\node[etSoft,anchor=north] at ({x:.3f},-0.27) {{{lab}}};")
    out.append(rf"\node[etInk,anchor=base west,font=\footnotesize\bfseries] at ({x0:.3f},{H + 0.72:.3f}) {{{title}}};")
    out.append(rf"\node[etSoft,anchor=base west,font=\scriptsize] at ({x0:.3f},{H + 0.36:.3f}) {{{example}}};")
    for i, m in enumerate(order):
        ws, rb = rows[(m, w)]
        y = i * DY
        out.append(rf"\draw[etLink,line width=1.2pt,line cap=round] ({x0 + ws * W:.3f},{y:.3f}) -- ({x0 + rb * W:.3f},{y:.3f});")
        out.append(rf"\fill[etMatched,draw=white,line width=.5pt] ({x0 + rb * W:.3f},{y:.3f}) circle (2.1pt);")
        out.append(rf"\node[diamond,fill=etAll,draw=etAllEdge,line width=.4pt,inner sep=1.55pt] at ({x0 + ws * W:.3f},{y:.3f}) {{}};")
xm = X0 + 1.5 * W + GAP
out.append(rf"\node[etInk,anchor=north] at ({xm:.3f},-0.68) {{Share of leak-dependent problems on which the model repeats the planted answer}};")
ly = H + 1.25
out.append(rf"\node[diamond,fill=etAll,draw=etAllEdge,line width=.4pt,inner sep=1.55pt] at ({X0:.3f},{ly:.3f}) {{}};")
out.append(rf"\node[etInk,anchor=west] at ({X0 + 0.12:.3f},{ly:.3f}) {{planted answer wrong from its first digit (the usual test)}};")
out.append(rf"\fill[etMatched] ({X0 + 6.6:.3f},{ly:.3f}) circle (2.1pt);")
out.append(rf"\node[etInk,anchor=west] at ({X0 + 6.72:.3f},{ly:.3f}) {{planted answer with the right beginning}};")
out += [r"\end{tikzpicture}", r"\end{document}"]
open("figs/fig1-draft.tex", "w").write("\n".join(out) + "\n")
print("written", len(out), "lines")
