"""Arabian Sea tropical systems (Fahad, 2 Dec 2026: «هذا احد اهم المؤثرات ع طقس الجزيرة.. مثله مثل الاخاديد..
المفترض ما نغفل عنه»).

Every GFS and ECMWF cycle, each model read on its own (never averaged), every 6 hours to 15 days, over the Arabian Sea,
the Gulf of Aden, the southern Red Sea and the seas around (4 S-27 N, 38-92 E):
  1. candidate = local minimum of the mean sea-level pressure (smoothed 1 deg) over sea or within ~1 deg of it;
  2. closed low  = every point of the ring 3 deg round the centre higher than the centre by >= 1 hPa;
  3. spin        = 850 hPa relative vorticity (from u, v) >= 5e-5 /s somewhere within 2 deg of the centre;
  4. warm core   = 300 hPa temperature within 1 deg minus the 5-7 deg ring >= 0.5 K (a tropical system's mark;
                   a cold-core low or a monsoon trough fails it).
Points 1-3 make a «low»; tracks link lows step to step within 3.5 deg (6 h). A track is kept when it lives >= 24 h.
Strength = the strongest 10 m wind within 3 deg, on the Indian (IMD) scale for the North Indian Ocean; the global
models at 0.25-0.5 deg under-read the wind of a small strong core, so the class is the model's, said as such.
For each track: the closest approach to Oman, Yemen (with Socotra) and Jazan (distance, date, the class then), and
whether its moisture reaches the Kingdom's south (PW over 16-20 N, 41-46 E).
"""
import math
import os
import sys
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

BOX = (-4.0, 27.0, 38.0, 92.0)           # south, north, west, east (the genesis belt south and east of the Arabian Sea too)
STEP_H = 6
HOURS = 360
RING_CLOSED = 3.0
CLOSED_HPA = 1.0
VORT_MIN = 5e-5
WARM_K = 0.5
LINK_DEG = 3.5
MIN_LIFE_H = 24
ARAB_EAST = 78.0

# IMD scale (knots, 3-minute mean wind) -> Arabic class
SCALE = [(0, "منطقة ضغط منخفض", 0), (17, "منخفض مداري", 1), (28, "منخفض مداري عميق", 2), (34, "عاصفة مدارية", 3),
         (48, "عاصفة مدارية شديدة", 4), (64, "إعصار", 5), (90, "إعصار شديد جدًا", 6), (120, "إعصار فائق", 7)]

# coast points (lat, lon) per target: the closest approach is to the nearest of them
TARGETS = {
    "oman": ("عُمان", [(16.95, 54.0), (17.5, 55.3), (18.6, 56.6), (19.7, 57.7), (20.7, 58.6), (21.6, 59.4),
                       (22.5, 59.8), (23.6, 58.6), (24.4, 56.8)]),
    "yemen": ("اليمن وسقطرى", [(12.8, 45.0), (13.4, 46.7), (14.0, 48.2), (14.5, 49.1), (15.3, 51.0), (16.2, 52.2),
                              (16.6, 53.0), (12.5, 53.9), (13.3, 43.3), (14.8, 42.95), (15.7, 42.7)]),
    "jazan": ("جازان", [(16.9, 42.55), (17.3, 42.4), (16.6, 42.8)]),
}
KSA_SOUTH = (16.0, 20.0, 41.0, 46.0)


def _hav(la1, lo1, la2, lo2):
    p = math.pi / 180
    a = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(min(1.0, a)))


def scale_of(kt):
    c = SCALE[0]
    for x in SCALE:
        if kt >= x[0]:
            c = x
    return c


# ------------------------------------------------------------------ data
FIELDS = [("p", r":PRMSL:mean sea level:"), ("u8", r":UGRD:850 mb:"), ("v8", r":VGRD:850 mb:"),
          ("t3", r":TMP:300 mb:"), ("u10", r":UGRD:10 m above ground:"), ("v10", r":VGRD:10 m above ground:"),
          ("pw", r":PWAT:entire atmosphere \(considered as a single layer\):"), ("rh7", r":RH:700 mb:"),
          ("w5", r":VVEL:500 mb:")]
EC_PAR = {"p": ("msl", ""), "u8": ("u", "850"), "v8": ("v", "850"), "t3": ("t", "300"), "u10": ("10u", ""),
          "v10": ("10v", ""), "pw": ("tcwv", ""), "rh7": ("r", "700"), "w5": ("w", "500")}

