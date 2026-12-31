"""Write a Markdown copy of each page for AI readers, and llms-full.txt with everything in one file.   python3 make_md.py [--check]"""
import os, re, sys
from html.parser import HTMLParser
from urllib.parse import urljoin
os.chdir(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://commonnoise.org/"
PAGES = {"index.html": BASE, "evidence/index.html": BASE + "evidence/", "radio/index.html": BASE + "radio/", "noise-to-bits/index.html": BASE + "noise-to-bits/"}
SKIP = {"nav", "button", "script", "style", "canvas", "video", "svg", "title"}
VOID = {"meta", "link", "img", "br", "hr", "source", "track", "input"}

class Page(HTMLParser):
    def __init__(s, url):
        super().__init__(); s.url = url; s.out = []; s.skip = 0; s.lists = []; s.pre = False; s.href = []; s.row = None; s.cell = None; s.body = False
    def put(s, t):
        (s.out if s.cell is None else s.cell).append(t)
    def block(s):
        if s.cell is None: s.put("\n\n" if not s.lists else "\n\n" + "   " * len(s.lists))
    def handle_starttag(s, t, a):
        a = dict(a)
        if t == "body": s.body = True
        if t in VOID:
            if t == "br" and not s.skip: s.put(" ")
            return
        if s.skip or t in SKIP or a.get("class") in ("find", "field", "btns"): s.skip += 1; return
        if t in ("h1", "h2", "h3"): s.put("\n\n" + "#" * int(t[1]) + " ")
        elif t == "p": s.block()
        elif t in ("ul", "ol"): s.lists.append([t, 0])
        elif t == "li":
            l = s.lists[-1]; l[1] += 1; s.put("\n" + "   " * (len(s.lists) - 1) + ("%d. " % l[1] if l[0] == "ol" else "- "))
        elif t == "pre": s.pre = True; s.put("\n\n```\n")
        elif t == "code" and not s.pre: s.put(" `" if s.cell else "`")
        elif t == "b" and not s.pre: s.put("**")
        elif t == "a": s.href.append(urljoin(s.url, a.get("href", ""))); s.put("[")
        elif t == "table": s.rows = 0; s.put("\n")
        elif t == "tr": s.row = []
        elif t in ("td", "th"): s.cell = []; s.span = int(a.get("colspan", 1))
        elif t == "small": s.put(" ")
        elif t in ("div", "section", "figure"): s.block()
    def handle_endtag(s, t):
        if t in VOID: return
        if s.skip: s.skip -= 1; return
        if t in ("ul", "ol"): s.lists.pop(); s.put("\n")
        elif t == "pre": s.pre = False; s.put("\n```\n")
        elif t == "code" and not s.pre: s.put("`")
        elif t == "b" and not s.pre: s.put("** ")
        elif t == "a": s.put("](%s)" % s.href.pop())
        elif t in ("td", "th"):
            c = " ".join("".join(s.cell).split()).replace("|", "\\|"); s.cell = None; s.row += [c] + [""] * (s.span - 1)
        elif t == "tr":
            s.put("\n| " + " | ".join(s.row) + " |"); s.rows += 1
            if s.rows == 1: s.put("\n|" + "---|" * len(s.row))
            s.row = None
    def handle_data(s, d):
        if s.body and not s.skip: s.put(d if s.pre else re.sub(r"\s+", " ", d))

def convert(path, url):
    p = Page(url); src = open(path, encoding="utf-8").read(); p.feed(src); p.close()
    assert p.skip == 0 and not p.lists, path + ": tags don't match"
    parts = re.split(r"(\n```\n.*?\n```\n)", "".join(p.out), flags=re.S)
    for i in range(0, len(parts), 2):
        t = re.sub(r"\*\* +([.,:;?!)])", r"**\1", parts[i]); t = re.sub(r"(?<=\S) {2,}", " ", t); t = re.sub(r"\*\* \n", "**\n", t)
        parts[i] = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", t))
    text = re.sub(r"\n{3,}", "\n\n", "".join(parts)).strip()
    return "<!-- Made from %s by make_md.py -->\n\n%s\n" % (url, text)

files = {p[:-4] + "md": convert(p, u) for p, u in PAGES.items()}
read = lambda p: open(p, encoding="utf-8").read()
absolute = lambda t, d: re.sub(r"\]\((?![a-z]+:|#)([^)\s]+)\)", lambda m: "](%s)" % urljoin("https://github.com/mikeumus/common-noise/blob/main/" + d, m[1]), t)
full = [read("llms.txt")] + [files[k] for k in files] + [absolute(read(p), os.path.dirname(p) + "/" if "/" in p else "") for p in ("AGENTS.md", "README.md", "flipper/README.md", "feed/README.md", "noise-to-bits/README.md", "noise-to-bits/proofs/README.md", "studies/shared-days/README.md", "DATA-LICENSE.md")]
files["llms-full.txt"] = "\n\n---\n\n".join(t.strip() for t in full) + "\n"
old = [p for p, t in files.items() if not os.path.exists(p) or read(p) != t]
if "--check" in sys.argv: sys.exit("out of date, run make_md.py: " + ", ".join(old) if old else 0)
for p in old: open(p, "w", encoding="utf-8").write(files[p]); print("wrote", p)
