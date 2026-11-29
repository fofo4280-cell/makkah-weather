#!/usr/bin/env python3
"""One-off comparison (Fahad 29 Nov 2026): the atmospheric river and its thunderstorm ingredients in the German ICON
global model and the ECMWF IFS, same start time, day by day (Makkah days, 6-hourly frames).

    icon_cmp.py OUT YYYYMMDDHH LAST_DAY

ICON: DWD open data (icosahedral 13 km, pressure-level T RELHUM U V, CAPE_ML, TOT_PREC), the last ~24 h of runs only.
IFS: ECMWF open data (0.25 deg, q u v, mucape, tp) on AWS.
IVT = 1/g * integral of q*V from 1000 to 600 hPa (1000 925 850 700 600, the levels both models give), as river.py.
Writes OUT/ivt_cmp.png, OUT/storm_cmp.png, OUT/cmp.json.
"""
import bz2
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LEV = [1000, 925, 850, 700, 600]
BOX = (8.0, 38.0, 30.0, 62.0)          # lat0 lat1 lon0 lon1
RES = 0.25
LAT = np.arange(BOX[0], BOX[1] + 1e-6, RES)
LON = np.arange(BOX[2], BOX[3] + 1e-6, RES)
G = 9.80665
DWD = "https://opendata.dwd.de/weather/nwp/icon/grib"


def _get(url, path):
    for k in range(4):
        try:
            with urllib.request.urlopen(url, timeout=120) as r:
                raw = r.read()
            open(path, "wb").write(bz2.decompress(raw) if url.endswith(".bz2") else raw)
            return path
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"{url}: {err!r}")


def _vals(path):
    import pygrib
    with pygrib.open(path) as g:
        return g[1].values.astype(np.float32).ravel()


# ------------------------------------------------------------------ ICON
class Icon:
    def __init__(self, cyc, tmp):
        self.c, self.h, self.tmp = cyc, cyc[8:], tmp
        la = np.degrees(self._ti("CLAT")) if np.abs(self._ti("CLAT")).max() < 4 else self._ti("CLAT")
        lo = np.degrees(self._ti("CLON")) if np.abs(self._ti("CLON")).max() < 7 else self._ti("CLON")
        sel = (la > BOX[0] - 1) & (la < BOX[1] + 1) & (lo > BOX[2] - 1) & (lo < BOX[3] + 1)
        self.sel = np.where(sel)[0]
        from scipy.spatial import cKDTree
        xyz = lambda a, b: np.c_[np.cos(np.radians(a)) * np.cos(np.radians(b)),
                                 np.cos(np.radians(a)) * np.sin(np.radians(b)), np.sin(np.radians(a))]
        T = cKDTree(xyz(la[self.sel], lo[self.sel]))
        gla, glo = np.meshgrid(LAT, LON, indexing="ij")
        _, self.idx = T.query(xyz(gla.ravel(), glo.ravel()))

    def _ti(self, v):
        p = os.path.join(self.tmp, f"icon_{v}.grb")
        if not os.path.exists(p):
            _get(f"{DWD}/{self.h}/{v.lower()}/icon_global_icosahedral_time-invariant_{self.c}_{v}.grib2.bz2", p)
        return _vals(p).astype(np.float64)

    def _grid(self, a):
        return a[self.sel][self.idx].reshape(len(LAT), len(LON))

    def pl(self, var, step, lev):
        p = os.path.join(self.tmp, f"i_{var}_{step}_{lev}.grb")
        _get(f"{DWD}/{self.h}/{var.lower()}/icon_global_icosahedral_pressure-level_{self.c}_{step:03d}_{lev}_{var}.grib2.bz2", p)
        a = self._grid(_vals(p)); os.remove(p)
        return a

    def sl(self, var, step):
        p = os.path.join(self.tmp, f"i_{var}_{step}.grb")
        _get(f"{DWD}/{self.h}/{var.lower()}/icon_global_icosahedral_single-level_{self.c}_{step:03d}_{var}.grib2.bz2", p)
        a = self._grid(_vals(p)); os.remove(p)
        return a

    def frame(self, step):
        # ICON gives no specific humidity on pressure levels: from RELHUM and T (Bolton, over water)
        q = {}
        for l in LEV:
            t, rh = self.pl("T", step, l), self.pl("RELHUM", step, l)
            e = np.clip(rh, 0, 100) / 100 * 611.2 * np.exp(17.67 * (t - 273.15) / (t - 29.65))
            q[l] = 0.622 * e / (l * 100.0 - 0.378 * e)
        u = {l: self.pl("U", step, l) for l in LEV}
        v = {l: self.pl("V", step, l) for l in LEV}
        return q, u, v, self.sl("CAPE_ML", step), self.sl("TOT_PREC", step)


