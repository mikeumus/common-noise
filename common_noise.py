#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Common Noise node: log a hardware random generator, once a second, beside a mesh radio. Or log just the radio's noise reading.

  common_noise.py check  [--json]                 what this computer can contribute; changes nothing
  common_noise.py init   [--area "text"]          make a random node id (area is optional, coarse, typed by you)
  common_noise.py run    [--flipper [PORT]] [--radio RADIO] [--radio-only] [--raw] [--practice] [--minutes N]
  common_noise.py noise  [--json]                 what your radio has heard in the last day
  common_noise.py verify [--json]                 check every record; exit 1 on damage
  common_noise.py health [--json]                 uptime and gross faults only (no scores, on purpose)
  common_noise.py export DIR                      copy records plus SHA256SUMS; sends nothing anywhere

Each second: read 25 fresh bytes (200 bits) from /dev/hwrng and count the ones. Beside it, a CONTROL count is computed from a public
formula, so anyone can recompute it: if an analysis finds an "effect" in the control, the analysis is wrong. One line is written a
minute, and each line holds the sha256 of the line before it, so later edits show.

RADIO is usb, usb:PORT or tcp:HOST for Meshtastic, meshcore:usb, meshcore:PORT or meshcore-tcp:HOST for MeshCore, and wifi or wifi:IFACE for a Wi-Fi card.
--flipper uses a Flipper Zero running the Common Noise app as the generator, and its own radio for noise unless --radio is given.
--radio-only needs no generator: it logs the radio's noise reading for the map and leaves the random counts empty.

