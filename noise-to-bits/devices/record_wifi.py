#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Record a Wi-Fi card's noise reading for the guessing test. macOS only. It listens, and never scans or sends.   python3 record_wifi.py OUT.json [SECONDS]"""
import json, os, subprocess, sys
JS = """ObjC.import("CoreWLAN");ObjC.import("Foundation");
const i=$.CWWiFiClient.sharedWiFiClient.interface,out=[],end=Date.now()+%d*1000;let next=Date.now();
while(Date.now()<end){out.push([Date.now(),parseInt(i.noiseMeasurement,10)]);next+=500;$.NSThread.sleepForTimeInterval(Math.max(0,(next-Date.now())/1000))}
JSON.stringify(out)"""


def main():
    seconds = int(sys.argv[2]) if len(sys.argv) > 2 else 1800
    r = subprocess.run(["osascript", "-l", "JavaScript", "-e", JS % seconds], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr.strip() or "no Wi-Fi reading")
    got = json.loads(r.stdout)
    if not got or any(not -200 <= n < 0 for _, n in got): sys.exit("this card gives no noise reading")
    with os.fdopen(os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(dict(device="wifi", sites=1, readings=got), f)
    print("recorded %d readings" % len(got))


if __name__ == "__main__":
    main()
