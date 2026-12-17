"""The upper jet and where it lifts the air, for the «الرياح» tab (Fahad, 5 Dec 2026, after Jason Nicholls' GFS 500 hPa
wind map of the 29 Nov - 2 Dec case: «الرفع أمام اللون الأخضر مباشرة ... لو أردنا إضافة الخريطة لصفحتنا»; «نعم»).

One dark map every 3 hours (Makkah time) for 16 days, GFS 0.25:
  - jet speed at 250 hPa, shaded in greens from 40 m/s (the jet core is near 200-250 hPa; at 500 only its lower edge shows);
  - upper divergence = mean of 200, 250 and 300 hPa, smoothed (~1 deg): divergence aloft means air is pulled out of
    the column, so it rises beneath (red, «lift»); convergence aloft means it sinks (blue, «sink»). 500 hPa is near
    the level of no divergence, so the lift is not read there;
  - 500 hPa heights as thin lines (the trough and the upper low, as in the expert's map); Arabic place names.
Lift aloft alone is not rain: moisture and instability below decide (the report's doctrine). The page line names the
Kingdom regions under lift / sink in that frame.

run(gfs_fields, cycle, out_fig) -> dict for mjo.json["jet"]: {days, rows[k]{d, hours[{h, up, dn, v}]}, hourly, extent}
frames fig/jet_KK_HH.webp.
"""
import os
from datetime import datetime, timedelta

import numpy as np

EXTENT = (2.0, 64.0, 8.0, 48.0)            # Italy and the Mediterranean to the Gulf and the Arabian Sea
CUT = (4.0, 52.0, 358.0 - 360, 68.0)       # south, north, west, east of the data read
HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
DAYS = 16
LEVELS = (200, 250, 300)
FIELDS = ([(f"u{p}", rf":UGRD:{p} mb:") for p in LEVELS] + [(f"v{p}", rf":VGRD:{p} mb:") for p in LEVELS]
          + [("z500", r":HGT:500 mb:")])
try:   # our identity (mapid.py, 17 Dec 2026) paints the land from the land mask
    import mapid as _MI
    if _MI.ON:
        FIELDS = FIELDS + [("land", r":LAND:surface:")]
except Exception:  # noqa: BLE001
    _MI = None
DIV_ON = 1.0          # 1e-5 /s: a grid point lifts / sinks from this divergence ...
SHARE_ON = 0.2        # ... and a region is named when a fifth of it does
DIV_MAX = 4.0
# Kingdom regions (lat south, north, lon west, east) for the line under the map
REGIONS = [("الشمال", 27.0, 32.2, 35.0, 44.5), ("الغربية", 20.0, 26.5, 37.5, 42.0), ("الوسطى", 22.5, 27.5, 42.0, 48.0),
           ("الشرقية", 22.0, 28.5, 48.0, 55.5), ("الجنوب", 16.5, 20.5, 41.0, 45.5)]
PLACES = [("مكة", 21.42, 39.83, "e"), ("جدة", 21.54, 39.17, "w"), ("المدينة", 24.47, 39.61, "w"),
          ("تبوك", 28.38, 36.57, "w"), ("حائل", 27.52, 41.69, "e"), ("الرياض", 24.71, 46.68, "e"),
          ("الدمام", 26.43, 50.10, "w"), ("أبها", 18.22, 42.50, "e"), ("الكويت", 29.37, 47.98, "e"),
          ("بغداد", 33.31, 44.36, "e"), ("الدوحة", 25.29, 51.53, "e"), ("القاهرة", 30.04, 31.24, "w"),
          ("روما", 41.90, 12.50, "e"), ("مسقط", 23.59, 58.41, "e")]
# jet speed (m/s): nothing under 40, then greens (the strong core, as on the expert's map); no red/orange (lift's colours)
SPEED = [(40, "#2c5a46", .45), (50, "#2f8a4c", .62), (60, "#43b54f", .78), (70, "#86d957", .88), (80, "#d4f29a", .95)]
SPEED_MAX = 90
BG = "#171717"
# lift / sink aloft: blue .. see-through .. red (colour, alpha)
DV = [(0.0, "#6fb6ff", .9), (0.2, "#3d86e0", .78), (0.34, "#2a5296", .42), (0.375, "#000000", 0.0),
      (0.625, "#000000", 0.0), (0.66, "#b3321f", .45), (0.8, "#ef4a2e", .8), (1.0, "#ff9a6b", .92)]   # clear inside ±DIV_ON