# ------------------------------------------------------------------ IFS
class Ifs:
    def __init__(self, cyc, tmp, steps):
        here = os.path.dirname(os.path.abspath(__file__))     # climate/ecmwf.py would shadow the ecmwf package
        keep = sys.path[:]
        sys.path[:] = [x for x in sys.path if os.path.abspath(x or ".") != here]
        sys.modules.pop("ecmwf", None)
        try:
            from ecmwf.opendata import Client
        finally:
            sys.path[:] = keep
        import pygrib
        d = datetime.strptime(cyc, "%Y%m%d%H")
        c = Client(source="aws")
        kw = dict(date=d.strftime("%Y%m%d"), time=d.hour, stream="oper", type="fc", step=steps)
        pp, ps = os.path.join(tmp, "e.pl"), os.path.join(tmp, "e.sfc")
        for t in range(5):
            try:
                c.retrieve(param=["q", "u", "v"], levelist=LEV, levtype="pl", target=pp, **kw)
                c.retrieve(param=["mucape", "tp"], levtype="sfc", target=ps, **kw)
                break
            except Exception as e:  # noqa: BLE001
                print("ifs retry", t, repr(e)[:120], flush=True)
                import time
                time.sleep(30 * (t + 1))
        self.d = {}
        for p in (pp, ps):
            with pygrib.open(p) as g:
                for m in g:
                    la, lo = m.latlons()
                    a = m.values
                    lat1, lon1 = la[:, 0], lo[0]
                    lon1 = (lon1 + 180) % 360 - 180
                    ii = np.argsort(lon1)
                    a, lon1 = a[:, ii], lon1[ii]
                    if lat1[0] > lat1[-1]:
                        a, lat1 = a[::-1], lat1[::-1]
                    jj = np.searchsorted(lat1, LAT - 1e-6)
                    kk = np.searchsorted(lon1, LON - 1e-6)
                    self.d[(m.shortName, int(m.endStep), int(m.level) if m.typeOfLevel == "isobaricInhPa" else 0)] = \
                        a[np.ix_(jj, kk)].astype(np.float32)

    def frame(self, step):
        g = lambda s, l=0: self.d[(s, step, l)]
        return ({l: g("q", l) for l in LEV}, {l: g("u", l) for l in LEV}, {l: g("v", l) for l in LEV},
                g("mucape"), g("tp") * 1000.0)


def ivt(q, u, v):
    qu = np.zeros_like(q[LEV[0]], dtype=np.float64); qv = np.zeros_like(qu)
    for a, b in zip(LEV[:-1], LEV[1:]):
        dp = (a - b) * 100.0
        qu += 0.5 * (q[a] * u[a] + q[b] * u[b]) * dp
        qv += 0.5 * (q[a] * v[a] + q[b] * v[b]) * dp
    return qu / G, qv / G


