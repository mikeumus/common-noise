#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Common Noise public feed: nodes send each finished minute, and anyone can read it straight away.   python3 feed/server.py [--port 8787] [--dir DIR]

  GET  /v1/latest                      the newest minute from every node
  GET  /v1/nodes                       every node: its source, first and last minute, number of lines, chain head
  GET  /v1/nodes/ID/latest             the newest minute from one node, with the time it reached us
  GET  /v1/nodes/ID/days               the days that hold data
  GET  /v1/nodes/ID/YYYY-MM-DD.jsonl   that day's lines, byte for byte as the node wrote them
  GET  /v1/stream                      live: each new minute as it arrives (server-sent events)
  POST /v1/nodes/ID                    for nodes only: new lines, in order. The first key used for an ID owns it

Lines are only added, never changed. Every line is checked before it is kept: format, chain, control formula and raw bits.
Nothing free-form is accepted, so the feed can't be used to host anything else. Addresses of senders and readers are not stored.
Nobody can start a new node without an invite, unless the feed runs with --open. Invites and blocks take effect at once, with no restart:

  python3 feed/server.py --dir DIR --invite [ID]    print a one-time code for one new node (with ID: only that id, and nobody else can take it)
  python3 feed/server.py --dir DIR --block ID       hide a node and refuse its lines. Its files are kept. --unblock ID undoes it

There are no averages or scores, on purpose. Standard library only, Python 3.9+. Run it behind a web server that adds HTTPS."""
import argparse, base64, hashlib, hmac, json, os, queue, re, secrets, shutil, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

GENESIS = "0" * 64
MAX_BODY, MAX_LINES, MAX_NODES, MAX_STREAMS, EARLY = 1 << 20, 120, 300, 100, 120
MAX_OPEN = 250                                                # connections at once
NEW_PER_HOUR, KEEP_FREE, BIRTH = 20, 5 << 30, 1_796_083_200   # limits on filling the disk; no node can have more lines than there were minutes since 1 December 2026
SOURCE = re.compile(r"hwrng:[\w.\-]{1,40}|flipper:stm32wb55|camera:v1|radio-only")   # practice data is refused
ID = re.compile(r"cn-[0-9a-f]{8}")
# What a radio or camera may say about itself. These are lists, not free text, so nobody can write words or links into a permanent public record.
SETUP = re.compile(r"\d{1,5}(\.\d{1,4})?(/\d{1,5}(\.\d{1,4})?){0,2}|[A-Z]{2,5}(_\d{2,3})?/((VERY_)?(LONG|MEDIUM|SHORT)_(FAST|SLOW|MODERATE|TURBO)|\d{1,5}/\d{1,2})")
REFUSED = {"no_picture", "small", "light", "repeats", "slow", "quiet", "stuck", "flicker", "smooth"}
CHECKS = {"light", "repeats", "changed", "stuck", "odd", "odd_corr", "oneway", "side", "again"}
NUM = (int, float)


def dump(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()


def ones(b):
    return bin(int.from_bytes(b, "big")).count("1")


def control(node, second):
    return ones(hashlib.sha256(("common-noise/control/1|%s|%d" % (node, second)).encode()).digest()[:25])


def number(x):
    return isinstance(x, NUM) and not isinstance(x, bool) and abs(x) < 1e12


def whole(x):
    return isinstance(x, int) and not isinstance(x, bool)


def fault(raw, r, node, prev, seq, now):
    """Why this line can't be kept, or None."""
    if not isinstance(r, dict) or set(r) - {"v", "node", "seq", "prev", "minute", "source", "app", "clock", "ones", "control", "radio", "raw", "camera"}: return "unknown field"
    if dump(r) != raw: return "not in the standard form"
    if r.get("v") != 1 or r.get("node") != node: return "wrong version or node"
    if r.get("prev") != prev or r.get("seq") != seq: return "chain"
    m = r.get("minute")
    if not whole(m) or m % 60 or not 1_700_000_000 < m <= now + EARLY: return "minute"
    if not isinstance(r.get("source"), str) or not SOURCE.fullmatch(r["source"]): return "source"
    if not isinstance(r.get("app"), str) or not re.fullmatch(r"[0-9a-f]{12}|unknown", r["app"]) or r.get("clock") not in ("synced", "unknown"): return "app or clock"
    n = r.get("ones")
    if not isinstance(n, list) or len(n) != 60 or any(x is not None and not (whole(x) and 0 <= x <= 200) for x in n): return "counts"
    if r["source"] == "radio-only" and any(x is not None for x in n): return "counts in a radio-only line"
    if r.get("control") != [control(node, m + i) for i in range(60)]: return "control"
    if "raw" in r:
        try:
            if len(r["raw"]) != 60 or any(b is not None and len(base64.b64decode(b, validate=True)) != 25 for b in r["raw"]): return "raw"
            if [None if b is None else ones(base64.b64decode(b)) for b in r["raw"]] != n: return "raw"
        except (ValueError, TypeError): return "raw"
    q = r.get("radio")
    if q is not None:
        if not isinstance(q, dict) or set(q) - {"noise_dbm", "channel_pct", "uptime_s", "t", "via", "setup"}: return "radio"
        if any(not number(q[k]) for k in ("noise_dbm", "channel_pct", "uptime_s", "t") if k in q): return "radio"
        if q.get("via") not in (None, "meshtastic", "meshcore", "flipper", "wifi") or not (q.get("setup") is None or isinstance(q["setup"], str) and SETUP.fullmatch(q["setup"])): return "radio"
    c = r.get("camera")
    if c is not None:
        if not isinstance(c, dict) or set(c) - {"size", "exposure", "refused", "raw"} or not re.fullmatch(r"\d{2,4}x\d{2,4}", str(c.get("size"))) or c.get("exposure") not in ("auto", "manual"): return "camera"
        for k, names in (("refused", REFUSED), ("raw", CHECKS)):
            if not isinstance(c.get(k), dict) or set(c[k]) - names or any(not (b is None or number(b)) for b in c[k].values()): return "camera"


