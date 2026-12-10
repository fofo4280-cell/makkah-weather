"""Snow chances at the places where snow falls in the Kingdom (Fahad 10 Dec 2026: «تكلم عن فرص هطول الثلج»; the same
day he pointed at a GFS snow chance on Alqan for 17 Dec that the north-box reading had missed: the box lay east of the
Tabuk mountains and read 3 PM only, while snow comes at night).

GFS 0.5 deg every 6 hours to day 10: temperature at each place's own height (between 850 and 700 hPa by their
geopotential heights), the freezing level, 6-hour precipitation rate, 700 hPa humidity, 1000-500 hPa thickness and
GFS's own categorical snow. Ingredient calls, not model snowfall:
  snow  = precipitation >= 0.1 mm/h, RH700 >= 70 %, and temperature at the place's height <= 0.5 C
          (lower towns, below 1200 m: <= 1 C and thickness <= 540 dam), or GFS categorical snow
  mixed = precipitation as above and temperature at the height <= 2.5 C (wet snow / small hail with rain)
Usual operational thresholds, not yet backtested against a Saudi snow archive."""
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np

# name, lat, lon, height (m)
SITES = (("جبل اللوز", 28.65, 35.30, 2580), ("علقان", 28.45, 35.40, 2300), ("تبوك", 28.38, 36.57, 780),
         ("طريف", 31.68, 38.65, 850), ("القريات", 31.33, 37.35, 500), ("عرعر", 30.97, 41.02, 550),
         ("سكاكا", 29.97, 40.20, 580), ("حائل وجبل أجا", 27.52, 41.70, 1300))
REC = (("t85", r":TMP:850 mb:"), ("t70", r":TMP:700 mb:"), ("z85", r":HGT:850 mb:"), ("z70", r":HGT:700 mb:"),
       ("z50", r":HGT:500 mb:"), ("z10", r":HGT:1000 mb:"), ("rh7", r":RH:700 mb:"), ("pr", r":PRATE:surface:"),
       ("cs", r":CSNOW:surface:"))
HOURS = 240


def _frame(cycle, fh):
    import daily
    import pygrib
    d, hh = cycle[:8], cycle[8:10]
    base = f"{daily.AWS}/gfs.{d}/{hh}/atmos/gfs.t{hh}z.pgrb2.0p50.f{fh:03d}"
    idx = daily.get(base + ".idx").decode().splitlines()
    starts = [int(x.split(":")[1]) for x in idx]
    out = {}
    for key, pat in REC:
        k = next((i for i, x in enumerate(idx) if re.search(pat, x)), None)
        if k is None:
            continue
        end = starts[k + 1] - 1 if k + 1 < len(starts) else ""
        blob = daily.get(base, {"Range": f"bytes={starts[k]}-{end}"})
        tmp = f"/tmp/snow_{os.getpid()}_{threading.get_ident()}.grb"
        open(tmp, "wb").write(blob)
        with pygrib.open(tmp) as g:
            m = g.message(1)
            a = np.ma.filled(np.ma.asarray(m.values, dtype=np.float32), np.nan)
            la, lo = m.latlons()[0][:, 0], m.latlons()[1][0]
        out[key] = [float(a[int(np.argmin(np.abs(la - s[1]))), int(np.argmin(np.abs(lo - s[2] % 360)))]) for s in SITES]
    return out


def call(t_site, thick, pr, rh, cs, height):
    if pr < 0.1 or rh < 70:
        return None
    cold = t_site <= 0.5 if height >= 1200 else (t_site <= 1.0 and thick <= 540)
    if cold or cs >= 0.5:
        return "snow"
    if t_site <= 2.5:
        return "mixed"
    return None


def scan(cycle, log=print):
    c0 = datetime.strptime(cycle, "%Y%m%d%H")
    fhs = list(range(6, HOURS + 1, 6))

    def one(fh):
        try:
            return fh, _frame(cycle, fh)
        except Exception as e:  # noqa: BLE001
            log("snow: frame failed:", fh, repr(e)[:120])
            return fh, None
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, fhs))
    out = {"cycle": cycle, "hours": HOURS, "sites": {}}
    ok = 0
    for fh, f in res:
        if not f or len(f) < len(REC) - 1:
            continue
        ok += 1
        t = (c0 + timedelta(hours=fh)).strftime("%Y-%m-%dT%H")
        for k, (name, _la, _lo, h) in enumerate(SITES):
            t85, t70 = f["t85"][k] - 273.15, f["t70"][k] - 273.15
            z85, z70 = f["z85"][k], f["z70"][k]
            ts = t85 + (t70 - t85) * (h - z85) / (z70 - z85)
            fz = z85 + (0 - t85) * (z70 - z85) / (t70 - t85) if t70 != t85 else None   # freezing level (m)
            th = (f["z50"][k] - f["z10"][k]) / 10.0
            pr = max(0.0, f["pr"][k] * 3600)
            cs = (f.get("cs") or [0] * len(SITES))[k]
            c = call(ts, th, pr, f["rh7"][k], cs, h)
            if c:
                out["sites"].setdefault(name, []).append(
                    [t, c, round(ts, 1), round(pr, 2), int(round(fz)) if fz is not None else None, round(th), int(round(cs))])
    out["frames"] = ok
    log("snow scan:", ok, "frames,", {k: len(v) for k, v in out["sites"].items()})
    return out if ok >= len(fhs) // 2 else None
