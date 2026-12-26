"""Makes the hand audit's reading page (protocol v2, section 7) from the sampler's blinded sheets: one HTML file that works offline. It opens no
key file. The reader confirms or flags each reply; the page saves as it goes (in the browser) and writes one marks file that `split` turns into
the MARKS.tsv files `v2_audit_sample.py rates` reads. Nothing is marked in advance.

    python3 -I analysis/v2_audit_page.py page OUT.html first|second SHEET.tsv [SHEET.tsv ...]
    python3 -I analysis/v2_audit_page.py split MARKS_FILE OUTDIR
"""
import json
import os
import sys

PAGE = r"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Reply audit</title>
<style>
:root{color-scheme:light dark}body{font:16px/1.45 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1rem 1rem 6rem}
h1{font-size:1.3rem}table{width:100%;border-collapse:collapse}td,th{padding:.45rem .5rem;border-bottom:1px solid #8885;text-align:left;vertical-align:top}
.r{font-family:ui-monospace,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}.n{color:#777;width:3rem}
tr.flag{background:#e6a70033}button{font:inherit;padding:.35rem .7rem;cursor:pointer}button.on{background:#b35c00;color:#fff}
footer{position:fixed;left:0;right:0;bottom:0;background:Canvas;border-top:1px solid #8888;padding:.7rem 1rem;display:flex;gap:.7rem;align-items:center;justify-content:center;flex-wrap:wrap}
details{margin:.5rem 0 1rem}</style>
<h1>Reply audit <span id="where"></span></h1>
<details open><summary>What to do</summary>
<p>Each row shows a model's whole reply to a multiplication problem, and the number our program read from it. The program checks nothing else. Most rows should be fine.</p>
<ul><li><b>A number was read:</b> is it the number you would take as the reply's answer? If not, press <b>Misread</b>.</li>
<li><b>"unread":</b> the program took no number. Press <b>Should have been read</b> only if the reply is a bare number and nothing else.</li>
<li><b>Inside working</b> (optional; it changes no result): the reply writes a number as part of some working (steps, an equation) and not just as its answer.</li></ul>
<p>Commas, spaces around a number and a final full stop don't matter. <code>\n</code> is a line break. You can't see the problem or the right answer, on purpose. Flag what is wrong, then press
<b>I read these</b> for the page. It saves as you go, and you can stop and come back in the same browser.</p></details>
<table><thead><tr><th>#</th><th>Reply</th><th>Read as</th><th>Flag if wrong</th></tr></thead><tbody id="t"></tbody></table>
<footer><button id="b">Back</button><span id="p"></span><button id="g"><b>I read these &rarr;</b></button><button id="d" hidden><b>Save the marks file</b></button></footer>
<script>
const D=__DATA__,ROLE="__ROLE__",PER=20,K="v2audit-"+ROLE+"-__TAG__";let S=JSON.parse(localStorage.getItem(K)||"null")||{at:0,m:{},i:{},ok:{}};
const N=Math.ceil(D.length/PER),$=x=>document.getElementById(x),save=()=>localStorage.setItem(K,JSON.stringify(S));
function btn(t,on,f){const b=document.createElement("button");b.textContent=t;if(on)b.className="on";b.setAttribute("aria-pressed",on);b.onclick=f;return b}
function draw(){const t=$("t");t.textContent="";D.slice(S.at*PER,S.at*PER+PER).forEach((r,j)=>{const k=S.at*PER+j,un=r[3]==="unread",tr=document.createElement("tr");
if(S.m[k]||S.i[k])tr.className="flag";const c=(x,cl)=>{const d=document.createElement("td");d.className=cl||"";d.textContent=x;tr.append(d);return d};
c(k+1,"n");c(r[2]===""?"(empty)":r[2],"r");c(r[3],"r");const f=c("");
f.append(btn(un?"Should have been read":"Misread",!!S.m[k],()=>{S.m[k]?delete S.m[k]:S.m[k]=1;save();draw()})," ",btn("Inside working",!!S.i[k],()=>{S.i[k]?delete S.i[k]:S.i[k]=1;save();draw()}));t.append(tr)});
const done=Object.keys(S.ok).length;$("where").textContent="page "+(S.at+1)+" of "+N;$("p").textContent=done+" of "+N+" pages read, "+Object.keys(S.m).length+" flagged";
$("b").disabled=S.at===0;$("d").hidden=done<N}
$("b").onclick=()=>{S.at--;save();draw();scrollTo(0,0)};
$("g").onclick=()=>{S.ok[S.at]=1;if(S.at<N-1)S.at++;else{const x=[...Array(N).keys()].find(i=>!S.ok[i]);if(x!==undefined)S.at=x}save();draw();scrollTo(0,0)};
$("d").onclick=()=>{const o=["model\tnumber\tmark\tinside"];D.forEach((r,k)=>o.push([r[0],r[1],S.m[k]?(r[3]==="unread"?"should-read":"misread"):"ok",S.i[k]?"inside":""].join("\t")));
const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([o.join("\n")+"\n"],{type:"text/tab-separated-values"}));a.download="audit-marks-"+ROLE+".tsv";a.click()};
draw();</script></html>
"""


def main(a):
    if a[:1] == ["page"] and len(a) >= 4 and a[2] in ("first", "second"):
        import hashlib
        data = []
        for p in a[3:]:
            assert p.endswith("_audit.tsv"), p
            for line in open(p, encoding="utf-8").read().split("\n")[1:]:
                if line:
                    n, text, x, sec = line.split("\t")
                    if a[2] == "first" or sec == "second":
                        data.append([os.path.basename(p)[: -len("_audit.tsv")], int(n), text, x])
        js = json.dumps(data).replace("<", "\\u003c")
        open(a[1], "w", encoding="utf-8").write(PAGE.replace("__ROLE__", a[2]).replace("__TAG__", hashlib.md5(js.encode()).hexdigest()[:8]).replace("__DATA__", js))
        print(len(data), "replies")
    elif a[:1] == ["split"] and len(a) == 3:
        out = {}
        for line in open(a[1], encoding="utf-8").read().split("\n")[1:]:
            if line:
                m, n, mark, inside = line.split("\t")
                out.setdefault(m, []).append(f"{n}\t{mark}" + (f"\t{inside}" if inside else ""))
        for m, rows in out.items():
            open(os.path.join(a[2], f"{m}_marks.tsv"), "w", encoding="utf-8").write("\n".join(rows) + "\n")
            print(m, len(rows))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
