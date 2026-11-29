#!/usr/bin/env python3
"""One-off (Fahad 29 Nov 2026): ICON vs ECMWF (same 06 UTC run) against the observed rain of 29 Nov (PDIR-Now 3-hourly,
0.04 deg, averaged to 0.25 deg) over the window from 06 UTC to the last 3-hour file available.

    icon_obs.py OUT YYYYMMDDHH
Writes OUT/obs_cmp.png and OUT/obs_cmp.json (scores over the Kingdom and the Hijaz box).
"""
import json
import os
import sys
from datetime import datetime, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import icon_cmp as IC  # noqa: E402
import obs_rain as OR  # noqa: E402

LAT, LON = IC.LAT, IC.LON


def obs(t0):
    """sum of the PDIR 3-hour files from t0 while they exist, on the 0.25 grid; and the end time"""
    tot, t = None, t0
    while True:
        a = OR.pdir_3h(t)
        if a is None:
            break
        tot = a if tot is None else tot + np.nan_to_num(a)
        t += timedelta(hours=3)
    if tot is None:
        return None, t0
    # the PDIR window: rows from 33.5 N down, columns from 34.0 E, 0.04 deg
    la = 33.5 - 0.04 * (np.arange(tot.shape[0]) + 0.5)
    lo = 34.0 + 0.04 * (np.arange(tot.shape[1]) + 0.5)
    g = np.full((len(LAT), len(LON)), np.nan)
    for j, y in enumerate(LAT):
        jj = np.abs(la - y) <= 0.125
        if not jj.any():
            continue
        for i, x in enumerate(LON):
            ii = np.abs(lo - x) <= 0.125
            if ii.any():
                g[j, i] = np.nanmean(tot[np.ix_(jj, ii)])
    return g, t


def scores(f, o, m, thr):
    ok = m & np.isfinite(o)
    F, O = (f >= thr) & ok, (o >= thr) & ok
    a, b, c = int((F & O).sum()), int((F & ~O).sum()), int((~F & O).sum())
    return {"hits": a, "false": b, "missed": c, "POD": round(a / max(1, a + c), 2), "FAR": round(b / max(1, a + b), 2),
            "CSI": round(a / max(1, a + b + c), 2), "BIAS": round((a + b) / max(1, a + c), 2)}


