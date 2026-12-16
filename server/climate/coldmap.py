"""ONE map of a coming cold wave (Fahad 12 Dec 2026: «موجات البرد القادمة اكتب سبب الموجة ومناطق تأثيرها بشكل عام ثم
خريطة توضح فيها أماكن التأثير وارسمها مجمعة بعدد الأيام في صورة واحدة»).

For each day of the case (thermalreport.read: start .. end, at most 8 days) the ECMWF IFS 0.25 deg (GFS only where IFS
cannot answer; Fahad 16 Dec 2026) 2 m temperature at
00 UTC (3 AM Makkah, near the dawn minimum) is compared with its normal for that day and hour (ERA5 1990-2019
hourly climatology of WeatherBench2, 00 UTC, t2m00_clim.npz, same 0.25 deg grid). A night counts at a place when it
is 3 degrees or more below normal (the cold-wave threshold of the report). The map shows, over land, how many nights
of the case each place is that cold; the same counts give the regions in words (share of each region's area with at
least one such night), so the words and the picture tell one story.

Light paper style (Fahad 11 Dec 2026): cream land, pale blue sea, dark coasts; data words in English, place names in
Arabic (Fahad 29 Nov 2026); no title box (legend strip only).
"""
import json
import math
import os
from datetime import date, datetime, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
EXTENT = (34.0, 56.5, 15.5, 32.6)       # west, east, south, north
ANOM = -3.0                             # a cold night: 3 degrees or more below normal
MAXD = 8
BG, SEA, LAND = "#faf8f3", "#dde9f2", "#f3ecd3"
COAST, INK, MUTED = "#222222", "#1d1d1d", "#5f6670"
# 1, 2, 3, 4, 5+ nights: pale to deep blue
COLS = ["#a7c7ec", "#6fa3dc", "#3f7cc4", "#24569c", "#122f63"]
TOWNS = [("طريف", 31.68, 38.65, "e"), ("القريات", 31.33, 37.34, "w"), ("عرعر", 30.98, 41.04, "e"),
         ("سكاكا", 29.97, 40.21, "w"), ("رفحاء", 29.63, 43.50, "e"), ("حفر الباطن", 28.43, 45.96, "e"),
         ("تبوك", 28.38, 36.57, "e"), ("حائل", 27.52, 41.69, "e"), ("العلا", 26.62, 37.92, "e"),
         ("بريدة", 26.33, 43.97, "e"), ("الدمام", 26.43, 50.10, "w"), ("الأحساء", 25.38, 49.59, "e"),
         ("المدينة", 24.47, 39.61, "e"), ("الرياض", 24.71, 46.68, "e"), ("ينبع", 24.09, 38.06, "w"),
         ("جدة", 21.54, 39.17, "w"), ("مكة", 21.42, 39.83, "n"), ("الطائف", 21.27, 40.42, "e"),
         ("الباحة", 20.01, 41.47, "w"), ("بيشة", 20.00, 42.60, "e"), ("وادي الدواسر", 20.46, 44.80, "e"),
         ("أبها", 18.22, 42.50, "e"), ("نجران", 17.49, 44.13, "e"), ("جازان", 16.89, 42.55, "w"),
         ("شرورة", 17.47, 47.11, "e")]
REG_SHORT = {"الحدود الشمالية": "الحدود الشمالية", "الجوف": "الجوف", "تبوك": "تبوك", "حائل": "حائل",
             "القصيم": "القصيم", "الرياض": "الرياض", "الشرقية": "الشرقية", "المدينة المنورة": "المدينة المنورة",
             "مكة المكرمة": "مكة المكرمة", "الباحة": "الباحة", "عسير": "عسير", "جازان": "جازان", "نجران": "نجران"}

_CL = {}


def clim():
    if not _CL:
        z = np.load(os.path.join(HERE, "t2m00_clim.npz"))
        _CL.update(doy=z["doy"], t=z["t"].astype(np.float32), lat=z["lat"], lon=z["lon"])
    return _CL