It never uploads and never transmits by radio. From your own radio it keeps the noise floor, channel use, uptime and channel settings
(region or frequency, and bandwidth, without which noise readings can't be compared). Messages, positions, names and other people's
nodes are ignored.
Python 3.9+ on Linux or macOS, standard library only. --radio needs the `meshtastic` or `meshcore` package for those radios.
Wi-Fi noise uses the `iw` command (or /proc/net/wireless) on Linux, or CoreWLAN through `osascript` on macOS.
Data folder: $COMMON_NOISE_DIR or ~/.common-noise
"""
import argparse, asyncio, base64, glob, hashlib, json, os, re, secrets, select, shutil, signal, subprocess, sys, threading, time

VERSION = 1
BYTES = 25                                    # 200 bits a second
STALE = 2048                                  # bytes thrown away first: the chip and the kernel both keep a queue of older bits
HWRNG = os.environ.get("COMMON_NOISE_HWRNG", "/dev/hwrng")
RNG_NAME = "/sys/class/misc/hw_random/rng_current"
NOT_DIRECT = ("tpm-rng", "virtio_rng", "smccc_trng")   # Linux driver names whose numbers are mixed in a security chip or handed over by another system
SYSTEMD = "/run/systemd/timesync/synchronized"
CLOCK = os.environ.get("COMMON_NOISE_CLOCK", SYSTEMD)   # systemd makes this file once the clock is set from the network
ROOT = os.environ.get("COMMON_NOISE_DIR", os.path.join(os.path.expanduser("~"), ".common-noise"))
GENESIS = "0" * 64
RADIO_KEEP = {"noiseFloor": "noise_dbm", "channelUtilization": "channel_pct", "uptimeSeconds": "uptime_s"}


def ones(b):
    return bin(int.from_bytes(b, "big")).count("1")


def control(node, second):
    """The public control: the first 25 bytes of sha256("common-noise/control/1|<node>|<unix second>"), ones counted."""
    return ones(hashlib.sha256(("common-noise/control/1|%s|%d" % (node, second)).encode()).digest()[:BYTES])


def config():
    try:
        with open(os.path.join(ROOT, "node.json")) as f:
            return json.load(f)
    except (OSError, ValueError):             # missing, or left empty by a power cut
        return None


def mac_clock():
    """macOS has no such file, so ask the kernel, as Linux's own tools do. True only if it says the clock is set from the network.
    Its stated uncertainty grows by up to 43 s a day between time checks. Linux gives up at 16 s, about nine hours without a check, and so do we."""
    import ctypes
    class Timex(ctypes.Structure):
        _fields_ = [("modes", ctypes.c_uint)] + [(n, ctypes.c_long) for n in ("offset", "freq", "maxerror", "esterror")] + [("status", ctypes.c_int), ("rest", ctypes.c_long * 24)]
    try:
        t = Timex()                           # modes = 0: only read, change nothing
        state = ctypes.CDLL(None).ntp_adjtime(ctypes.byref(t))
        return state not in (-1, 5) and not t.status & 0x40 and 0 <= t.maxerror < 16000000    # 5 and 0x40 both mean "not set from the network"
    except (OSError, AttributeError):
        return False


def clock():
    return "synced" if os.path.exists(CLOCK) or (sys.platform == "darwin" and CLOCK == SYSTEMD and mac_clock()) else "unknown"


def rng_name():
    try:
        with open(RNG_NAME) as f:
            return f.read().strip() or None
    except OSError:
        return None


# ---------------------------------------------------------------- radio (optional)
def radio_fields(packet, my_num):
    """Keep three numbers from OUR OWN node's local statistics; None for every other packet."""
    if not my_num or packet.get("from") != my_num:
        return None
    s = packet.get("decoded", {}).get("telemetry", {}).get("localStats")
    if not isinstance(s, dict):
        return None
    out = {name: s[key] for key, name in RADIO_KEEP.items() if isinstance(s.get(key), (int, float))}
    if out.get("noise_dbm") in (None, 0, -120):   # 0 or Meshtastic's starting value of -120: nothing measured yet
        out.pop("noise_dbm", None)
    return out or None


def need(package):
    sys.exit("this radio needs the `%s` package: python3 -m venv ~/cn && ~/cn/bin/pip install %s, then use ~/cn/bin/python" % (package, package))


class Link:
    """Keeps a radio connected in the background, so a missing or unplugged radio never holds up the counting."""
    RETRY = 60
    via, first = "", ""

    def begin(self):
        self.latest, self.iface, self.setup, self.lock, self.closing = None, None, None, threading.Lock(), False
        self.thread = threading.Thread(target=self.keep, daemon=True); self.thread.start()

    def keep(self):
        while not self.closing:
            try:
                why = self.session()
            except (Exception, SystemExit) as e:  # the libraries exit the program on some errors; counting must go on
                why = str(e) or type(e).__name__
            self.iface = None
            if not self.closing:
                print("radio: %s. Still running; trying again in %d s" % (why, self.RETRY), flush=True)
                time.sleep(self.RETRY)

    def put(self, f):
        with self.lock:
            self.latest = dict(f, t=int(time.time()), via=self.via, **({"setup": self.setup} if self.setup else {}))

    def take(self):
        with self.lock:
            v, self.latest = self.latest, None
        return v or {}

    def close(self):
        self.closing = True


class Radio(Link):
    """Meshtastic. The radio hands out its own statistics every 15 minutes."""
    via = "meshtastic"

    def __init__(self, spec):
        self.kind, _, self.where = spec.partition(":")
        try:
            from pubsub import pub            # installed with meshtastic
            import meshtastic.serial_interface, meshtastic.tcp_interface
        except ImportError:
            need("meshtastic")
        self.serial, self.tcp, self.lost = meshtastic.serial_interface.SerialInterface, meshtastic.tcp_interface.TCPInterface, threading.Event()
        pub.subscribe(self.on_packet, "meshtastic.receive.telemetry")
        pub.subscribe(self.on_lost, "meshtastic.connection.lost")
        self.begin()

    def session(self):
        self.lost.clear()
        # noNodes: ask the radio not to send its list of other people's nodes
        i = self.serial(devPath=self.where or None, noNodes=True) if self.kind == "usb" else self.tcp(hostname=self.where, noNodes=True)
        if getattr(i, "myInfo", None) is None:   # the library returns quietly when it finds no radio
            raise OSError("no radio found")
        try:                                  # region and channel shape, such as US/LONG_FAST
            c = i.localNode.localConfig.lora; name = lambda f: c.DESCRIPTOR.fields_by_name[f].enum_type.values_by_number[getattr(c, f)].name
            self.setup = "%s/%s" % (name("region"), name("modem_preset") if c.use_preset else "%s/%s" % (c.bandwidth, c.spread_factor))
        except (AttributeError, KeyError):
            self.setup = None
        self.iface = i
        print("radio connected; its first noise reading can take 15 minutes", flush=True)
        self.lost.wait()
        i.close()
        return "connection lost"

    def on_lost(self, interface):
        if interface is self.iface:
            self.lost.set()

    def on_packet(self, packet, interface):
        f = radio_fields(packet, getattr(getattr(interface, "myInfo", None), "my_node_num", None))
        if f:
            self.put(f)

    def close(self):
        self.closing = True
        if self.iface:
            t = threading.Thread(target=self.iface.close, daemon=True); t.start(); t.join(3)


class MeshCoreRadio(Link):
    """MeshCore companion radio. We ask it for its statistics once a minute; it answers over the cable or network, not by radio."""
    via, EVERY = "meshcore", 60

    def __init__(self, spec):
        self.kind, _, self.where = spec.partition(":")
        try:
            import meshcore
        except ImportError:
            need("meshcore")
        self.lib = meshcore.MeshCore
        self.begin()

    def port(self):
        if self.where != "usb":
            return self.where
        from serial.tools import list_ports   # installed with meshcore
        found = [p.device for p in list_ports.comports() if p.vid]
        if len(found) != 1:
            raise OSError("no radio found on USB" if not found else "several USB devices; name one, such as meshcore:" + found[0])
        return found[0]

    def session(self):
        return asyncio.run(self.talk())

    async def talk(self):
        if self.kind == "meshcore":
            mc = await self.lib.create_serial(self.port())
        else:
            host, _, port = self.where.partition(":")
            mc = await self.lib.create_tcp(host, int(port or 5000))
        if mc is None:
            raise OSError("no answer; the radio needs MeshCore's companion firmware")
        try:
            i = mc.self_info or {}
            self.setup = "%s/%s/%s" % (i["radio_freq"], i["radio_bw"], i["radio_sf"]) if i.get("radio_freq") else None   # MHz/kHz/spreading factor
            self.iface, misses = mc, 0
            print("radio connected; it is asked for a noise reading once a minute", flush=True)
            while not self.closing:
                e = await mc.commands.get_stats_radio()
                n = (getattr(e, "payload", None) or {}).get("noise_floor") if e else None
                misses = 0 if n is not None else misses + 1
                if misses == 3:
                    return "it gives no noise reading; the firmware may be older than 1.11, or the connection was lost"
                if n and n != -120:           # 0: not measured yet. -120: MeshCore's lowest value, so the real one is unknown
                    self.put({"noise_dbm": n})
                end = time.monotonic() + self.EVERY
                while time.monotonic() < end and not self.closing:
                    await asyncio.sleep(min(.25, self.EVERY))
            return "closed"
        finally:
            await mc.disconnect()

    def close(self):
        self.closing = True
        self.thread.join(3)


def parse_iw_survey(text):
    """The in-use noise floor (dBm) and frequency (MHz) from `iw dev IFACE survey dump`, or None.
    Drivers that leave the noise out, or report 0 or -256 as a placeholder, give None."""
    entries, cur = [], None
    for line in text.splitlines():
        if line.startswith("Survey data from"):
            if cur is not None:
                entries.append(cur)
            cur = {"frequency": None, "noise": None, "in_use": False}
        elif cur is not None and ":" in line:
            key, _, value = line.partition(":")
            key = key.strip()
            if key == "frequency":
                m = re.search(r"\d+", value)
                if m:
                    cur["frequency"] = int(m.group(0))
                cur["in_use"] = "[in use]" in value
            elif key == "noise":
                m = re.search(r"-?\d+", value)
                if m:
                    cur["noise"] = int(m.group(0))
    if cur is not None:
        entries.append(cur)
    active = [e for e in entries if e["in_use"]]
    for e in active or entries:
        if e["frequency"] and e["noise"] is not None and -200 <= e["noise"] < 0:
            return e["noise"], e["frequency"]
    return None


def parse_proc_wireless(text, iface=None):
    """The noise column (dBm) from /proc/net/wireless, if the driver fills it in. Older kernels only."""
    for line in text.splitlines()[2:]:
        name, sep, rest = line.partition(":")
        name = name.strip()
        if not sep or (iface and name != iface):
            continue
        cols = rest.split()
        if len(cols) < 4:
            continue
        try:
            noise = int(float(cols[3]))
        except ValueError:
            continue
        if -200 <= noise < 0:
            return noise
    return None


WIFI_SYSTEM = "macos" if sys.platform == "darwin" else "linux" if sys.platform.startswith("linux") else ""
WIFI_WIDTHS = {1: 20, 2: 40, 3: 80, 4: 160, 5: 320}      # CoreWLAN CWChannelWidth


def wifi_frequency(channel, band):
    """Centre frequency in MHz from a CoreWLAN channel number and band (1=2.4 GHz, 2=5 GHz, 3=6 GHz)."""
    if not channel:
        return None
    if band == 1 or (band not in (2, 3) and channel <= 14):
        return 2407 + 5 * channel
    if band == 2:
        return 5000 + 5 * channel
    if band == 3:
        return 5950 + 5 * channel
    return None


def wifi_macos_script(iface):
    """The small CoreWLAN query run by osascript. It asks only for the current interface, never scans."""
    which = "c.interfaceWithName(%s)" % json.dumps(iface) if iface else "c.interface()"
    return ('ObjC.import("CoreWLAN");'
            'const c=$.CWWiFiClient.sharedWiFiClient;const i=%s;'
            'if(!i||!i.powerOn){JSON.stringify(null)}else{'
            'const ch=i.wlanChannel;'
            'JSON.stringify({noise_dbm:parseInt(i.noiseMeasurement,10),'
            'channel:ch?parseInt(ch.channelNumber,10):null,'
            'band:ch?parseInt(ch.channelBand,10):null,'
            'width:ch?parseInt(ch.channelWidth,10):null})}' % which)


def wifi_interfaces():
    """Wireless network interfaces the system knows about."""
    if WIFI_SYSTEM == "macos":
        js = 'ObjC.import("CoreWLAN");const a=$.CWWiFiClient.sharedWiFiClient.interfaces;JSON.stringify(a.js?Array.from(a.js,i=>i.interfaceName.js).filter(Boolean):[]);'
        try:
            out = subprocess.run(["osascript", "-l", "JavaScript", "-e", js], capture_output=True, text=True, timeout=5)
            if out.returncode == 0:
                return sorted(json.loads(out.stdout.strip() or "[]"))
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        return []
    return sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob("/sys/class/net/*/wireless"))


