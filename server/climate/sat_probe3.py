#!/usr/bin/env python3
"""Probe 2 of the live cloud layer (study only): the pictures exactly as the model page asks them (Web Mercator box,
explicit times 15 minutes apart), and the service's answer headers (cross-origin use)."""
import math
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

OUT = sys.argv[1]
W = "https://view.eumetsat.int/geoserver/wms"


def merc(lat, lon):
    return 6378137 * math.radians(lon), 6378137 * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


x0, y0 = merc(-40, -20)
x1, y1 = merc(60, 110)
w = 1300
h = round(w * (y1 - y0) / (x1 - x0))
now = datetime.now(timezone.utc) - timedelta(minutes=40)
top = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
for k in range(1):
    t = top - timedelta(minutes=15 * k)
    for lay in ("msg_iodc:ir108", "msg_iodc:rgb_convection"):
        u = (f"{W}?service=WMS&request=GetMap&version=1.3.0&layers={lay}&styles=&crs=EPSG:3857&bbox={x0},{y0},{x1},{y1}"
             f"&width={w}&height={h}&format=image/png&transparent=true&time={t:%Y-%m-%dT%H:%M:%SZ}")
        req = urllib.request.Request(u, headers={"User-Agent": "climate-report-test/1.0", "Origin": "https://fofo4280-cell.github.io"})
        with urllib.request.urlopen(req, timeout=120) as r:
            b = r.read()
            print(lay, t, len(b), r.headers.get("Content-Type"), r.headers.get("Access-Control-Allow-Origin"), flush=True)
        open(os.path.join(OUT, f"{lay.split(':')[1]}_wide.png"), "wb").write(b)
