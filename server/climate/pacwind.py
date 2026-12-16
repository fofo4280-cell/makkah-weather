"""Equatorial Pacific wind at 850 hPa (Fahad 16 Dec 2026, after the reference «Zonal Winds Burst Index»: 10S-10N,
145E-100W, filtered to the sub-seasonal band). Daily 12 UTC GFS analyses for HIST days (cached one small file a day in
state/hist/YYYYMMDD_u.npz), the run's own days after them, then the same time-only band-pass as the four-sector beat
(firbeat.tband with 10-100 days: the reference's high-pass at 0.010 cycle/day, the synoptic noise removed; zero
padding at the end) so only the sub-seasonal swing stays. Check on Dec 2025-May 2026: same shape as the reference
(Jan westerly, Feb-Mar easterly, early-April westerly peak collapsing through May), our amplitude smaller (~2 vs 8).
Reading: a westerly peak = the MJO core over the Pacific; its collapse = the core leaving toward the western
hemisphere and Africa, which usually comes before the return of support to the Kingdom."""
import os
from datetime import datetime, timedelta, timezone

import numpy as np

HIST = 400
BOX = (145, 260, -10, 10)                 # lon0, lon1 (0..360 E), lat0, lat1
U85 = [("u85", r":UGRD:850 mb:")]
SHOW = 135                                # days drawn before today (the page offers 1 / 3 / 4 months)


def box_mean(u):
    la = np.arange(90, -90.1, -1.0)
    j = (la >= BOX[2]) & (la <= BOX[3])
    w = np.cos(np.radians(la[j]))[:, None]
    a = u[j][:, BOX[0]:BOX[1] + 1]
    return float((a * w).sum() / (w.sum() * a.shape[1]))


def history(state, day0, gfs_fields, log=print):
    from concurrent.futures import ThreadPoolExecutor
    d = os.path.join(state or "/tmp/pacwind", "hist")
    os.makedirs(d, exist_ok=True)

    def one(k):
        dt = day0 - timedelta(days=k)
        p = os.path.join(d, dt.strftime("%Y%m%d") + "_u.npz")
        if not os.path.exists(p):
            try:
                u = gfs_fields(dt.strftime("%Y%m%d") + "12", 0, res="1p00", fields=U85)["u85"]
                np.savez(p, pac=box_mean(u))
            except Exception as e:  # noqa: BLE001
                log("pacific wind skip", dt, repr(e)[:100])
                return dt, None
        try:
            return dt, float(np.load(p)["pac"])
        except Exception:  # noqa: BLE001
            os.remove(p)
            return dt, None
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, range(HIST, 0, -1)))
    old = (day0 - timedelta(days=HIST + 2)).strftime("%Y%m%d")
    for f in os.listdir(d):
        if f.endswith("_u.npz") and f[:8] < old:
            os.remove(os.path.join(d, f))
    return {dt: x for dt, x in res if x is not None}


def forecast(gfs_fields, cycle, day0, n=15, log=print):
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    out = {}
    for k in range(n + 1):
        dt = day0 + timedelta(days=k)
        fh = int((datetime(dt.year, dt.month, dt.day, 12, tzinfo=timezone.utc) - t0).total_seconds() // 3600)
        try:
            out[dt] = box_mean(gfs_fields(cycle if fh >= 0 else dt.strftime("%Y%m%d") + "12", max(fh, 0), res="1p00", fields=U85)["u85"])
        except Exception as e:  # noqa: BLE001
            log("pacific wind forecast skip", dt, repr(e)[:100])
    return out


def run(gfs_fields, cycle, day0, state, log=print):
    from firbeat import tband
    H = history(state, day0, gfs_fields, log)
    F = forecast(gfs_fields, cycle, day0, log=log)
    S = dict(H)
    S.update(F)
    if len(H) < 200:
        log("pacific wind: history too short", len(H))
        return None
    ds = sorted(S)
    full = [ds[0] + timedelta(days=k) for k in range((ds[-1] - ds[0]).days + 1)]
    t = np.arange(len(full))
    have = np.array([x in S for x in full])
    raw = np.interp(t, t[have], np.array([S[x] for x in full if x in S]))
    f = tband(raw[:, None], 10, 100)[:, 0]
    i0 = full.index(day0) if day0 in full else len(H) - 1
    s0 = max(0, i0 - SHOW)
    ser = [[full[k].isoformat(), round(float(f[k]), 2), round(float(raw[k]), 2)] for k in range(s0, len(full))]
    sd = float(np.std(f[:i0 + 1]))
    # state now: the filtered value and its 5-day trend
    v, tr = float(f[i0]), float(f[i0] - f[max(0, i0 - 5)])
    pk = float(max(f[max(0, i0 - 20):i0 + 1]))
    if v >= 0.5 * sd and tr >= 0:
        cls = "rise"         # westerly building: the core is crossing to the Pacific
    elif pk >= 0.8 * sd and tr < 0:
        cls = "fall"         # the westerly peak is collapsing: the core is leaving the Pacific
    elif v <= -0.5 * sd:
        cls = "east"         # easterly: the core is far from the Pacific (Indian Ocean / Maritime Continent)
    else:
        cls = "weak"
    log("pacific wind:", len(H), "days, now", round(v, 2), "trend", round(tr, 2), "sd", round(sd, 2), cls)
    return {"u": ser, "lev": 850, "box": list(BOX), "sd": round(sd, 2), "now": round(v, 2), "trend": round(tr, 2),
            "cls": cls, "band": "10-100"}