import mapstyle as _MS
if _MS.LIGHT:   # Dr. Khalid's light paper (Fahad 11 Dec 2026): pale to deep greens, darker = faster
    SPEED = [(40, "#cfeccb", .8), (50, "#98d593", .85), (60, "#57b663", .9), (70, "#258a3d", .92), (80, "#0c5523", .95)]
    DV = [(0.0, "#0b3d7a", .9), (0.2, "#2f6db5", .75), (0.34, "#8fbfe6", .45), (0.375, "#ffffff", 0.0),
          (0.625, "#ffffff", 0.0), (0.66, "#ffffff", 0.0), (0.8, "#ffffff", 0.0), (1.0, "#ffffff", 0.0)]
    # no lift / sink shading at all (Fahad 11 Dec 2026: «اللون الاحمر احذفه.. أستطيع قراءة خطوط الكنتور في طبقة
    # 500»، ثم «حتى الأزرق احذفه»): the jet greens and the 500 hPa heights only
SHOW_DIV = not _MS.LIGHT
# the lift places again without colour (Fahad 12 Dec 2026, «اماكن الرفع»): a soft grey dotted fill and a dashed ink
# edge where the upper divergence is DIV_ON or more; False hides them (green and 500 heights only)
LIFT_INK = _MS.LIGHT
SHOW_NAMES = False   # no city names on the jet map (Fahad 12 Dec 2026: «احذف اسماء المدن لا احتاجها»)
_G = {}


def _cut(f):
    """the box of the data (lon 0..359 rolled to -2..68), lat descending"""
    lat = np.linspace(90, -90, 721)
    lon = np.arange(1440) * 0.25
    s, n, w, e = CUT
    j = (lat >= s) & (lat <= n)
    lon2 = np.where(lon > 180, lon - 360, lon)
    order = np.argsort(lon2)
    lo = lon2[order]
    i = (lo >= w) & (lo <= e)
    return {k: v[j][:, order][:, i] for k, v in f.items()}, lat[j], lo[i]


def divergence(u, v, lat, lon):
    """horizontal divergence on the sphere (1/s), lat descending"""
    R = 6.371e6
    phi = np.radians(lat)[:, None]
    dlam = np.radians(lon[1] - lon[0])
    dphi = np.radians(lat[1] - lat[0])        # negative: lat descending
    dudx = np.gradient(u, axis=1) / dlam / (R * np.cos(phi))
    dvcos = np.gradient(v * np.cos(phi), axis=0) / dphi / (R * np.cos(phi))
    return dudx + dvcos


def measure(f, lat, lon):
    from scipy.ndimage import gaussian_filter
    div = np.mean([divergence(f[f"u{p}"], f[f"v{p}"], lat, lon) for p in LEVELS], axis=0) * 1e5
    div = gaussian_filter(div, 4)                           # ~1 deg: the synoptic pattern, not the grid noise
    spd = gaussian_filter(np.hypot(f["u250"], f["v250"]), 2)
    up, dn = [], []
    for name, s, n, w, e in REGIONS:
        m = ((lat >= s) & (lat <= n))[:, None] & ((lon >= w) & (lon <= e))[None, :]
        a, b = float(np.mean(div[m] >= DIV_ON)), float(np.mean(div[m] <= -DIV_ON))
        if a >= SHARE_ON and a >= b:
            up.append([name, round(a * 100)])
        elif b >= SHARE_ON:
            dn.append([name, round(b * 100)])
    up.sort(key=lambda r: -r[1])
    dn.sort(key=lambda r: -r[1])
    box = ((lat >= 12) & (lat <= 36))[:, None] & ((lon >= 25) & (lon <= 60))[None, :]
    return div, spd, {"up": up, "dn": dn, "v": int(round(float(np.max(spd[box]))))}


