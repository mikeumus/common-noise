"""Check that the page, the program and the evidence agree.   python3 check.py [--write]
--write first refreshes SHA256SUMS and the hash shown on the page. It changes nothing else."""
import glob, hashlib, html, os, re, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
FILES = ["common_noise.py", "common-noise.service"]
read = lambda p: open(p, encoding="utf-8").read()
sums = {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in FILES}
if "--write" in sys.argv:
    open("SHA256SUMS", "w").write("".join("%s  %s\n" % (h, f) for f, h in sums.items()))
    page = re.sub(r'(<code id="sha">)[^<]*', r"\g<1>" + sums["common_noise.py"], read("index.html"))
    open("index.html", "w", encoding="utf-8").write(page)
bad = []
need = lambda ok, what: ok or bad.append(what)
need(not re.search(r"\.ones|\.control|\.raw", read("field.js") + read("live.js")), "the home page must not read the random counts: see studies/shared-days")
need(read("SHA256SUMS") == "".join("%s  %s\n" % (h, f) for f, h in sums.items()), "SHA256SUMS is out of date: run check.py --write")
need('<code id="sha">%s<' % sums["common_noise.py"] in read("index.html"), "the hash on the page is out of date: run check.py --write")
# every local link and picture exists
for p in ("index.html", "evidence/index.html", "radio/index.html", "noise-to-bits/index.html", "noise-to-bits/devices/phone/index.html"):
    for u in re.findall(r'(?:href|src|poster)="([^"]+)"', read(p)):
        u = html.unescape(u)
        if u.startswith(("https://commonnoise.org/", "https://github.com/mikeumus/common-noise/blob/main/")):
            t = re.sub(r"^https://(commonnoise\.org|github\.com/mikeumus/common-noise/blob/main)/", "", u)
        elif re.match(r"[a-z]+:|#", u):
            continue
        else:
            t = os.path.normpath(os.path.join(os.path.dirname(p), re.split("[#?]", u)[0] or "."))
            if "?v=" in u: need(u.endswith(hashlib.sha256(open(t, "rb").read()).hexdigest()[:8]), "%s asks for an old %s: run stamp.py" % (p, t))
        t = t or "."
        need(os.path.isfile(os.path.join(t, "index.html") if os.path.isdir(t) else t), "%s links to %s, which is missing" % (p, u))
# the chart and the table show the same seven sets
chart = [(int(n), float(v)) for n, v in re.findall(r"', (\d+), (-?[\d.]+)\]", read("chart.js").replace('”', ""))]
num = lambda s: float(s.replace("−", "-").replace("+", ""))
table = [(int(n), num(v)) for n, v in re.findall(r'<td class="n">(\d+)</td><td class="n">([−+][\d.]+)</td>', read("evidence/index.html"))]
need(len(chart) == 7 and chart == table, "chart.js and the evidence table differ: %s / %s" % (chart, table))
need(sum(n for n, _ in chart[1:]) == 3054, "the six other sets no longer add up to 3,054")
MD = ["README.md", "SIMILAR-PROJECTS.md", "AGENTS.md", "flipper/README.md", "feed/README.md", "noise-to-bits/README.md", "noise-to-bits/devices/README.md", "noise-to-bits/proofs/README.md", "studies/shared-days/README.md"] + sorted(glob.glob("devices/*.md"))
for p in MD:
    for u in re.findall(r"\]\(([^)\s]+)\)", read(p)):
        u = u.replace("https://github.com/mikeumus/common-noise/blob/main/", os.path.relpath(".", os.path.dirname(p) or ".") + "/")
        if not re.match(r"[a-z]+:|#", u):
            need(os.path.exists(os.path.normpath(os.path.join(os.path.dirname(p), u.split("#")[0]))), "%s links to %s, which is missing" % (p, u))
for p in MD + ["index.html", "radio/index.html", "noise-to-bits/index.html", "noise-to-bits/devices/phone/index.html", "llms.txt"]:
    need("—" not in read(p), "em dash in " + p)
import subprocess
for f in subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split("\n"):
    need(not f.startswith(".wrangler"), f + " must not be committed")
r = subprocess.run([sys.executable, "make_md.py", "--check"], capture_output=True, text=True); need(r.returncode == 0, r.stderr.strip())
for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', read("index.html"), re.S): __import__("json").loads(block)
print("\n".join(bad) or "all good"); sys.exit(bool(bad))
