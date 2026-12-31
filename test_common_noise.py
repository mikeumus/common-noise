"""Run: python3 -m unittest test_common_noise -v   (offline, no hardware)"""
import re, contextlib, importlib, importlib.util, io, json, os, pty, signal, socket, struct, subprocess, sys, tempfile, threading, time, types, unittest
from unittest import mock


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.dev = os.path.join(self.tmp, "hwrng")
        with open(self.dev, "wb") as f: f.write(os.urandom(1 << 21))
        os.environ.update(COMMON_NOISE_DIR=os.path.join(self.tmp, "d"), COMMON_NOISE_HWRNG=self.dev)
        import common_noise; self.c = importlib.reload(common_noise)
        self.c.RNG_NAME = os.path.join(self.tmp, "no-driver-name")   # do not read the real machine's

    def cli(self, *a):
        o = io.StringIO()
        with contextlib.redirect_stdout(o): rc = self.c.main(list(a))
        return rc, o.getvalue()

    def run_minutes(self, n, *extra, start=1_800_000_000 - 1_800_000_000 % 60):
        """Run the real loop on a fake clock."""
        t = [float(start) + .2]
        def sleep(s): t[0] += s + 1e-3
        with mock.patch.object(self.c.time, "time", lambda: t[0]), mock.patch.object(self.c.time, "sleep", sleep):
            return self.cli("run", "--minutes", str(n), *extra)

    def test_full_path(self):
        self.assertEqual(json.loads(self.cli("check", "--json")[1])["next"], "init")
        self.cli("init", "--area", "Testland"); self.assertEqual(self.run_minutes(12)[0], 0)
        rc, o = self.cli("verify", "--json"); v = json.loads(o)
        self.assertEqual((rc, v["minutes"], v["problem_count"]), (0, 12, 0)); self.assertGreaterEqual(v["seconds"], 12 * 60 - 1)
        self.assertEqual(json.loads(self.cli("health", "--json")[1])["verdict"], "ok")
        out = os.path.join(self.tmp, "x"); self.cli("export", out); self.assertIn("SHA256SUMS", os.listdir(out))

    def test_restart_continues_the_chain_and_raw_matches(self):
        self.cli("init"); self.run_minutes(2, "--raw"); self.run_minutes(2, "--raw", start=1_800_000_600)
        self.assertEqual(json.loads(self.cli("verify", "--json")[1])["minutes"], 4); self.assertEqual(self.cli("verify")[0], 0)

    def test_any_edit_is_caught(self):
        self.cli("init"); self.run_minutes(3); p = self.c.files()[0]
        L = open(p).read().splitlines(); r = json.loads(L[1]); r["ones"][5] = 150
        L[1] = json.dumps(r, sort_keys=True, separators=(",", ":")); open(p, "w").write("\n".join(L) + "\n")
        self.assertEqual(self.cli("verify")[0], 1)
        with self.assertRaises(SystemExit): self.cli("export", os.path.join(self.tmp, "y"))

    def test_a_dead_generator_is_flagged_and_gaps_stay_gaps(self):
        with open(self.dev, "wb") as f: f.write(b"\0" * (2048 + 25) * 700)
        self.cli("init"); self.run_minutes(13)
        h = json.loads(self.cli("health", "--json")[1]); self.assertEqual(h["verdict"], "attention"); self.assertGreater(h["missing_seconds"], 0)

    def test_a_background_node_stops_cleanly_on_either_signal(self):
        self.cli("init")
        for n, sig in enumerate((signal.SIGINT, signal.SIGTERM), 1):
            p = subprocess.Popen([sys.executable, self.c.__file__, "run", "--practice"], stdout=subprocess.PIPE, text=True,
                                 preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))   # what a shell does to `cmd &`
            p.stdout.readline(); time.sleep(2.3); p.send_signal(sig); out, _ = p.communicate(timeout=10)
            self.assertEqual(p.returncode, 0); self.assertIn("stopped", out)
        v = json.loads(self.cli("verify", "--json")[1]); self.assertEqual(v["problem_count"], 0); self.assertGreaterEqual(v["seconds"], 2)

    def test_practice_is_marked(self):
        self.cli("init"); self.run_minutes(1, "--practice"); self.assertEqual(json.loads(self.cli("verify", "--json")[1])["practice_minutes"], 1)

    def test_radio_keeps_three_numbers_from_our_own_node_only(self):
        s = {"noiseFloor": -97, "channelUtilization": 3.5, "uptimeSeconds": 9, "numOnlineNodes": 4}
        pk = lambda frm, **d: {"from": frm, "decoded": d}
        self.assertEqual(self.c.radio_fields(pk(7, telemetry={"localStats": s}), 7), {"noise_dbm": -97, "channel_pct": 3.5, "uptime_s": 9})
        for other in (pk(8, telemetry={"localStats": s}), pk(7, text="hello"), pk(7, position={"latitude": 1.0}), pk(7, telemetry={"deviceMetrics": {}}), {}):
            self.assertIsNone(self.c.radio_fields(other, 7))
        self.assertIsNone(self.c.radio_fields(pk(7, telemetry={"localStats": s}), None))

    def test_clock_state_is_recorded(self):
        self.cli("init"); self.c.CLOCK = self.dev; self.run_minutes(1); self.c.CLOCK = "/nonexistent"; self.run_minutes(1, start=1_800_000_600)
        self.assertEqual(json.loads(self.cli("verify", "--json")[1])["clock_synced_minutes"], 1)

    def test_power_cut_mid_line_does_not_break_the_chain(self):
        self.cli("init"); self.run_minutes(2)
        with open(self.c.files()[-1], "ab") as f: f.write(b'{"app":"half a li')
        self.assertEqual(self.cli("verify")[0], 1)
        self.run_minutes(2, start=1_800_000_600)
        v = json.loads(self.cli("verify", "--json")[1]); self.assertEqual((v["minutes"], v["problem_count"]), (4, 0))
        self.assertTrue([f for f in os.listdir(self.c.ROOT) if f.startswith("torn-")])

    def test_waking_up_in_the_past_keeps_the_chain_in_order(self):
        self.cli("init"); self.run_minutes(2); self.run_minutes(2, start=1_800_000_000 - 3 * 86400); self.run_minutes(1, start=1_800_000_000 + 86400)
        self.assertEqual(json.loads(self.cli("verify", "--json")[1])["problem_count"], 0); self.assertEqual(len(self.c.files()), 2)

    def test_older_bits_are_thrown_away(self):
        with open(self.dev, "wb") as f: f.write((b"\0" * 2048 + b"\xff" * 25) * 70)
        self.cli("init"); self.run_minutes(1)
        self.assertEqual({x for x in json.loads(open(self.c.files()[0]).readline())["ones"] if x is not None}, {200})

    def test_a_mac_asks_the_kernel_and_believes_a_no(self):
        def kernel(state, status, maxerror):
            def ntp_adjtime(p): t = p._obj; assert t.modes == 0; t.status, t.maxerror = status, maxerror; return state
            return mock.Mock(ntp_adjtime=ntp_adjtime)
        self.c.CLOCK = self.c.SYSTEMD
        with mock.patch.object(self.c.sys, "platform", "darwin"), mock.patch.object(self.c.os.path, "exists", lambda p: False):
            for reply, want in (((0, 0x2081, 290644), "synced"), ((5, 0x2081, 290644), "unknown"), ((0, 0x2041, 290644), "unknown"), ((-1, 0, 0), "unknown"), ((0, 0x2001, 15000000), "synced"), ((0, 0x2001, 16000000), "unknown")):
                with mock.patch("ctypes.CDLL", lambda _: kernel(*reply)): self.assertEqual(self.c.clock(), want, reply)
        with mock.patch.object(self.c.sys, "platform", "linux"), mock.patch.object(self.c.os.path, "exists", lambda p: False): self.assertEqual(self.c.clock(), "unknown")

    def test_a_clock_nudged_back_does_not_overwrite_a_count(self):
        self.cli("init"); T = 1_800_000_000; t = iter([T + .2, T + 1, T + 1.1, T + 1.9, T + 1.95, T + 2, T + 59.5, T + 60, T + 60.1, T + 61] + [T + 120] * 9); reads = []
        with mock.patch.object(self.c.time, "time", lambda: next(t)), mock.patch.object(self.c.time, "sleep", lambda s: None), \
             mock.patch.object(self.c.os, "urandom", lambda n: (reads.append(1), bytes([255 if len(reads) == 1 else 0]) * n)[1]):
            self.cli("run", "--practice", "--minutes", "1")
        r = json.loads(open(self.c.files()[0]).readline())["ones"]; self.assertEqual((r[1], r[2]), (200, 0))

    def test_stopping_during_a_write_keeps_the_chain(self):
        self.cli("init"); real, hits = os.fsync, []
        def fsync(fd):
            real(fd); hits.append(1)
            if len(hits) == 1: os.kill(os.getpid(), signal.SIGTERM)
        with mock.patch.object(self.c.os, "fsync", fsync): self.run_minutes(3, "--practice")
        v = json.loads(self.cli("verify", "--json")[1]); self.assertEqual((v["problem_count"], v.get("repeated_minutes", 0)), (0, 0)); self.assertEqual(v["minutes"], 2)

    def test_a_clock_fixed_mid_minute_is_not_called_synced(self):
        self.cli("init"); fixed = 1_800_000_000 + 30
        with mock.patch.object(self.c, "clock", lambda: "synced" if self.c.time.time() >= fixed else "unknown"): self.run_minutes(2)
        self.assertEqual([json.loads(l)["clock"] for l in open(self.c.files()[0])], ["unknown", "synced"])

    def test_empty_node_file_and_silent_generator(self):
        os.makedirs(self.c.ROOT); open(os.path.join(self.c.ROOT, "node.json"), "w").close(); open(self.dev, "w").close()
        self.assertIn("gives no data", json.loads(self.cli("check", "--json")[1])["next"]); self.assertEqual(self.cli("init")[0], 0)
        os.chmod(self.dev, 0)
        if os.geteuid(): self.assertIn("chgrp", json.loads(self.cli("check", "--json")[1])["next"])

    def test_hwrng_file_with_no_generator_behind_it(self):
        self.c.RNG_NAME = os.path.join(self.tmp, "rng_current")
        with open(self.c.RNG_NAME, "w") as f: f.write("none\n")
        r = json.loads(self.cli("check", "--json")[1]); self.assertFalse(r["hwrng"]); self.assertIn("no hardware generator", r["next"])

    def test_mixed_or_borrowed_generators_are_refused(self):
        self.cli("init"); self.c.RNG_NAME = os.path.join(self.tmp, "rng_current")
        for name in ("tpm-rng-0", "virtio_rng.0", "smccc_trng"):
            with open(self.c.RNG_NAME, "w") as f: f.write(name + "\n")
            self.assertIn(name, json.loads(self.cli("check", "--json")[1])["next"])
            with self.assertRaises(SystemExit) as e: self.cli("run")
            self.assertIn(name, str(e.exception)); self.assertEqual(self.c.files(), [])

    def test_a_placeholder_is_not_a_noise_reading(self):
        for n in (0, -120, None):
            self.assertEqual(self.c.radio_fields({"from": 7, "decoded": {"telemetry": {"localStats": {"noiseFloor": n, "uptimeSeconds": 5}}}}, 7), {"uptime_s": 5})

    def test_a_damaged_line_is_reported_not_a_crash(self):
        self.cli("init"); self.run_minutes(1)
        with open(self.c.files()[-1], "a") as f: f.write('[1, 2]\n{"ones": null}\nnot json\n')
        self.assertEqual(self.cli("verify")[0], 1); self.assertEqual(json.loads(self.cli("health", "--json")[1])["verdict"], "attention")

    def test_radio_missing_then_found_then_unplugged(self):
        subs, made = {}, []
        class Iface:
            def __init__(self, devPath=None, noNodes=False):
                made.append(noNodes); self.closed = False
                self.myInfo = None if len(made) == 1 else types.SimpleNamespace(my_node_num=7)
                if len(made) == 2: sys.exit(1)              # what the library does when it finds two radios
            def close(self): self.closed = True
        mod = lambda n, **k: (lambda m: (m.__dict__.update(k), m)[1])(types.ModuleType(n))
        ser, tcp = mod("meshtastic.serial_interface", SerialInterface=Iface), mod("meshtastic.tcp_interface", TCPInterface=Iface)
        fake = {"pubsub": mod("pubsub", pub=types.SimpleNamespace(subscribe=lambda f, topic: subs.__setitem__(topic, f))),
                "meshtastic": mod("meshtastic", serial_interface=ser, tcp_interface=tcp), "meshtastic.serial_interface": ser, "meshtastic.tcp_interface": tcp}
        def until(f):
            for _ in range(300):
                if f(): return
                time.sleep(.01)
            self.fail("timed out")
        with mock.patch.dict(sys.modules, fake), mock.patch.object(self.c.Radio, "RETRY", .02), contextlib.redirect_stdout(io.StringIO()):
            r = self.c.Radio("usb"); until(lambda: r.iface); first = r.iface; self.assertEqual(len(made), 3); self.assertTrue(all(made))
            self.assertEqual(r.take(), {})
            subs["meshtastic.receive.telemetry"]({"from": 7, "decoded": {"telemetry": {"localStats": {"noiseFloor": -99}}}}, first)
            self.assertEqual(r.take()["noise_dbm"], -99)
            subs["meshtastic.connection.lost"](first); until(lambda: r.iface and r.iface is not first); self.assertTrue(first.closed)

    def radio_only(self, n, feed, start=1_800_000_000):
        """Run radio-only on the fake clock; feed(k) gives the radio's reading for minute k."""
        k = iter(range(99)); link = types.SimpleNamespace(take=lambda: feed(next(k)), close=lambda: None, latest=None)
        with mock.patch.object(self.c, "open_radio", lambda spec: link): return self.run_minutes(n, "--radio", "usb", "--radio-only", start=start)

    def test_radio_only_logs_noise_and_leaves_the_counts_empty(self):
        os.remove(self.dev); self.cli("init")
        self.radio_only(16, lambda k: {"noise_dbm": -100 + k, "t": 1_800_000_000 + 60 * k, "via": "meshcore", "setup": "910.525/62.5/7"} if k > 13 else {})
        rc, o = self.cli("verify", "--json"); v = json.loads(o)
        self.assertEqual((rc, v["seconds"], v["missing_seconds"], v["radio_only_minutes"], v["radio_readings"]), (0, 0, 0, 16, 2))
        h = json.loads(self.cli("health", "--json")[1]); self.assertEqual((h["verdict"], h["faults"]), ("ok", []))
        n = json.loads(self.cli("noise", "--json")[1]); self.assertEqual((n["readings"], n["latest_dbm"], n["quietest_dbm"], n["setup"]), (2, -85, -86, "910.525/62.5/7"))

    def test_radio_only_says_so_when_the_radio_is_silent(self):
        self.cli("init"); self.assertEqual(json.loads(self.cli("noise", "--json")[1])["readings"], 0)
        self.radio_only(10, lambda k: {}); self.assertIn("too early", self.cli("health")[1])
        self.radio_only(15, lambda k: {"channel_pct": 2.0, "t": 1}, start=1_800_003_600); self.assertIn("no noise reading from the radio for 25 minutes", self.cli("health")[1])

    def test_radio_only_needs_a_radio_and_refuses_a_mix(self):
        self.cli("init")
        for bad in (["--radio-only"], ["--radio-only", "--radio", "usb", "--practice"], ["--radio-only", "--radio", "usb", "--raw"], ["--practice", "--radio", "tcp:"], ["--practice", "--radio", "meshcore"], ["--practice", "--radio", "bluetooth:x"]):
            with self.assertRaises(SystemExit) as e: self.cli("run", "--minutes", "1", *bad)
            self.assertIn("--radio", str(e.exception))
        with self.assertRaises(SystemExit) as e: self.cli("run", "--minutes", "1", "--practice", "--radio", "bluetooth:x")
        self.assertIn("noise floor", str(e.exception))

    def test_iw_survey_reads_the_in_use_entry_and_ignores_placeholders(self):
        iw = """Survey data from wlan0
        frequency:              2412 MHz
        noise:                 -101 dBm
Survey data from wlan0
        frequency:              5180 MHz [in use]
        noise:                 -94 dBm
        channel active time:  12345 ms
"""
        self.assertEqual(self.c.parse_iw_survey(iw), (-94, 5180))
        self.assertIsNone(self.c.parse_iw_survey("""Survey data from wlan0
        frequency:              5180 MHz [in use]
        noise:                   0 dBm
Survey data from wlan0
        frequency:              2412 MHz
        noise:                 -101 dBm
"""))
        self.assertIsNone(self.c.parse_iw_survey("Survey data from wlan0\n        frequency: 5180 MHz [in use]\n"))
        self.assertEqual(self.c.parse_proc_wireless("""Inter-| sta-|   Quality        |   Discarded packets
 face | tus | link level noise |  nwid crypt frag retry misc
 wlan0: 0000   70.  -30.  -256        0      0      0      0    0
eth0: 0000   70.  -30.  -88        0      0      0      0    0
""", "wlan0"), None)
        self.assertEqual(self.c.parse_proc_wireless("""Inter-| sta-|   Quality        |   Discarded packets
 face | tus | link level noise |  nwid crypt frag retry misc
 wlan0: 0000   70.  -30.  -96        0      0      0      0    0
"""), -96)

    def test_wifi_reading_uses_survey_only_and_records_channel(self):
        self.c.WIFI_SYSTEM = "linux"
        calls, survey = [], """Survey data from wlan0
        frequency:              5180 MHz [in use]
        noise:                 -93 dBm
"""
        def fake_run(cmd, **kw):
            calls.append(cmd)
            text = survey if cmd[-2:] == ["survey", "dump"] else "    channel 36 (5180 MHz), width: 80 MHz, center1: 5210 MHz\n"
            return types.SimpleNamespace(returncode=0, stdout=text, stderr="")
        with mock.patch.object(self.c.subprocess, "run", fake_run):
            self.assertEqual(self.c.wifi_reading("wlan0"), {"noise_dbm": -93, "setup": "5180/80"})
        self.assertEqual(calls, [["iw", "dev", "wlan0", "survey", "dump"], ["iw", "dev", "wlan0", "info"]])

    def test_macos_wifi_reading_uses_corewlan_without_a_scan(self):
        self.c.WIFI_SYSTEM = "macos"
        calls = []
        def fake_run(cmd, **kw):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0, stdout='{"noise_dbm":-93,"channel":149,"band":2,"width":3}\n', stderr="")
        with mock.patch.object(self.c.subprocess, "run", fake_run):
            self.assertEqual(self.c.wifi_reading("en0"), {"noise_dbm": -93, "setup": "5745/80"})
        self.assertEqual(calls[0][:3], ["osascript", "-l", "JavaScript"])
        self.assertIn('interfaceWithName("en0")', calls[0][4])
        self.assertIn("noiseMeasurement", calls[0][4])
        self.assertNotIn("scan", calls[0][4].lower())
        self.assertEqual(self.c.wifi_frequency(149, 2), 5745)
        self.assertEqual(self.c.wifi_frequency(6, 1), 2437)
        self.assertEqual(self.c.wifi_frequency(37, 3), 6135)

    def test_macos_wifi_interface_list_comes_from_corewlan(self):
        self.c.WIFI_SYSTEM = "macos"
        seen = []
        def fake_run(cmd, **kw):
            seen.append(cmd)
            return types.SimpleNamespace(returncode=0, stdout='["en0"]\n', stderr="")
        with mock.patch.object(self.c.subprocess, "run", fake_run):
            self.assertEqual(self.c.wifi_interfaces(), ["en0"])
        self.assertEqual(seen[0][:3], ["osascript", "-l", "JavaScript"])

    def test_wifi_macos_placeholders_are_not_readings(self):
        self.c.WIFI_SYSTEM = "macos"
        for payload in ('null', '{"noise_dbm":0,"channel":149,"band":2,"width":3}', '{"noise_dbm":-256,"channel":149,"band":2,"width":3}'):
            with mock.patch.object(self.c.subprocess, "run", lambda *a, _p=payload, **k: types.SimpleNamespace(returncode=0, stdout=_p+"\n", stderr="")):
                self.assertIsNone(self.c.wifi_reading("en0"))

    def test_wifi_radio_starts_on_the_first_card_and_publishes_a_reading(self):
        got = {"noise_dbm": -92, "setup": "2412/20"}
        with mock.patch.object(self.c, "wifi_interfaces", lambda: ["wlan0"]), \
             mock.patch.object(self.c, "wifi_reading", lambda iface: got), \
             mock.patch.object(self.c.WifiRadio, "EVERY", .05), contextlib.redirect_stdout(io.StringIO()):
            r = self.c.open_radio("wifi")
            self.assertIsInstance(r, self.c.WifiRadio)
            v = {}
            for _ in range(100):
                v = r.take()
                if v: break
                time.sleep(.01)
            r.close()
        self.assertEqual(r.thread.is_alive(), False)
        self.assertEqual({k: v[k] for k in ("noise_dbm", "via", "setup")}, {"noise_dbm": -92, "via": "wifi", "setup": "2412/20"})

    @unittest.skipUnless(importlib.util.find_spec("meshcore"), "needs the meshcore package")
    def test_meshcore_library_against_a_simulated_radio(self):
        """The real MeshCore library, talking over TCP to a stand-in for the radio."""
        asked, floor = [], [0]
        srv = socket.create_server(("127.0.0.1", 0)); srv.settimeout(10)
        def frame(b): return b">" + struct.pack("<H", len(b)) + b
        info = bytes([5, 1, 20, 22]) + b"K" * 32 + struct.pack("<ii", 51500000, -120000) + bytes(4) + struct.pack("<II", 910525, 62500) + bytes([7, 5]) + b"SECRETNAME"
        def serve():
            s, _ = srv.accept(); buf = b""
            with s:
                while True:
                    d = s.recv(500)
                    if not d: return
                    buf += d
                    while len(buf) >= 3 and len(buf) >= 3 + struct.unpack("<H", buf[1:3])[0]:
                        n = struct.unpack("<H", buf[1:3])[0]; c, buf = buf[3:3 + n], buf[3 + n:]; asked.append(c[0])
                        if c[0] == 1: s.sendall(frame(info))
                        if c[0] == 56:
                            s.sendall(frame(bytes([24, 1]) + struct.pack("<hbbII", floor[0], -90, 20, 1, 2)))
                            floor[0] = -104 if not floor[0] else -107
        threading.Thread(target=serve, daemon=True).start(); out = io.StringIO()
        with mock.patch.object(self.c.MeshCoreRadio, "EVERY", .3), mock.patch.object(self.c.MeshCoreRadio, "RETRY", .2), contextlib.redirect_stdout(out):
            r = self.c.open_radio("meshcore-tcp:127.0.0.1:%d" % srv.getsockname()[1]); got, end = [], time.time() + 8
            while len(got) < 2 and time.time() < end:
                v = r.take(); got += [v] if v else []; time.sleep(.02)
            r.close()
        srv.close(); self.assertFalse(r.thread.is_alive(), "did not stop")
        self.assertEqual([g["noise_dbm"] for g in got], [-104, -107])       # the first answer, 0, means "not measured yet"
        self.assertEqual((got[0]["via"], got[0]["setup"]), ("meshcore", "910.525/62.5/7"))
        self.assertEqual(set(got[0]), {"noise_dbm", "t", "via", "setup"}); self.assertNotIn("SECRET", json.dumps(got))
        self.assertEqual(set(asked), {1, 56})                               # hello and statistics; nothing that transmits

    def fake_flipper(self, reply):
        """A stand-in for the Flipper app on a pseudo-terminal; reply(letter, n) gives the bytes to send back."""
        m, sl = pty.openpty(); n = [0]; self.times = []
        def serve():
            buf = b""
            while True:
                try: buf += os.read(m, 64)
                except OSError: return
                while b"?" in buf[:-1]:                                            # like the app: skip to a question; the time before it is kept
                    before, buf = buf.split(b"?", 1); self.times += re.findall(rb"@(\d{13})\n", before); n[0] += 1
                    c, buf = buf[:1], buf[1:]; os.write(m, reply(c, n[0]))
        threading.Thread(target=serve, daemon=True).start()
        return os.ttyname(sl), m, sl

    def test_flipper_is_the_generator_and_gives_noise(self):
        os.remove(self.dev); self.cli("init")
        noise = lambda n: -200 if n % 10 == 0 else -1015                          # one second in ten has a nearby transmission
        port, m, sl = self.fake_flipper(lambda c, n: b"CN1 " + c + b" " + (b"ff" + b"00" * 24) + b" %d 915000000\n" % noise(n))
        self.assertEqual(self.run_minutes(2, "--flipper", port, "--raw")[0], 0); os.close(sl)
        v = json.loads(self.cli("verify", "--json")[1]); self.assertEqual((v["problem_count"], v["radio_readings"]), (0, 2)); self.assertGreaterEqual(v["seconds"], 118)
        r = json.loads(open(self.c.files()[0]).readline()); self.assertEqual({x for x in r["ones"] if x is not None}, {8}); self.assertEqual(r["source"], "flipper:stm32wb55")
        self.assertEqual({k: r["radio"][k] for k in ("noise_dbm", "via", "setup")}, {"noise_dbm": -101.5, "via": "flipper", "setup": "915.000/270"})
        self.assertGreaterEqual(len(self.times), 1)                               # the app was told the time, for when it counts alone

    def test_flipper_drops_late_garbled_and_missing_answers(self):
        good = b"CN1 %c " + b"0f" * 25 + b" 0 915000000\n"
        port, m, sl = self.fake_flipper(lambda c, n: {1: good % c, 2: good % b"z", 3: b"CN1 " + c + b" 0f0f\n", 4: b"", 5: b"junk\r\n>: " + good % c}[n])
        f = self.c.Flipper(port); f.WAIT = .15
        with contextlib.redirect_stdout(io.StringIO()):
            got = [f.read() for _ in range(4)]                                    # connecting uses the first question
        self.assertEqual([g is not None for g in got], [False, False, False, True]); self.assertEqual(f.take(), {})   # noise 0 means none yet
        f.close(); os.close(sl)

    def test_flipper_missing_is_a_gap_not_a_crash(self):
        f = self.c.Flipper(os.path.join(self.tmp, "nope")); o = io.StringIO()
        with contextlib.redirect_stdout(o): self.assertIsNone(f.read()); self.assertIsNone(f.read())
        self.assertEqual(o.getvalue().count("no answer from a Flipper"), 1)
        with self.assertRaises(SystemExit): self.cli("init"); self.cli("run", "--flipper", "--practice")

    def test_control_is_public_and_fixed(self):
        self.assertEqual(self.c.control("cn-00000000", 1800000000), self.c.control("cn-00000000", 1800000000))
        x = [self.c.control("cn-00000000", i) for i in range(20000)]; self.assertAlmostEqual(sum(x) / len(x), 100, delta=.3)

    def test_the_program_has_no_way_to_send(self):
        src = open(self.c.__file__).read()
        for bad in ("urllib", "requests", "http", "import socket", "sendText", "sendData", "sendPosition"): self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