def draw(path, lat, lon, f, div, spd, when=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib import patheffects as pe
    from matplotlib.colors import LinearSegmentedColormap, ListedColormap, BoundaryNorm, to_rgba
    from scipy.ndimage import zoom
    import mapstyle as MS
    import figures
    pc = ccrs.PlateCarree()
    fig, ax = MS.frame(EXTENT, width_px=1400)
    ext = [lon[0], lon[-1], lat[-1], lat[0]]
    # jet speed, banded like the expert's map
    lv = [s for s, _, _ in SPEED] + [200]
    cm = ListedColormap([to_rgba(c, a) for _, c, a in SPEED])
    ax.contourf(lon, lat, spd, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N), transform=pc, zorder=1,
                antialiased=True)
    # lift / sink aloft, see-through in the middle
    dv = DV
    dcm = LinearSegmentedColormap.from_list("lift", [(p, (*to_rgba(c)[:3], a)) for p, c, a in dv], N=256)
    d = np.clip(div, -DIV_MAX, DIV_MAX)
    if SHOW_DIV:
        ax.imshow(zoom(d, 2, order=1), extent=ext, origin="upper", cmap=dcm, vmin=-DIV_MAX, vmax=DIV_MAX,
                  interpolation="bilinear", transform=pc, zorder=2)
    elif LIFT_INK:
        import matplotlib as _mpl
        _mpl.rcParams["hatch.color"] = (0.15, 0.15, 0.15, 0.55)
        _mpl.rcParams["hatch.linewidth"] = 0.6
        ax.contourf(lon, lat, d, levels=[DIV_ON, 99], colors=[(0.2, 0.2, 0.2, 0.10)], hatches=["...."],
                    transform=pc, zorder=2)
        ax.contour(lon, lat, d, levels=[DIV_ON], colors=["#1d1d1d"], linewidths=0.9, linestyles=[(0, (4, 2.5))],
                   alpha=0.8, transform=pc, zorder=2)
    # jet direction: faint streamlines where the wind is 40 m/s or more
    u, v = f["u250"].copy(), f["v250"].copy()
    u[spd < 40], v[spd < 40] = np.nan, np.nan
    st = 4
    ax.streamplot(lon[::st], lat[::-st], u[::-st, ::st], v[::-st, ::st], density=1.6, color=(.1, .1, .1, .45) if MS.LIGHT else (1, 1, 1, .38),
                  linewidth=0.6, arrowsize=0.7, transform=pc, zorder=3)
    # 500 hPa heights (dam), every 6
    z = f["z500"] / 10.0
    cs = ax.contour(lon, lat, z, levels=np.arange(500, 600, 6), colors="#333333" if MS.LIGHT else "#e9edf1", linewidths=0.6, alpha=0.55,
                    transform=pc, zorder=4)
    fp, fb = MS.fonts()
    for t in ax.clabel(cs, fmt="%d", fontsize=6.5, inline=True, inline_spacing=2):
        t.set_color("#333333" if MS.LIGHT else "#cfd6dd")
        t.set_fontproperties(fp)
        t.set_fontsize(6.5)
    MS.overlay(ax, cities=False, grid=False)
    halo = [pe.withStroke(linewidth=2.6, foreground=(1, 1, 1, .85) if MS.LIGHT else (0, 0, 0, .8))]
    w, e, s, n = EXTENT
    for name, y, x, side in (PLACES if SHOW_NAMES else []):
        if not (w < x < e and s < y < n):
            continue
        ax.plot([x], [y], marker="o", markersize=4.2, color="#ffffff", markeredgecolor="#111111", markeredgewidth=.7,
                transform=pc, zorder=8)
        dx = 0.6 if side == "e" else -0.6
        ax.text(x + dx, y, figures._rtl(name), transform=pc, ha="left" if side == "e" else "right", va="center",
                fontproperties=fb, fontsize=10, color=MS.INK, path_effects=halo, zorder=8)
    if when:   # date and hour in English on the picture (Fahad, 29 Nov 2026: map data in English)
        ax.text(w + .5, n - .6, when, transform=pc, ha="left", va="top", fontproperties=fb, fontsize=9,
                color=MS.INK, path_effects=halo, zorder=9)
    MS.save(fig, path)


