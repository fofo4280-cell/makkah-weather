#!/usr/bin/env python3
"""Observed rain of past days over the Kingdom from satellite estimates, for the reading test (hindcast.py).

Source: PERSIANN-PDIR-Now daily (UC Irvine CHRS, 0.04 deg, public, about an hour behind), UTC days. Each day gives
the share of every region with 1 mm or more and 5 mm or more, its maximum, and the wettest spots named by the
nearest town. Other public sources are probed and listed in the log.

    obs_rain.py FIRST_DAY LAST_DAY OUT_JSON
"""
import gzip
import json
import os
import re
import sys
import urllib.request
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

UA = "climate-report-test/1.0"
PDIR = "https://persiann.eng.uci.edu/CHRSdata/PDIRNow/PDIRNowdaily/"
PROBE = ["https://persiann.eng.uci.edu/CHRSdata/PDIRNow/", PDIR,
         "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH2/", "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH_RT/",
         "https://ftp.cpc.ncep.noaa.gov/precip/CPC_UNI_PRCP/GAUGE_GLB/RT/2026/"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def probe():
    for u in PROBE:
        try:
            t = get(u).decode("latin-1")
            names = re.findall(r'href="([^"?/][^"]*)"', t)
            print("PROBE", u, len(names), names[:6], names[-6:], flush=True)
        except Exception as e:  # noqa: BLE001
            print("PROBE", u, "failed", repr(e)[:120], flush=True)


def pdir_day(d):
    """(rain mm on 0.04 deg from 60N, lon 0..360) or None"""
    names = [f"pdirnow1d{d:%y%m%d}.bin.gz", f"pdirnow1d{d:%Y%m%d}.bin.gz"]
    for n in names:
        try:
            raw = gzip.decompress(get(PDIR + n))
        except Exception as e:  # noqa: BLE001
            print("pdir", n, repr(e)[:100], flush=True)
            continue
        for dt in (">i2", "<i2", ">f4", "<f4"):
            if len(raw) != 3000 * 9000 * np.dtype(dt).itemsize:
                continue
            a = np.frombuffer(raw, dtype=dt).reshape(3000, 9000).astype(np.float32)
            if dt.endswith("i2"):
                a = np.where(a < 0, np.nan, a / 100.0)
            else:
                a = np.where(a < 0, np.nan, a)
            sub = a[:, :]
            ok = np.isfinite(sub)
            mx = float(np.nanmax(sub)) if ok.any() else 0
            print("pdir", n, dt, "max", mx, "wet share", float(np.nanmean(sub > 1)), flush=True)
            if 1 < mx < 2000:
                return a
        print("pdir", n, "size", len(raw), "not understood", flush=True)
    return None


def summarise(a, regs):
    import sa_geo as G
    lat = 60 - 0.04 * (np.arange(3000) + 0.5)
    lon = 0.04 * (np.arange(9000) + 0.5)
    j = (lat >= 15.5) & (lat <= 33)
    i = (lon >= 34) & (lon <= 56)
    sub = a[np.ix_(j, i)]
    LA, LO = np.meshgrid(lat[j], lon[i], indexing="ij")
    idx = G.region_of_points(regs, LA.ravel(), LO.ravel()).reshape(LA.shape)
    out = {"regions": {}}
    inside = idx >= 0
    v = np.nan_to_num(sub)
    out["ksa1"] = round(float((v[inside] >= 1).mean()), 4)
    out["ksa5"] = round(float((v[inside] >= 5).mean()), 4)
    for k, r in enumerate(regs):
        m = idx == k
        if not m.any():
            continue
        x = v[m]
        row = {"wet1": round(float((x >= 1).mean()), 4), "wet5": round(float((x >= 5).mean()), 4),
               "max": round(float(x.max()), 1), "spots": []}
        if x.max() >= 2:
            # the wettest spots, at least 25 km apart
            order = np.argsort(-np.where(m, v, -1).ravel())
            taken = []
            for q in order[:4000]:
                y = v.ravel()[q]
                if y < 2 or len(taken) >= 6:
                    break
                la_, lo_ = LA.ravel()[q], LO.ravel()[q]
                if any(abs(la_ - a_) < 0.25 and abs(lo_ - b_) < 0.25 for a_, b_, _ in taken):
                    continue
                taken.append((la_, lo_, y))
            for la_, lo_, y in taken:
                n_, dk = G.nearest_place(la_, lo_)
                row["spots"].append({"lat": round(float(la_), 2), "lon": round(float(lo_), 2), "mm": round(float(y), 1),
                                     "near": n_, "km": round(float(dk))})
        out["regions"][r["name"]] = row
    return out


PDIR3 = "https://persiann.eng.uci.edu/CHRSdata/PDIRNow/PDIRNow3hourly/"
# the Kingdom's window of the 0.04 deg grid (rows from 59.98 N, columns from 0.02 E)
_J0, _J1 = int((60 - 33.5) / 0.04), int((60 - 15.5) / 0.04)
_I0, _I1 = int(34.0 / 0.04), int(56.5 / 0.04)


def pdir_3h(t):
    """the 3-hour rain (mm) that starts at UTC time t on the Kingdom window, or None when the file is missing"""
    n = f"pdirnow3h{t:%y%m%d%H}.bin.gz"
    try:
        raw = gzip.decompress(get(PDIR3 + n))
    except Exception as e:  # noqa: BLE001
        print("pdir3h", n, repr(e)[:100], flush=True)
        return None
    if len(raw) != 3000 * 9000 * 4:
        print("pdir3h", n, "size", len(raw), flush=True)
        return None
    a = np.frombuffer(raw, dtype="<f4").reshape(3000, 9000)[_J0:_J1, _I0:_I1].astype(np.float32)
    return np.where(a < 0, np.nan, a)


CM2 = "https://ftp.cpc.ncep.noaa.gov/precip/CMORPH2/CMORPH2NRT/DATA/"


def cmorph_30m(t):
    """CMORPH2 near-real-time (CPC: microwave + IR blend, 0.25 deg) rain (mm) of the half hour that starts at UTC
    time t, as (rain, lat ascending, lon) over 15-34 N, 34-57 E; None when the file is missing"""
    import tempfile
    import netCDF4
    u = f"{CM2}{t:%Y}/{t:%Y%m}/{t:%Y%m%d}/CMORPH2_0.25deg-30min_{t:%Y%m%d%H%M}.RT.nc"
    import time
    raw = None
    for k in range(3):
        try:
            raw = get(u); break
        except Exception as e:  # noqa: BLE001
            if "404" in repr(e) or k == 2:
                print("cmorph2", t, repr(e)[:100], flush=True)
                return None
            time.sleep(5 * (k + 1))
    with tempfile.NamedTemporaryFile(suffix=".nc") as f:
        f.write(raw); f.flush()
        with netCDF4.Dataset(f.name) as nc:
            vs = nc.variables
            la = np.asarray(vs[next(k for k in vs if k.lower().startswith("lat"))][:], float)
            lo = np.asarray(vs[next(k for k in vs if k.lower().startswith("lon"))][:], float)
            name = next(k for k in vs if "prec" in k.lower() or k.lower() in ("cmorph", "rain"))
            a = np.ma.filled(np.ma.masked_invalid(vs[name][:]).astype(float), np.nan).squeeze()
            unit = getattr(vs[name], "units", "")
    lo = (lo + 180) % 360 - 180
    if la[0] > la[-1]:
        a, la = a[::-1], la[::-1]
    jj, ii = (la >= 15) & (la <= 34), (lo >= 34) & (lo <= 57)
    a = a[np.ix_(jj, ii)]
    a = np.where(a < 0, np.nan, a)
    # a rate in mm per hour covers half an hour
    if "hr" in unit.lower() or "/h" in unit.lower() or not unit:
        a = a * 0.5
    return a, la[jj], lo[ii]


def zones_day(d, zones=None):
    """{zone: [[share x1000 >= 1 mm per frame], [max x10 per frame], day share x1000 >= 1 mm, day max x10]} of the
    Makkah day d (frames of 3 hours from midnight Makkah = 21 UTC of the day before), troughreach.ZONES boxes;
    None unless all 8 frames are there (verif.py zone log)"""
    from datetime import datetime
    import troughreach as TR
    zones = zones or TR.ZONES
    lat = 60 - 0.04 * (np.arange(_J0, _J1) + 0.5)
    lon = 0.04 * (np.arange(_I0, _I1) + 0.5)
    t0 = datetime(d.year, d.month, d.day) - timedelta(hours=3)
    frames = []
    for k in range(8):
        a = pdir_3h(t0 + timedelta(hours=3 * k))
        if a is None:
            return None
        frames.append(np.nan_to_num(a))
    tot = sum(frames)
    out = {}
    for key, _n, a_, b_, c_, d_ in zones:
        j = (lat >= a_) & (lat <= b_)
        i = (lon >= c_) & (lon <= d_)
        if not j.any() or not i.any():
            continue
        cut = lambda x: x[np.ix_(j, i)]
        out[key] = [[int(round(1000 * float((cut(f) >= 1).mean()))) for f in frames],
                    [int(round(10 * float(cut(f).max()))) for f in frames],
                    int(round(1000 * float((cut(tot) >= 1).mean()))), int(round(10 * float(cut(tot).max())))]
    return out


def main():
    a, b, path = sys.argv[1:4]
    probe()
    import sa_geo as G
    regs = G.regions()
    res = {}
    d = date.fromisoformat(a)
    while d <= date.fromisoformat(b):
        try:
            x = pdir_day(d)
            res[d.isoformat()] = summarise(x, regs) if x is not None else None
            print(d, json.dumps(res[d.isoformat()], ensure_ascii=False)[:600], flush=True)
        except Exception as e:  # noqa: BLE001
            print(d, "failed", repr(e), flush=True)
        json.dump(res, open(path, "w"), ensure_ascii=False)
        d += timedelta(days=1)


if __name__ == "__main__":
    main()
