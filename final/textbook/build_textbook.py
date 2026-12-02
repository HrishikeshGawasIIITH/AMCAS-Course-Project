"""Build the self-contained AMCAS project textbook -> final/textbook/AMCAS_Textbook.html

Sources: final/textbook/src/*.md (sorted by name). Markdown plus these line directives:
  @fig  <path> [{width}] | caption        embed a PNG/JPG (base64) from the project
  @code <path>[:a-b | ::name] | title     embed source (whole file, line range, or one def/class)
  @include <path>                         embed a markdown file (headings demoted to h4)
  @eq   <html>                            centred display equation
  @@html ... @@end                        raw HTML block (SVG diagrams)
  @allsource                              appendix with every source file of the project
Chapters are '# ', sections '## ', subsections '### '. Numbers and the table of contents are generated.
Usage: python final/textbook/build_textbook.py
"""
import base64, glob, html, mimetypes, os, re
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "AMCAS_Textbook.html")

SOURCES = [  # (path, one-line role) for the source appendix, in pipeline order
    ("v1/spice/mc_cell.py", "v1: Monte Carlo netlist of the OpenRAM dp_cell"),
    ("v1/spice/sweep.py", "v1: runs every VDD point"),
    ("v1/spice/sweep2.py", "v1: extra 0.85 V and 0.8 V points"),
    ("v1/spice/rawread.py", "ngspice binary .raw reader"),
    ("v1/spice/analyse.py", "v1: waveforms to fault_params.json"),
    ("v1/ml/sramfault.py", "v1: quantizer, uniform flips, SramMemory sampler"),
    ("v1/ml/run_exp.py", "v1: all experiments for one model"),
    ("v1/ml/diag_gpt2.py", "v1: per-tensor INT4 diagnostic"),
    ("v1/ml/run_all.sh", "v1: batch script (WSL)"),
    ("v1/plots.py", "v1: figures and summary.md"),
    ("sram8t/sim/cell8t.py", "8T cell netlist, flattened model cards, mismatch"),
    ("sram8t/sim/design.py", "8T sizing sweep and Monte Carlo sign-off"),
    ("sram8t/sim/postlayout.py", "128-cell PEX column check"),
    ("sram8t/sim/run27.sh", "server 27 driver for the sign-off runs"),
    ("sram8t/sim/v2char.py", "v2 characterisation: stack, write, hold, leak"),
    ("sram8t/sim/v2is.py", "v2 importance sampling of the read tail"),
    ("sram8t/sim/v2col.py", "v2 PEX column validation of the read model"),
    ("sram8t/sim/run27v2.sh", "server 27 driver for v2 characterisation"),
    ("sram8t/layout/gen_cell.py", "Magic script generator for the 8T cell"),
    ("sram8t/layout/gen_array.py", "Magic generator for the 128 x 64 array"),
    ("sram8t/layout/render.py", "layout PNG renderer"),
    ("v2/model/build_model.py", "v2 fault model builder"),
    ("v2/ml/sramfault2.py", "v2 GPU fault injector"),
    ("v2/ml/run_v2.py", "v2 experiments"),
    ("v2/ml/run_a.sh", "v2 batch script A"),
    ("v2/ml/run_b.sh", "v2 batch script B"),
    ("v2/ml/checks/gpt2_tied.py", "check: which tensor type breaks GPT-2"),
    ("v2/ml/checks/gpt2_culprit.py", "check: restore one tensor at a time, logit shift"),
    ("v2/ml/checks/final_numbers.py", "check: per-chip Vmin, ECC and polarity numbers"),
    ("v2/plots_v2.py", "v2 figures and summary_v2.md"),
    ("final/textbook/build_textbook.py", "this textbook's builder"),
]

# ------------------------------------------------------------------ code highlighting
PY_KW = set("""False None True and as assert break class continue def del elif else except finally for from global if
import in is lambda nonlocal not or pass raise return try while with yield""".split())
TOK = re.compile(r'(?P<str>"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|f?r?"(?:\\.|[^"\\\n])*"|f?r?\'(?:\\.|[^\'\\\n])*\')'
                 r'|(?P<com>(?<![\w${#])#[^\n]*|//[^\n]*)|(?P<num>\b\d+(?:\.\d+)?(?:e[+-]?\d+)?\b)|(?P<id>[A-Za-z_]\w*)|(?P<ws>\s+)|(?P<op>.)')