def main():
    out, cyc = sys.argv[1], sys.argv[2]
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ecmwf-opendata", "eccodes"])
    t0 = datetime.strptime(cyc, "%Y%m%d%H")
    o, t1 = obs(t0)
    if o is None:
        sys.exit("no PDIR file")
    step = int((t1 - t0).total_seconds() // 3600)
    print("observed window", t0, "to", t1, "step", step, flush=True)
    tmp = os.path.join(out, "_tmp"); os.makedirs(tmp, exist_ok=True)
    fc = {}
    I = IC.Icon(cyc, tmp)
    fc["ICON"] = np.clip(I.sl("TOT_PREC", step), 0, None)
    # only tp is needed: a light request
    here = os.path.dirname(os.path.abspath(__file__))
    keep = sys.path[:]
    sys.path[:] = [x for x in sys.path if os.path.abspath(x or ".") != here]
    sys.modules.pop("ecmwf", None)
    from ecmwf.opendata import Client
    sys.path[:] = keep
    import pygrib
    p = os.path.join(tmp, "tp.grb")
    Client(source="aws").retrieve(date=t0.strftime("%Y%m%d"), time=t0.hour, stream="oper", type="fc", step=[step],
                                   param=["tp"], levtype="sfc", target=p)
    with pygrib.open(p) as g:
        m_ = g[1]
        la, lo = m_.latlons()
        a = m_.values
    lat1, lon1 = la[:, 0], (lo[0] + 180) % 360 - 180
    ii = np.argsort(lon1); a, lon1 = a[:, ii], lon1[ii]
    if lat1[0] > lat1[-1]:
        a, lat1 = a[::-1], lat1[::-1]
    fc["ECMWF"] = np.clip(a[np.ix_(np.searchsorted(lat1, LAT - 1e-6), np.searchsorted(lon1, LON - 1e-6))] * 1000, 0, None)
    # masks: the Kingdom (land inside the PDIR window and the box) and the Hijaz
    import cartopy.io.shapereader as shp
    from shapely.geometry import Point
    from shapely.prepared import prep
    ksa = next(r.geometry for r in shp.Reader(shp.natural_earth("10m", "cultural", "admin_0_countries")).records()
               if r.attributes.get("ADM0_A3") == "SAU")
    P = prep(ksa)
    gla, glo = np.meshgrid(LAT, LON, indexing="ij")
    mk = np.array([P.contains(Point(x, y)) for y, x in zip(gla.ravel(), glo.ravel())]).reshape(gla.shape)
    hz = mk & (gla >= 18) & (gla <= 27) & (glo <= 42.5)
    res = {"window": [t0.isoformat(), t1.isoformat()]}
    for name, f in fc.items():
        r = {}
        for lab, m in (("kingdom", mk), ("hijaz", hz)):
            ok = m & np.isfinite(o)
            r[lab] = {"t1": scores(f, o, m, 1.0), "t5": scores(f, o, m, 5.0),
                      "corr": round(float(np.corrcoef(f[ok], o[ok])[0, 1]), 2),
                      "fc_mean": round(float(f[ok].mean()), 2), "obs_mean": round(float(o[ok].mean()), 2),
                      "fc_max": round(float(f[ok].max()), 1), "obs_max": round(float(o[ok].max()), 1)}
        res[name] = r
    json.dump(res, open(os.path.join(out, "obs_cmp.json"), "w"), indent=1)
    print(json.dumps(res, indent=1), flush=True)
    # picture
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    import figures as F
    F._geo_hook()
    import river as RV
    pc = ccrs.PlateCarree()
    lv = [1, 2, 5, 10, 20, 40, 80, 500]
    cm = ListedColormap(["#c6dbef", "#6baed6", "#2171b5", "#41ab5d", "#fec44f", "#f03b20", "#7a0177"])
    nm = BoundaryNorm(lv, cm.N)
    fig, axs = plt.subplots(1, 3, figsize=(16, 6.4), subplot_kw={"projection": pc})
    for ax, (lab, f) in zip(axs, [("Observed (PDIR-Now satellite)", o), ("ICON", fc["ICON"]), ("ECMWF", fc["ECMWF"])]):
        ax.set_extent((34, 56, 15.5, 33), pc)
        ax.add_feature(cf.LAND, facecolor=RV.LAND, zorder=0); ax.add_feature(cf.OCEAN, facecolor=RV.SEA, zorder=0)
        ax.add_feature(cf.COASTLINE, linewidth=.5, edgecolor="#5d6670", zorder=3)
        ax.add_feature(cf.BORDERS, linewidth=.35, edgecolor="#8a8f96", zorder=3)
        im = ax.pcolormesh(LON, LAT, np.where(f >= 1, f, np.nan), cmap=cm, norm=nm, transform=pc, zorder=1)
        F.draw_cities(ax, pc, fontsize=6.5, wide=True)
        sc = "" if lab.startswith("Obs") else \
            f"\nKingdom ≥1 mm: CSI {res[lab]['kingdom']['t1']['CSI']}, bias {res[lab]['kingdom']['t1']['BIAS']} · Hijaz CSI {res[lab]['hijaz']['t1']['CSI']}"
        ax.set_title(lab + sc, fontsize=10)
    fig.suptitle(f"Rain {t0:%d %b %H}Z to {t1:%d %b %H}Z (mm) · forecasts from the {t0:%d %b %H}Z run", fontsize=12)
    cax = fig.add_axes([0.3, 0.06, 0.4, 0.02])
    fig.colorbar(im, cax=cax, orientation="horizontal").ax.tick_params(labelsize=8)
    fig.savefig(os.path.join(out, "obs_cmp.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    main()