def main():
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ecmwf-opendata", "eccodes"])
    out, cyc, last = sys.argv[1], sys.argv[2], date.fromisoformat(sys.argv[3])
    tmp = os.path.join(out, "_tmp"); os.makedirs(tmp, exist_ok=True)
    t0 = datetime.strptime(cyc, "%Y%m%d%H")
    # Makkah days from the first full 6-hourly frame; frames 00 06 12 18 UTC of each day (03 09 15 21 Makkah)
    days, steps = [], []
    d = (t0 + timedelta(hours=3)).date()
    while d <= last:
        fs = [int((datetime(d.year, d.month, d.day, h) - t0).total_seconds() // 3600) for h in (0, 6, 12, 18)]
        fs = [s for s in fs if s >= 0]
        if fs:
            days.append((d, fs)); steps += fs
        d += timedelta(days=1)
    rain_steps = sorted({s for _d, fs in days for s in (fs[0], fs[-1] + 6)})
    allsteps = sorted(set(steps) | set(rain_steps))
    print("days", [(str(a), b) for a, b in days], flush=True)
    res = {}
    for name, M in (("ICON", None), ("ECMWF", None)):
        try:
            M = Icon(cyc, tmp) if name == "ICON" else Ifs(cyc, tmp, allsteps)
        except Exception as e:  # noqa: BLE001
            print(name, "failed:", repr(e), flush=True)
            continue
        R = {}
        for dd, fs in days:
            mx = np.zeros((len(LAT), len(LON))); cap = np.zeros_like(mx); vec = None
            for s in fs:
                q, u, v, ca, _tp = M.frame(s)
                qu, qv = ivt(q, u, v)
                m = np.hypot(qu, qv)
                if vec is None or m.max() > np.hypot(*vec).max():
                    vec = (qu, qv)
                mx = np.maximum(mx, m); cap = np.maximum(cap, np.nan_to_num(ca))
            tp = M.frame(fs[-1] + 6)[4] - M.frame(fs[0])[4] if name == "ECMWF" else \
                M.sl("TOT_PREC", fs[-1] + 6) - M.sl("TOT_PREC", fs[0])
            R[dd.isoformat()] = {"ivt": mx, "cape": cap, "tp": np.clip(tp, 0, None), "vec": vec}
            print(name, dd, "ivt max", int(mx.max()), "cape max", int(cap.max()), flush=True)
        res[name] = R
    np.savez_compressed(os.path.join(out, "fields.npz"), **{f"{m}_{d}_{k}": v[k] for m, R in res.items()
                                                                  for d, v in R.items() for k in ("ivt", "cape", "tp")})
    draw(out, res, days, cyc)


def draw(out, res, days, cyc):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    import figures as F
    F._geo_hook()
    import river as RV
    models = [m for m in ("ICON", "ECMWF") if m in res]
    stat = {}
    pc = ccrs.PlateCarree()
    ext = (32, 60, 10, 36)
    # Hijaz / Red Sea box for the numbers
    hj = (np.ix_((LAT >= 17) & (LAT <= 28), (LON >= 35) & (LON <= 43)))
    ar_ = (np.ix_((LAT >= 15) & (LAT <= 32), (LON >= 35) & (LON <= 56)))
    for kind in ("ivt", "storm"):
        n = len(days)
        fig, axs = plt.subplots(n, len(models), figsize=(5.2 * len(models), 4.3 * n + 0.9),
                                subplot_kw={"projection": pc}, squeeze=False)
        for i, (dd, _fs) in enumerate(days):
            for j, m in enumerate(models):
                ax = axs[i][j]
                ax.set_extent(ext, pc)
                ax.add_feature(cf.LAND, facecolor=RV.LAND, zorder=0)
                ax.add_feature(cf.OCEAN, facecolor=RV.SEA, zorder=0)
                ax.add_feature(cf.COASTLINE, linewidth=.5, edgecolor="#5d6670", zorder=3)
                ax.add_feature(cf.BORDERS, linewidth=.35, edgecolor="#8a8f96", zorder=3)
                r = res[m].get(dd.isoformat())
                if r is None:
                    continue
                if kind == "ivt":
                    cm = ListedColormap(RV.CAT_COLS); nm = BoundaryNorm(RV.CATS + [5000], cm.N)
                    f = np.where(r["ivt"] >= RV.CATS[0], r["ivt"], np.nan)
                    im = ax.pcolormesh(LON, LAT, f, cmap=cm, norm=nm, transform=pc, zorder=1, alpha=.9)
                    qu, qv = r["vec"]
                    k = 8
                    mm = np.hypot(qu, qv)[::k, ::k]
                    ok = mm >= 150
                    X, Y = np.meshgrid(LON[::k], LAT[::k])
                    ax.quiver(X[ok], Y[ok], (qu[::k, ::k] / mm)[ok], (qv[::k, ::k] / mm)[ok], transform=pc, scale=38,
                              width=.0028, color="#26313d", zorder=4)
                    stat.setdefault(m, {})[dd.isoformat()] = {"ivt_max_hijaz": int(r["ivt"][hj].max()),
                                                              "ivt_max_arabia": int(r["ivt"][ar_].max()),
                                                              "area_250_arabia_pct": round(100 * float((r["ivt"][ar_] >= 250).mean()), 1)}
                else:
                    cols = ["#fff4c2", "#fed976", "#feb24c", "#fd8d3c", "#f03b20", "#bd0026", "#6e016b"]
                    lv = [250, 500, 750, 1000, 1500, 2000, 3000, 9000]
                    cm = ListedColormap(cols); nm = BoundaryNorm(lv, cm.N)
                    f = np.where(r["cape"] >= 250, r["cape"], np.nan)
                    im = ax.pcolormesh(LON, LAT, f, cmap=cm, norm=nm, transform=pc, zorder=1, alpha=.85)
                    cs = ax.contour(LON, LAT, r["tp"], levels=[2, 10, 25], colors=["#2b8cbe", "#08589e", "#081d58"],
                                    linewidths=[.6, 1.0, 1.5], transform=pc, zorder=4)
                    s = stat.setdefault(m, {}).setdefault(dd.isoformat(), {})
                    s.update({"cape_max_hijaz": int(r["cape"][hj].max()), "rain_max_hijaz_mm": round(float(r["tp"][hj].max()), 1),
                              "rain2_area_arabia_pct": round(100 * float((r["tp"][ar_] >= 2).mean()), 1)})
                F.draw_cities(ax, pc, fontsize=6.5, wide=True)
                lab = f"{m} · {F.en_day(dd)}"
                ax.text(0.015, 0.975, lab, transform=ax.transAxes, ha="left", va="top", fontsize=10, fontweight="bold",
                        color="#1b2733", bbox=dict(boxstyle="round,pad=.3", fc=(1, 1, 1, .8), ec="none"), zorder=8)
        ttl = ("Integrated water vapour transport 1000–600 hPa, daily max (kg/m/s); arrows: direction at the strongest frame"
               if kind == "ivt" else
               "Thunderstorm ingredients: CAPE daily max (J/kg, ICON mixed-layer / ECMWF most-unstable); "
               "contours: 24 h rain 2 / 10 / 25 mm")
        fig.suptitle(f"ICON vs ECMWF · run {cyc[6:8]} {['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][int(cyc[4:6]) - 1]} {cyc[8:]}Z\n{ttl}",
                     fontsize=11, y=.995)
        cax = fig.add_axes([0.25, 0.012, 0.5, 0.008])
        cb = fig.colorbar(im, cax=cax, orientation="horizontal")
        cb.ax.tick_params(labelsize=8)
        fig.tight_layout(rect=(0, 0.03, 1, 0.975))
        fig.savefig(os.path.join(out, f"{kind}_cmp.png"), dpi=130)
        plt.close(fig)
    json.dump(stat, open(os.path.join(out, "cmp.json"), "w"), indent=1)
    print(json.dumps(stat, indent=1))
    subprocess.run(["rm", "-rf", os.path.join(out, "_tmp")])


if __name__ == "__main__":
    main()