def highlight(src, lang):
    if lang not in ("py", "sh", "js"):
        return html.escape(src)
    out = []
    for m in TOK.finditer(src):
        k, t = m.lastgroup, m.group()
        e = html.escape(t)
        if k == "str":
            out.append(f'<span class="s">{e}</span>')
        elif k == "com" and (lang != "py" or t.startswith("#")) and not (lang == "py" and t.startswith("//")):
            out.append(f'<span class="c">{e}</span>')
        elif k == "num":
            out.append(f'<span class="n">{e}</span>')
        elif k == "id" and t in PY_KW:
            out.append(f'<span class="k">{e}</span>')
        elif k == "id" and lang == "py" and src[m.end():m.end() + 1] == "(":
            out.append(f'<span class="f">{e}</span>')
        else:
            out.append(e)
    return "".join(out)


def lang_of(p):
    return {".py": "py", ".sh": "sh", ".js": "js"}.get(os.path.splitext(p)[1], "txt")


def code_block(path, sel, title, open_=True):
    full = os.path.join(ROOT, path)
    raw = open(full, "rb").read()
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        lines = raw.decode("cp1252").splitlines()
    a, b = 1, len(lines)
    if sel and sel.startswith("::"):
        name = sel[2:]
        a = next(i for i, l in enumerate(lines, 1) if re.match(rf"\s*(def|class)\s+{re.escape(name)}\b", l))
        ind = len(lines[a - 1]) - len(lines[a - 1].lstrip())
        b = a
        for i in range(a, len(lines)):
            l = lines[i]
            if l.strip() and (len(l) - len(l.lstrip())) <= ind and not l.lstrip().startswith((")", "]", "}")):
                break
            b = i + 1
        while b > a and not lines[b - 1].strip():
            b -= 1
    elif sel:
        a, b = (int(x) for x in sel.lstrip(":").split("-"))
    body = "\n".join(lines[a - 1:b])
    nums = "\n".join(str(i) for i in range(a, b + 1))
    where = f"{path}" + (f", lines {a}–{b}" if (a, b) != (1, len(lines)) else f", {len(lines)} lines")
    head = f'<div class="codehead"><span class="file">{html.escape(where)}</span>{(" — " + html.escape(title)) if title else ""}</div>'
    pre = (f'<div class="code"><pre class="ln">{nums}</pre><pre class="src"><code>{highlight(body, lang_of(path))}</code></pre></div>')
    if open_:
        return f'<div class="codebox">{head}{pre}</div>'
    return f'<details class="codebox"><summary>{head}</summary>{pre}</details>'


def fig(path, width, caption, n):
    full = os.path.join(ROOT, path)
    mime = mimetypes.guess_type(full)[0] or "image/png"
    data = base64.b64encode(open(full, "rb").read()).decode()
    st = f' style="max-width:{width}"' if width else ""
    cap = markdown.markdown(caption).removeprefix("<p>").removesuffix("</p>")
    return (f'<figure id="fig{n}"><img src="data:{mime};base64,{data}" alt="Figure {n}"{st}>'
            f'<figcaption><b>Figure {n}.</b> {cap}<br><span class="srcpath">File: {html.escape(path)}</span></figcaption></figure>')


def include_md(path):
    raw = open(os.path.join(ROOT, path), "rb").read()
    try:
        txt = raw.decode("utf-8")
    except UnicodeDecodeError:
        txt = raw.decode("cp1252")
    txt = re.sub(r"^#{1,3} ", "#### ", txt, flags=re.M)
    return (f'<details class="incl"><summary>Full text of <code>{html.escape(path)}</code></summary>'
            f'{markdown.markdown(txt, extensions=["tables"])}</details>')


def all_source():
    parts = []
    for p, role in SOURCES:
        if os.path.exists(os.path.join(ROOT, p)):
            parts.append(code_block(p, None, role, open_=False))
    return "\n".join(parts)