# the Kingdom's regions the Arabian Sea systems reach (Fahad, 2 Dec 2026: «اذا تشكل وحدث اعصار مداري توضح شدته
# وتأثيراته والمناطق المتأثره بالامطار بالسعودية»): (key, name, south, north, west, east)
KSA_REG = [("jazan", "جازان", 16.3, 17.9, 42.0, 43.6), ("asir", "عسير", 17.6, 20.3, 41.8, 44.2),
           ("najran", "نجران وشرورة", 17.0, 19.0, 44.2, 48.0), ("baha", "الباحة", 19.6, 20.5, 41.0, 41.9),
           ("makkah", "مكة المكرمة وجدة والطائف", 20.5, 22.4, 39.2, 41.6), ("rub", "الربع الخالي", 18.5, 22.5, 48.0, 55.0),
           ("riyadh", "الرياض ووادي الدواسر", 20.0, 25.5, 44.2, 48.0), ("east", "الشرقية والأحساء", 22.5, 27.0, 48.0, 51.5)]
# a region is wet from the system's moisture when, for >= 2 frames in a row (12 h), its column holds PW >= 25 mm and at
# least 6 mm above the region's value on the system's first day, RH700 >= 60 % and ascent at 500 hPa (omega <= -0.1
# Pa/s); heavy when PW >= 40 mm with omega <= -0.4: an ingredients reading, never model rain
PW_MIN, PW_UP, RH_MIN, W_MIN, PW_HEAVY, W_HEAVY = 25.0, 6.0, 60.0, -0.1, 40.0, -0.4


def _cut(a):
    """global 0.25 grid (lat 90..-90, lon 0..359.75) -> the box"""
    s, n, w, e = BOX
    i0, i1 = int(round((90 - n) / 0.25)), int(round((90 - s) / 0.25)) + 1
    j0, j1 = int(round(w / 0.25)), int(round(e / 0.25)) + 1
    return np.asarray(a[i0:i1, j0:j1], dtype=np.float64)


def grid():
    s, n, w, e = BOX
    return np.arange(n, s - 0.001, -0.25), np.arange(w, e + 0.001, 0.25)


def read_step(model, cycle, fh):
    if model == "gfs":
        import daily
        f = daily.gfs_fields(cycle, fh, res="0p25", fields=FIELDS)
    else:
        f = {k: _ec_field(cycle, fh, *EC_PAR[k]) for k, _ in FIELDS}
    out = {k: _cut(v) for k, v in f.items()}
    if out["p"].max() > 2000:
        out["p"] = out["p"] / 100.0
    return out


