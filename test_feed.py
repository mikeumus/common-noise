"""Run: python3 -m unittest test_feed -v   (offline)"""
import base64, contextlib, hashlib, io, json, os, sys, tempfile, threading, time, unittest, urllib.error, urllib.request
from unittest import mock
import common_noise as cn, publish
from feed import server as feed

N, KEY = "cn-0123abcd", "a" * 64


def line(prev, seq, minute, **x):
    b = [os.urandom(25) for _ in range(60)]
    r = dict(v=1, node=N, seq=seq, prev=prev, minute=minute, source="flipper:stm32wb55", app="0123456789ab", clock="synced", ones=[feed.ones(i) for i in b],
             control=[feed.control(N, minute + i) for i in range(60)], radio=dict(noise_dbm=-102.5, t=minute, via="flipper", setup="915.000/270"), raw=[base64.b64encode(i).decode() for i in b])
    r.update(x)
    return feed.dump(r)


def chain(n, start):
    out, prev = [], feed.GENESIS
    for i in range(n):
        out.append(line(prev, i + 1, start + 60 * i)); prev = hashlib.sha256(out[-1]).hexdigest()
    return out


class T(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); self.s = feed.serve(self.dir, 0); self.url = "http://127.0.0.1:%d" % self.s.server_address[1]
        threading.Thread(target=self.s.serve_forever, daemon=True).start(); self.addCleanup(self.s.server_close); self.addCleanup(self.s.shutdown)
        self.m = int(time.time()) // 60 * 60 - 600

    def call(self, path, body=None, key=KEY):
        q = urllib.request.Request(self.url + path, body, {"Authorization": "Bearer " + key} if body is not None else {})
        try:
            with urllib.request.urlopen(q, timeout=5) as f: return f.status, f.read()
        except urllib.error.HTTPError as e: return e.code, e.read()

    def test_lines_come_back_byte_for_byte_and_survive_a_restart(self):
        L = chain(3, self.m); self.assertEqual(self.call("/v1/nodes/" + N, b"\n".join(L))[0], 200)
        day = time.strftime("%Y-%m-%d", time.gmtime(self.m)); self.assertIn(day, json.loads(self.call("/v1/nodes/%s/days" % N)[1]))
        self.assertEqual(b"".join(self.call("/v1/nodes/%s/%s.jsonl" % (N, d))[1] for d in json.loads(self.call("/v1/nodes/%s/days" % N)[1])), b"\n".join(L) + b"\n")
        a = json.loads(self.call("/v1/latest")[1])[0]; self.assertEqual(feed.dump(a["line"]), L[-1]); self.assertLess(abs(a["received"] - time.time()), 5)
        f = self.s.feed; last = f.path(N, f.days(N)[-1] + ".jsonl")
        with open(last, "ab") as o: o.write(b'{"half')
        again = feed.Feed(self.dir); self.assertEqual(again.public(N), f.public(N)); self.assertEqual(open(last, "rb").read()[-1:], b"\n")

    def test_only_the_first_key_can_add(self):
        L = chain(2, self.m); self.call("/v1/nodes/" + N, L[0])
        self.assertEqual(self.call("/v1/nodes/" + N, L[1], "b" * 64)[0], 403); self.assertEqual(self.call("/v1/nodes/" + N, L[1], "")[0], 401)
        self.assertEqual(json.loads(self.call("/v1/nodes")[1])[0]["lines"], 1); self.assertNotIn(b"key", self.call("/v1/nodes")[1])

    def test_bad_lines_are_refused(self):
        g, m = feed.GENESIS, self.m; good = json.loads(line(g, 1, m)); wrong = list(good["ones"]); wrong[3] = (wrong[3] + 1) % 200
        for name, x in dict(extra=dict(note="hello"), practice=dict(source="practice"), text=dict(source="hwrng:<script>"), future=dict(minute=m + 7200), count=dict(ones=wrong), control=dict(control=[0] * 60),
                            place=dict(radio=dict(lat=1)), setup=dict(radio=dict(setup="visit example.com now")), prev=dict(prev="1" * 64), seq=dict(seq=2), raw=dict(raw="x"), nan=dict(radio=dict(noise_dbm=float("nan"))), app=dict(app="hi there")).items():
            with self.subTest(name): self.assertIn(self.call("/v1/nodes/" + N, feed.dump(dict(good, **x)))[0], (400, 409))
        for b in (b"not json", b"[]", b"[" * 5000, json.dumps(good).encode(), b"\xff\xfe"): self.assertEqual(self.call("/v1/nodes/" + N, b)[0], 400)
        self.assertEqual(json.loads(self.call("/v1/nodes")[1]), []); self.assertEqual(os.listdir(os.path.join(self.dir, "nodes")), [])
        for p in ("/v1/nodes/../../etc/passwd", "/v1/nodes/%s/key" % N, "/v1/nodes/%s/received.tsv" % N): self.assertEqual(self.call(p)[0], 404)

    def test_limits_on_filling_the_disk(self):
        L = chain(2, self.m)
        with mock.patch.object(feed, "KEEP_FREE", 1 << 62): self.assertEqual(self.call("/v1/nodes/" + N, L[0])[0], 503)
        with mock.patch.object(feed, "NEW_PER_HOUR", 0): self.assertEqual(self.call("/v1/nodes/" + N, L[0])[0], 503)
        self.assertEqual(self.call("/v1/nodes/" + N, L[0])[0], 200)
        with mock.patch.object(feed, "BIRTH", time.time() + 1e6): self.assertEqual(self.call("/v1/nodes/" + N, L[1])[0], 429)
        self.assertEqual(self.call("/v1/nodes/" + N, L[1])[0], 200)

    def test_stream_sends_a_minute_as_it_arrives(self):
        f = urllib.request.urlopen(self.url + "/v1/stream", timeout=5); self.assertEqual(f.readline(), b": connected\n"); f.readline()
        L = chain(1, self.m + 540); self.call("/v1/nodes/" + N, L[0]); self.assertEqual(f.readline(), b"event: minute\n"); self.assertEqual(f.readline(), b"data: " + L[0] + b"\n"); f.close()

    def node(self, n):                        # a node's folder with n saved minutes
        d = tempfile.mkdtemp(); self.enterContext_(mock.patch.object(cn, "ROOT", d)); prev = feed.GENESIS
        for i in range(n):
            r = json.loads(line(prev, i + 1, self.m - 60 * (n - i))); prev = cn.write(r)
        return d, prev

    def enterContext_(self, c): c.__enter__(); self.addCleanup(c.__exit__, None, None, None)

    def test_a_node_sends_its_backlog_then_new_minutes_and_recovers_from_an_outage(self):
        d, prev = self.node(70)
        with contextlib.redirect_stdout(io.StringIO()) as o:
            p = publish.Publisher(self.url, N)
            with mock.patch.object(p, "post", side_effect=OSError): self.assertEqual([p.tick() for _ in range(6)], [15, 30, 60, 120, 240, 300])
            self.assertEqual(json.loads(self.call("/v1/nodes")[1]), []); self.assertEqual(p.tick(), 1); self.assertEqual(self.s.feed.nodes[N]["seq"], 70)
            with mock.patch.object(p, "post", side_effect=AssertionError): self.assertEqual(p.tick(), 1)     # nothing new, nothing sent
            new = line(prev, 71, self.m)
            with open(cn.files()[-1], "ab") as f:
                f.write(new[:300]); f.flush(); p.tick(); self.assertEqual(self.s.feed.nodes[N]["seq"], 70)   # half a line waits
                f.write(new[300:] + b"\n")
            p.tick()
        self.assertEqual(self.s.feed.nodes[N]["seq"], 71); self.assertIn("can't reach the feed", o.getvalue()); self.assertIn("up to date", o.getvalue())
        self.assertEqual(os.stat(os.path.join(d, "feed.key")).st_mode & 0o777, 0o600)
        F = self.s.feed; self.assertEqual(b"".join(open(F.path(N, x + ".jsonl"), "rb").read() for x in F.days(N)), b"".join(raw + b"\n" for _, _, raw in cn.lines()))

    def test_a_node_whose_history_changed_is_told(self):
        self.node(2); self.call("/v1/nodes/" + N, line(feed.GENESIS, 1, self.m), "c" * 64)
        with open(os.path.join(cn.ROOT, "feed.key"), "w") as f: f.write("c" * 64)
        with contextlib.redirect_stdout(io.StringIO()) as o: self.assertFalse(publish.Publisher(self.url, N).send())
        self.assertIn("different record", o.getvalue()); self.assertEqual(self.s.feed.nodes[N]["seq"], 1)

    def test_plain_http_is_refused_except_locally(self):
        with self.assertRaises(SystemExit): publish.Publisher("http://example.com", N)


if __name__ == "__main__":
    unittest.main()
