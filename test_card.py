"""python3 -m unittest test_card   Made-up card files only; no Flipper needed."""
import base64, importlib.util, json, os, pty, re, struct, tempfile, threading, tty, unittest
H = os.path.dirname(os.path.abspath(__file__)); s = importlib.util.spec_from_file_location("card", os.path.join(H, "flipper", "card.py")); K = importlib.util.module_from_spec(s); s.loader.exec_module(K)
T0 = 1798400000000                      # a made-up Unix time in ms


def rec(kind, ms, data=b"", noise=-1005, freq=0):
    r = b"CN" + kind + bytes([freq]) + struct.pack("<Ih", ms % 2 ** 32, noise) + data.ljust(25, b"\0"); x = 0
    for c in r: x ^= c
    return r + bytes([x])


def told(ms, unix): return rec(b"T", ms, struct.pack("<Q", unix))


def alone(start, seconds, rate=1.0, after=True, before=True):
    """A Flipper whose clock runs `rate` times true speed. Each second's bits hold the TRUE second, so placing can be checked."""
    b = rec(b"H", start) + (told(start - 3000, T0 - round(3000 / rate)) if before else b"")
    for k in range(seconds): b += rec(b"S", start + 1000 * k, struct.pack("<I", int((T0 + 1000 * k / rate) // 1000)))
    end = start + 1000 * seconds
    return b + (told(end, T0 + round(1000 * seconds / rate)) if after else b"")


class Card(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); os.makedirs(self.d + "/card"); json.dump(dict(v=1, node="cn-0000test", area=None, created=0), open(self.d + "/node.json", "w"))
        self.n = 0

    def put(self, name, b):
        self.n += 1; open(self.d + "/card/" + name, "wb").write(b); g = K.growth(self.d); g[name] = self.n; json.dump(g, open(self.d + "/card/growth.json", "w"))

    def lines(self):
        return [json.loads(l) for f in sorted(os.listdir(self.d + "/data")) for l in open(self.d + "/data/" + f)] if os.path.isdir(self.d + "/data") else []

    def errors(self):
        """Seconds between where each record was put and where it truly belongs."""
        return [r["minute"] + i - struct.unpack("<I", base64.b64decode(b)[:4])[0] for r in self.lines() for i, b in enumerate(r["raw"]) if b]

    def verify(self):
        import common_noise as c
        c.ROOT = self.d; return c.verify()[0]

    def test_a_fast_clock_is_corrected(self):
        self.put("a.cnl", alone(5000, 86400, 1.00005)); K.bring(self.d); e = self.errors()      # 4.3 s fast by the end of a day
        self.assertGreater(len(e), 86390); self.assertLessEqual(max(map(abs, e)), 1); self.assertLess(sum(map(abs, e)) / len(e), .01)
        self.assertEqual({r["clock"] for r in self.lines()}, {"bracketed"}); self.assertEqual(self.verify(), [])

    def test_open_waits_then_comes_once(self):
        whole = alone(5000, 300); self.put("a.cnl", whole[:-36 * 100]); n = K.bring(self.d); self.assertIn("waiting", n[0]); self.assertEqual(self.lines(), [])
        self.put("a.cnl", whole); K.bring(self.d); self.assertEqual(len(self.errors()), 300); k = len(self.lines()); K.bring(self.d); self.assertEqual(len(self.lines()), k)

    def test_restarted_app_is_one_sided_and_no_time_is_left_out(self):
        self.put("a.cnl", alone(5000, 120, after=False)); self.put("b.cnl", alone(5000, 90, after=False, before=False)); self.put("c.cnl", alone(5000, 60))
        n = " ".join(K.bring(self.d)); self.assertIn("one-sided", n); self.assertIn("unknown", n); self.assertEqual(sum(1 for _ in self.errors()), 180)

    def test_damage_is_skipped(self):
        b = bytearray(alone(5000, 200)); b[36 * 50 + 12] ^= 1; del b[36 * 90:36 * 90 + 17]; self.put("a.cnl", bytes(b)); K.bring(self.d)
        self.assertEqual(len(self.errors()), 198); self.assertEqual(self.verify(), [])

    def test_wrong_computer_clock_and_short_breaks(self):
        b = alone(5000, 600, after=False) + told(605000, T0 + 600000 + 3600000); self.put("a.cnl", b); self.assertIn("unusable", K.bring(self.d)[0]); self.assertEqual(self.lines(), [])
        self.put("b.cnl", rec(b"H", 9000) + told(6000, T0) + rec(b"S", 9000, struct.pack("<I", T0 // 1000 + 3)) + told(10000, T0 + 4040)); self.assertIn("bracketed", " ".join(K.bring(self.d)))

    def test_counter_wrap(self):
        self.put("a.cnl", alone(2 ** 32 - 60000, 120)); K.bring(self.d); self.assertEqual(self.errors(), [0] * 120)

    def test_copy_over_the_command_line(self):
        body = os.urandom(10000); m, sl = pty.openpty(); tty.setraw(m); tty.setraw(sl)
        def flipper():
            buf = b""
            while True:
                try: buf += os.read(m, 1000)
                except OSError: return
                while b"\r" in buf:
                    q, _, buf = buf.partition(b"\r"); q = q.replace(b"\x03", b"")
                    os.write(m, q + b"\r\n")
                    if q.startswith(b"storage list"): os.write(m, b"\t[D] x\r\n\t[F] 0123456789ab.cnl 10000b\r\n\t[F] other.txt 5b\r\n")
                    if q.startswith(b"storage read_chunks"):
                        os.write(m, b"Size: 10000\r\n")
                        for i in range(0, 10000, 4096):
                            os.write(m, b"\r\nReady?\r\n"); assert os.read(m, 1) == b"y"; os.write(m, body[i:i + 4096])
                        os.write(m, b"\r\n")
                    os.write(m, b"\r\n>: ")
        threading.Thread(target=flipper, daemon=True).start()
        c = K.Cli(os.ttyname(sl)); self.assertEqual(c.ls(), {"0123456789ab.cnl": 10000}); self.assertEqual(c.get("0123456789ab.cnl"), body); c.close()


if __name__ == "__main__": unittest.main()
