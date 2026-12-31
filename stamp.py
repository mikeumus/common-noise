"""Give each script and stylesheet link a short fingerprint of the file, so browsers never mix an old one with a new page.   python3 stamp.py"""
import hashlib, os, re
os.chdir(os.path.dirname(os.path.abspath(__file__)))
for p in ("index.html", "evidence/index.html", "radio/index.html", "noise-to-bits/index.html", "phone/index.html", "noise-to-bits/devices/phone/index.html"):
    s = open(p, encoding="utf-8").read(); d = os.path.dirname(p)
    def f(m):
        t = os.path.join(d, m[2]); return '%s"%s?v=%s"' % (m[1], m[2], hashlib.sha256(open(t, "rb").read()).hexdigest()[:8])
    n = re.sub(r'((?:<script (?:type="module" )?src=|<link rel="stylesheet" href=))"((?:\.\./)*[\w-]+\.(?:js|css))(?:\?v=\w+)?"', f, s)
    if n != s: open(p, "w", encoding="utf-8").write(n); print("stamped", p)