class Gate:
    """Two small files the owner edits with the commands above: invites (a code's fingerprint, and the id it is for, if any) and blocked (ids)."""
    def __init__(self, root):
        self.root, self.seen = root, {}

    def lines(self, name):
        p = os.path.join(self.root, name)
        try: s = os.stat(p)
        except FileNotFoundError: return []
        now = (s.st_mtime_ns, s.st_size, s.st_ino)
        if self.seen.get(name, (None,))[0] != now:
            with open(p) as f: self.seen[name] = (now, f.read().split("\n"))
        return [x for x in self.seen[name][1] if x]

    def write(self, name, lines):
        p = os.path.join(self.root, name); t = p + "." + secrets.token_hex(4)
        with os.fdopen(os.open(t, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f: f.write("".join(x + "\n" for x in lines))
        if os.geteuid() == 0: o = os.stat(self.root); os.chown(t, o.st_uid, o.st_gid)       # run with sudo: the service must still be able to read it
        os.replace(t, p)

    def blocked(self, node): return node in self.lines("blocked")

    def invite(self, node=""):
        code = secrets.token_hex(16); self.write("invites", self.lines("invites") + [(hashlib.sha256(code.encode()).hexdigest() + " " + node).strip()])
        return code

    def match(self, node, code, open_):
        """-> (allowed, the invite line to use up)."""
        L = [x.split(" ") for x in self.lines("invites")]; h = hashlib.sha256(code.encode()).hexdigest()
        kept = [x for x in L if len(x) > 1 and x[1] == node]
        for x in kept or [x for x in L if len(x) == 1]:
            if hmac.compare_digest(x[0], h): return True, " ".join(x)
        return open_ and not kept, None

    def use(self, line):
        if line: self.write("invites", [x for x in self.lines("invites") if x != line])


class Feed:
    def __init__(self, root, open_=False):
        self.gate, self.open = Gate(root), open_
        self.root, self.lock, self.streams, self.nodes, self.born = root, threading.Lock(), set(), {}, []
        os.makedirs(os.path.join(root, "nodes"), exist_ok=True)
        for node in sorted(os.listdir(os.path.join(root, "nodes"))):
            self.nodes[node] = self.load(node)

    def path(self, node, *x):
        return os.path.join(self.root, "nodes", node, *x)

    def days(self, node):
        d = self.path(node)
        return sorted(f[:-6] for f in os.listdir(d) if re.fullmatch(r"\d{4}-\d\d-\d\d\.jsonl", f))

    def load(self, node):
        """Rebuild a node's state from its files, and cut off a line left half-written by a power cut."""
        with open(self.path(node, "key")) as f:
            s = dict(key=f.read().strip(), head=GENESIS, seq=0, first=None, last=None, source=None, latest=None, received=None)
        for day in self.days(node):
            p = self.path(node, day + ".jsonl")
            with open(p, "rb") as f:
                b = f.read()
            cut = b.rfind(b"\n") + 1
            if cut < len(b):
                os.truncate(p, cut)
            for raw in b[:cut].splitlines():
                self.step(s, raw, json.loads(raw), None)
        return s

    @staticmethod
    def step(s, raw, r, received):
        s.update(head=hashlib.sha256(raw).hexdigest(), seq=r["seq"], first=s["first"] or r["minute"], last=r["minute"], source=r["source"], latest=r, received=received)

    def shown(self):
        return [n for n in list(self.nodes) if not self.gate.blocked(n)]

    def add(self, node, key, body, now=None, invite=""):
        """-> (status, answer). The answer always says which line we have last, so a node can carry on from there."""
        now = now or time.time(); digest = hashlib.sha256(key.encode()).hexdigest()
        with self.lock:
            s, used = self.nodes.get(node), None
            if self.gate.blocked(node): return 403, dict(error="this node is blocked here")
            if s is None:
                ok, used = self.gate.match(node, invite, self.open)
                if not ok: return 403, dict(error="a new node needs an invite here")
                self.born = [t for t in self.born if t > now - 3600]
                if len(self.nodes) >= MAX_NODES or len(self.born) >= NEW_PER_HOUR: return 503, dict(error="no room for new nodes right now")
                s = dict(key=digest, head=GENESIS, seq=0, first=None, last=None, source=None, latest=None, received=None)
            elif not hmac.compare_digest(s["key"], digest):
                return 403, dict(error="this node id belongs to another key")
            have = lambda **x: dict(x, seq=s["seq"], head=s["head"])
            todo = body.splitlines()
            if len(todo) > MAX_LINES: return 413, have(error="too many lines")
            if todo and shutil.disk_usage(self.root).free < KEEP_FREE: return 503, have(error="the feed's disk is nearly full")
            kept = 0
            for raw in todo:
                if s["seq"] > (now - BIRTH) / 60 * 1.1 + 1000: return 429, have(error="more lines than minutes", kept=kept)
                try:
                    r = json.loads(raw)
                except (ValueError, RecursionError):
                    return 400, have(error="not json", kept=kept)
                try:
                    why = fault(raw, r, node, s["head"], s["seq"] + 1, now)
                except (ValueError, TypeError, KeyError, OverflowError):
                    why = "malformed"
                if why: return (409 if why == "chain" else 400), have(error=why, kept=kept)
                if node not in self.nodes:
                    os.makedirs(self.path(node), exist_ok=True)
                    with open(self.path(node, "key"), "w") as f: f.write(digest)
                    self.nodes[node] = s; self.born.append(now); self.gate.use(used)
                day = max([time.strftime("%Y-%m-%d", time.gmtime(r["minute"]))] + self.days(node)[-1:])
                with open(self.path(node, day + ".jsonl"), "ab") as f:
                    f.write(raw + b"\n"); f.flush(); os.fsync(f.fileno())
                with open(self.path(node, "received.tsv"), "a") as f:      # when each line became public
                    f.write("%d\t%d\n" % (r["seq"], now))
                self.step(s, raw, r, int(now)); kept += 1
                if now - r["minute"] < 600:                                 # the stream is live; a backlog goes only to the files
                    for q in list(self.streams):
                        try: q.put_nowait(raw)
                        except queue.Full: pass
            return 200, have(kept=kept)

    def public(self, node):
        s = self.nodes[node]
        return dict(node=node, source=s["source"], first=s["first"], last=s["last"], lines=s["seq"], head=s["head"])


class Server(ThreadingHTTPServer):
    daemon_threads, request_queue_size = True, 128

    def __init__(self, *a):
        self.room = threading.BoundedSemaphore(MAX_OPEN); super().__init__(*a)

    def process_request(self, request, address):
        if not self.room.acquire(blocking=False): return self.shutdown_request(request)      # full: hang up
        try: super().process_request(request, address)
        except BaseException: self.room.release(); raise

    def process_request_thread(self, request, address):
        try: super().process_request_thread(request, address)
        finally: self.room.release()

    def handle_error(self, request, address): pass                                           # the usual message would print the address


class Handler(BaseHTTPRequestHandler):
    protocol_version, server_version, sys_version, timeout = "HTTP/1.1", "common-noise-feed", "", 60

    def log_message(self, *a):                # no log, so no addresses are kept
        pass

    def reply(self, code, body, kind="application/json", cache="no-cache"):
        body = body if isinstance(body, bytes) else dump(body) + b"\n"
        self.send_response(code)
        for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", cache), ("Access-Control-Allow-Origin", "*"), ("X-Content-Type-Options", "nosniff")):
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Methods", "GET, POST"), ("Access-Control-Allow-Headers", "Authorization, Content-Type"), ("Access-Control-Max-Age", "86400"), ("Content-Length", "0")):
            self.send_header(k, v)
        self.end_headers()

    def do_GET(self):
        F, p = self.server.feed, self.path.split("?")[0].rstrip("/")
        if p in ("", "/v1"): return self.reply(200, __doc__.split("\n\n")[1].encode() + b"\n\nData: CC0. Don't use these bits for passwords or keys: they are public.\n", "text/plain; charset=utf-8")
        if p == "/v1/nodes": return self.reply(200, [F.public(n) for n in F.shown()])
        if p == "/v1/latest": return self.reply(200, [dict(line=s["latest"], received=s["received"]) for s in [F.nodes[n] for n in F.shown()] if s["latest"]])
        if p == "/v1/stream": return self.stream(F)
        m = re.fullmatch(r"/v1/nodes/(cn-[0-9a-f]{8})/(latest|days|(\d{4}-\d\d-\d\d)\.jsonl)", p)
        if not m or m.group(1) not in F.shown(): return self.reply(404, dict(error="not found"))
        node, s = m.group(1), F.nodes[m.group(1)]
        if m.group(2) == "latest": return self.reply(200, dict(line=s["latest"], received=s["received"]))
        if m.group(2) == "days": return self.reply(200, F.days(node))
        if m.group(3) not in F.days(node): return self.reply(404, dict(error="not found"))
        with F.lock:                          # never hand out half a line
            with open(F.path(node, m.group(3) + ".jsonl"), "rb") as f: b = f.read()
        self.reply(200, b, "application/x-ndjson")

    do_HEAD = do_GET

    def stream(self, F):
        if len(F.streams) >= MAX_STREAMS: return self.reply(503, dict(error="too many live readers; use /v1/latest"))
        q = queue.Queue(200); F.streams.add(q)
        try:
            self.send_response(200)
            for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*"), ("Connection", "close"), ("X-Accel-Buffering", "no")): self.send_header(k, v)
            self.end_headers(); self.close_connection = True
            if self.command == "HEAD": return
            self.wfile.write(b": connected\n\n"); self.wfile.flush()
            while True:
                try: self.wfile.write(b"event: minute\ndata: " + q.get(timeout=20) + b"\n\n")
                except queue.Empty: self.wfile.write(b": still here\n\n")
                self.wfile.flush()
        except OSError:
            pass
        finally:
            F.streams.discard(q)

    def do_POST(self):
        m = re.fullmatch(r"/v1/nodes/(cn-[0-9a-f]{8})", self.path); a = self.headers.get("Authorization", "")
        try: n = int(self.headers.get("Content-Length", ""))
        except ValueError: n = -1
        if not 0 <= n <= MAX_BODY:
            self.close_connection = True
            return self.reply(413, dict(error="too big"))
        body = self.rfile.read(n)
        if not m: return self.reply(404, dict(error="not found"))
        if not re.fullmatch(r"Bearer [0-9a-f]{64}", a): return self.reply(401, dict(error="a node key is needed"))
        self.reply(*self.server.feed.add(m.group(1), a[7:], body, invite=self.headers.get("X-Invite", "")[:64]))


def serve(root, port, host="127.0.0.1", open_=False):
    s = Server((host, port), Handler); s.feed = Feed(root, open_)
    return s


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8787); p.add_argument("--host", default="127.0.0.1"); p.add_argument("--dir", default="feed-data")
    p.add_argument("--open", action="store_true", help="let anyone start a node, with no invite")
    p.add_argument("--invite", nargs="?", const="", metavar="ID"); p.add_argument("--block", metavar="ID"); p.add_argument("--unblock", metavar="ID")
    a = p.parse_args(); g = Gate(a.dir)
    for x in (a.invite, a.block, a.unblock):
        if x and not ID.fullmatch(x): sys.exit("a node id looks like cn-0123abcd")
    if a.invite is not None or a.block or a.unblock:
        os.makedirs(a.dir, exist_ok=True)
        if a.invite is not None: print(g.invite(a.invite))
        if a.block: g.write("blocked", sorted(set(g.lines("blocked")) | {a.block})); print("blocked " + a.block)
        if a.unblock: g.write("blocked", [x for x in g.lines("blocked") if x != a.unblock]); print("unblocked " + a.unblock)
        sys.exit(0)
    s = serve(a.dir, a.port, a.host, a.open)
    print("feed on http://%s:%d/v1" % (a.host, a.port), flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: pass
