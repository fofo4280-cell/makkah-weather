#!/usr/bin/env python3
"""Probe of the public observed-rain sources with hours, for the 3-hourly verification log (verif.py). Prints
listings and the size of one file of each; writes out/probe.txt. By hand (verif-study.yml)."""
import os
import re
import sys
import urllib.request

UA = "climate-report-test/1.0"
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "probe.txt"), "w")


def p(*a):
    print(*a, flush=True)
    print(*a, file=LOG, flush=True)


def get(u, n=None):
    req = urllib.request.Request(u, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(n) if n else r.read()


def ls(u):
    try:
        t = get(u).decode("latin-1")
        names = re.findall(r'href="([^"?][^"]*)"', t)
        names = [x for x in names if not x.startswith(("/", "http", "#"))]
        p("LIST", u, len(names), names[:8], "...", names[-8:])
        return names
    except Exception as e:  # noqa: BLE001
        p("LIST", u, "failed", repr(e)[:150])
        return []


root = "https://persiann.eng.uci.edu/CHRSdata/PDIRNow/"
for d in ls(root):
    if d.endswith("/"):
        sub = ls(root + d)
        files = [x for x in sub if not x.endswith("/")]
        dirs = [x for x in sub if x.endswith("/")]
        if dirs:
            sub2 = ls(root + d + dirs[-1])
            files = [x for x in sub2 if not x.endswith("/")]
            base = root + d + dirs[-1]
        else:
            base = root + d
        if files:
            try:
                b = get(base + files[-1])
                p("FILE", base + files[-1], len(b))
            except Exception as e:  # noqa: BLE001
                p("FILE", base + files[-1], "failed", repr(e)[:120])
for u in ["https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/", "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/GLOBE/",
          "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/GLOBE/data/",
          "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH2/",
          "https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/early/",
          "https://gpm1.gesdisc.eosdis.nasa.gov/data/GPM_L3/GPM_3IMERGHHE.07/"]:
    names = ls(u)
    dirs = [x for x in names if x.endswith("/")]
    for k in range(2):
        if not dirs:
            break
        u = u + dirs[-1]
        names = ls(u)
        dirs = [x for x in names if x.endswith("/")]
    files = [x for x in names if not x.endswith("/")]
    if files:
        try:
            b = get(u + files[-1], 2_000_000)
            p("FILE", u + files[-1], len(b), b[:8])
        except Exception as e:  # noqa: BLE001
            p("FILE", u + files[-1], "failed", repr(e)[:120])