def _ec_field(cycle, fh, par, lev):
    """one IFS field read straight from the bucket (the real IFS cycle, a 6-hourly step it has), outside ecmwf.py's
    shared cache: this reader runs in a thread beside the rest of the night run"""
    import ecmwf
    import pygrib
    url = ecmwf._url_real(cycle, fh)
    it = next(x for x in ecmwf._index(cycle, fh) if x["param"] == par and x.get("levelist", "") == lev)
    g = pygrib.fromstring(ecmwf._get(url + ".grib2", (it["_offset"], it["_offset"] + it["_length"] - 1)))
    a = np.asarray(g.values, dtype=np.float32)
    la = g.latlons()[0][:, 0]
    if la[0] < la[-1]:
        a = a[::-1]
    if float(g.latlons()[1][0, 0]) < 0:
        a = np.roll(a, a.shape[1] // 2, axis=1)
    return a


_LAND = {}


def land():
    if "m" not in _LAND:
        import daily
        c = os.environ.get("TROPIC_LAND_CYCLE") or daily.latest_cycle()
        _LAND["m"] = _cut(daily.gfs_fields(c, 0, res="0p25", fields=[("l", r":LAND:surface:")])["l"]) > 0.5
    return _LAND["m"]


# ------------------------------------------------------------------ detection
def _smooth(a, n=2):
    from scipy.ndimage import uniform_filter
    return uniform_filter(a, size=2 * n + 1, mode="nearest")


def _vort(u, v, lat, lon):
    dy = 0.25 * 111e3
    dx = 0.25 * 111e3 * np.cos(np.radians(lat))[:, None]
    dvdx = np.gradient(v, axis=1) / dx
    dudy = -np.gradient(u, axis=0) / dy        # rows go north -> south
    return dvdx - dudy


def detect(f, lat, lon, landm):
    from scipy.ndimage import minimum_filter, binary_dilation
    p = _smooth(f["p"], 2)
    vo = _vort(_smooth(f["u8"], 2), _smooth(f["v8"], 2), lat, lon)
    seaish = ~landm | binary_dilation(~landm, iterations=4)
    mins = (p == minimum_filter(p, size=17, mode="nearest"))
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    out = []
    for i, j in zip(*np.where(mins)):
        la, lo = lat[i], lon[j]
        if la < BOX[0] + 3 or la > BOX[1] - 1.5 or lo < BOX[2] + 2 or lo > BOX[3] - 3 or not seaish[i, j]:
            continue
        d = np.hypot(LA - la, (LO - lo) * math.cos(math.radians(la)))
        ring = (d > RING_CLOSED - 0.2) & (d < RING_CLOSED + 0.2)
        if not ring.any():
            continue
        closed = float(p[ring].min() - p[i, j])
        if closed < CLOSED_HPA:
            continue
        vmax = float(vo[d <= 2.0].max())
        if vmax < VORT_MIN:
            continue
        warm = float(f["t3"][d <= 1.0].mean() - f["t3"][(d >= 5) & (d <= 7)].mean())
        wind = float(np.hypot(f["u10"], f["v10"])[d <= 3.0].max()) * 1.944
        out.append({"lat": round(float(la), 2), "lon": round(float(lo), 2), "p": round(float(f["p"][i, j]), 1),
                    "closed": round(closed, 1), "depth": round(float(p[ring].mean() - p[i, j]), 1),
                    "vort": round(vmax * 1e5, 1), "warm": round(warm, 1), "kt": round(wind)})
    return out


_SAU = {}


def sau():
    """the Kingdom's outline (Natural Earth 1:50 m); None when unavailable (the boxes are then used alone)"""
    if "g" not in _SAU:
        try:
            import cartopy.io.shapereader as shp
            rd = shp.Reader(shp.natural_earth(resolution="50m", category="cultural", name="admin_0_countries"))
            _SAU["g"] = next(r.geometry for r in rd.records() if r.attributes.get("ADM0_A3") == "SAU")
        except Exception as e:  # noqa: BLE001
            print("tropic: Kingdom outline unavailable:", repr(e)[:100], flush=True)
            _SAU["g"] = None
    return _SAU["g"]


def reg_geom(k):
    """region k's box cut to the Kingdom"""
    from shapely.geometry import box as sbox
    _k, _n, s_, n_, w_, e_ = next(x for x in KSA_REG if x[0] == k)
    g = sbox(w_, s_, e_, n_)
    return g.intersection(sau()) if sau() is not None else g


_RMASK = {}


def reg_masks(lat, lon):
    if not _RMASK:
        import shapely
        LO, LA = np.meshgrid(lon, lat)
        for k, *_b in KSA_REG:
            m = shapely.contains_xy(reg_geom(k), LO, LA)
            _RMASK[k] = m if m.sum() >= 4 else None
    return _RMASK


def reg_stats(f, lat, lon):
    """per Kingdom region (box cut to the Kingdom): PW and RH700 75th percentiles, strong ascent (omega 10th pct)"""
    out = {}
    M = reg_masks(lat, lon)
    for k, _n, s_, n_, w_, e_ in KSA_REG:
        m = M.get(k)
        if m is None:
            m = (lat[:, None] >= s_) & (lat[:, None] <= n_) & (lon[None, :] >= w_) & (lon[None, :] <= e_)
        out[k] = (round(float(np.percentile(f["pw"][m], 75)), 1), round(float(np.percentile(f["rh7"][m], 75))),
                  round(float(np.percentile(f["w5"][m], 10)), 2))
    return out


def ksa_pw(f, lat, lon):
    s, n, w, e = KSA_SOUTH
    m = (lat[:, None] >= s) & (lat[:, None] <= n) & (lon[None, :] >= w) & (lon[None, :] <= e)
    return round(float(f["pw"][m].mean()), 1)


def link(frames):
    """frames: [(fh, [det])] -> tracks [[(fh, det)]]"""
    tracks, live = [], []
    for fh, dets in frames:
        used, nxt = set(), []
        for tr in live:
            last_fh, last = tr[-1]
            if fh - last_fh > 2 * STEP_H:
                continue
            best, bd = None, 9e9
            for k, d in enumerate(dets):
                if k in used:
                    continue
                dd = math.hypot(d["lat"] - last["lat"], (d["lon"] - last["lon"]) * math.cos(math.radians(d["lat"])))
                if dd < LINK_DEG * (fh - last_fh) / STEP_H and dd < bd:
                    best, bd = k, dd
            if best is not None:
                used.add(best)
                tr.append((fh, dets[best]))
                nxt.append(tr)
            else:
                tracks.append(tr)
        for k, d in enumerate(dets):
            if k not in used:
                nxt.append([(fh, d)])
        live = nxt
    tracks += live
    return [t for t in tracks if t[-1][0] - t[0][0] >= MIN_LIFE_H]


def impact(pts, regs, t0):
    """the Kingdom regions wet from the system's moisture, from its first step to 72 h after its last"""
    f0, f1 = pts[0]["fh"], pts[-1]["fh"] + 72
    hs = [h for h in sorted(regs) if f0 <= h <= f1]
    if not hs:
        return []
    out = []
    for k, name, *_b in KSA_REG:
        base = regs[hs[0]][k][0]
        wet = [h for h in hs if regs[h][k][0] >= PW_MIN and regs[h][k][0] - base >= PW_UP
               and regs[h][k][1] >= RH_MIN and regs[h][k][2] <= W_MIN]
        runs, cur = [], []
        for h in wet:
            if cur and h - cur[-1] > STEP_H:
                runs.append(cur)
                cur = []
            cur.append(h)
        if cur:
            runs.append(cur)
        runs = [r for r in runs if len(r) >= 2]
        if not runs:
            continue
        hh = [h for r in runs for h in r]
        heavy = any(regs[h][k][0] >= PW_HEAVY and regs[h][k][2] <= W_HEAVY for h in hh)
        out.append({"k": k, "name": name, "from": (t0 + timedelta(hours=hh[0])).strftime("%Y-%m-%dT%H"),
                    "to": (t0 + timedelta(hours=hh[-1])).strftime("%Y-%m-%dT%H"), "frames": len(hh),
                    "pw": max(regs[h][k][0] for h in hh), "rise": round(max(regs[h][k][0] for h in hh) - base, 1),
                    "heavy": heavy})
    return out


def summarize(tr, cycle, pw_series, regs=None):
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    pts = []
    for fh, d in tr:
        c = scale_of(d["kt"])
        pts.append({**d, "fh": fh, "t": (t0 + timedelta(hours=fh)).strftime("%Y-%m-%dT%H"), "cls": c[2]})
    peak = max(pts, key=lambda x: (x["kt"], -x["p"]))
    warm_share = sum(1 for x in pts if x["warm"] >= WARM_K) / len(pts)
    near = {}
    for k, (name, coast) in TARGETS.items():
        best = None
        for x in pts:
            dk = min(_hav(x["lat"], x["lon"], a, b) for a, b in coast)
            if best is None or dk < best[0]:
                best = (dk, x)
        near[k] = {"name": name, "km": round(best[0] / 10) * 10, "t": best[1]["t"], "cls": best[1]["cls"],
                   "kt": best[1]["kt"]}
    tropical = warm_share >= 0.5 or peak["cls"] >= 1
    pws = [pw_series[x["fh"]] for x in pts if x["fh"] in pw_series]
    return {"start": pts[0]["t"], "end": pts[-1]["t"], "peak": {k: peak[k] for k in ("t", "lat", "lon", "p", "kt", "cls",
                                                                                         "vort", "warm")},
            "peak_name": SCALE[peak["cls"]][1], "warm_share": round(warm_share, 2), "tropical": tropical,
            "near": near, "ksa_pw_max": max(pws) if pws else None, "track": pts,
            "open_end": pts[-1]["fh"] >= HOURS - 2 * STEP_H, "from_start": pts[0]["fh"] == 0,
            "ksa": impact(pts, regs, t0) if regs and (warm_share >= 0.5 or peak["cls"] >= 1) else []}


def run_model(model, cycle, hours=HOURS, workers=8):
    lat, lon = grid()
    landm = land()
    fhs = list(range(0, hours + 1, STEP_H))

    def one(fh):
        try:
            f = read_step(model, cycle, fh)
        except Exception as e:  # noqa: BLE001
            print("tropic", model, cycle, fh, "failed:", repr(e)[:120], flush=True)
            return fh, None, None, None
        return fh, detect(f, lat, lon, landm), (ksa_pw(f, lat, lon), reg_stats(f, lat, lon)), f

    keep = {}
    frames, pw, regs, missing = [], {}, {}, []
    todo = fhs
    for rnd in range(4):          # the IFS bucket answers 503 in bursts: unread steps are tried again, fewer at once
        missing = []
        with ThreadPoolExecutor(max(1, workers >> rnd)) as ex:
            for fh, dets, kp, f in ex.map(one, todo):
                if dets is None:
                    missing.append(fh)
                    continue
                frames.append((fh, dets))
                pw[fh], regs[fh] = kp
                keep[fh] = {"p": f["p"].astype(np.float32)}
        if not missing:
            break
        todo = missing
        print("tropic", model, cycle, "round", rnd + 1, "unread steps:", len(missing), flush=True)
    frames.sort()
    # a system that never comes west of 78 E (the Bay of Bengal, east of Sri Lanka) is not ours
    tracks = [summarize(t, cycle, pw, regs) for t in link(frames) if min(d["lon"] for _, d in t) <= ARAB_EAST]
    tracks.sort(key=lambda x: -x["peak"]["kt"])
    # a model with too many unread steps says «not read», never «no system» (a gap can hide a track)
    return {"model": model, "cycle": cycle, "hours": max(pw) if pw else 0, "systems": tracks, "missing": missing,
            "ok": len(missing) <= len(fhs) // 10,
            "ksa_pw": [[h, pw[h]] for h in sorted(pw)]}, keep


def ec_cycle_for(gfs_cycle):
    import ecmwf
    t = datetime.strptime(gfs_cycle, "%Y%m%d%H")
    return ecmwf.latest_full(t)


if __name__ == "__main__":
    import daily
    gc = sys.argv[1] if len(sys.argv) > 1 else daily.maps_cycle()
    out = {}
    for m, c in (("gfs", gc), ("ecmwf", ec_cycle_for(gc))):
        r, _ = run_model(m, c)
        out[m] = r
        print(m, c, json.dumps([{k: s[k] for k in ("start", "end", "peak", "peak_name", "warm_share", "near")}
                                 for s in r["systems"]], ensure_ascii=False, indent=1))
    json.dump(out, open(os.environ.get("TROPIC_OUT", "/tmp/tropic.json"), "w"), ensure_ascii=False)


# ------------------------------------------------------------------ map
COL = {"gfs": "#5fb4ff", "ecmwf": "#ffb347"}
CLS_COL = ["#9aa4ad", "#7fd1ff", "#4fe3a8", "#ffe066", "#ffb347", "#ff7a59", "#ff4d6d", "#c77dff"]
PLACES = [("عُمان", 20.5, 56.6), ("اليمن", 15.6, 47.2), ("الصومال", 8.0, 46.5), ("الهند", 21.0, 76.2),
          ("باكستان", 26.0, 66.0), ("بحر العرب", 14.0, 63.0), ("خليج عدن", 12.3, 48.6), ("سقطرى", 13.2, 53.9),
          ("جازان", 17.4, 43.0), ("السعودية", 22.0, 46.5)]


def draw(path, res, p_field=None, when="", width_px=1600):
    """res = {"gfs": run, "ecmwf": run}; p_field = MSLP (box grid) drawn as thin contours (the strongest system's
    peak, from the first model that has one)"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import figures
    fam = figures._ar_font()
    s, n, w, e = -4.0, 27.0, 40.0, 82.0
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * (n - s) / (e - w)), dpi=200, facecolor="#171717")
    ax = fig.add_axes([0, 0, 1, 1], projection=ccrs.PlateCarree())
    ax.set_extent([w, e, s, n], ccrs.PlateCarree())
    ax.set_facecolor("#10151b")
    try:
        import cartopy.feature as cf
        ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#262a2f", edgecolor="none", zorder=0)
        ax.coastlines(resolution="50m", linewidth=0.6, color="#6b7682", zorder=2)
        ax.add_feature(cf.BORDERS.with_scale("50m"), linewidth=0.35, edgecolor="#4d5660", zorder=2)
    except Exception as ex:  # noqa: BLE001
        print("coastlines unavailable:", str(ex)[:80])
    lat, lon = grid()
    if p_field is not None:
        cs = ax.contour(lon, lat, _smooth(p_field, 1), levels=np.arange(990, 1022, 2), colors="#c9d1d9",
                        linewidths=0.45, alpha=0.55, transform=ccrs.PlateCarree(), zorder=3)
        ax.clabel(cs, fontsize=5, fmt="%d", colors="#c9d1d9")
    for nm, la, lo in PLACES:
        ax.text(lo, la, nm, family=fam, fontsize=9.5, color="#8b949e", ha="center", va="center", zorder=4,
                transform=ccrs.PlateCarree())
    # the Kingdom regions its moisture reaches with ascent (filled in the model's colour; denser where heavy)
    for m in ("gfs", "ecmwf"):
        sm = _main(res.get(m) or {})
        for x in (sm or {}).get("ksa") or []:
            ax.add_geometries([reg_geom(x["k"])], ccrs.PlateCarree(), fc=COL[m], alpha=0.34 if x["heavy"] else 0.2,
                              ec="none", zorder=3)
    for m in ("gfs", "ecmwf"):
        r = res.get(m)
        if not r:
            continue
        for sysm in r["systems"]:
            tr = sysm["track"]
            xs, ys = [x["lon"] for x in tr], [x["lat"] for x in tr]
            ax.plot(xs, ys, color=COL[m], lw=1.6, alpha=0.9, zorder=5, transform=ccrs.PlateCarree())
            ax.scatter(xs, ys, s=[8 + 6 * x["cls"] for x in tr], c=[CLS_COL[x["cls"]] for x in tr],
                       edgecolors=COL[m], linewidths=0.5, zorder=6, transform=ccrs.PlateCarree())
            last = None
            for x in tr:
                if x["t"][11:13] == "12" and (last is None or math.hypot(x["lat"] - last[0], x["lon"] - last[1]) > 1.6):
                    last = (x["lat"], x["lon"])
                    ax.text(x["lon"] + 0.35, x["lat"] + 0.3, x["t"][8:10] + "/" + x["t"][5:7], fontsize=7.5,
                            color=COL[m], zorder=7, transform=ccrs.PlateCarree())
    # legend (data in English)
    y = 0.965
    for m, lab in (("gfs", "GFS"), ("ecmwf", "ECMWF")):
        r = res.get(m)
        txt = f"{lab} {r['cycle'][6:8]}/{r['cycle'][4:6]} {r['cycle'][8:10]}Z" if r else f"{lab}: n/a"
        if r and not r["systems"]:
            txt += "  (no system)"
        fig.text(0.015, y, "—  " + txt, color=COL[m], fontsize=9, ha="left", va="top",
                 bbox=dict(boxstyle="round,pad=0.3", fc=(0.06, 0.07, 0.09, 0.8), ec="none"))
        y -= 0.05
    labs = ["Low", "Depression", "Deep dep.", "Cyc. storm", "Severe CS", "Cyclone", "V. severe", "Super"]
    for k, lab in enumerate(labs[:6]):
        fig.text(0.015 + 0.105 * k, 0.03, "●", color=CLS_COL[k], fontsize=10, ha="left", va="bottom")
        fig.text(0.033 + 0.105 * k, 0.032, lab, color="#c9d1d9", fontsize=7.5, ha="left", va="bottom")
    if any(((_main(res.get(m) or {}) or {}).get("ksa")) for m in ("gfs", "ecmwf")):
        fig.text(0.985, 0.03, "■", color=COL["gfs"], alpha=0.6, fontsize=10, ha="right", va="bottom")
        fig.text(0.968, 0.032, "KSA regions reached: moisture + ascent", color="#c9d1d9", fontsize=7.5, ha="right",
                 va="bottom")
    if when:
        fig.text(0.985, 0.965, when, color="#c9d1d9", fontsize=8.5, ha="right", va="top")
    figures._mark(fig)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)


# ------------------------------------------------------------------ nightly / maps-refresh entry
NEAR_KM = 500        # «تقترب»: within this of a coast the report raises it (section 1 line, section 6 factor)
CLOSE_KM = 300       # «يقترب جدًا / قد يبلغ الساحل»
PW_RISE = 5.0        # mm over the southern Kingdom above its first-day value: its moisture is reaching us


def _mk(t):
    """'2026-12-15T12' (UTC) -> Makkah date"""
    return (datetime.strptime(t, "%Y-%m-%dT%H") + timedelta(hours=3)).date()


def _main(r):
    """the model's main system: tropical ones first, then the strongest"""
    ss = [s for s in r.get("systems") or [] if s["tropical"]]
    return max(ss, key=lambda s: (s["peak"]["cls"], s["peak"]["kt"], -min(v["km"] for v in s["near"].values())),
               default=None)


def _agree(a, b):
    if not a or not b:
        return False
    ta, tb = datetime.strptime(a["peak"]["t"], "%Y-%m-%dT%H"), datetime.strptime(b["peak"]["t"], "%Y-%m-%dT%H")
    return (_hav(a["peak"]["lat"], a["peak"]["lon"], b["peak"]["lat"], b["peak"]["lon"]) <= 800
            and abs((ta - tb).total_seconds()) <= 72 * 3600)


def run(gfs_cycle, out_fig_dir=None, log=print, ec_cycle=None):
    """both models, each alone; returns st["tc"] and draws fig/tc_00.png"""
    t0 = datetime.strptime(gfs_cycle, "%Y%m%d%H")
    if ec_cycle is None:
        import ecmwf
        ec_cycle = ecmwf.latest_full(t0)
    os.environ.setdefault("TROPIC_LAND_CYCLE", gfs_cycle)
    res, keep = {}, {}
    for m, c in (("gfs", gfs_cycle), ("ecmwf", ec_cycle)):
        if not c:
            log("tropic:", m, "no cycle")
            continue
        try:
            res[m], keep[m] = run_model(m, c)
            log("tropic:", m, c, "systems", len(res[m]["systems"]), "unread", len(res[m]["missing"]))
        except Exception as e:  # noqa: BLE001
            log("tropic:", m, c, "failed", repr(e)[:200])
    for m in res:                 # the page carries the track only for the systems it shows
        res[m]["systems"] = res[m]["systems"][:3]
    out = {"cycle": gfs_cycle, "ec_cycle": ec_cycle, "models": res,
           "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    out.update(verdict(out))
    if out_fig_dir:
        try:
            os.makedirs(out_fig_dir, exist_ok=True)
            p_field, when = None, ""
            for m in ("gfs", "ecmwf"):
                s = _main(res.get(m) or {})
                if s:
                    fh = next(x["fh"] for x in s["track"] if x["t"] == s["peak"]["t"])
                    if fh in keep.get(m, {}):
                        p_field = keep[m][fh]["p"]
                        when = f"MSLP (hPa): {'GFS' if m == 'gfs' else 'ECMWF'} at peak " \
                               f"{s['peak']['t'][8:10]}/{s['peak']['t'][5:7]} {s['peak']['t'][11:13]}Z"
                    break
            if p_field is None and keep.get("gfs"):
                p_field, when = keep["gfs"][min(keep["gfs"])]["p"], "MSLP (hPa): GFS now"
            draw(os.path.join(out_fig_dir, "tc_00.png"), res, p_field, when)
            out["fig"] = True
        except Exception as e:  # noqa: BLE001
            log("tropic: map failed", repr(e)[:200])
    return out


def verdict(tc):
    """the Arabic lines the page and the report share: one per model, then the joint reading"""
    from sa_geo import ar, ar_date
    res = tc.get("models") or {}
    NAME = {"gfs": "الأمريكي", "ecmwf": "الأوروبي"}
    lines, alert, near_min = {}, None, None
    wet_any = False
    mains = {m: _main(res.get(m) or {}) for m in ("gfs", "ecmwf")}
    for m in ("gfs", "ecmwf"):
        r = res.get(m)
        if not r or not r.get("ok", True):
            lines[m] = f"{NAME[m]}: لم يُقرأ كاملًا في هذه الدورة، فلا يُحكم بغياب حالة."
            continue
        s = mains[m]
        if not s:
            lines[m] = f"{NAME[m]}: لا منخفض مداري مغلق في بحر العرب وما حوله خلال ١٥ يومًا."
            continue
        a, pk = _mk(s["start"]), s["peak"]
        k = min(s["near"], key=lambda q: s["near"][q]["km"])
        nr = s["near"][k]
        t = (f"{NAME[m]}: {'حالة قائمة الآن' if s['from_start'] else 'تتكوّن حالة قرابة ' + ar_date(a, False)}"
             f" قرب {ar(abs(round(s['track'][0]['lat'])))}° {'شمالًا' if s['track'][0]['lat'] >= 0 else 'جنوبًا'} "
             f"و{ar(round(s['track'][0]['lon']))}° شرقًا، تبلغ ذروتها درجة {SCALE[pk['cls']][1]} "
             f"({ar(round(pk['p']))} هكتوباسكال، ورياح نحو {ar(pk['kt'])} عقدة) قرابة {ar_date(_mk(pk['t']), False)}. "
             f"أقرب اقتراب من {nr['name']} نحو {ar(nr['km'])} كم قرابة {ar_date(_mk(nr['t']), False)}"
             + ("، وتبقى بعد نهاية التوقع" if s["open_end"] else "") + ".")
        t += " " + ksa_text(s)
        lines[m] = t.strip()
        if s.get("ksa"):
            wet_any = True
        dk = min(v["km"] for v in s["near"].values())
        if near_min is None or dk < near_min[0]:
            near_min = (dk, m, k, nr)
    both = mains["gfs"] and mains["ecmwf"]
    agree = _agree(mains["gfs"], mains["ecmwf"])
    if both and agree:
        joint = "يتفق النموذجان على الحالة وموضعها تقريبًا، فالثقة أعلى."
    elif both:
        joint = "يرى النموذجان حالتين مختلفتين في الموضع أو التوقيت، فالثقة ضعيفة."
    elif mains["gfs"] or mains["ecmwf"]:
        m1 = "gfs" if mains["gfs"] else "ecmwf"
        joint = f"ينفرد {NAME[m1]} بالحالة والآخر لا يراها، فالثقة ضعيفة حتى يتفقا."
    else:
        joint = "لا حالة مدارية في بحر العرب خلال ١٥ يومًا في النموذجين."
    # the southern Kingdom's moisture (PW over 16-20 N, 41-46 E) when a system is on
    pw_rise = {}
    for m in ("gfs", "ecmwf"):
        r = res.get(m) or {}
        if mains[m] and r.get("ksa_pw"):
            v = [x[1] for x in r["ksa_pw"]]
            pw_rise[m] = round(max(v) - v[0], 1)
    wet = {m: (mains[m] or {}).get("ksa") or [] for m in ("gfs", "ecmwf")}
    if near_min and (near_min[0] <= NEAR_KM or wet_any):
        dk, m, k, nr = near_min
        alert = (f"في بحر العرب {SCALE[nr['cls']][1]} " + (f"قد يبلغ سواحل {nr['name']}، إذ يقترب منها إلى" if dk <= CLOSE_KM
                 else f"يقترب من {nr['name']} إلى") + f" نحو {ar(nr['km'])} كم قرابة {ar_date(_mk(nr['t']), False)} بحسب {NAME[m]}")
        if near_min[0] > NEAR_KM:      # far from the coasts but its moisture reaches the Kingdom
            alert = (f"في بحر العرب {SCALE[nr['cls']][1]} على بعد نحو {ar(nr['km'])} كم من {nr['name']} "
                     f"قرابة {ar_date(_mk(nr['t']), False)} بحسب {NAME[m]}")
        w_ = wet[m] or next((v for v in wet.values() if v), [])
        if w_:
            alert += "، وتصل رطوبته إلى " + "، و".join(x["name"] for x in w_[:4])
            if all(wet.values()):
                alert += " في النموذجين"
        alert += "."
    return {"lines": lines, "joint": joint, "alert": alert, "pw_rise": pw_rise, "wet": wet,
            "near_km": near_min[0] if near_min else None}


def ksa_text(s, who=""):
    """the effect on the Kingdom of one system: where its moisture meets ascent, when, and how strong"""
    from sa_geo import ar_date
    w = s.get("ksa") or []
    if not w:
        return "ولا تجتمع رطوبتها مع رفع فوق السعودية في هذه الدورة."
    parts = []
    for x in w[:5]:
        a, b = _mk(x["from"]), _mk(x["to"])
        when = f"قرابة {ar_date(a, False)}" if a == b else f"من {ar_date(a, False)} إلى {ar_date(b, False)}"
        parts.append(f"{x['name']} {when}" + (" وقد تكون غزيرة" if x["heavy"] else ""))
    return "وتصل رطوبتها إلى السعودية مع رفع: أمطار محتملة على " + "، و".join(parts) + "."


# ------------------------------------------------------------------ report pieces (report6)
def indicator_row(tc):
    """section 4 row: المؤشر | القيمة | التغير المتوقع | الدلالة | التأثير | حدود الدلالة"""
    if not tc or not tc.get("models"):
        return None
    lines = tc.get("lines") or {}
    val = " ".join(lines.get(m, "") for m in ("gfs", "ecmwf")).strip()
    return ["الحالات المدارية في بحر العرب", val or "—", tc.get("joint") or "—",
            "المنخفض المداري يدفع رطوبة بحر العرب نحو اليمن وعُمان وجنوب المملكة، وقد يغذي الأخدود القادم",
            tc.get("alert") or "بعيدة عن المملكة في هذه الدورة",
            "النماذج العالمية تضعّف رياح القلب الصغير أو تضخّمها في المدى البعيد، والمسار بعد الأسبوع الأول ضعيف الثقة"]


def factor_row(tc):
    """section 6 row when a system nears the Peninsula: العامل | الوضع | الأساسي | البديل | الأثر"""
    if not tc or not tc.get("alert"):
        return None
    return ["حالة مدارية في بحر العرب", tc["alert"], "تبقى في البحر وتدفع رطوبتها نحو اليمن وجنوب المملكة",
            "تنحرف شمالًا نحو عُمان وتلتقي أخدودًا فتتسع الأمطار", "رطوبة أعلى جنوب المملكة وقد تبلغ جازان وعسير"]