# ------------------------------------------------------------------ assemble
def build():
    src = "\n\n".join(open(f, encoding="utf-8").read() for f in sorted(glob.glob(os.path.join(HERE, "src", "*.md"))))
    blocks, nfig = {}, [0]

    def tok(h):
        k = f"ZZTOK{len(blocks)}ZZ"
        blocks[k] = h
        return f"\n\n{k}\n\n"

    src = re.sub(r"^@@html\n([\s\S]*?)\n@@end$", lambda m: tok(m.group(1)), src, flags=re.M)

    def directive(m):
        kind, arg = m.group(1), m.group(2).strip()
        if kind == "fig":
            p, _, cap = arg.partition("|")
            w = re.search(r"\{(.+?)\}", p)
            nfig[0] += 1
            return tok(fig(re.sub(r"\{.+?\}", "", p).strip(), w.group(1) if w else None, cap.strip(), nfig[0]))
        if kind == "code":
            p, _, title = arg.partition("|")
            p = p.strip()
            mm = re.match(r"(.+?)(::\w+|:\d+-\d+)?$", p)
            return tok(code_block(mm.group(1), mm.group(2), title.strip()))
        if kind == "include":
            return tok(include_md(arg))
        if kind == "eq":
            return tok(f'<div class="eq">{arg}</div>')
        if kind == "allsource":
            return tok(all_source())
        return m.group(0)

    src = re.sub(r"^@(fig|code|include|eq|allsource)\b(.*)$", directive, src, flags=re.M)
    body = markdown.markdown(src, extensions=["tables", "fenced_code", "md_in_html", "attr_list", "sane_lists"])
    for k, v in blocks.items():
        body = body.replace(f"<p>{k}</p>", v).replace(k, v)

    # number headings, build TOC
    toc, cnt = [], [0, 0, 0]

    def head(m):
        lvl, text = int(m.group(1)), m.group(2)
        plain = re.sub("<[^>]+>", "", text)
        appendix = plain.startswith("Appendix")
        if lvl == 1:
            front = appendix or plain.startswith(("Preface", "How to read"))
            if not front:
                cnt[0] += 1
            cnt[1] = cnt[2] = 0
            num = "" if front else f"{cnt[0]}"
            if appendix:
                cnt[0] = ord(plain[9]) * 100     # unique ids for appendix sections
        elif lvl == 2:
            cnt[1] += 1; cnt[2] = 0
            num = f"{cnt[0]}.{cnt[1]}" if cnt[0] < 100 else ""
        else:
            cnt[2] += 1
            num = f"{cnt[0]}.{cnt[1]}.{cnt[2]}" if cnt[0] < 100 else ""
        hid = f"s{cnt[0]}-{cnt[1]}-{cnt[2]}" if plain[:8] != "How to r" else "start"
        if lvl <= 2:
            toc.append((lvl, hid, num, plain))
        label = f'<span class="num">{num}</span> ' if num else ""
        cls = ' class="chapter"' if lvl == 1 else ""
        return f'<h{lvl} id="{hid}"{cls}>{label}{text}</h{lvl}>'

    body = re.sub(r"<h([123])>(.*?)</h\1>", head, body)
    toc_html = []
    for lvl, hid, num, plain in toc:
        toc_html.append(f'<a class="t{lvl}" href="#{hid}">{(num + " ") if num else ""}{html.escape(plain)}</a>')
    page = TEMPLATE.replace("%%TOC%%", "\n".join(toc_html)).replace("%%BODY%%", body)
    open(OUT, "w", encoding="utf-8", newline="\n").write(page)
    left = re.findall(r"ZZTOK\d+ZZ|^@\w+", page, flags=re.M)
    print(f"wrote {OUT}: {len(page)/1e6:.2f} MB, {nfig[0]} figures, {len(toc)} TOC entries, unresolved: {left[:5]}")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AMCAS Project Textbook: Approximate 8T SRAM for Quantized Transformers</title>
