#!/usr/bin/env python3
"""Probe of the EUMETSAT view service layers for a live cloud layer on the model page (study only): the layer
names, titles and newest times of the geostationary imagery over the Kingdom; one picture of each candidate."""
import os
import re
import sys
import urllib.request

OUT = sys.argv[1]
LOG = open(os.path.join(OUT, "sat.txt"), "w")
W = "https://view.eumetsat.int/geoserver/wms"


def p(*a):
    print(*a, flush=True)
    print(*a, file=LOG, flush=True)


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "climate-report-test/1.0"}), timeout=180) as r:
        return r.read()


cap = get(W + "?service=WMS&request=GetCapabilities&version=1.3.0").decode("utf-8", "replace")
open(os.path.join(OUT, "cap.xml"), "w").write(cap)
layers = re.findall(r"<Layer[^>]*>\s*<Name>([^<]+)</Name>\s*<Title>([^<]*)</Title>(.*?)</Layer>", cap, re.S)
p("layers", len(layers))
cand = []
for n, t, body in layers:
    if re.search(r"iodc|mtg_fd|msg_fes|rgb|ir|wv|convect|cloud|fci|seviri", n, re.I):
        tm = re.search(r'<Dimension name="time"[^>]*>([^<]*)</Dimension>', body)
        last = tm.group(1).split(",")[-1][-60:] if tm else ""
        p("L", n, "|", t, "|", last)
        cand.append(n)
for n in cand:
    if re.search(r"iodc.*(ir108|convection|rgb_eview|natural)|mtg_fd.*(ir105|convection|rgb_)", n, re.I):
        u = (f"{W}?service=WMS&request=GetMap&version=1.3.0&layers={n}&styles=&crs=EPSG:4326&bbox=12,32,34,60"
             "&width=700&height=550&format=image/png&transparent=true")
        try:
            b = get(u)
            open(os.path.join(OUT, re.sub(r"[^a-z0-9]+", "_", n.lower()) + ".png"), "wb").write(b)
            p("MAP", n, len(b))
        except Exception as e:  # noqa: BLE001
            p("MAP", n, "failed", repr(e)[:100])
