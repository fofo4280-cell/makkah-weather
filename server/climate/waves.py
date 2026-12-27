"""Synoptic Rossby waves at 500 hPa: zonal wavenumbers 4-8 and the Plumb (1985) wave-activity flux."""
import os
import time
from datetime import date, datetime, timedelta
from multiprocessing import get_context

import numpy as np

A, OMEGA, G = 6.371e6, 7.292e-5, 9.80665
# soft band: half weight at the edges so the waves do not ring
WEIGHTS = {3: 0.5, 4: 1.0, 5: 1.0, 6: 1.0, 7: 1.0, 8: 1.0, 9: 0.5}


# planetary Rossby waves, wavenumbers 1-3 at 500 hPa (Fahad 11 Dec 2026, after Dr. Khalid's SCORPION reading)
WEIGHTS_PLANET = {1: 1.0, 2: 1.0, 3: 1.0, 4: 0.5}


def band(z, weights=None):
    """Keep zonal wavenumbers 4-8 (soft edges) of a lat x lon (global, 1 degree) field, or the given weights."""
    f = np.fft.rfft(z, axis=1)
    w = np.zeros(f.shape[1])
    for k, v in (weights or WEIGHTS).items():
        w[k] = v
    return np.fft.irfft(f * w[None, :], n=z.shape[1], axis=1)


def plumb_flux(zp, lat, lon, p_hpa=500.0):
    """Horizontal Plumb stationary wave-activity flux (m^2/s^2) from the wave height zp (gpm)."""
    phi = np.radians(lat)[:, None]
    lam = np.radians(lon)
    f = 2 * OMEGA * np.sin(phi)
    with np.errstate(divide="ignore", invalid="ignore"):
        psi = np.where(np.abs(np.degrees(phi)) >= 10, G * zp / f, 0.0)
    dl = lam[1] - lam[0]
    dp = np.radians(lat[1] - lat[0])
    psi_l = (np.roll(psi, -1, 1) - np.roll(psi, 1, 1)) / (2 * dl)
    psi_ll = (np.roll(psi, -1, 1) - 2 * psi + np.roll(psi, 1, 1)) / dl ** 2
    psi_p = np.gradient(psi, dp, axis=0)
    psi_lp = np.gradient(psi_l, dp, axis=0)
    c = np.cos(phi)
    pf = p_hpa / 1000.0
    with np.errstate(divide="ignore", invalid="ignore"):
        fx = pf * c / (2 * A ** 2 * c ** 2) * (psi_l ** 2 - psi * psi_ll)
        fy = pf * c / (2 * A ** 2 * c) * (psi_l * psi_p - psi * psi_lp)
    mask = np.abs(np.degrees(phi)) < 12
    fx = np.where(mask, 0, np.nan_to_num(fx))
    fy = np.where(mask, 0, np.nan_to_num(fy))
    return fx, fy


def extremes(zp, lat, lon, box, size=13, minimum=20.0):
    """Highs and lows of the wave field inside box (south, north, west, east): [(kind, lat, lon, value)]."""
    from scipy.ndimage import maximum_filter, minimum_filter
    s, n, w, e = box
    out = []
    hi = (zp == maximum_filter(zp, size=size, mode="wrap")) & (zp >= minimum)
    lo = (zp == minimum_filter(zp, size=size, mode="wrap")) & (zp <= -minimum)
    for kind, m in (("H", hi), ("L", lo)):
        for j, i in zip(*np.nonzero(m)):
            if s <= lat[j] <= n and w <= lon[i] <= e:
                out.append((kind, float(lat[j]), float(lon[i]), float(zp[j, i])))
    return out


def near(zp, lat, lon, area):
    """the wave trough and ridge nearest the Kingdom: {"trough": {lat, lon, v, area}, "ridge": {lat, lon, v}}, each only
    when it is there (a trough axis need not be a closed low). area(lat, lon) names the trough's place."""
    out = {}
    jb, ib = (lat >= 16) & (lat <= 30), (lon >= 26) & (lon <= 48)
    sub = zp[np.ix_(jb, ib)]
    jj, ii = np.unravel_index(int(np.argmin(sub)), sub.shape)
    if sub[jj, ii] <= -15:
        la, lo = float(lat[jb][jj]), float(lon[ib][ii])
        out["trough"] = {"lat": la, "lon": lo, "v": int(round(float(sub[jj, ii]))), "area": area(la, lo)}
    ridge = [m for m in extremes(zp, lat, lon, (10, 35, 46, 70), size=11, minimum=15) if m[0] == "H"]
    if ridge:
        r = max(ridge, key=lambda m: m[3])
        out["ridge"] = {"lat": r[1], "lon": r[2], "v": int(round(r[3]))}
    return out


# ---------------------------------------------------------------------------------------------------------------
# Hour by hour (Fahad, 27 Dec 2026: «موجات روسبي في الطبقة الوسطى اجعلها كل 3 ساعات»): the same map every 3 hours of the
# Makkah day, waveh_KK_HH.webp (KK = the row in mjo.json "waves", HH = Makkah hour 00..21), from the GFS 1 degree 500 hPa
# heights of the cycle. Rows get "hours": [{h, trough, ridge}] for the line under the map. The daily pictures wave_KK.png
# and the daily rows (read by the report) are unchanged.
HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
_H = {}


def _hour_frame(job):
    """one frame: fetch the GFS step, filter, draw; returns (k, summary) or (k, None)"""
    k, h, d, fh = job
    g = _H
    try:
        import figures
        import mapid
        z = None
        for t in range(3):
            try:
                z = g["gfs_fields"](g["cycle"], fh, fields=[g["z500"]])["z500"]
                break
            except Exception:  # noqa: BLE001
                if t == 2:
                    raise
                time.sleep(3 * (t + 1))
        zp = band(z)
        lat, lon = g["lat"], g["lon"]
        marks = extremes(zp, lat, lon, (5, 55, 5, 95))
        mapid.midwave(os.path.join(g["fig"], f"waveh_{k:02d}_{h:02d}.webp"), zp, lat, lon, marks, figures.WAVE_REGION,
                      figures.SCALES["wave"]["vmax"], day=mapid.when_txt(date.fromisoformat(d), h),
                      src=mapid.run_txt("GFS", g["cycle"]))
        return k, {"h": h, **near(zp, lat, lon, g["area"])}
    except Exception as e:  # noqa: BLE001
        print("wave hourly failed", d, h, repr(e)[:160], flush=True)
        return k, None


def hourly(gfs_fields, cycle, out_fig, rows, lat, lon, z500, area, procs=3, log=print):
    """draws the 3-hourly frames of the days in rows (mjo.json "waves") and adds rows[k]["hours"]"""
    _H.update(gfs_fields=gfs_fields, cycle=cycle, fig=out_fig, lat=lat, lon=lon, z500=z500, area=area)
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    jobs = []
    for k, r in enumerate(rows):
        for h in HOURS:
            fh = int((datetime.fromisoformat(r["d"]) + timedelta(hours=h - 3) - t0).total_seconds() // 3600)   # Makkah = UTC + 3
            if 0 <= fh <= 384:
                jobs.append((k, h, r["d"], fh))
    ts, n = time.time(), 0
    res = {}
    with get_context("fork").Pool(procs) as pool:
        for k, s in pool.imap_unordered(_hour_frame, jobs):
            if s:
                res.setdefault(k, []).append(s)
                n += 1
    for k, hs in res.items():
        rows[k]["hours"] = sorted(hs, key=lambda x: x["h"])
    log("waves hourly:", n, "of", len(jobs), "frames in", int(time.time() - ts), "s", flush=True)
    return rows