def normal(d):
    """the ERA5 00 UTC 2 m normal of day d on the 0.25 grid (lat 35..13, lon 32..59), C"""
    C = clim()
    doy = d.timetuple().tm_yday
    k = int(np.argmin(np.abs(C["doy"] - doy)))
    return C["t"][k], C["lat"], C["lon"]


SRC = {}       # the model of the last map: {"ec": IFS cycle or None, "n_ec": days from ECMWF, "n_gfs": days from GFS}


def fetch(cycle, days, gfs_fields=None, log=print):
    """{day: 2 m at 00 UTC on the climatology's grid}, land mask. ECMWF IFS 0.25 (Fahad 16 Dec 2026: «في الموجات
    الباردة خذها من الأوروبي لا الأمريكي مع درجات الحرارة السطحية»), from the newest complete IFS run at or before the
    cycle; GFS 0.25 of the cycle only for a day ECMWF cannot answer (counted in SRC, said under the map)"""
    if gfs_fields is None:
        import daily
        gfs_fields = daily.gfs_fields
    import thermalmap as TM
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    out, land = {}, None
    C = clim()
    ec = None
    try:
        import ecmwf
        ec = ecmwf.latest_full(t0)
    except Exception as e:  # noqa: BLE001
        log("cold map: no ECMWF run found", repr(e)[:120], flush=True)
    SRC.clear()
    SRC.update(ec=ec, n_ec=0, n_gfs=0)
    for d in days:
        vt = datetime(d.year, d.month, d.day, 0)
        if ec:
            try:
                import ecmwf
                fe = int((vt - datetime.strptime(ec, "%Y%m%d%H")).total_seconds() // 3600)
                a, la, lo = TM._cut(ecmwf._at(ec, fe, "2t", "") - 273.15)
                out[d] = _regrid(a, la, lo, C["lat"], C["lon"])
                SRC["n_ec"] += 1
                if land is None:
                    lm, la2, lo2 = TM._cut(ecmwf._field(ec, 0, "lsm", ""))
                    land = _regrid(lm, la2, lo2, C["lat"], C["lon"]) > 0.5
                continue
            except Exception as e:  # noqa: BLE001
                log("cold map: ECMWF 2 m not read, GFS used", d, repr(e)[:120], flush=True)
        fh = int((vt - t0).total_seconds() // 3600)
        if fh < 0 or fh > 384:
            continue
        try:
            a, la, lo = TM._cut(gfs_fields(cycle, fh, res="0p25", fields=TM.T2)["t2"] - 273.15)
            out[d] = _regrid(a, la, lo, C["lat"], C["lon"])
            SRC["n_gfs"] += 1
            if land is None:
                lm, la2, lo2 = TM._cut(gfs_fields(cycle, max(fh, 3), res="0p25", fields=TM.LAND)["land"])
                land = _regrid(lm, la2, lo2, C["lat"], C["lon"]) > 0.5
        except Exception as e:  # noqa: BLE001
            log("cold map: GFS 2 m not read", d, fh, repr(e)[:120], flush=True)
    log(f"cold map: {SRC['n_ec']} days ECMWF {ec}, {SRC['n_gfs']} days GFS", flush=True)
    return out, land


def _regrid(a, la, lo, LA, LO):
    from scipy.interpolate import RegularGridInterpolator
    la, a = (la, a) if la[0] < la[-1] else (la[::-1], a[::-1])
    f = RegularGridInterpolator((la, lo), a, bounds_error=False, fill_value=np.nan)
    g = np.meshgrid(LA, LO, indexing="ij")
    return f((g[0], g[1]))


def count(fs):
    """nights at or below ANOM per grid point, and the deepest anomaly"""
    n, deep = None, None
    for d, f in fs.items():
        nm, _la, _lo = normal(d)
        an = f - nm
        c = (an <= ANOM).astype(np.int16)
        n = c if n is None else n + c
        deep = an if deep is None else np.fmin(deep, an)
    return n, deep


_REG = []


def regions():
    if not _REG:
        from matplotlib.path import Path
        for r in json.load(open(os.path.join(HERE, "sa_regions.json"))):
            g = r["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            _REG.append((r["name"], [Path(np.asarray(p[0])) for p in polys], polys))
    return _REG


_KM = {}


def ksa_mask(lat, lon):
    """grid points inside the Kingdom (union of the 13 regions)"""
    key = (len(lat), len(lon), float(lat[0]), float(lon[0]))
    if key not in _KM:
        g = np.meshgrid(lat, lon, indexing="ij")
        pts = np.c_[g[1].ravel(), g[0].ravel()]
        m = np.zeros(len(pts), bool)
        for _name, paths, _p in regions():
            for p in paths:
                m |= p.contains_points(pts)
        _KM[key] = m.reshape(g[0].shape)
    return _KM[key]


def by_region(n, lat, lon):
    """[(region, share of its land with >= 1 cold night, most nights)] sorted by share"""
    g = np.meshgrid(lat, lon, indexing="ij")
    pts = np.c_[g[1].ravel(), g[0].ravel()]
    out = []
    for name, paths, _ in regions():
        m = np.zeros(len(pts), bool)
        for p in paths:
            m |= p.contains_points(pts)
        if not m.any():
            continue
        v = n.ravel()[m]
        out.append((name, float((v >= 1).mean()), int(v.max())))
    return sorted(out, key=lambda x: -x[1])


def words(rs):
    """the regions in general terms: most of / parts of"""
    most = [REG_SHORT.get(r, r) for r, s, _ in rs if s >= 0.5]
    part = [REG_SHORT.get(r, r) for r, s, _ in rs if 0.1 <= s < 0.5]
    return most, part


def draw(path, n, lat, lon, land, label, width_px=1400):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from scipy.ndimage import zoom, gaussian_filter
    import figures as F
    fam = F._ar_font()
    W, E, S, N = EXTENT
    asp = (N - S) / ((E - W) * math.cos(math.radians((S + N) / 2)))
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * asp + 0.55), dpi=200)
    fig.patch.set_facecolor(BG)
    hk = 0.55 / (width_px / 200 * asp + 0.55)
    ax = fig.add_axes([0, hk, 1, 1 - hk])
    ax.set_facecolor(SEA)
    up = 5
    lf = gaussian_filter(zoom(land.astype(float), up, order=1), 1.6)
    ksa = gaussian_filter(zoom(ksa_mask(lat, lon).astype(float), up, order=1), 1.0)
    nf = gaussian_filter(zoom(np.where(ksa_mask(lat, lon), n, 0).astype(float), up, order=1), 2.2)
    flo = np.linspace(lon[0], lon[-1], lf.shape[1])
    fla = np.linspace(lat[0], lat[-1], lf.shape[0])
    ax.add_patch(plt.Rectangle((W - 1, S - 1), E - W + 2, N - S + 2, color=SEA, zorder=-1))
    ax.contourf(flo, fla, lf, levels=[0.5, 2], colors=[LAND], zorder=0)
    cm = ListedColormap(COLS)
    lev = [0.5, 1.5, 2.5, 3.5, 4.5, 99]
    nrm = BoundaryNorm(lev, cm.N)
    shown = np.where((lf > 0.5) & (ksa > 0.5) & (nf >= 0.5), nf, np.nan)
    ax.contourf(flo, fla, shown, levels=lev, cmap=cm, norm=nrm, alpha=.95, zorder=1)
    cs = ax.contour(flo, fla, lf, levels=[0.5], colors=[COAST], linewidths=[.6], zorder=3)
    try:      # small inland water rings out
        for pth in cs.get_paths():
            pth.vertices = pth.vertices
        segs = [sg for sg in cs.allsegs[0] if len(sg) > 40]
        cs.remove()
        for sg in segs:
            ax.plot(sg[:, 0], sg[:, 1], color=COAST, lw=.6, zorder=3)
    except Exception:  # noqa: BLE001
        pass
    for _name, _paths, polys in regions():
        for p in polys:
            xy = np.asarray(p[0])
            ax.plot(xy[:, 0], xy[:, 1], color="#8a8373", lw=.45, alpha=.7, zorder=2)
    halo = [pe.withStroke(linewidth=2.6, foreground=(1, 1, 1, .85))]
    for nm, la, lo, side in TOWNS:
        if not (W < lo < E and S < la < N):
            continue
        ax.plot(lo, la, "o", ms=3.2, color=INK, mec="#ffffff", mew=.6, zorder=6)
        if side == "n":      # Makkah: above its dot, clear of Taif (Fahad 3 Dec 2026)
            ax.text(lo, la + .14, F._rtl(nm), ha="center", va="bottom", fontsize=8.6, color=INK, family=fam,
                    path_effects=halo, zorder=7)
            continue
        dx, ha = {"e": (.16, "left"), "w": (-.16, "right")}[side]
        ax.text(lo + dx, la, F._rtl(nm), ha=ha, va="center", fontsize=8.6, color=INK, family=fam,
                path_effects=halo, zorder=7)
    ax.set_xlim(W, E)
    ax.set_ylim(S, N)
    ax.set_aspect(1 / math.cos(math.radians((S + N) / 2)))
    ax.axis("off")
    # legend strip under the map
    kx = fig.add_axes([0.05, hk * 0.18, 0.9, hk * 0.62])
    kx.set_xlim(0, 10)
    kx.set_ylim(0, 1)
    kx.axis("off")
    kx.text(0, .5, f"Nights 3°C or more below normal  •  {label}", ha="left", va="center", fontsize=8.2, color=INK,
            family=fam)
    for i, (c, t) in enumerate(zip(COLS, ["1", "2", "3", "4", "5+"])):
        x0 = 5.6 + i * .86
        kx.add_patch(plt.Rectangle((x0, .2), .8, .6, color=c))
        kx.text(x0 + .4, .5, t, ha="center", va="center", fontsize=8.2, color="#ffffff" if i >= 2 else INK,
                family=fam, fontweight="bold")
    fig.savefig(path, dpi=200, facecolor=BG)
    plt.close(fig)
    try:
        from PIL import Image
        Image.open(path).convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT,
                                                 dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


EN_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def build(st, r, out_dir, name="coldmap.png", log=print):
    """the map and its numbers for the case r (thermalreport.read); None when nothing is read"""
    if not r.get("kind") or r["kind"] != "cold" or not r.get("a"):
        return None
    a = r["a"]
    end = r.get("end") or (r.get("b") or a) + timedelta(days=1)
    days = [a + timedelta(days=k) for k in range(min(MAXD, max(1, (end - a).days + 1)))]
    cyc = str((st.get("thermal") or {}).get("cycle") or st.get("cycle") or "")
    if len(cyc) != 10:
        return None
    fs, land = fetch(cyc, days, log=log)
    if not fs or land is None:
        return None
    n, deep = count(fs)
    C = clim()
    lat, lon = C["lat"], C["lon"]
    n = np.where(land, n, 0)
    rs = by_region(n, lat, lon)
    d1, d2 = min(fs), max(fs)
    lab = f"{d1.day} {EN_MON[d1.month - 1]}" + (f" - {d2.day} {EN_MON[d2.month - 1]}" if d2 != d1 else "")
    out = {"days": [d.isoformat() for d in sorted(fs)], "regions": rs, "max": int(n.max()), "img": None,
           "src": dict(SRC)}
    if out_dir:
        fig = os.path.join(out_dir, "fig")
        os.makedirs(fig, exist_ok=True)
        try:
            draw(os.path.join(fig, name), n, lat, lon, land, lab)
            out["img"] = name
        except Exception as e:  # noqa: BLE001
            log("cold map not drawn", repr(e)[:200], flush=True)
    # towns: nights each, for the words
    tn = []
    for nm, la, lo, _s in TOWNS:
        j, i = int(np.argmin(abs(lat - la))), int(np.argmin(abs(lon - lo)))
        tn.append((nm, int(n[j, i]), float(deep[j, i])))
    out["towns"] = sorted(tn, key=lambda x: (-x[1], x[2]))
    return out
