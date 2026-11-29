#!/usr/bin/env python3
"""Chance of a severe storm from ECMWF, for the model page's ECMWF tab (Fahad, 29 Nov 2026: «أصلح احتمال العاصفة
الشديدة في الخريطة واجعلها مرتبطة بكل نموذج على حده الأمريكي في الأمريكي والاوروبي في الاوروبي»).

The GFS tab keeps svrprob.py (GFS ingredients, svr.json). This one gives the same layer from the IFS 0.25 open data:
the ingredients and the logistic fit of the thunderstorm outlook along the river (riverstorm.py / stormec_study.py,
stormec_coef.json: a strong storm = 20 mm or more within 25 km in a day, PERSIANN), read for each Makkah day
(9 PM UTC to 9 PM UTC; instability, shear and moisture of 9 AM - 9 PM Makkah, rain of the whole day), on the same
grid, colours and pictures as svrprob.py, so the page shows the two the same way.

    run(cycle, figdir) -> dict for svr_ec.json (pictures fig/svre_KK.png)
"""
import base64
import os
from datetime import datetime, timedelta, timezone

import numpy as np

import riverstorm as RS
import svrprob as SV

G = 9.80665
DAYS = SV.DAYS


def _crop():
    return slice(SV.J0, SV.J1), slice(SV.I0, SV.I1)


def _snap(st, s):
    return min(st, key=lambda x: abs(x - s))


def run(cycle, figdir, days=DAYS, log=print):
    import ecmwf
    C = RS.coef()
    if C is None:
        raise RuntimeError("stormec_coef.json missing")
    js, is_ = _crop()
    land = ecmwf._field(cycle, 0, "lsm", "")[js, is_] > 0.5
    hgt = np.clip(ecmwf._field(cycle, 0, "z", "")[js, is_] / G, 0, None).astype(np.float32)
    st = ecmwf.steps(cycle)
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    first = (t0 + timedelta(hours=27)).date()     # as svrprob: day 1 = the day after the run's date
    os.makedirs(figdir, exist_ok=True)
    out = {"cycle": cycle, "made": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "model": "ecmwf",
           "label": SV.LABEL, "unit": "٪", "extent": SV.EXTENT,
           "grid": {"lat0": SV.LAT0, "lon0": SV.LON0, "d": SV.D, "ny": SV.NY, "nx": SV.NX}, "legend": SV.legend(),
           "days": []}
    for k in range(1, days + 1):
        day = first + timedelta(days=k - 1)
        fh0 = int((datetime.combine(day, datetime.min.time(), timezone.utc) - timedelta(hours=3) - t0).total_seconds()
                  // 3600)                        # midnight Makkah = 21 UTC the day before
        if fh0 + 24 > st[-1]:
            break
        inst = [s for s in st if fh0 + 9 <= s <= fh0 + 21]
        if not inst:
            break
        mid = _snap(inst, fh0 + 12)               # 3 PM Makkah
        raw = RS._fetch(cycle, inst, mid, _snap(st, fh0), _snap(st, fh0 + 24), js, is_)
        p = RS.probability(raw, hgt, land, day.timetuple().tm_yday, C)
        p = np.nan_to_num(np.asarray(p, float), nan=0.0)
        name = f"svre_{k:02d}.png"
        SV.picture(p, os.path.join(figdir, name))
        v = np.clip(np.round(p), 0, 100).astype(np.uint8)
        out["days"].append({"d": day.isoformat(), "lead": k, "file": name, "max": int(v.max()),
                            "vals": base64.b64encode(v.tobytes()).decode()})
        log(f"svr ec {day} lead {k}: max {v.max()} %, cells >= 10 %: {int((v >= 10).sum())}", flush=True)
    return out