def wifi_macos_reading(iface):
    """One read-only CoreWLAN reading from a macOS Wi-Fi interface, through osascript. Returns a dict or None."""
    script = wifi_macos_script(iface)
    try:
        out = subprocess.run(["osascript", "-l", "JavaScript", "-e", script], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as e:
        raise OSError("could not run osascript: %s" % e)
    if out.returncode != 0:
        why = (out.stderr or out.stdout).strip().splitlines()
        raise OSError(why[0] if why else "CoreWLAN query failed")
    text = out.stdout.strip().splitlines()
    data = json.loads(text[-1]) if text else None
    if not isinstance(data, dict):
        return None
    noise = data.get("noise_dbm")
    if not isinstance(noise, int) or not -200 <= noise < 0:
        return None
    freq = wifi_frequency(data.get("channel"), data.get("band"))
    width = WIFI_WIDTHS.get(data.get("width"))
    setup = "%d/%d" % (freq, width) if freq and width else "%d" % freq if freq else None
    out = {"noise_dbm": noise}
    if setup:
        out["setup"] = setup
    return out


def wifi_reading(iface):
    """One read-only reading of a Wi-Fi interface. Returns {'noise_dbm': ..., 'setup': ...} or None.
    It never runs a scan, so it does not send probes or change the channel."""
    if WIFI_SYSTEM == "macos":
        return wifi_macos_reading(iface)

    def proc_reading():
        try:
            with open("/proc/net/wireless") as f:
                proc = f.read()
        except OSError:
            return None
        n = parse_proc_wireless(proc, iface)
        return {"noise_dbm": n} if n is not None else None
    try:
        out = subprocess.run(["iw", "dev", iface, "survey", "dump"], capture_output=True, text=True, timeout=5)
    except FileNotFoundError:
        return proc_reading()
    except (OSError, subprocess.SubprocessError) as e:
        raise OSError("could not run iw: %s" % e)
    if out.returncode != 0:
        got = proc_reading()
        if got:
            return got
        why = (out.stderr or out.stdout).strip().splitlines()
        raise OSError(why[0] if why else "iw survey dump failed")
    got = parse_iw_survey(out.stdout)
    if not got:
        return None
    noise, freq = got
    setup = "%d" % freq
    try:
        info = subprocess.run(["iw", "dev", iface, "info"], capture_output=True, text=True, timeout=5)
        m = re.search(r"width:\s*(\d+)\s*MHz", info.stdout) if info.returncode == 0 else None
        if m:
            setup = "%d/%s" % (freq, m.group(1))
    except (OSError, subprocess.SubprocessError):
        pass
    return {"noise_dbm": noise, "setup": setup}


class WifiRadio(Link):
    """Wi-Fi card. It asks the driver for its current noise floor once a minute, with no scan and no transmission."""
    via, EVERY, RETRY = "wifi", 60, 60

    def __init__(self, spec):
        self.kind, _, self.where = spec.partition(":")
        self.begin()

    def session(self):
        iface = self.where or next(iter(wifi_interfaces()), None)
        if not iface:
            raise OSError("no Wi-Fi interface found (Wi-Fi noise reading needs Linux or macOS)")
        self.iface = iface
        print("Wi-Fi connected on %s; it is asked for a noise reading once a minute" % iface, flush=True)
        while not self.closing:
            try:
                got = wifi_reading(iface)
            except OSError as e:
                return str(e)
            if not got:
                return "no noise reading from %s; this Wi-Fi driver may not measure it" % iface
            if got.get("setup"):
                self.setup = got["setup"]
            self.put({"noise_dbm": got["noise_dbm"]})
            end = time.monotonic() + self.EVERY
            while time.monotonic() < end and not self.closing:
                time.sleep(min(.25, self.EVERY))
        return "closed"

    def close(self):
        self.closing = True
        self.thread.join(3)


def open_radio(spec):
    kind, _, where = spec.partition(":")
    if kind == "usb" or (kind == "tcp" and where):
        return Radio(spec)
    if kind in ("meshcore", "meshcore-tcp") and where:
        return MeshCoreRadio(spec)
    if kind == "wifi":
        return WifiRadio(spec)
    if kind in ("bluetooth", "bt", "ble"):
        sys.exit("--radio bluetooth is not supported: standard Bluetooth gives signal strength (RSSI), not a noise floor in dBm. Use --radio wifi or a Meshtastic or MeshCore radio")
    sys.exit("--radio takes usb, usb:PORT, tcp:HOST, meshcore:usb, meshcore:PORT, meshcore-tcp:HOST, wifi or wifi:IFACE")


# ---------------------------------------------------------------- Flipper Zero (optional)
class Flipper:
    """Asks the Common Noise app on a Flipper Zero for 25 fresh random bytes and a noise reading, over USB."""
    ANSWER = re.compile(rb"CN1 ([a-z]) ([0-9a-f]{50}) (-?\d{1,4}) (\d{1,10})\n")
    PORTS = ("/dev/cu.usbmodemflip_*3", "/dev/serial/by-id/usb-Flipper_Devices_Inc._Flipper_*-if02")   # the second port, which only exists while the app is open; the first is the Flipper's command line
    WAIT, RETRY = .4, 5

    def __init__(self, port=""):
        self.port, self.fd, self.tried, self.turn, self.heard, self.latest, self.said, self.timed = port, None, -1e9, 0, [], None, False, -1e9

    def ask(self, fd):
        """One question, one answer. The letter changes every time, so a late answer to an older question is dropped."""
        self.turn = (self.turn + 1) % 26
        letter = bytes([97 + self.turn])
        now = time.monotonic()
        if now - self.timed >= 60:               # tell it the time, for when it counts alone; older apps ignore this
            os.write(fd, b"@%d\n" % (time.time() * 1000)); self.timed = now
        os.write(fd, b"?" + letter)
        end, buf = time.monotonic() + self.WAIT, b""
        while time.monotonic() < end and len(buf) < 4096:
            if select.select([fd], [], [], max(0, end - time.monotonic()))[0]:
                buf += os.read(fd, 4096)
                for m in self.ANSWER.finditer(buf):
                    if m.group(1) == letter:
                        return m
        return None

    def connect(self):
        if time.monotonic() - self.tried < self.RETRY:
            return
        self.tried = time.monotonic()
        import termios, tty
        for p in [self.port] if self.port else sorted(q for g in self.PORTS for q in glob.glob(g)):
            fd = None
            try:
                fd = os.open(p, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                tty.setraw(fd); termios.tcflush(fd, termios.TCIOFLUSH)
                if self.ask(fd):
                    self.fd, self.said = fd, False
                    print("Flipper connected", flush=True)
                    return
            except PermissionError:
                if not self.said:
                    print("not allowed to open the Flipper's port; on Linux, add yourself to the dialout group", flush=True); self.said = True
            except (OSError, termios.error):
                pass
            if fd is not None:
                os.close(fd)
        if not self.said:
            print("no answer from a Flipper. Open the Common Noise app on it, and close qFlipper if it holds the port; trying again every %d s" % self.RETRY, flush=True)
            self.said = True

    def read(self):
        if self.fd is None:
            self.connect()
        if self.fd is None:
            return None
        try:
            m = self.ask(self.fd)
        except OSError:
            m = None
            self.close(); print("Flipper disconnected; trying again every %d s" % self.RETRY, flush=True)
        if not m:
            return None
        if int(m.group(3)):
            self.heard.append((int(m.group(4)), int(m.group(3)) / 10)); self.latest = self.heard[-1]; del self.heard[:-120]
        return bytes.fromhex(m.group(2).decode())

    def take(self):
        """The minute's middle noise reading, on the frequency it is set to now."""
        v, self.heard, self.latest = self.heard, [], None
        v = [(f, n) for f, n in v if f == v[-1][0]]
        if not v:
            return {}
        return dict(noise_dbm=sorted(n for _, n in v)[len(v) // 2], t=int(time.time()), via="flipper", setup="%.3f/270" % (v[0][0] / 1e6))   # MHz/kHz

    def close(self):
        if self.fd is not None:
            import termios
            for step in (lambda: termios.tcflush(self.fd, termios.TCIOFLUSH), lambda: os.close(self.fd)):   # drop unsent bytes, or closing can wait for them
                try:
                    step()
                except (OSError, termios.error):
                    pass
        self.fd, self.timed = None, -1e9         # after a break, the time goes first


# ---------------------------------------------------------------- records
def files():
    d = os.path.join(ROOT, "data")
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".jsonl")] if os.path.isdir(d) else []


def lines():
    for p in files():
        with open(p, "rb") as f:
            for i, raw in enumerate(f, 1):
                yield os.path.basename(p), i, raw.rstrip(b"\n")


def head():
    h, seq = GENESIS, 0
    for _, _, raw in lines():
        h, seq = hashlib.sha256(raw).hexdigest(), seq + 1
    return h, seq


def recover():
    """A power cut can leave half a line at the end. It was never a finished record: move it aside so the chain goes on."""
    for p in files()[-1:]:
        with open(p, "rb") as f:
            b = f.read()
        cut = b.rfind(b"\n") + 1
        if cut < len(b):
            with open(os.path.join(ROOT, "torn-%d.bin" % time.time()), "wb") as f:
                f.write(b[cut:])
            os.truncate(p, cut)
            print("the last line was cut short, probably by a power cut; moved it to a torn-*.bin file", flush=True)


def write(rec):
    d = os.path.join(ROOT, "data")
    os.makedirs(d, exist_ok=True)
    line = json.dumps(rec, sort_keys=True, separators=(",", ":")).encode()
    # A Pi has no clock of its own and can wake up in the past. Never go back to an older file, or the chain would be out of order.
    name = max([time.strftime("%Y-%m-%d", time.gmtime(rec["minute"])) + ".jsonl"] + [os.path.basename(p) for p in files()[-1:]])
    with open(os.path.join(d, name), "ab") as f:
        f.write(line + b"\n"); f.flush(); os.fsync(f.fileno())
    return hashlib.sha256(line).hexdigest()


def run(a):
    cfg = config() or sys.exit("run `init` first")
    flipper = Flipper(a.flipper) if a.flipper is not None else None
    if flipper and (a.practice or a.radio_only):
        sys.exit("--flipper is a generator of its own; leave out --practice and --radio-only")
    if a.radio_only:
        if not a.radio or a.practice or a.raw:
            sys.exit("--radio-only goes with --radio, and not with --practice or --raw")
        read, source = (lambda: None), "radio-only"
    elif flipper:
        read, source = flipper.read, "flipper:stm32wb55"
    elif a.practice:
        read, source = (lambda: os.urandom(BYTES)), "practice"
    else:
        try:
            dev = open(HWRNG, "rb", buffering=0)
        except OSError as e:
            sys.exit("cannot read %s (%s). Run `check` for what to do, or use --radio-only or --practice." % (HWRNG, e.strerror))

        def read():
            try:
                end = time.monotonic() + .2   # slow generators make bits on request and have no queue worth emptying
                for _ in range(STALE // 64):
                    dev.read(64)
                    if time.monotonic() > end:
                        break
                return dev.read(BYTES)
            except OSError:
                return None                   # a gap, not a crash
        source = "hwrng:" + (rng_name() or "unknown")
        if (rng_name() or "").startswith(NOT_DIRECT):
            sys.exit(NOT_OURS % rng_name())
    import fcntl
    lock = open(os.path.join(ROOT, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("already running")
    radio = open_radio(a.radio) if a.radio else flipper
    recover()
    with open(os.path.abspath(__file__), "rb") as f:
        app = hashlib.sha256(f.read()).hexdigest()[:12]   # which version of this program wrote the line
    prev, seq = head()
    stopping = threading.Event()              # only a flag: stopping in the middle of a write would break the chain
    def stop(*_):
        stopping.set()
    for sig in (signal.SIGINT, signal.SIGTERM):   # shells start background jobs with SIGINT ignored, so set both by hand
        signal.signal(sig, stop)
    print("logging as %s from %s; Ctrl-C stops cleanly" % (cfg["node"], source), flush=True)
    minute, hw, raw, done, began = None, None, None, 0, "unknown"

    def flush():
        nonlocal prev, seq, done
        rec = dict(v=VERSION, node=cfg["node"], seq=seq + 1, prev=prev, minute=minute, source=source, app=app, clock="synced" if began == clock() == "synced" else "unknown",
                   ones=hw, control=[control(cfg["node"], minute + i) for i in range(60)], radio=radio.take() if radio else None)
        if a.raw:
            rec["raw"] = [None if b is None else base64.b64encode(b).decode() for b in raw]
        prev, seq, done = write(rec), seq + 1, done + 1

    while True:
        now = time.time()
        time.sleep(max(0.0, int(now) + 1 - now))           # wake just after each UTC second begins
        if stopping.is_set():
            break
        s = int(time.time()); m = s - s % 60
        if m != minute:
            if minute is not None:
                flush()
                if a.minutes and done >= a.minutes:
                    return 0
            minute, hw, raw, began = m, [None] * 60, [None] * 60, clock()
        if hw[s - m] is not None:                          # the clock was nudged back; keep the first count
            continue
        b = read()
        if b and len(b) == BYTES:                          # a short or empty read stays a gap; nothing is made up
            hw[s - m], raw[s - m] = ones(b), b
    if minute is not None and (any(x is not None for x in hw) or (a.radio_only and radio.latest)):
        flush()
    print("\nstopped; %d minutes written" % done, flush=True)
    for x in {radio, flipper} - {None}:
        x.close()
    return 0


def verify():
    prev, seq, problems = GENESIS, 0, []
    st = dict(minutes=0, practice_minutes=0, radio_only_minutes=0, seconds=0, missing_seconds=0, radio_readings=0, clock_synced_minutes=0, first=None, last=None)
    seen = set()
    for f, i, raw in lines():
        seq += 1; at = "%s:%d " % (f, i)
        try:
            r = json.loads(raw)
            if r["prev"] != prev: problems.append(at + "chain break")
            if r["seq"] != seq: problems.append(at + "sequence %s, expected %d" % (r["seq"], seq))
            if r["minute"] in seen and seen: st["repeated_minutes"] = st.get("repeated_minutes", 0) + 1   # a restart inside one minute
            seen.add(r["minute"])
            if len(r["ones"]) != 60 or any(x is not None and not 0 <= x <= 200 for x in r["ones"]): problems.append(at + "bad counts")
            if r["control"] != [control(r["node"], r["minute"] + k) for k in range(60)]: problems.append(at + "control does not match its formula")
            if r.get("raw") and [None if b is None else ones(base64.b64decode(b)) for b in r["raw"]] != r["ones"]: problems.append(at + "raw bits do not match counts")
            got, alone = sum(x is not None for x in r["ones"]), r["source"] == "radio-only"
            if alone and got: problems.append(at + "counts in a radio-only line")
            st["minutes"] += 1; st["practice_minutes"] += r["source"] == "practice"; st["radio_only_minutes"] += alone
            st["seconds"] += got; st["missing_seconds"] += 0 if alone else 60 - got
            st["clock_synced_minutes"] += r.get("clock") == "synced"
            st["radio_readings"] += bool(r.get("radio")); st["first"] = st["first"] or r["minute"]; st["last"] = r["minute"]
        except (ValueError, KeyError, TypeError) as e:
            problems.append(at + "unreadable (%s)" % type(e).__name__)
        prev = hashlib.sha256(raw).hexdigest()
    return problems, dict(st, head=prev)


def health():
    """Uptime and faults that no working generator shows. Scores are left out so nobody goes looking for patterns by eye."""
    problems, st = verify()
    c, stuck, last, faults, radio, seen, alone, quiet = [], 0, None, [], "off", None, False, 0
    for _, _, raw in lines():
        try:
            rec = json.loads(raw); vals = [x for x in rec["ones"] if x is not None]
        except (ValueError, KeyError, TypeError):
            continue
        r = rec.get("radio"); alone = rec.get("source") == "radio-only"
        if r and (r.get("noise_dbm") or not alone):
            seen, quiet = rec["minute"], 0
        else:
            quiet += 1
        radio = "off" if r is None else "no reading yet (Meshtastic sends one every 15 minutes, MeshCore and Wi-Fi one a minute)" if seen is None else "last reading %d minutes before the last record" % ((rec["minute"] - seen) // 60)
        for x in vals:
            stuck = stuck + 1 if x == last else 1
            last = x
            if stuck == 12: faults.append("same count 12 seconds in a row")
        c += vals
    if alone and quiet > 20:
        faults.append("no noise reading from the radio for %d minutes" % quiet)
    if st["minutes"] > 1 and not alone and not vals:
        faults.append("the generator gave nothing in the last minute")
    if len(c) >= 600:
        mean = sum(c) / len(c); var = sum((x - mean) ** 2 for x in c) / len(c)
        if abs(mean - 100) > 1: faults.append("counts are strongly biased")
        if not 35 < var < 70: faults.append("spread is far from a fair coin's")
    return dict(st, chain="intact" if not problems else "%d problems" % len(problems), radio=radio, faults=sorted(set(faults)),
                verdict="attention" if problems or faults else "ok" if (seen is not None if alone else len(c) >= 600) else "too early (waiting for a noise reading)" if alone else "too early (needs 10 minutes)")


def noise():
    """The radio's own readings, last 24 hours. Unlike the counts, these are fine to look at: they are not part of any blind test."""
    got = []
    for _, _, raw in lines():
        try:
            r = json.loads(raw).get("radio") or {}
        except (ValueError, AttributeError):
            continue
        if r.get("noise_dbm"):
            got.append((r["t"], r["noise_dbm"], r.get("setup")))
    got = [g for g in got if g[0] > got[-1][0] - 86400 and g[2] == got[-1][2]]   # one day, one channel setting
    v = sorted(g[1] for g in got)
    return dict(readings=len(v), latest_dbm=got[-1][1] if got else None, quietest_dbm=v[0] if v else None, typical_dbm=v[len(v) // 2] if v else None,
                noisiest_dbm=v[-1] if v else None, setup=got[-1][2] if got else None, note="closer to zero is noisier" if v else "no noise reading yet")


NOT_OURS = "/dev/hwrng here is '%s': a virtual machine's or security chip's mixed numbers, not a generator we can read directly. Use another machine, or `--radio-only`"


def check():
    out = dict(python="%d.%d" % sys.version_info[:2], hwrng=os.path.exists(HWRNG) and rng_name() != "none",   # Linux can show the file with no generator behind it
               hwrng_driver=rng_name(), hwrng_readable=False, clock=clock(), node=(config() or {}).get("node"))
    denied = False
    if out["hwrng"]:
        try:
            with open(HWRNG, "rb", buffering=0) as f:
                out["hwrng_readable"] = len(f.read(BYTES)) == BYTES
        except OSError as e:
            denied = isinstance(e, PermissionError)
    from importlib.util import find_spec
    for m in ("meshtastic", "meshcore"):
        out[m + "_package"] = find_spec(m) is not None
    out["wifi_interfaces"] = wifi_interfaces()
    out["wifi_reader"] = "CoreWLAN" if WIFI_SYSTEM == "macos" else "iw" if shutil.which("iw") else "proc" if WIFI_SYSTEM == "linux" else None
    borrowed = (out["hwrng_driver"] or "").startswith(NOT_DIRECT)
    out["next"] = (NOT_OURS % out["hwrng_driver"] if borrowed else "no hardware generator here: use a Raspberry Pi 4 or 5, or another machine that has /dev/hwrng. With a Meshtastic or MeshCore radio, or a Wi-Fi card on Linux or macOS, you can still log noise: `init`, then `run --radio usb --radio-only` or `run --radio wifi --radio-only`. `run --practice` lets you try the program" if not out["hwrng"]
                   else "give your user read access until the next reboot:  sudo chgrp \"$(id -gn)\" /dev/hwrng && sudo chmod g+r /dev/hwrng" if denied
                   else "the generator is there but gives no data; its driver may not be working on this computer" if not out["hwrng_readable"]
                   else "init" if not out["node"] else "run")
    return out


def export(dest):
    problems, st = verify()
    if problems:
        sys.exit("not exported: %d problems, run `verify`" % len(problems))
    if not files():
        sys.exit("nothing recorded yet")
    os.makedirs(dest, exist_ok=True)
    names = [shutil.copy2(p, dest) for p in files()] + [shutil.copy2(os.path.join(ROOT, "node.json"), dest)]
    with open(os.path.join(dest, "SHA256SUMS"), "w") as o:
        for n in names:
            with open(n, "rb") as f:
                o.write("%s  %s\n" % (hashlib.sha256(f.read()).hexdigest(), os.path.basename(n)))
    print("exported %d files to %s%s. Nothing was sent anywhere." % (len(names), dest, " (includes practice data, which does not count)" if st["practice_minutes"] else ""))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for c in ("check", "verify", "health", "noise"):
        s.add_parser(c).add_argument("--json", action="store_true")
    s.add_parser("init").add_argument("--area", default="", help="optional and coarse, such as a country or city; it is exported with your data")
    r = s.add_parser("run")
    r.add_argument("--radio"); r.add_argument("--flipper", nargs="?", const="", metavar="PORT"); r.add_argument("--radio-only", action="store_true"); r.add_argument("--raw", action="store_true"); r.add_argument("--practice", action="store_true"); r.add_argument("--minutes", type=int, default=0)
    s.add_parser("export").add_argument("dir")
    a = p.parse_args(argv)
    if a.cmd == "run":
        return run(a)
    if a.cmd == "export":
        return export(a.dir)
    if a.cmd == "init":
        if config():
            sys.exit("already set up as %s" % config()["node"])
        os.makedirs(ROOT, mode=0o700, exist_ok=True)
        p = os.path.join(ROOT, "node.json")
        with open(p + ".new", "w") as f:
            json.dump(dict(v=VERSION, node="cn-" + secrets.token_hex(4), area=a.area.strip()[:60], created=int(time.time())), f, indent=1); f.flush(); os.fsync(f.fileno())
        os.replace(p + ".new", p)
        print("node id %s (random, not linked to you or your radio)" % config()["node"])
        return 0
    if a.cmd == "verify":
        problems, st = verify(); out = dict(st, problems=problems[:20], problem_count=len(problems)); rc = 1 if problems else 0
    else:
        out = dict(check=check, health=health, noise=noise)[a.cmd](); rc = 0
    if a.json:
        print(json.dumps(out))
    else:
        for k, v in out.items():
            print("%-18s %s" % (k, v))
    return rc


if __name__ == "__main__":
    sys.exit(main())
