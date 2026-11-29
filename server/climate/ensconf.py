"""Agreement of the ECMWF ensemble with the engine's calls (Fahad 29 Nov 2026, item 2 of the accuracy audit:
«الثقة من النماذج التجميعية»; no model rain is used).

The 50 members of the ECMWF ensemble (open data, 0.25 deg, 3-hourly to 144 h) are read zone by zone and frame by frame
exactly as timing.py reads GFS (500 hPa ascent, 700 hPa humidity, PW, CAPE (most unstable), 600 hPa steering, the
10 m collision), and each member goes through the same engine (engine.day_read) with the night's own column
(vertical.py), sea cells (seacell.py) and Rossby support. For every zone and day the result is how many members make
the same call: «مرجح» or stronger (yes), any call (any), and the spread of their peak hours. It is an agreement count
among the members, not a calibrated probability: the report gives it as a count («٣٨ من ٥٠ نسخة»), never as a
percentage of chance.

    fetch(cycle, day0, ndays, procs) -> {"cycle", "members", "days": [{"d", "z": {zone: [per-member frame lists]}}]}
    agree(E, st, day0) -> {day: {zone: [yes, any, members, peak hours (members with a call)]}}
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np

import ecmwf
import timing
import troughreach as TR

FIELDS = [("w500", "w", "500"), ("rh700", "r", "700"), ("pw", "tcwv", ""), ("cape", "mucape", ""),
          ("u6", "u", "600"), ("v6", "v", "600"), ("u10", "10u", ""), ("v10", "10v", "")]
MAX_FH = 144     # the ensemble is 3-hourly to 144 h


def _get(url, rng=None, tries=10):
    """AWS first (S3 answers 503 «slow down» under many parallel reads: back off), ECMWF's own server every 3rd try"""
    import urllib.request
    for k in range(tries):
        u = url.replace(ecmwf.EC, ecmwf.MIRROR) if k % 3 == 2 else url
        try:
            req = urllib.request.Request(u, headers={"Range": "bytes=%d-%d" % rng} if rng else {})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            if k == tries - 1:
                raise
            time.sleep(1.5 * (k + 1) + np.random.rand())


def _url(cycle, fh):
    d, hh = cycle[:8], cycle[8:10]
    return f"{ecmwf.EC}/{d}/{hh}z/ifs/0p25/enfo/{d}{hh}0000-{fh}h-enfo-ef"


def _cut(a):
    """the global 0.25 deg field (lat 90..-90, lon -180..) -> the troughreach box (lat 33..14, lon 34..56)"""
    la = np.arange(90, -90.001, -0.25)
    lo = np.arange(-180, 180, 0.25)
    j = (la <= TR.BOX[1] + 1e-6) & (la >= TR.BOX[0] - 1e-6)
    i = (lo >= TR.BOX[2] - 1e-6) & (lo <= TR.BOX[3] + 1e-6)
    return a[np.ix_(j, i)]


def step(cycle, fh, procs=8):
    """{member: {field: box array}} at one step"""
    import pygrib
    idx = [json.loads(x) for x in _get(_url(cycle, fh) + ".index").decode().splitlines() if x.strip()]
    want = {(p, lv): n for n, p, lv in FIELDS}
    jobs = [x for x in idx if (x["param"], x.get("levelist", "")) in want and x.get("type") in ("pf", "cf")]
    out = {}

    def raw(x):       # bytes in threads; pygrib decoding is not thread-safe, so it runs on this thread below
        return x, _get(_url(cycle, fh) + ".grib2", (x["_offset"], x["_offset"] + x["_length"] - 1))
    with ThreadPoolExecutor(procs) as ex:
        for x, b in ex.map(raw, jobs):
            g = pygrib.fromstring(b)
            a = np.asarray(g.values, dtype=np.float32)
            lats = g.latlons()
            if lats[0][0, 0] < lats[0][-1, 0]:
                a = a[::-1]
            if float(lats[1][0, 0]) >= 0:          # a 0..360 grid: move it to -180..180 first
                a = np.roll(a, a.shape[1] // 2, axis=1)
            out.setdefault(int(x.get("number", 0)), {})[want[(x["param"], x.get("levelist", ""))]] = _cut(a)
    return {m: g for m, g in out.items() if len(g) == len(FIELDS)}


def fetch(cycle, day0, ndays, procs=8, log=print):
    """the members' zone values of the Makkah days day0 .. day0+ndays-1, every 3 hours (steps to 144 h only)"""
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    res = {}
    t_start = time.time()
    for k in range(ndays):
        d = day0 + timedelta(days=k)
        for h in timing.HOURS:
            fh = int((datetime(d.year, d.month, d.day) + timedelta(hours=h - 3) - t0).total_seconds() // 3600)
            if not 0 <= fh <= MAX_FH or fh % 3:
                continue
            try:
                mem = step(cycle, fh, procs)
            except Exception as e:  # noqa: BLE001
                log("ensemble step failed", fh, repr(e)[:120])
                continue
            for m, g in mem.items():
                res.setdefault(m, {}).setdefault(d.isoformat(), {})[h] = timing._vals(g)
            log(f"ensemble {d} {h:02d} fh {fh}: {len(mem)} members ({round(time.time() - t_start)} s)")
    members = sorted(res)
    days = []
    for d in sorted({d for m in res.values() for d in m}):
        z = {}
        for key in TR.NAME:
            z[key] = [[dict(res[m][d][h][key], h=h) for h in timing.HOURS if h in res[m].get(d, {})] for m in members]
        days.append({"d": d, "z": z})
    return {"cycle": cycle, "members": len(members), "days": days}


def agree(E, st, day0):
    """{day: {zone: [yes, any, members, sorted peak hours of the members with a call]}}: each member through the engine,
    with the night's column, sea cells and Rossby support (st) and its own 3-hourly zone values"""
    import engine
    out = {}
    n = E.get("members") or 0
    for day in E.get("days") or []:
        d = datetime.strptime(day["d"], "%Y-%m-%d").date()
        acc = {}
        for m in range(n):
            T = {"days": [{"d": day["d"], "z": {k: v[m] for k, v in day["z"].items() if m < len(v) and v[m]}}],
                 "cycle": E["cycle"]}
            stm = dict(st, timing=T)
            for r in engine.day_read(stm, d, day0):
                a = acc.setdefault(r["zone"], [0, 0, n, []])
                code = {"محتمل": 1, "مرجح": 2, "متوقع": 3}.get(r["call"], 0)
                a[0] += code >= 2
                a[1] += code >= 1
                if code >= 1:
                    a[3].append(r["peak"])
        for a in acc.values():
            a[3].sort()
        out[day["d"]] = acc
    return out
