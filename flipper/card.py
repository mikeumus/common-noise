#!/usr/bin/env python3
"""Bring home what a Flipper Zero counted alone, from its SD card.   python3 flipper/card.py NODE_FOLDER [--port PORT] [--no-fetch]
Copies the app's files over USB (the live recording can carry on), sets every second to the right time, and adds them to NODE_FOLDER, a
node of its own beside the live one. Nothing on the card is changed or deleted. Standard library only.

Time: the app keeps its own milliseconds, plus the times a computer told it before and after. A stretch between two such times is stretched
to fit both, so the Flipper's clock error is measured and removed; its minutes are marked `clock: bracketed`. A stretch with only one is
marked `one-sided`. One with none is left out. A stretch that is still open waits for the next connection."""
import argparse, base64, glob, json, os, re, select, struct, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); SIZE = 36
FREQS = (915000000, 906875000, 910525000, 869525000, 433920000, 315000000)      # the app's list, in its order
CARD = "/ext/apps_data/common_noise"


class Cli:
    """The Flipper's own command line, on its first USB port."""
    def __init__(self, port):
        import termios, tty
        self.fd, self.buf = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK), b""
        tty.setraw(self.fd); termios.tcflush(self.fd, termios.TCIOFLUSH)
        self.send(b"\x03"); time.sleep(.3)
        while select.select([self.fd], [], [], .3)[0]: os.read(self.fd, 4096)
        self.send(b"\r"); self.until(b">: ")

    def send(self, b): os.write(self.fd, b)

    def fill(self, wait):
        if not select.select([self.fd], [], [], wait)[0]: raise OSError("the Flipper stopped answering")
        self.buf += os.read(self.fd, 4096)

    def until(self, mark, wait=5):
        while mark not in self.buf: self.fill(wait)
        a, _, self.buf = self.buf.partition(mark); return a

    def take(self, n):
        while len(self.buf) < n: self.fill(5)
        a, self.buf = self.buf[:n], self.buf[n:]; return a

    def ls(self):
        self.send(b"storage list %s\r" % CARD.encode()); self.until(b"\r\n")
        return {m[0].decode(): int(m[1]) for m in re.findall(rb"\[F\] ([0-9a-f]{12}\.cnl) (\d+)b", self.until(b">: "))}

    def get(self, name, chunk=4096):
        self.send(b"storage read_chunks %s/%s %d\r" % (CARD.encode(), name.encode(), chunk)); self.until(b"\r\n")
        m = re.match(rb"Size: (\d+)", self.until(b"\r\n"))
        if not m: self.until(b">: "); raise OSError("could not read %s" % name)
        left, out = int(m[1]), []
        while left:
            self.until(b"Ready?\r\n"); self.send(b"y"); out.append(self.take(min(chunk, left))); left -= len(out[-1])
        self.until(b">: "); return b"".join(out)

    def close(self): os.close(self.fd)


def records(b):
    """(kind, freq, ms, noise, data). Damage is skipped, one byte at a time until the next good record."""
    i = 0; add = last = 0
    while i + SIZE <= len(b):
        r = b[i:i + SIZE]; x = 0
        for c in r: x ^= c
        if r[:2] != b"CN" or r[2:3] not in (b"H", b"S", b"T") or x: i += 1; continue
        ms, noise = struct.unpack_from("<Ih", r, 4)
        if ms + add < last - 2 ** 31: add += 2 ** 32            # the app's counter starts again after 49 days
        last = ms + add; i += SIZE
        yield r[2:3].decode(), r[3], ms + add, noise, r[10:35]


def stretches(b, closed):
    """Each time alone as (state, times told, seconds). closed: the app has started again since, so nothing more is coming."""
    out, cur = [], None
    for k, f, ms, noise, data in records(b):
        if k == "H":
            if cur: out.append(cur)
            cur = dict(before=None, after=None, rows=[])
        elif cur is None: continue
        elif k == "T":
            t = (ms, struct.unpack_from("<Q", data)[0])
            if cur["rows"]: cur["after"] = t; out.append(cur); cur = None
            else: cur["before"] = t
        else: cur["rows"].append((ms, f, noise, data))
    if cur: out.append(dict(cur, open=not closed))
    return out