<script>(function(){var t=null;try{t=localStorage.getItem("amcas-theme")}catch(e){}if(!t)t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";document.documentElement.dataset.theme=t})()</script>
<style>
:root{--ink:#1f2328;--mute:#59636e;--line:#d8dee4;--bg:#ffffff;--side:#f6f8fa;--acc:#12352F;--acc2:#2F8F83;--hl:#E2582D;--code:#f6f8fa;
 --link:#0b62c4;--hover:#e7ecf0;--active:#dcebe7;--th:#eaf2ef;--zebra:#fafbfc;--codehead:#eef1f4;--lnbg:#f0f2f4;--lnfg:#9aa4ae;
 --eqbg:#f7faf9;--quote:#f2f8f6;--srcpath:#8c959f;--topbg:#12352F;--topfg:#fff;--input:#fff;
 --s:#0a7a3e;--c:#7d8590;--k:#cf222e;--n:#0550ae;--f:#8250df;color-scheme:light}
html[data-theme=dark]{--ink:#e6edf3;--mute:#9da7b3;--line:#30363d;--bg:#0d1117;--side:#161b22;--acc:#7fd1c1;--acc2:#4fb8a8;--hl:#ff8a5c;--code:#161b22;
 --link:#58a6ff;--hover:#1f262e;--active:#183a33;--th:#1b2a27;--zebra:#11161d;--codehead:#1c2128;--lnbg:#12171d;--lnfg:#6e7681;
 --eqbg:#121a19;--quote:#10201c;--srcpath:#7d8590;--topbg:#2f8f83;--topfg:#fff;--input:#0d1117;
 --s:#7ee2a8;--c:#8b949e;--k:#ff7b72;--n:#79c0ff;--f:#d2a8ff;color-scheme:dark}
html[data-theme=dark] figure img{border-color:#30363d;filter:brightness(.94)}
html[data-theme=dark] .diagram svg{filter:invert(.92) hue-rotate(180deg)}
nav .bar{display:flex;align-items:center;justify-content:space-between;gap:6px;margin:0 6px 4px}
#theme{font:inherit;font-size:12px;border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:14px;padding:3px 10px;cursor:pointer;white-space:nowrap}
#theme:hover{background:var(--hover)}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:12px}
body{margin:0;font:16px/1.6 "Segoe UI",Calibri,system-ui,sans-serif;color:var(--ink);background:var(--bg)}
nav{position:fixed;top:0;left:0;bottom:0;width:300px;overflow-y:auto;background:var(--side);border-right:1px solid var(--line);padding:16px 12px 40px}
nav .brand{font-weight:700;color:var(--acc);font-size:15px}
nav .sub{font-size:12px;color:var(--mute);margin:0 6px 12px}
nav input{width:100%;padding:6px 8px;border:1px solid var(--line);border-radius:6px;margin-bottom:10px;font:inherit;font-size:13px;background:var(--input);color:var(--ink)}
nav a{display:block;text-decoration:none;color:var(--ink);border-radius:5px;padding:3px 8px}
nav a:hover{background:var(--hover)}
nav a.t1{font-weight:600;font-size:14px;margin-top:8px}
nav a.t2{font-size:13px;padding-left:22px;color:var(--mute)}
nav a.active{background:var(--active);color:var(--acc)}
main{margin-left:300px;padding:28px 48px 120px;max-width:1060px;min-width:0;overflow-x:hidden}
main pre{overflow-x:auto;max-width:100%}
h1.chapter{font-size:30px;color:var(--acc);border-bottom:3px solid var(--acc2);padding-bottom:6px;margin:64px 0 14px}
h1.chapter:first-of-type{margin-top:8px}
h2{font-size:22px;color:var(--acc);margin:36px 0 8px;border-bottom:1px solid var(--line);padding-bottom:3px}
h3{font-size:18px;color:var(--acc2);margin:26px 0 6px}
h4{font-size:15.5px;margin:20px 0 4px}
.num{color:var(--hl);font-variant-numeric:tabular-nums;margin-right:4px}
p,li{max-width:80ch}
a{color:var(--link)}
table{border-collapse:collapse;margin:12px 0 18px;font-size:14px;display:block;overflow-x:auto;max-width:100%}
th,td{border:1px solid var(--line);padding:4px 9px;text-align:left;vertical-align:top}
th{background:var(--th)}
tr:nth-child(even) td{background:var(--zebra)}
code{font:13.5px/1.45 Consolas,"Cascadia Mono",monospace;background:var(--code);padding:1px 4px;border-radius:4px}
pre code{background:none;padding:0}
pre{margin:0}
main>pre,div.highlight pre{background:var(--code);border:1px solid var(--line);border-radius:6px;padding:10px 14px;overflow-x:auto}
.codebox{border:1px solid var(--line);border-radius:7px;margin:14px 0 20px;background:var(--code);overflow:hidden}
.codehead{font-size:13px;padding:6px 12px;background:var(--codehead);border-bottom:1px solid var(--line);color:var(--mute)}
.codehead .file{font-family:Consolas,monospace;color:var(--acc);font-weight:600}
details.codebox>summary{cursor:pointer;list-style:none}
details.codebox>summary::-webkit-details-marker{display:none}
details.codebox>summary .codehead::before{content:"▸ ";color:var(--hl)}
details.codebox[open]>summary .codehead::before{content:"▾ "}
.code{display:flex;width:100%;overflow-x:auto;max-height:640px;overflow-y:auto}
.code pre{font:12.8px/1.5 Consolas,"Cascadia Mono",monospace;padding:8px 12px}
.code pre.ln{color:var(--lnfg);text-align:right;user-select:none;border-right:1px solid var(--line);background:var(--lnbg);padding-right:8px}
.s{color:var(--s)}.c{color:var(--c);font-style:italic}.k{color:var(--k);font-weight:600}.n{color:var(--n)}.f{color:var(--f)}
figure{margin:20px 0;text-align:center}
figure img{max-width:100%;border:1px solid var(--line);border-radius:6px;background:#fff}
figcaption{font-size:14px;color:var(--mute);text-align:left;margin-top:6px;max-width:none}
.srcpath{font-family:Consolas,monospace;font-size:12px;color:var(--srcpath)}
.eq{font:17px/1.6 "Cambria Math",Cambria,"Times New Roman",serif;text-align:center;margin:14px 0;padding:8px;background:var(--eqbg);border-radius:6px}
blockquote{margin:16px 0;padding:10px 16px;border-left:4px solid var(--acc2);background:var(--quote);border-radius:0 6px 6px 0}
blockquote p{margin:4px 0}
.diagram{margin:18px 0;text-align:center}
.diagram svg{max-width:100%;height:auto}
details.incl{border:1px solid var(--line);border-radius:7px;padding:6px 12px;margin:12px 0}
details.incl>summary{cursor:pointer;color:var(--acc);font-weight:600}
.top{position:fixed;right:18px;bottom:18px;background:var(--topbg);color:var(--topfg);border-radius:20px;padding:6px 12px;text-decoration:none;font-size:13px}
@media (max-width:900px){nav{position:static;width:auto;height:auto;max-height:50vh}main{margin-left:0;padding:16px}}
@media print{html[data-theme=dark]{--ink:#1f2328;--mute:#59636e;--line:#d8dee4;--bg:#fff;--acc:#12352F;--acc2:#2F8F83;--code:#f6f8fa;--th:#eaf2ef;--zebra:#fafbfc;--codehead:#eef1f4;--lnbg:#f0f2f4;--eqbg:#f7faf9;--quote:#f2f8f6;--s:#0a7a3e;--c:#7d8590;--k:#cf222e;--n:#0550ae;--f:#8250df;--link:#0b62c4}html[data-theme=dark] .diagram svg,html[data-theme=dark] figure img{filter:none}nav,.top{display:none}main{margin:0;max-width:none}details{display:block}.code{max-height:none}h1.chapter{page-break-before:always}}
</style></head>
<body>
<nav id="toc"><div class="bar"><div class="brand">AMCAS Project Textbook</div><button id="theme" onclick="toggleTheme()" title="Switch light / dark theme"></button></div>
<div class="sub">Approximate 8T SRAM for quantized transformer inference</div>
<input id="q" placeholder="Filter contents…" oninput="filt(this.value)">
%%TOC%%
</nav>
<main>
%%BODY%%
</main>
<a class="top" href="#">↑ Top</a>
<script>
function setThemeLabel(){document.getElementById('theme').textContent=document.documentElement.dataset.theme==='dark'?'☀ Light':'☾ Dark'}
function toggleTheme(){const t=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=t;try{localStorage.setItem('amcas-theme',t)}catch(e){}setThemeLabel()}
setThemeLabel();
function filt(v){v=v.toLowerCase();document.querySelectorAll('#toc a').forEach(a=>{a.style.display=a.textContent.toLowerCase().includes(v)?'':'none'})}
const links=[...document.querySelectorAll('#toc a')];const map=new Map(links.map(a=>[a.getAttribute('href').slice(1),a]));
const obs=new IntersectionObserver(es=>{es.forEach(e=>{if(e.isIntersecting){links.forEach(l=>l.classList.remove('active'));const a=map.get(e.target.id);if(a){a.classList.add('active');a.scrollIntoView({block:'nearest'})}}})},{rootMargin:'0px 0px -80% 0px'});
document.querySelectorAll('main h1[id],main h2[id]').forEach(h=>obs.observe(h));
</script>
</body></html>
"""

if __name__ == "__main__":
    build()