def legends():
    """the page's colour keys: jet speed and lift / sink aloft (English, Fahad 29 Nov 2026)"""
    sp = {"label": "Jet speed, 250 hPa", "unit": "m/s", "vmin": 40, "vmax": SPEED_MAX, "ticks": [40, 50, 60, 70, 80, 90],
          "stops": []}
    for k, (a, c, _) in enumerate(SPEED):
        b = SPEED[k + 1][0] if k + 1 < len(SPEED) else SPEED_MAX
        sp["stops"] += [{"p": (a - 40) / (SPEED_MAX - 40), "c": c}, {"p": (b - 40) / (SPEED_MAX - 40), "c": c}]
    dv = {"label": "Upper divergence 200-300 hPa", "unit": "1e-5 /s", "vmin": -DIV_MAX, "vmax": DIV_MAX,
          "ticks": [-4, -2, 0, 2, 4], "lo": "Sinking", "hi": "" if _MS.LIGHT else "Lifting",
          "stops": [{"p": p, "c": ("#f3ecd3" if _MS.LIGHT else "#2a2a2a") if a == 0 else c} for p, c, a in DV]}
    return {"jet": sp, "jetd": dv} if SHOW_DIV else {"jet": sp}


def _frame(job):
    k, h, d, fh, out_fig = job
    try:
        f, lat, lon = _cut(_G["gfs_fields"](_G["cycle"], fh, res="0p25", fields=FIELDS))
        div, spd, r = measure(f, lat, lon)
        dd = datetime.fromisoformat(d)
        when = dd.strftime("%a %d %b") + f", {h:02d}:00 Makkah"
        png = os.path.join(out_fig, f"jet_{k:02d}_{h:02d}.png")
        if _MI is not None and _MI.ON:   # our identity (Fahad 17 Dec 2026)
            _MI.jet(png, lat, lon, f, div, spd, r, _MI.when_txt(dd, h), _MI.run_txt("GFS", _G.get("cycle")))
        else:
            draw(png, lat, lon, f, div, spd, when)
        from PIL import Image
        Image.open(png).convert("RGB").save(png[:-4] + ".webp", "WEBP", quality=80, method=4)
        os.remove(png)
        return k, h, {"h": h, **r}
    except Exception as e:  # noqa: BLE001
        print("jet frame failed", d, h, repr(e)[:160], flush=True)
        return k, h, None


def run(gfs_fields, cycle, out_fig, procs=3, log=print):
    import glob
    import time
    from multiprocessing import get_context
    for p in glob.glob(os.path.join(out_fig, "jet_??_??.webp")):
        os.remove(p)
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    today = (t0 + timedelta(hours=3)).date()          # the Makkah day of the cycle
    _G.update(gfs_fields=gfs_fields, cycle=cycle)
    days = [(today + timedelta(days=k)).isoformat() for k in range(DAYS)]
    jobs = []
    for k, d in enumerate(days):
        dd = datetime.fromisoformat(d)
        for h in HOURS:
            fh = int((dd + timedelta(hours=h - 3) - t0).total_seconds() // 3600)   # Makkah = UTC + 3
            if fh < 0 or fh > 384 or (fh > 120 and fh % 3):
                continue
            jobs.append((k, h, d, fh, out_fig))
    ts = time.time()
    res = {}
    with get_context("fork").Pool(procs) as pool:
        for k, h, s in pool.imap_unordered(_frame, jobs):
            if s:
                res.setdefault(k, []).append(s)
    rows = [{"d": d, "hours": sorted(res.get(k, []), key=lambda x: x["h"])} for k, d in enumerate(days)]
    log("jet map:", sum(len(v) for v in res.values()), "of", len(jobs), "frames in", int(time.time() - ts), "s",
        flush=True)
    return {"days": days, "rows": rows, "hourly": list(HOURS), "extent": list(EXTENT), "cycle": cycle}
