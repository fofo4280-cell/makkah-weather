#!/usr/bin/env python3
"""Probe 2: the CMORPH real-time 8 km half-hour files and the PERSIANN-PDIR-Now 3-hourly layout (study only)."""
import bz2
import gzip
import os
import re
import sys
import urllib.request

import numpy as np

OUT = sys.argv[1]
LOG = open(os.path.join(OUT, "probe2.txt"), "w")


def p(*a):
    print(*a, flush=True)
    print(*a, file=LOG, flush=True)


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "climate-report-test/1.0"}), timeout=180) as r:
        return r.read()


def ls(u):
    t = get(u).decode("latin-1")
    n = [x for x in re.findall(r'href="([^"?][^"]*)"', t) if not x.startswith(("/", "http", "#"))]
    p("LIST", u, len(n), n[:4], n[-6:])
    return n


p(get("https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/GLOBE/data/CTL/CMORPH_V0.x_RT_8km-30min.ctl").decode()[:1500])
u = "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/GLOBE/data/2026/"
n = ls(u)
u += [x for x in n if x.endswith("/")][-1]
n = ls(u)
d = [x for x in n if x.endswith("/")]
if d:
    u += d[-1]
    n = ls(u)
f = [x for x in n if not x.endswith("/")]
for name in f[-3:-2] + f[:1]:
    b = get(u + name)
    p("FILE", u + name, len(b))
    for dec in (lambda x: x, gzip.decompress, bz2.decompress):
        try:
            r = dec(b)
            p(" decoded", len(r))
            for dt in ("<f4", ">f4"):
                a = np.frombuffer(r, dtype=dt)
                p("  ", dt, a.size, np.nanmin(a[a > -1e30]) if a.size else None, np.nanmax(a[(a > -1e30) & (a < 1e30)]))
            break
        except Exception as e:  # noqa: BLE001
            p(" dec fail", repr(e)[:80])
p(get("https://persiann.eng.uci.edu/CHRSdata/PDIRNow/PDIRNow_readme.txt").decode("latin-1")[:2500])
b = gzip.decompress(get("https://persiann.eng.uci.edu/CHRSdata/PDIRNow/PDIRNow3hourly/pdirnow3h26112815.bin.gz"))
p("PDIR3h", len(b), len(b) / (3000 * 9000))
for dt in (">i2", "<i2", ">f4", "<f4"):
    if len(b) == 3000 * 9000 * np.dtype(dt).itemsize:
        a = np.frombuffer(b, dtype=dt).reshape(3000, 9000).astype(float)
        p(dt, a.min(), a.max(), (a > 0).mean())
