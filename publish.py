#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Send your node's records to a public feed, minute by minute. Optional, and separate on purpose: common_noise.py itself can't send anything.

  python3 publish.py URL            keep sending each new minute, until Ctrl-C
  python3 publish.py URL --once     send what is saved now, then stop
  python3 publish.py URL --dry-run  show the next line that would be sent; sends nothing
  python3 publish.py URL --invite CODE    the first time, if the feed's owner gave you a code

The first time, it says what will be public and asks you to agree. Nothing is sent before that.

Everything sent is public straight away, and stays public for good. It sends the record lines exactly as saved: the counts, the control, the
times, your random node id, the kind of generator, and the radio's noise reading. Lines made with --raw also hold the bits. It doesn't send
your area. The times show when your node was running. The feed sees your internet address, as any website does; our feed server doesn't store it.

It reads the same data folder as common_noise.py ($COMMON_NOISE_DIR or ~/.common-noise) and never changes a record. If the feed can't be reached,
nothing is lost: the feed says which line it has last, and sending carries on from there. Practice data is refused. Python 3.9+, standard library only."""
import argparse, hashlib, json, os, re, secrets, sys, time, urllib.error, urllib.request
import common_noise as cn


PUBLIC = """This makes your node's records public, for good. They can't be taken back.

  What everyone will see: the counts, any raw bits you kept, the radio's noise readings, your random node id and the kind of generator.
  They will also see every minute your node was running. That can hint at when someone is home, or when your power was out.
  Not sent: your name, your area, or messages from your radio. The feed's website sees your internet address, as any website does.
  Your records so far are sent too, not only new ones. Anyone may copy them and use them for anything (CC0).
"""


class Stay(urllib.request.HTTPRedirectHandler):
    """Never follow a redirect: it would hand this node's key to another website."""
    def redirect_request(self, *a): return None


def agreed(url, yes=False):
    """Ask once for each feed address, and remember the answer."""
    p = os.path.join(cn.ROOT, "feed.agreed"); url = url.rstrip("/")
    if os.path.exists(p):
        with open(p) as f:
            if url in f.read().splitlines(): return True
    print(PUBLIC, flush=True)
    if not yes:
        if not sys.stdin.isatty(): sys.exit("nothing sent. Run this yourself once to agree, or add --yes if you have read the text above")
        if input("Send to %s? Type yes to agree: " % url).strip().lower() != "yes": return False
    with open(p, "a") as f: f.write(url + "\n")
    return True


class Publisher:
    BATCH, LOOK, WAIT, SLOW = 60, 1, 15, 300

    def __init__(self, url, node, invite=None):
        if not re.match(r"https://|http://(127\.0\.0\.1|localhost)[:/]", url):
            sys.exit("the address must start with https://")
        p = os.path.join(cn.ROOT, "feed.key")
        if not os.path.exists(p):             # proves that later lines come from the same node
            with os.fdopen(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                f.write(secrets.token_hex(32))
        with open(p) as f:
            self.key = f.read().strip()
        self.invite, self.web = invite, urllib.request.build_opener(Stay)
        self.url, self.said, self.sent = url.rstrip("/") + "/v1/nodes/" + node, None, None

    def say(self, t):
        if t != self.said:
            print(t, flush=True); self.said = t

    def post(self, body):
        q = urllib.request.Request(self.url, body, {"Authorization": "Bearer " + self.key, "Content-Type": "application/x-ndjson", "User-Agent": "common-noise/1", **({"X-Invite": self.invite} if self.invite else {})})
        try:
            with self.web.open(q, timeout=20) as f:
                return f.status, json.loads(f.read())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read())
            except ValueError:
                return e.code, {}

    @staticmethod
    def saved():
        """Finished lines only: the node may be writing one right now."""
        for p in cn.files():
            with open(p, "rb") as f:
                for raw in f:
                    if raw.endswith(b"\n"):
                        yield raw[:-1]

    def send(self):
        """-> True when the feed has every line saved here."""
        code, have = self.post(b"")           # an empty message only asks what the feed has
        while code == 200:
            todo, seq, prev = [], 0, cn.GENESIS
            for raw in self.saved():
                if seq == have["seq"] and prev != have["head"]:
                    code, have = 409, dict(error="the feed holds a different record for this node"); break
                prev, seq = hashlib.sha256(raw).hexdigest(), seq + 1
                if seq > have["seq"] and len(todo) < self.BATCH:
                    todo.append(raw)
            if code != 200 or not todo:
                break
            code, have = self.post(b"\n".join(todo))
        if code == 200:
            self.say("the public feed is up to date")
            return True
        self.say("the feed refused this: %s (%s)" % (have.get("error", "no reason given"), code))
        return False

    def tick(self):
        """Send if something new is saved. -> seconds until the next look."""
        now = [(p, os.path.getsize(p)) for p in cn.files()[-1:]]
        if now == self.sent:
            return self.LOOK
        try:
            ok = self.send()
        except (OSError, ValueError, KeyError) as e:
            self.say("can't reach the feed (%s). Your records are safe here; the rest is sent later" % type(e).__name__); ok = False
        if ok:
            self.sent, self.pause = now, self.WAIT
            return self.LOOK
        p = getattr(self, "pause", self.WAIT); self.pause = min(self.SLOW, p * 2)
        return p


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url"); p.add_argument("--once", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--invite", metavar="CODE"); p.add_argument("--yes", action="store_true", help="agree that your records become public for good")
    a = p.parse_args(argv); cfg = cn.config() or sys.exit("set up the node first: common_noise.py init")
    if a.dry_run:
        last = None
        for last in Publisher.saved(): pass
        print(last.decode() if last else "nothing recorded yet"); return 0
    f = Publisher(a.url, cfg["node"], a.invite)
    if not agreed(a.url, a.yes): print("nothing sent"); return 1
    if a.once:
        try:
            return 0 if f.send() else 1
        except OSError as e:
            sys.exit("can't reach the feed (%s)" % type(e).__name__)
    print("sending %s's records to %s. They are public as soon as they arrive. Ctrl-C stops" % (cfg["node"], a.url), flush=True)
    try:
        while True:
            time.sleep(f.tick())
    except KeyboardInterrupt:
        print("\nstopped sending"); return 0


if __name__ == "__main__":
    sys.exit(main())