def place(s):
    """Unix seconds for one stretch: (clock, drift in ms or None, [(second, freq, noise, bits)])."""
    a, z = s["before"], s["after"]
    if a and z:
        rate = (z[1] - a[1]) / (z[0] - a[0]); clock, drift = "bracketed", (z[0] - a[0]) - (z[1] - a[1])
        if abs(drift) > 250 + 5e-4 * (z[0] - a[0]): return "unusable", drift, []      # far beyond a crystal's error: a computer's clock was wrong
        at = lambda ms: a[1] + (ms - a[0]) * rate
    elif a or z:
        c = a or z; clock, drift = "one-sided", None; at = lambda ms: c[1] + ms - c[0]
    else: return "unknown", None, []
    return clock, drift, [(int(at(ms) // 1000), f, n, d) for ms, f, n, d in s["rows"]]


def bring(folder, app="card"):
    """Turn copied files into the node's records, once each. Returns a list of notes."""
    os.environ["COMMON_NOISE_DIR"] = folder; sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
    import common_noise as c
    c.ROOT = folder; cfg = c.config() or sys.exit("make the node first: COMMON_NOISE_DIR=%s python3 common_noise.py init" % folder)
    state = os.path.join(folder, "card-state.json"); done = json.load(open(state)) if os.path.exists(state) else {}
    files = sorted(glob.glob(os.path.join(folder, "card", "*.cnl")), key=os.path.getmtime); minutes, notes, new = {}, [], dict(done)
    grown = growth(folder)
    for p in files:
        name = os.path.basename(p); S = stretches(open(p, "rb").read(), closed=grown.get(name, 0) < max(grown.values(), default=0))
        for i, s in enumerate(S):
            if i < done.get(name, 0): continue
            if s.get("open"): notes.append("%s: %d seconds waiting for the next connection" % (name, len(s["rows"]))); break
            clock, drift, rows = place(s); new[name] = i + 1
            if s["rows"]: notes.append("%s: %d seconds, clock %s%s" % (name, len(s["rows"]), clock, "" if drift is None else ", %+d ms off by the end" % drift))
            for sec, f, noise, d in rows:
                m = minutes.setdefault((sec - sec % 60, clock), dict(hw=[None] * 60, noise=[]))
                if m["hw"][sec % 60] is None: m["hw"][sec % 60] = d
                if noise and f < len(FREQS): m["noise"].append((f, noise / 10))
    c.recover(); prev, seq = c.head()
    for (minute, clock), m in sorted(minutes.items()):
        v = [n for f, n in m["noise"] if f == m["noise"][-1][0]]
        seq += 1; prev = c.write(dict(v=c.VERSION, node=cfg["node"], seq=seq, prev=prev, minute=minute, source="flipper-card:stm32wb55", app=app, clock=clock,
            ones=[None if d is None else c.ones(d) for d in m["hw"]], control=[c.control(cfg["node"], minute + i) for i in range(60)],
            radio=dict(noise_dbm=sorted(v)[len(v) // 2], t=minute + 59, via="flipper", setup="%.3f/270" % (FREQS[m["noise"][-1][0]] / 1e6)) if v else {},
            raw=[None if d is None else base64.b64encode(d).decode() for d in m["hw"]]))
    with open(state + ".new", "w") as f: json.dump(new, f)
    os.replace(state + ".new", state); return notes + ["%d minutes added" % len(minutes)]


def growth(folder):
    """At which visit each file last grew. Only the open app's file can grow, so once another file grows later, this one is finished."""
    p = os.path.join(folder, "card", "growth.json"); return json.load(open(p)) if os.path.exists(p) else {}


def fetch(folder, port):
    """Copy new or longer files."""
    ports = [port] if port else sorted(glob.glob("/dev/cu.usbmodemflip_*1") + glob.glob("/dev/serial/by-id/usb-Flipper_Devices_Inc._Flipper_*-if00"))
    if len(ports) != 1: raise OSError("no Flipper found" if not ports else "several Flippers; name one with --port")
    d = os.path.join(folder, "card"); os.makedirs(d, exist_ok=True); c = Cli(ports[0]); grew = []
    try:
        for name, size in c.ls().items():
            p = os.path.join(d, name)
            if os.path.exists(p) and os.path.getsize(p) >= size: continue
            b = c.get(name)
            with open(p + ".new", "wb") as f: f.write(b)
            os.replace(p + ".new", p); grew.append(name)
    finally: c.close()
    if grew:
        g = growth(folder); n = max(g.values(), default=0) + 1; g.update({x: n for x in grew})
        with open(os.path.join(d, "growth.json"), "w") as f: json.dump(g, f)
    return grew


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder"); p.add_argument("--port", default=""); p.add_argument("--no-fetch", action="store_true", help="only use files already copied"); a = p.parse_args()
    a.folder = os.path.abspath(os.path.expanduser(a.folder))
    try:
        if not a.no_fetch: fetch(a.folder, a.port)
    except OSError as e: print("card not read: %s" % e)
    print("; ".join(bring(a.folder)))


if __name__ == "__main__": main()
