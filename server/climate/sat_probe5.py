#!/usr/bin/env python3
"""Probe 4 of the live cloud layer (study only, Fahad 29 Nov 2026: a daytime picture with sunlit cloud texture and
cold tops): every msg_iodc layer of the EUMETView WMS, and the RGB candidates over the northern Red Sea."""
import math
import os
import re
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

OUT = sys.argv[1]
W = "https://view.eumetsat.int/geoserver/wms"
H = {"User-Agent": "climate-report-test/1.0"}


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=180) as r:
        return r.read(), r.headers.get("Content-Type")


cap, _ = get(f"{W}?service=WMS&request=GetCapabilities&version=1.3.0")
open(os.path.join(OUT, "cap.xml"), "wb").write(cap)
txt = cap.decode("utf8", "replace")
names = sorted(set(re.findall(r"<Name>(msg_iodc:[^<]+)</Name>", txt)))
print("\n".join(names), flush=True)
for n in names:
    m = re.search(r"<Name>" + re.escape(n) + r"</Name>.*?<Title>([^<]*)</Title>.*?(<Dimension[^>]*>[^<]*</Dimension>)?", txt, re.S)
    print(n, "|", m.group(1) if m else "", flush=True)


def merc(lat, lon):
    return 6378137 * math.radians(lon), 6378137 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


x0, y0 = merc(21, 33)
x1, y1 = merc(30, 41)
w = 700
h = round(w * (y1 - y0) / (x1 - x0))
now = datetime.now(timezone.utc) - timedelta(minutes=40)
t = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
if len(sys.argv) > 2:
    t = datetime.strptime(sys.argv[2], "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
elif not 5 <= t.hour <= 13:          # a sunlit hour over Arabia
    t = t.replace(hour=8, minute=0)
for lay in names:
    if not re.search(r"vis006|ir108", lay, re.I):
        continue
    u = (f"{W}?service=WMS&request=GetMap&version=1.3.0&layers={lay}&styles=&crs=EPSG:3857&bbox={x0},{y0},{x1},{y1}"
         f"&width={w}&height={h}&format=image/png&transparent=true&time={t:%Y-%m-%dT%H:%M:%SZ}")
    try:
        b, ct = get(u)
        print(lay, t, len(b), ct, flush=True)
        open(os.path.join(OUT, lay.split(":")[1] + ".png"), "wb").write(b)
    except Exception as e:  # noqa: BLE001
        print(lay, "failed", repr(e)[:120], flush=True)
