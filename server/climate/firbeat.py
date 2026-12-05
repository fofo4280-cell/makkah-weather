"""The MJO «beat» in four sectors after Dr. Khalid Al-Otaibi's new MJO FIR method (5 Dec 2026: he dropped the JMA RMM
index, «تحاليل JMA ترث مشاكل تحليل PCA/Anomaly ... أصبح العمل فيزيائيا خالصا ... منهجية FIR تنتج خرائط مكانية»).
Fahad, 5 Dec 2026: «طبق المنهج الجديد ... وانت اختبرها ايضا».

His formula is unpublished. Ours, tested against 43 of his dated panels (Dec 2025 - Nov 2026, read from his video):
  - the raw daily field (GFS 00 UTC analyses, no climatology removed, no PCA), band-passed in TIME only (30-90 days,
    FFT with zero padding at the end), every grid point kept;
  - the equatorial mean 10S-10N, its zonal wavenumber-1 part: the longitude of the active centre (the minimum: low
    800 hPa height = the convective, rising side; low OLR = deep cloud) and its amplitude in the field's own units;
  - sectors as on his charts: EAST 1 0-90E (bottom right), EAST 2 90-180E (top right), WEST 1 180-90W (top left),
    WEST 2 90W-0 (bottom left); the point is drawn at angle (lon - 90 deg).
Match with his sector (leave-one-out): MJO wave (z800, centre shifted -45 deg, the shift fitted on his panels)
28/43 = 65 %, OLR 29/43 = 67 % (chance 25 %); most misses are in the next sector. His Kelvin and Rossby panels could
not be matched (chance level with every variant tried), so they are not built.

run(mh, state, t0, gfs_fields) -> dict for mjo.json["fir"].
"""
import os
from datetime import timedelta

import numpy as np

LAT = np.arange(40, -40.1, -1.0)
P0, P1 = 30.0, 90.0
EQ = 10.0
SHIFT = {"mjo": -45.0, "olr": 0.0}
SECTORS = ["E1", "E2", "W1", "W2"]
TRACK = 45                                  # days of track sent to the page
OLR = [("olr", r":ULWRF:top of atmosphere:")]


def band(a):
    return a[50:131].astype(np.float32)


def olr_history(state, t0, days, gfs_fields, log=print):
    """{date: OLR (W/m2), the day's mean of the 00 UTC run's four 6-hour averages}, cached state/hist/YYYYMMDD_o.npz"""
    from concurrent.futures import ThreadPoolExecutor
    d = os.path.join(state, "hist")
    os.makedirs(d, exist_ok=True)
    want = [t0 - timedelta(days=k) for k in range(days, 0, -1)]

    def one(dt):
        p = os.path.join(d, dt.strftime("%Y%m%d") + "_o.npz")
        if not os.path.exists(p):
            try:
                cyc = dt.strftime("%Y%m%d00")
                o = np.mean([gfs_fields(cyc, h, fields=OLR)["olr"] for h in (6, 12, 18, 24)], axis=0)
                np.savez_compressed(p, olr=band(o))
            except Exception as e:  # noqa: BLE001
                log("fir beat: OLR skip", dt.date(), repr(e)[:100])
                return dt, None
        try:
            return dt, np.load(p)["olr"].astype(np.float32)
        except Exception:  # noqa: BLE001
            os.remove(p)
            return dt, None

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, want))
    for f in os.listdir(d):
        if f.endswith("_o.npz") and f[:8] < (t0 - timedelta(days=days + 2)).strftime("%Y%m%d"):
            os.remove(os.path.join(d, f))
    return {dt.date(): a for dt, a in res if a is not None}


def tband(X, p0=P0, p1=P1, pad=120):
    nt = X.shape[0]
    Y = X - X.mean(0)
    F = np.fft.rfft(np.concatenate([Y, np.zeros((pad,) + Y.shape[1:])]), axis=0)
    f = np.fft.rfftfreq(nt + pad)
    F[(f < 1 / p1) | (f > 1 / p0)] = 0
    return np.fft.irfft(F, n=nt + pad, axis=0)[:nt]


def _series(byday):
    """a continuous daily array over the dates present (gaps filled linearly), and the dates"""
    ds = sorted(byday)
    full = [ds[0] + timedelta(days=k) for k in range((ds[-1] - ds[0]).days + 1)]
    X = np.full((len(full),) + byday[ds[0]].shape, np.nan, np.float64)
    for k, dd in enumerate(full):
        if dd in byday:
            X[k] = byday[dd]
    ok = np.isfinite(X[:, 0, 0])
    if not ok.all():
        t = np.arange(len(full))
        flat = X.reshape(len(full), -1)
        for j in range(flat.shape[1]):
            flat[~ok, j] = np.interp(t[~ok], t[ok], flat[ok, j])
        X = flat.reshape(X.shape)
    return full, X


def beat(X, shift):
    j = np.abs(LAT) <= EQ
    e = X[:, j].mean(1)
    lonr = np.radians(np.arange(X.shape[2]) * 360.0 / X.shape[2])
    c = (e * np.exp(-1j * lonr)).mean(1) * 2
    lon_min = ((-np.degrees(np.angle(c))) + 180 + shift) % 360
    return lon_min, np.abs(c)


def sector(lon):
    return SECTORS[int((lon % 360) // 90)]


def run(mh, state, t0, gfs_fields, log=print):
    z = {dd: v["z800"] for dd, v in mh.items() if v.get("z800") is not None}
    o = olr_history(state, t0, len(z) + 2, gfs_fields, log)
    out = {"method": "time-only band-pass %d-%d d, 10S-10N, wavenumber 1" % (P0, P1), "match": {"mjo": 65, "olr": 67}}
    for key, byday, unit in (("mjo", z, "m"), ("olr", o, "W/m2")):
        if len(byday) < 200:
            log("fir beat:", key, "too short", len(byday))
            continue
        ds, X = _series(byday)
        lon, amp = beat(tband(X), SHIFT[key])
        n = min(TRACK, len(ds))
        pts = []
        for k in range(len(ds) - n, len(ds)):
            th = np.radians(lon[k] - 90)
            pts.append({"d": ds[k].isoformat(), "lon": round(float(lon[k]), 1), "a": round(float(amp[k]), 3),
                        "x": round(float(amp[k] * np.cos(th)), 3), "y": round(float(amp[k] * np.sin(th)), 3)})
        now = sector(lon[-1])
        since = ds[-1]
        for k in range(len(ds) - 1, -1, -1):
            if sector(lon[k]) != now:
                break
            since = ds[k]
        half = ds[-1]                       # since when on this side (the two western sectors support the Kingdom)
        for k in range(len(ds) - 1, -1, -1):
            if sector(lon[k])[0] != now[0]:
                break
            half = ds[k]
        a_ref = float(np.percentile(amp, 50))
        out[key] = {"unit": unit, "track": pts, "sector": now, "since": since.isoformat(), "half_since": half.isoformat(), "lon": round(float(lon[-1])),
                    "amp": round(float(amp[-1]), 2), "median": round(a_ref, 2), "edge": ds[-1].isoformat()}
        log("fir beat", key, now, "since", since, "lon", int(lon[-1]), "amp", round(float(amp[-1]), 2))
    return out
