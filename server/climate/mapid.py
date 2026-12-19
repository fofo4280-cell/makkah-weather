"""One identity for every map of the site (Fahad 17 Dec 2026, thread «توحيد هوية جميع خرائط الموقع»: «هويتنا الجديدة
في الخرائط جميلة.. عدل جميع الخرائط في الموقع بنفس الهوية واعد حركة 3 ساعات لخرائط الرطوبة والرياح»).

The identity is the one of the river, storm and Red Sea maps (rivdesign.py, 16 Dec 2026): a navy top strip with the
title and the number cards, cream paper, a soft relief ground, the coral & teal palette, Arabic place names with a paper
halo, the key and a short reading in a strip under the map. Data labels in English; no Kingdom border line (country
borders only, faint), no title box on the map, no name or logo at the bottom.

kingdom(path, kind, f, when, src) draws the Kingdom maps of the «الرطوبة» and «الرياح» cards (krh7, krh5, kt5, kw7, kw5),
daily and every 3 hours, with the wind arrows drawn into the picture. Each map records where its map panel sits in
the picture (figures.GEO and BOX), so the page's tap and zoom read the right place.
"""
import json
import math
import os

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patheffects as pe
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from scipy.ndimage import gaussian_filter, zoom

import figures as F
import rivdesign as D

P = D.P
FAM = D.FAM
ON = True          # False: every map keeps its old drawing
BOX = {}           # kind -> [x0, x1, y0, y1] of the map panel in the picture (fractions, y from the bottom)
HERE = os.path.dirname(os.path.abspath(__file__))
_BORD = []


def borders():
    """country borders (the page's own borders.json, copied here), faint; the Kingdom gets no line of its own"""
    if not _BORD:
        try:
            g = json.load(open(os.path.join(HERE, "borders.json")))
            for ft in g["features"]:
                gm = ft["geometry"]
                for ln in (gm["coordinates"] if gm["type"] == "MultiLineString" else [gm["coordinates"]]):
                    _BORD.append(np.array(ln, float))
        except Exception as e:  # noqa: BLE001
            print("borders unavailable:", repr(e)[:80])
    return _BORD


def draw_borders(ax, W, E, S, N):
    for ln in borders():
        if ln[:, 0].max() < W or ln[:, 0].min() > E or ln[:, 1].max() < S or ln[:, 1].min() > N:
            continue
        ax.plot(ln[:, 0], ln[:, 1], color="#b3a88f", lw=.55, ls=(0, (3, 2)), alpha=.8, zorder=2.2)


def frame(extent, title, sub, cards, width_in=11.0, hdr_in=1.25, bot_in=1.55, top=18, map_w=.96):
    """the picture: header strip, the map panel (true proportions), the strip under it; -> fig, ax, H (inches)"""
    W, E, S, N = extent
    kx = math.cos(math.radians((S + N) / 2))
    map_h_in = width_in * map_w * (N - S) / ((E - W) * kx)
    H = hdr_in + map_h_in + bot_in + .15
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    D.header(fig, top, title, sub, cards, hdr_in / H)
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .05) / H, map_w, map_h_in / H])
    ax.set_xlim(W, E); ax.set_ylim(S, N); ax.set_aspect(1 / kx); ax.axis("off")
    return fig, ax, H


def fix(ax, extent):
    """the frame again after imshow (which resets the aspect): true proportions, edge to edge"""
    W, E, S, N = extent
    ax.set_xlim(W, E); ax.set_ylim(S, N)
    ax.set_aspect(1 / math.cos(math.radians((S + N) / 2)))


def ground(ax, lat, lon, hgt, land, up=4):
    """cream relief over the pale sea, the coast in grey; lat may run north -> south (GFS order)"""
    sb = lambda a: a  # noqa: E731
    ext = [lon[0], lon[-1], min(lat[0], lat[-1]), max(lat[0], lat[-1])]
    if lat[0] < lat[-1]:
        hgt, land = hgt[::-1], land[::-1]
    h, lf = D._relief(ax, sb, hgt, land, ext, up)
    flo = np.linspace(lon[0], lon[-1], h.shape[1])
    fla = np.linspace(ext[3], ext[2], h.shape[0])
    ax.contour(flo, fla, lf, levels=[0.5], colors=[P["coast"]], linewidths=[.7], zorder=2.3)
    return ext, flo, fla


def shade(ax, a, lat, lon, cmap, vmin, vmax, alpha, up=4, floor=None):
    """a field on the map, smooth; alpha is an array or a number; floor: values under it fade out"""
    if lat[0] < lat[-1]:
        a = a[::-1]
    fine = zoom(np.asarray(a, float), up, order=3)
    rgba = cmap(np.clip((fine - vmin) / (vmax - vmin), 0, 1))
    al = np.full(fine.shape, float(alpha)) if np.isscalar(alpha) else alpha(fine)
    if floor is not None:
        al = al * np.clip((fine - floor[0]) / max(floor[1] - floor[0], 1e-6), 0, 1)
    rgba[..., 3] = al
    ext = [lon[0], lon[-1], min(lat[0], lat[-1]), max(lat[0], lat[-1])]
    ax.imshow(rgba, extent=ext, interpolation="bilinear", zorder=1)
    return fine


def names(ax, places, extent, side=None, fs=9.5, skip=()):
    W, E, S, N = extent
    halo = [pe.withStroke(linewidth=2.6, foreground=P["paper"])]
    for q in places:
        nm, y, x = q[0], q[1], q[2]
        if nm in skip or not (W + .3 < x < E - .3 and S + .3 < y < N - .3):
            continue
        sd = (side or {}).get(nm, "e")
        dx, dy, ha, va = {"e": (.2, 0, "left", "center"), "w": (-.2, 0, "right", "center"),
                          "n": (0, .2, "center", "bottom"), "s": (0, -.2, "center", "top")}[sd]
        ax.plot(x, y, "o", ms=3.2, color=P["ink"], mec="white", mew=.8, zorder=7)
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va=va, fontsize=fs, color=P["ink"], path_effects=halo, zorder=7)


def ramp(cols):
    return LinearSegmentedColormap.from_list("id", [(p, to_rgb(c)) for p, c in cols], N=256)


def key(fig, rect, cmap, vmin, vmax, ticks, label, fmt=lambda v: f"{v:g}"):
    bx = fig.add_axes(rect)
    bx.imshow(np.linspace(0, 1, 300)[None, :], aspect="auto", cmap=cmap, extent=[vmin, vmax, 0, 1])
    bx.set_xticks(ticks); bx.set_xticklabels([fmt(t) for t in ticks], fontsize=7.5, color=P["muted"])
    bx.set_yticks([]); bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    H_ = fig.get_figheight()
    fig.text(rect[0], rect[1] + rect[3] + .3 / H_, label, fontsize=8.5, fontweight="bold", color=P["ink"])


def note(fig, x, y_in, lines, fs=7.4):
    H_ = fig.get_figheight()
    for i, t in enumerate(lines):
        fig.text(x, (y_in - i * .2) / H_, t, fontsize=fs, color=P["muted"], va="top")


def bars(fig, rect, labels, vals, cols, title, sub, fmt=lambda v: f"{v:.0f}", top=None):
    """the strip panel: one bar per city / region, in the map's own colours"""
    a = fig.add_axes(rect); a.set_facecolor(P["paper"])
    x = np.arange(len(vals))
    a.bar(x, vals, width=.7, color=cols, zorder=2)
    tp = top or max(max(vals) * 1.25, 1e-6)
    for i, v in enumerate(vals):
        a.text(i, v + tp * .02, fmt(v), ha="center", va="bottom", fontsize=7, color=P["ink"])
    a.set_xticks(x); a.set_xticklabels([F.en(t) for t in labels], fontsize=7.4, color=P["muted"])
    a.set_ylim(0, tp); a.set_yticks([]); a.tick_params(length=0)
    for s_ in ("top", "right", "left"):
        a.spines[s_].set_visible(False)
    a.spines["bottom"].set_color(P["line"])
    H_ = fig.get_figheight()
    fig.text(rect[0], rect[1] + rect[3] + .32 / H_, title, fontsize=8.5, fontweight="bold", color=P["ink"])
    fig.text(rect[0], rect[1] + rect[3] + .22 / H_, sub, fontsize=7, color=P["muted"], va="top")
    return a


def when_txt(d, hour):
    """«Thu 17 Dec 2026 · 15:00 Makkah» (data in English, Fahad 29 Nov 2026)"""
    return f"{D.WK[d.weekday()]} {d.day} {D.MON[d.month - 1]} {d.year}  ·  {int(hour):02d}:00 Makkah"


def run_txt(model, cycle):
    """«GFS run 17 Dec 00 UTC»"""
    if not cycle:
        return model
    c = str(cycle)
    return f"{model} run {int(c[6:8])} {D.MON[int(c[4:6]) - 1]} {c[8:10]} UTC"


def sbars(fig, rect, labels, vals, cols, title, sub, fmt=lambda v: f"{v:+.1f}"):
    """bars up and down from a zero line"""
    a = fig.add_axes(rect); a.set_facecolor(P["paper"])
    x = np.arange(len(vals))
    a.bar(x, vals, width=.62, color=cols, zorder=2)
    a.axhline(0, color=P["line"], lw=.8)
    tp = max(max(abs(q) for q in vals) * 1.4, 1e-6)
    for i_, q in enumerate(vals):
        a.text(i_, q + (tp * .04 if q >= 0 else -tp * .04), fmt(q), ha="center", va="bottom" if q >= 0 else "top",
               fontsize=7, color=P["ink"])
    a.set_xticks(x); a.set_xticklabels(labels, fontsize=7.4, color=P["muted"])
    a.set_ylim(-tp, tp); a.set_yticks([]); a.tick_params(length=0)
    for s_ in a.spines.values():
        s_.set_visible(False)
    H_ = fig.get_figheight()
    fig.text(rect[0], rect[1] + rect[3] + .33 / H_, title, fontsize=8.5, fontweight="bold", color=P["ink"])
    fig.text(rect[0], rect[1] + rect[3] + .23 / H_, sub, fontsize=7, color=P["muted"], va="top")
    return a


def save(fig, ax, path, geo_key, extent, colors=256):
    """saves, records where the map panel sits (figures.GEO under the picture's family name, BOX under the family)"""
    import re
    geo_key = re.sub(r"(_\d+)+(?=\.png$)", "", os.path.basename(path)) if geo_key is None else geo_key
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    b = ax.get_position()
    W, E, S, N = extent
    box = [round(float(q), 5) for q in (b.x0, b.x1, b.y0, b.y1)]
    F.GEO[geo_key] = [box + [W, E, S, N]]
    BOX[geo_key[:-4]] = box
    plt.close(fig)
    if path.endswith(".png"):
        D._shrink(path, colors, True)
    return box


# ------------------------------------------------------------------ the Kingdom maps (krh7, krh5, kt5, kw7, kw5)
EXTENT = (33.0, 57.5, 14.0, 33.5)
# moisture: dry sand -> paper -> teal -> deep teal; the 500 hPa cold: teal (cold) -> paper -> coral (mild)
RH_COLS = [(0, "#c9a477"), (.2, "#e3cba3"), (.4, "#f1e6cf"), (.5, "#eef0e6"), (.6, "#cfe7e3"), (.7, "#86c6c0"),
           (.8, "#2f8f8f"), (.9, "#1f6f78"), (1, "#13495a")]
T5_COLS = [(0, "#13495a"), (.2, "#1f7a80"), (.4, "#86c6c0"), (.55, "#eef0e6"), (.7, "#f7c99b"), (.85, "#e05a47"),
           (1, "#8f1d3a")]
WS_COLS = [(0, "#f6f4ef"), (.12, "#d3ebe7"), (.3, "#86c6c0"), (.45, "#2f8f8f"), (.6, "#f4a261"), (.78, "#e05a47"),
           (.9, "#8f1d3a"), (1, "#4a0f2a")]
KSPEC = {
    "krh7": dict(title="HUMIDITY  ·  700 hPa", fld="rh7", cols=RH_COLS, vmin=0, vmax=100, thr=70, unit="%",
                 ticks=[0, 20, 40, 60, 80, 100], label="RELATIVE HUMIDITY 700 hPa (~3 km), %",
                 lines=[50, 70, 90], note="teal: moist enough for clouds to grow (60 %+)  ·  sand: dry air  ·  lines at 50, 70, 90 %"),
    "krh5": dict(title="HUMIDITY  ·  500 hPa", fld="rh5", cols=RH_COLS, vmin=0, vmax=100, thr=60, unit="%",
                 ticks=[0, 20, 40, 60, 80, 100], label="RELATIVE HUMIDITY 500 hPa (~5.5 km), %",
                 lines=[50, 70, 90], note="teal: deep moisture that lets clouds grow tall  ·  lines at 50, 70, 90 %"),
    "kt5": dict(title="TEMPERATURE  ·  500 hPa", fld="t5", cols=T5_COLS, vmin=-26, vmax=-2, thr=-10, unit="°C",
                ticks=[-26, -22, -18, -14, -10, -6, -2], label="TEMPERATURE 500 hPa (~5.5 km), °C",
                lines=None, note="teal: cold air aloft (more unstable over a warm ground)  ·  coral: mild air that caps clouds  ·  lines every 2 °C"),
    "kt2": dict(title="SURFACE TEMPERATURE", fld="t2", cols=[(0, "#13495a"), (.2, "#1f7a80"), (.35, "#86c6c0"),
                (.5, "#eef0e6"), (.65, "#f7c99b"), (.8, "#e05a47"), (1, "#8f1d3a")], vmin=-5, vmax=35, thr=5, unit="°C",
                ticks=[-5, 0, 5, 10, 15, 20, 25, 30, 35], label="TEMPERATURE AT 2 m, °C", lines=None,
                note="teal: cold  ·  coral: warm  ·  lines every 2 °C, the 0 °C line bold"),
    "kw7": dict(title="WIND  ·  700 hPa", fld="w7", cols=WS_COLS, vmin=0, vmax=30, thr=15, unit="m/s",
                ticks=[0, 5, 10, 15, 20, 25, 30], label="WIND SPEED 700 hPa (~3 km), m/s", lines=None,
                note="arrows: the wind's direction, longer when stronger  ·  lines every 5 m/s"),
    "kw5": dict(title="WIND  ·  500 hPa", fld="w5", cols=WS_COLS, vmin=0, vmax=50, thr=25, unit="m/s",
                ticks=[0, 10, 20, 30, 40, 50], label="WIND SPEED 500 hPa (~5.5 km), m/s", lines=None,
                note="arrows: the wind's direction, longer when stronger  ·  lines every 5 m/s"),
}
# the cities read for the cards and the strip (the Kingdom's main cities, west to east)
STRIP = ["تبوك", "المدينة", "جدة", "مكة", "الطائف", "الباحة", "أبها", "جازان", "نجران", "حائل", "بريدة", "الرياض",
         "الدمام", "سكاكا"]
NAMES = [q for q in __import__("ksa").PLACES if q[0] not in ("الخرطوم", "أسوان", "الغردقة", "أسمرة", "المكلا", "سيئون",
                                                          "البصرة", "الحديدة", "ضباء", "الوجه", "شرورة", "الجوف")]
SIDE = {"جدة": "w", "مكة": "e", "الطائف": "s", "ينبع": "w", "الليث": "w", "القنفذة": "w", "جازان": "w",
        "بورتسودان": "w", "الأحساء": "s", "الدمام": "n", "بيشة": "e", "الباحة": "e"}
DIR16 = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def _at(a, lat, lon, y, x):
    j, i = int(np.argmin(np.abs(lat - y))), int(np.argmin(np.abs(lon - x)))
    return float(a[j, i])


def _city(nm):
    return next((c for c in F.SAUDI_CITIES if c[0] == nm), None) or next((c for c in NAMES if c[0] == nm), None)


def dir_from(u, v):
    """where the wind comes from, 16 points"""
    deg = (math.degrees(math.atan2(-u, -v)) + 360) % 360
    return DIR16[int((deg + 11.25) // 22.5) % 16]


def kingdom(path, kind, f, when, src, width_in=11.0, geo_key=None):
    """one Kingdom map in our identity; f: lat (north->south), lon, hgt, land and the kind's fields (rh7, rh5, t5 in
    deg C, u7/v7, u5/v5)"""
    with plt.rc_context({"font.family": FAM}):
        return _kingdom(path, kind, f, when, src, width_in, geo_key)


def _kingdom(path, kind, f, when, src, width_in, geo_key):
    sp = KSPEC[kind]
    lat, lon = np.asarray(f["lat"]), np.asarray(f["lon"])
    W, E, S, N = EXTENT
    j = (lat >= S - 1) & (lat <= N + 1); i = (lon >= W - 1) & (lon <= E + 1)
    lat, lon = lat[j], lon[i]
    cut = lambda a: np.asarray(a)[np.ix_(j, i)]  # noqa: E731
    wind = kind in ("kw7", "kw5")
    if wind:
        lv = kind[2]
        u, v = cut(f["u" + lv]), cut(f["v" + lv])
        a = np.hypot(u, v)
    else:
        a = cut(f[sp["fld"]])
    cities = [c for c in STRIP if _city(c)]
    vals = {c: _at(a, lat, lon, _city(c)[1], _city(c)[2]) for c in cities}
    # the cards: read off the map's own numbers at the cities
    if kind in ("krh7", "krh5"):
        wet = [c for c in cities if vals[c] >= sp["thr"]]
        top = max(cities, key=vals.get)
        dry = min(cities, key=vals.get)
        cards = [("Humid cities", f"{len(wet)} of {len(cities)}", f"{sp['thr']}% or more", P["teal"] if wet else P["muted"]),
                 ("Most humid", F.en(top), f"{vals[top]:.0f}%", P["teal"]),
                 ("Driest", F.en(dry), f"{vals[dry]:.0f}%", P["sand"]),
                 ("Makkah", f"{vals['مكة']:.0f}%", "relative humidity", P["teal"] if vals["مكة"] >= sp["thr"] else P["ink"])]
    elif kind == "kt2":
        cold = min(cities, key=vals.get); warm = max(cities, key=vals.get)
        c5 = [c for c in cities if vals[c] <= 5]
        cards = [("Coldest city", F.en(cold), f"{vals[cold]:.0f} °C", P["teal"]),
                 ("Warmest city", F.en(warm), f"{vals[warm]:.0f} °C", P["coral"]),
                 ("Cold cities", f"{len(c5)} of {len(cities)}", "5 °C or colder", P["teal"] if c5 else P["muted"]),
                 ("Makkah", f"{vals['مكة']:.0f} °C", "at 2 m", P["ink"])]
    elif kind == "kt5":
        cold = min(cities, key=vals.get); warm = max(cities, key=vals.get)
        c10 = [c for c in cities if vals[c] <= -10]
        cards = [("Coldest aloft", F.en(cold), f"{vals[cold]:.0f} °C", P["teal"]),
                 ("Mildest aloft", F.en(warm), f"{vals[warm]:.0f} °C", P["coral"]),
                 ("Cold cities", f"{len(c10)} of {len(cities)}", "−10 °C or colder", P["teal"] if c10 else P["muted"]),
                 ("Makkah", f"{vals['مكة']:.0f} °C", "500 hPa", P["ink"])]
    else:
        top = max(cities, key=vals.get)
        cy = _city(top); mk = _city("مكة")
        ut, vt = _at(u, lat, lon, cy[1], cy[2]), _at(v, lat, lon, cy[1], cy[2])
        um, vm = _at(u, lat, lon, mk[1], mk[2]), _at(v, lat, lon, mk[1], mk[2])
        jet = float(np.nanmax(a[(lat >= 16)[:, None] & (lat <= 32)[:, None] & np.ones_like(a, bool)]))
        cards = [("Strongest city", F.en(top), f"{vals[top]:.0f} m/s from {dir_from(ut, vt)}",
                  P["coral"] if vals[top] >= sp["thr"] else P["teal"]),
                 ("Makkah", f"{vals['مكة']:.0f} m/s", f"from {dir_from(um, vm)}", P["ink"]),
                 ("Peak over Arabia", f"{jet:.0f} m/s", "16–32°N", P["coral"] if jet >= sp["thr"] else P["teal"])]
    fig, ax, H = frame(EXTENT, sp["title"], when + (f"   ·   {src}" if src else ""), cards, width_in=width_in)
    _, flo, fla = ground(ax, lat, lon, cut(f["hgt"]), cut(f["land"]), up=4)
    cm = ramp(sp["cols"])
    if kind in ("krh7", "krh5"):
        fine = shade(ax, a, lat, lon, cm, 0, 100, lambda x: np.clip(.25 + abs(x - 45) / 60, .25, .86))
    elif kind in ("kt5", "kt2"):
        fine = shade(ax, a, lat, lon, cm, sp["vmin"], sp["vmax"], .72)
    else:
        fine = shade(ax, a, lat, lon, cm, sp["vmin"], sp["vmax"], lambda x: np.clip(.2 + x / (sp["vmax"] * .5), .2, .85))
    flo2 = np.linspace(lon[0], lon[-1], fine.shape[1]); fla2 = np.linspace(lat[0], lat[-1], fine.shape[0])
    fl_ = gaussian_filter(fine, 3)
    if kind in ("krh7", "krh5"):
        ax.contour(flo2, fla2, fl_, levels=sp["lines"], colors=[P["muted"], P["teal"], "#13495a"],
                   linewidths=[.55, .9, 1.2], zorder=3)
    elif kind in ("kt5", "kt2"):
        lv = np.arange(-40, 6, 2) if kind == "kt5" else np.arange(-20, 50, 2)
        cs = ax.contour(flo2, fla2, fl_, levels=lv, colors=[P["ink"]],
                        linewidths=[1.3 if (kind == "kt2" and x == 0) else .5 for x in lv], alpha=.45, zorder=3)
        for t in ax.clabel(cs, fmt=lambda x: f"{x:.0f}", fontsize=6.5, inline=True, inline_spacing=2):
            t.set_color(P["ink"]); t.set_alpha(.7)
    else:
        lv = np.arange(5, 80, 5)
        ax.contour(flo2, fla2, fl_, levels=lv, colors=[P["ink"]], linewidths=[.6 if x % 10 == 0 else .3 for x in lv],
                   alpha=.35, zorder=3)
        # the arrows: every ~0.9 deg, coloured ink, length with the speed
        st = max(1, int(round(.9 / abs(lat[1] - lat[0]))))
        L2, A2 = np.meshgrid(lon[::st], lat[::st])
        u2, v2, s2 = u[::st, ::st], v[::st, ::st], a[::st, ::st]
        inb = (L2 > W + .2) & (L2 < E - .2) & (A2 > S + .2) & (A2 < N - .2)
        ax.quiver(L2[inb], A2[inb], u2[inb], v2[inb], color=P["ink"], alpha=.72, scale=sp["vmax"] * 26,
                  width=.0022, headwidth=3.6, headlength=4, headaxislength=3.6, zorder=4)
    draw_borders(ax, W, E, S, N)
    names(ax, NAMES, EXTENT, SIDE, fs=9)
    fix(ax, EXTENT)
    # the strip: the key on the left, the cities' values on the right
    key(fig, [.06, .95 / H, .36, .13 / H], cm, sp["vmin"], sp["vmax"], sp["ticks"], sp["label"])
    note(fig, .06, .62, [sp["note"]], fs=7)
    bc = [cm(np.clip((vals[c] - sp["vmin"]) / (sp["vmax"] - sp["vmin"]), 0, 1)) for c in cities]
    if kind in ("kt5", "kt2"):
        bars(fig, [.52, .3 / H, .44, .78 / H], cities, [vals[c] - sp["vmin"] for c in cities], bc,
             "THE CITIES", "temperature at 500 hPa (°C)" if kind == "kt5" else "temperature at 2 m (°C)", fmt=lambda x: f"{x + sp['vmin']:.0f}",
             top=(sp["vmax"] - sp["vmin"]) * 1.2)
    else:
        bars(fig, [.52, .3 / H, .44, .78 / H], cities, [vals[c] for c in cities], bc, "THE CITIES",
             "humidity at the level (%)" if not wind else "wind speed at the level (m/s)",
             top=(100 if not wind else max(max(vals.values()), sp["thr"])) * 1.2)
    box = save(fig, ax, path, geo_key, EXTENT)
    BOX[kind] = box
    return {"cards": [[c[0], c[1], c[2]] for c in cards]}


# ------------------------------------------------------------------ the upper jet and its lift (jet_KK_HH)
JET_COLS = [(0, "#d3ebe7"), (.2, "#86c6c0"), (.4, "#2f8f8f"), (.6, "#f4a261"), (.8, "#e05a47"), (1, "#8f1d3a")]
JET_REG_EN = {"الشمال": "North", "الغربية": "West", "الوسطى": "Centre", "الشرقية": "East", "الجنوب": "South"}


def jet(path, lat, lon, f, div, spd, r, when, src):
    with plt.rc_context({"font.family": FAM}):
        return _jet(path, lat, lon, f, div, spd, r, when, src)


def _jet(path, lat, lon, f, div, spd, r, when, src):
    import jetmap as J
    W, E, S, N = J.EXTENT
    up = dict(r["up"]); dn = dict(r["dn"])
    best_up = r["up"][0] if r["up"] else None
    cards = [("Jet core", f"{r['v']} m/s", "250 hPa · over Arabia", P["coral"] if r["v"] >= 50 else P["teal"]),
             ("Lift aloft", F.en(best_up[0]) if best_up else "none", f"{best_up[1]}% of the region" if best_up
              else "no region lifted", P["coral"] if best_up else P["muted"]),
             ("Sinking aloft", F.en(r["dn"][0][0]) if r["dn"] else "none", f"{r['dn'][0][1]}% of the region" if r["dn"]
              else "no region sinking", P["teal"] if r["dn"] else P["muted"])]
    fig, ax, H = frame(J.EXTENT, "UPPER JET  ·  LIFT ALOFT", when + (f"   ·   {src}" if src else ""), cards,
                       bot_in=1.55)
    # the ground: no relief data on this frame, so paper land and pale sea from the land mask
    lf = f.get("land")
    ext = [lon[0], lon[-1], min(lat[0], lat[-1]), max(lat[0], lat[-1])]
    if lf is not None:
        lf2 = np.clip(gaussian_filter(zoom(lf.astype(float), 3, order=1), 1.5), 0, 1)
        sea, gr = np.array(to_rgb(P["sea"])), np.array(to_rgb(P["land"]))
        ax.imshow(sea * (1 - lf2[..., None]) + gr * lf2[..., None], extent=ext, interpolation="bilinear", zorder=0)
        ax.contour(np.linspace(lon[0], lon[-1], lf2.shape[1]), np.linspace(lat[0], lat[-1], lf2.shape[0]), lf2,
                   levels=[.5], colors=[P["coast"]], linewidths=[.6], zorder=2.3)
    cm = ramp(JET_COLS)
    shade(ax, spd, lat, lon, cm, 40, 90, lambda x: np.clip((x - 34) / 14, 0, .88), up=2)
    # the lift: a soft grey stipple and a dashed ink edge (no red or blue, Fahad 11-12 Dec 2026)
    d = np.clip(div, -J.DIV_MAX, J.DIV_MAX)
    matplotlib.rcParams["hatch.color"] = (*to_rgb(P["ink"]), .45)
    matplotlib.rcParams["hatch.linewidth"] = .55
    ax.contourf(lon, lat, d, levels=[J.DIV_ON, 99], colors=[(*to_rgb(P["ink"]), .06)], hatches=["...."], zorder=2.5)
    ax.contour(lon, lat, d, levels=[J.DIV_ON], colors=[P["ink"]], linewidths=.8, linestyles=[(0, (4, 2.5))],
               alpha=.7, zorder=2.6)
    u, v = f["u250"].copy(), f["v250"].copy()
    u[spd < 40], v[spd < 40] = np.nan, np.nan
    st = 4
    ax.streamplot(lon[::st], lat[::-st], u[::-st, ::st], v[::-st, ::st], density=1.5, color=(*to_rgb(P["ink"]), .42),
                  linewidth=.6, arrowsize=.7, zorder=3)
    z = f["z500"] / 10.0
    cs = ax.contour(lon, lat, z, levels=np.arange(500, 600, 6), colors=[P["muted"]], linewidths=.6, alpha=.75, zorder=4)
    for t in ax.clabel(cs, fmt="%d", fontsize=6.5, inline=True, inline_spacing=2):
        t.set_color(P["muted"])
    draw_borders(ax, W, E, S, N)
    fix(ax, J.EXTENT)
    key(fig, [.06, .95 / H, .36, .13 / H], cm, 40, 90, [40, 50, 60, 70, 80, 90], "JET SPEED 250 hPa, m/s")
    note(fig, .06, .62, ["dotted: upper divergence that lifts the air beneath  ·  grey lines: 500 hPa heights (dam)"],
         fs=7)
    regs = [q[0] for q in J.REGIONS]
    vals = [up.get(q, 0) - dn.get(q, 0) for q in regs]
    a = fig.add_axes([.52, .3 / H, .44, .78 / H]); a.set_facecolor(P["paper"])
    x = np.arange(len(regs))
    a.bar(x, vals, width=.62, color=[P["coral"] if q > 0 else P["teal"] if q < 0 else P["line"] for q in vals], zorder=2)
    a.axhline(0, color=P["line"], lw=.8)
    for i_, q in enumerate(vals):
        a.text(i_, q + (4 if q >= 0 else -4), f"{abs(q)}%" if q else "—", ha="center", va="bottom" if q >= 0 else "top",
               fontsize=7, color=P["ink"])
    a.set_xticks(x); a.set_xticklabels([JET_REG_EN.get(q, q) for q in regs], fontsize=7.4, color=P["muted"])
    a.set_ylim(-110, 110); a.set_yticks([]); a.tick_params(length=0)
    for s_ in a.spines.values():
        s_.set_visible(False)
    fig.text(.52, (.3 + .78 + .32) / H, "THE KINGDOM'S REGIONS", fontsize=8.5, fontweight="bold", color=P["ink"])
    fig.text(.52, (.3 + .78 + .22) / H, "share lifted (up, coral) or sinking (down, teal) aloft", fontsize=7,
             color=P["muted"], va="top")
    return save(fig, ax, path, None, J.EXTENT)


# ------------------------------------------------------------------ the surface wind collision (tconvh_KK_HH, tconv)
CONV_COLS = [(0, "#fbe6cf"), (.25, "#f4a261"), (.5, "#e05a47"), (.75, "#b8344a"), (1, "#5a1030")]
CONV_AT = [("الطائف", 21.27, 40.42), ("الهدا", 21.36, 40.28), ("مكة", 21.42, 39.83), ("جدة", 21.54, 39.17),
           ("الباحة", 20.01, 41.47), ("أبها", 18.22, 42.50), ("جازان", 16.89, 42.55), ("المدينة", 24.47, 39.61),
           ("الرياض", 24.71, 46.68), ("حائل", 27.52, 41.69), ("تبوك", 28.38, 36.57)]


def collision(path, f, hour, when, src, kind="conv"):
    with plt.rc_context({"font.family": FAM}):
        return _collision(path, f, hour, when, src, kind)


def _collision(path, f, hour, when, src, kind):
    import taifconv as T
    W, E, S, N = T.MAP
    lat, lon = f["lat"], f["lon"]
    j = (lat >= S - .5) & (lat <= N + .5); i = (lon >= W - .5) & (lon <= E + .5)
    la, lo = lat[j], lon[i]
    sub = lambda a: a[np.ix_(j, i)]  # noqa: E731
    uh, vh, caph = f["H"][hour]
    cv0 = sub(T.convergence(uh, vh, lat))
    near = {}
    for nm, y, x in CONV_AT:
        m = (np.abs(la - y) <= .35)[:, None] & (np.abs(lo - x) <= .35)[None, :]
        near[nm] = max(0.0, float(cv0[m].max()))
    landm = sub(f["land"]) > .5
    kw = (la >= 16)[:, None] & (la <= 32.5)[:, None] & (lo >= 34.5)[None, :] & (lo <= 56)[None, :]
    pk = np.where(kw, cv0, -9)
    jj, ii = np.unravel_index(int(np.argmax(pk)), pk.shape)
    import sa_geo
    try:
        where = sa_geo.nearest_place(float(la[jj]), float(lo[ii]))
        where = where[0] if isinstance(where, (list, tuple)) else (where or {}).get("name", "")
    except Exception:  # noqa: BLE001
        where = ""
    mk = next(q for q in CONV_AT if q[0] == "مكة")
    um, vm = float(sub(uh)[np.argmin(abs(la - mk[1])), np.argmin(abs(lo - mk[2]))]), \
        float(sub(vh)[np.argmin(abs(la - mk[1])), np.argmin(abs(lo - mk[2]))])
    hot = [nm for nm, q in near.items() if q >= T.AXIS_MIN]
    cards = [("Strongest collision", F.en(where) if where else f"{la[jj]:.1f}°N {lo[ii]:.1f}°E",
              f"{pk[jj, ii]:.1f} ×1e-5/s", P["coral"] if pk[jj, ii] >= T.AXIS_MIN else P["muted"]),
             ("Places colliding", f"{len(hot)} of {len(near)}", "of the strip's places", P["coral"] if hot else P["muted"]),
             ("Makkah wind", f"{math.hypot(um, vm):.0f} m/s", f"from {dir_from(um, vm)} · 10 m", P["ink"])]
    title = "SURFACE WIND COLLISION" if kind == "conv" else "SURFACE COLLISION  ·  ENERGY"
    fig, ax, H = frame(T.MAP, title, when + (f"   ·   {src}" if src else ""), cards)
    up = 6
    _, flo, fla = ground(ax, la, lo, sub(f["hgt"]), sub(f["land"]).astype(float), up=up)
    cv = zoom(cv0, up, order=3)
    cm = ramp(CONV_COLS)
    if kind == "cape":
        shade(ax, sub(caph), la, lo, D._cape_cmap(), 0, 2500, lambda x: np.clip((x - 100) / 500, 0, .82), up=up)
    else:
        rg = cm(np.clip((cv - 1) / 7, 0, 1))
        rg[..., 3] = np.clip((cv - 1) / 2.5, 0, 1) * .85
        ax.imshow(rg, extent=[lo[0], lo[-1], la[-1], la[0]], interpolation="bilinear", zorder=1)
    u, v = sub(uh), sub(vh)
    spd = np.hypot(u, v)
    ax.streamplot(lo, la[::-1], u[::-1], v[::-1], color=(*to_rgb(P["ink"]), .45), density=2.2,
                  linewidth=np.clip(.25 + .06 * spd[::-1], .25, .9), arrowsize=.5, zorder=3)
    land_f = gaussian_filter(zoom(landm.astype(float), up, order=1), 3) > .5
    fla_d = np.linspace(la[0], la[-1], cv.shape[0]); flo_d = np.linspace(lo[0], lo[-1], cv.shape[1])
    for xs, ys in T.conv_axes(cv, fla_d, flo_d, land_f):
        ax.plot(xs, ys, color=P["wine"], lw=1.6, ls=(0, (4, 3)), solid_capstyle="round", zorder=4,
                path_effects=[pe.withStroke(linewidth=3.6, foreground="white")])
    draw_borders(ax, W, E, S, N)
    names(ax, NAMES, T.MAP, SIDE, fs=9)
    fix(ax, T.MAP)
    if kind == "cape":
        key(fig, [.06, .95 / H, .36, .13 / H], D._cape_cmap(), 0, 2500, [500, 1000, 1500, 2000, 2500],
            "INSTABILITY (CAPE), J/kg", fmt=lambda q: f"{q:,.0f}")
    else:
        key(fig, [.06, .95 / H, .36, .13 / H], cm, 1, 8, [1, 2, 4, 6, 8], "SURFACE CONVERGENCE, ×1e-5 /s")
    note(fig, .06, .62, ["wine dashed: the axis of a collision zone  ·  lines: the 10 m wind"], fs=7)
    nm_ = list(near)
    bars(fig, [.52, .3 / H, .44, .78 / H], nm_, [near[q] for q in nm_],
         [cm(np.clip((near[q] - 1) / 7, 0, 1)) if near[q] >= 1 else P["line"] for q in nm_], "THE PLACES",
         "strongest collision within ~35 km (×1e-5 /s)", fmt=lambda q: f"{q:.1f}", top=max(8, max(near.values()) * 1.2))
    return save(fig, ax, path, None, T.MAP)


# ------------------------------------------------------------------ the tropical belt and the mid-level waves
# (Fahad 17 Dec 2026: «الهوية كاملة بألوانها» for the tropical source maps, and «كلها بنفس الهوية الجديدة حتى موجات روسبي
# في الطبقة المتوسطة»): coral = what favours convection (divergence aloft / a trough's lift is drawn teal as the cold
# side), teal = what suppresses it. The diverging ramp runs coral (negative) -> paper -> teal (positive) for chi200,
# and teal (trough, negative) -> paper -> coral (ridge, positive) for the 500 hPa waves.
DIV_SUPPORT = [(0, "#8f1d3a"), (.18, "#e05a47"), (.34, "#f4a261"), (.46, "#fbe6cf"), (.5, "#f6f4ef"), (.54, "#d3ebe7"),
               (.66, "#86c6c0"), (.82, "#2f8f8f"), (1, "#13495a")]
TROUGH_RIDGE = [(0, "#13495a"), (.18, "#1f7a80"), (.34, "#86c6c0"), (.46, "#d3ebe7"), (.5, "#f6f4ef"), (.54, "#fbe6cf"),
                (.66, "#f4a261"), (.82, "#e05a47"), (1, "#8f1d3a")]
BELT_SECTORS = [("Africa", 0, 50), ("Indian Ocean", 50, 100), ("Maritime", 100, 150), ("W Pacific", 150, 210),
                ("E Pacific", 210, 280), ("Americas", 280, 360)]


def _geo_ground(ax, pc, extent, scale="50m"):
    import cartopy.feature as cfeature
    ax.set_facecolor(P["sea"])
    ax.add_feature(cfeature.LAND.with_scale(scale), facecolor=P["land"], edgecolor="none", zorder=0)
    ax.add_feature(cfeature.COASTLINE.with_scale(scale), edgecolor=P["coast"], linewidth=.6, zorder=4)
    ax.add_feature(cfeature.BORDERS.with_scale(scale), edgecolor="#b3a88f", linewidth=.45, linestyle=(0, (3, 2)),
                   zorder=4)
    for sp in ax.spines.values():
        sp.set_visible(False)


def _lon_txt(x):
    x = x % 360
    return "180°" if x == 180 else "0°" if x == 0 else f"{x:.0f}°E" if x < 180 else f"{360 - x:.0f}°W"


def belt(path, field, lat, lon, kind, vectors, vec_ref, day=None, src="GFS"):
    with plt.rc_context({"font.family": FAM}):
        return _belt(path, field, lat, lon, kind, vectors, vec_ref, day, src)


def _belt(path, field, lat, lon, kind, vectors, vec_ref, day, src):
    import cartopy.crs as ccrs
    from matplotlib.axes import Axes
    import figures as F_
    sc = F_.SCALES[kind]
    vmax = sc["vmax"]
    o_ = np.argsort(lat)[::-1]
    la, f = lat[o_], field[o_]
    j = (la <= 40) & (la >= -40)
    la, f = la[j], f[j]
    u, v = vectors[0][o_][j], vectors[1][o_][j]
    lo = np.asarray(lon) % 360
    # the cards: Arabia, the strongest support and suppression on the equatorial band
    A = f[np.ix_((la >= 12) & (la <= 32), (lo >= 35) & (lo <= 60))]
    ar = float(np.nanmean(A))
    eq = (la >= -15) & (la <= 15)
    E = f[eq]
    jm, im_ = np.unravel_index(int(np.nanargmin(E)), E.shape)
    jx, ix = np.unravel_index(int(np.nanargmax(E)), E.shape)
    fam = "KELVIN" if kind == "twk" else "ROSSBY"
    cards = [("Over Arabia", "supports" if ar < -.15 * vmax else "suppresses" if ar > .15 * vmax else "neutral",
              f"{ar:+.1f} million m2/s",
              P["coral"] if ar < -.15 * vmax else P["teal"] if ar > .15 * vmax else P["muted"]),
             ("Strongest support", _lon_txt(lo[im_]), f"{E[jm, im_]:+.1f} on the equator band", P["coral"]),
             ("Strongest suppression", _lon_txt(lo[ix]), f"{E[jx, ix]:+.1f} on the equator band", P["teal"])]
    sub = (f"{day}   ·   " if day else "") + f"{src}   ·   chi 200 hPa, " + ("Kelvin family 2-30 d, eastward" if kind == "twk"
                                                                               else "Rossby family 5-90 d, westward")
    width_in, hdr_in, bot_in = 14.0, 1.3, 2.0
    map_w = .96
    map_h_in = width_in * map_w * 80 / 360
    H = hdr_in + map_h_in + bot_in + .15
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    D.header(fig, 18, f"{fam} FAMILY  ·  UPPER DIVERGENCE", sub, cards, hdr_in / H)
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .05) / H, map_w, map_h_in / H], projection=pc180)
    ax.set_extent([-180, 179.99, -40, 40], crs=pc180)
    _geo_ground(ax, pc, None, "110m")
    cm = ramp(DIV_SUPPORT)
    fw = np.hstack([f, f[:, :1]])
    fine = zoom(fw, 3, order=3)
    rg = cm(np.clip((fine + vmax) / (2 * vmax), 0, 1))
    rg[..., 3] = np.clip(np.abs(fine) / (vmax * .45), 0, 1) * .85
    ax.imshow(rg, extent=[-180, 180, la[-1], la[0]], origin="upper", interpolation="bilinear", transform=pc180, zorder=1)
    st = sc["step"]
    lv = [x for x in np.arange(-12 * st, 12 * st + st / 2, st) if abs(x) > st / 2]
    ax.contour(np.arange(-180.0, 181.0), la, fw, levels=lv, colors=[P["ink"]], linewidths=.35, alpha=.3,
               transform=pc180, zorder=2)
    sl = slice(2, None, 5)
    jj = np.arange(len(la))[sl]
    ii = np.arange(0, 360, 5)
    X, Y = np.meshgrid(ii - 180.0, la[jj])
    ref = max(float(vec_ref), 1e-6)
    Axes.quiver(ax, X, Y, u[np.ix_(jj, ii)] / ref, v[np.ix_(jj, ii)] / ref, color=P["ink"], alpha=.55, scale=60,
                width=.0011, headwidth=3.8, headlength=3.8, headaxislength=3.4, zorder=3)
    ax.plot([0, 359.9], [0, 0], color=P["muted"], lw=.6, transform=pc, zorder=4)
    for x_ in range(0, 360, 60):
        ax.text(x_ - 180, -41, _lon_txt(x_), transform=pc180, ha="center", va="top", fontsize=7.5, color=P["muted"])
    for nm, y, x in (("المحيط الهندي", -25, 75), ("المحيط الهادي", -25, 200), ("المحيط الأطلسي", -25, 335)):
        ax.text(x - 180, y, F.en(nm), transform=pc180, ha="center", fontsize=9, color="#7a9aa0", style="italic",
                path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])], zorder=5)
    key(fig, [.06, 1.05 / H, .34, .13 / H], cm, -vmax, vmax, sc["ticks"], "CHI 200 hPa, million m2/s",
        fmt=lambda q: f"{q:g}")
    note(fig, .06, .72, ["coral: divergence aloft, supports convection  ·  teal: convergence aloft, suppresses",
                         "arrows: the divergent wind"], fs=7.2)
    vals = [float(np.nanmean(f[np.ix_(eq, (lo >= a) & (lo < b))])) for nm, a, b in BELT_SECTORS]
    sbars(fig, [.52, .32 / H, .44, .8 / H], [q[0] for q in BELT_SECTORS], [-q for q in vals],
          [cm(np.clip((q + vmax) / (2 * vmax), 0, 1)) for q in vals], "THE EQUATORIAL BAND  (15°S-15°N)",
          "up: supports convection  ·  down: suppresses", fmt=lambda q: f"{-q:+.1f}")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
    D._shrink(path, 256, True)


def midwave(path, zp, lat, lon, marks, extent, vmax, day=None, src="GFS"):
    with plt.rc_context({"font.family": FAM}):
        return _midwave(path, zp, lat, lon, marks, extent, vmax, day, src)


MID_AT = [("تبوك", 28.38, 36.57), ("حائل", 27.52, 41.69), ("المدينة", 24.47, 39.61), ("الرياض", 24.71, 46.68),
          ("الدمام", 26.43, 50.10), ("مكة", 21.42, 39.83), ("أبها", 18.22, 42.50), ("جازان", 16.89, 42.55)]


def _midwave(path, zp, lat, lon, marks, extent, vmax, day, src):
    import cartopy.crs as ccrs
    import figures as F_
    w, e, s, n = extent
    j = (lat >= s - 3) & (lat <= n + 3); i = (lon >= w - 3) & (lon <= e + 3)
    la, lo = lat[j], lon[i]
    z = zp[np.ix_(j, i)]
    o = np.argsort(la); la, z = la[o], z[o]
    labs = F_._wave_labels(marks, extent)
    tr = [m for m in labs if m[0] == "L"]; rd = [m for m in labs if m[0] != "L"]
    at = {nm: float(z[np.argmin(abs(la - y)), np.argmin(abs(lo - x))]) for nm, y, x in MID_AT}
    ar = float(np.mean(list(at.values())))
    cards = [("Deepest trough", f"{tr[0][3]:+.0f} m".replace("-", "−") if tr else "none",
              f"{tr[0][1]:.0f}°N {tr[0][2]:.0f}°E" if tr else "", P["teal"] if tr else P["muted"]),
             ("Strongest ridge", f"{rd[0][3]:+.0f} m" if rd else "none", f"{rd[0][1]:.0f}°N {rd[0][2]:.0f}°E" if rd else "",
              P["coral"] if rd else P["muted"]),
             ("Over the Kingdom", "trough" if ar < -15 else "ridge" if ar > 15 else "flat",
              f"{ar:+.0f} m on the cities".replace("-", "−"), P["teal"] if ar < -15 else P["coral"] if ar > 15 else P["muted"])]
    kx = math.cos(math.radians((s + n) / 2))
    width_in, hdr_in, bot_in, map_w = 12.0, 1.25, 1.7, .96
    map_h_in = width_in * map_w * (n - s) / (e - w)          # plate carree, as the old map
    H = hdr_in + map_h_in + bot_in + .15
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    D.header(fig, 18, "MID-LEVEL WAVES  ·  500 hPa", (f"{day}   ·   " if day else "") + f"{src}   ·   height departure",
             cards, hdr_in / H)
    pc = ccrs.PlateCarree()
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .05) / H, map_w, map_h_in / H], projection=pc)
    ax.set_extent([w, e, s, n], crs=pc)
    _geo_ground(ax, pc, extent)
    fz = zoom(z, 4, order=3)
    flo = np.linspace(lo[0], lo[-1], fz.shape[1]); fla = np.linspace(la[0], la[-1], fz.shape[0])
    cm = ramp(TROUGH_RIDGE)
    rg = cm(np.clip((fz + vmax) / (2 * vmax), 0, 1))
    rg[..., 3] = np.clip(np.abs(fz) / (vmax * .35), 0, 1) * .85
    ax.imshow(rg, extent=[flo[0], flo[-1], fla[0], fla[-1]], origin="lower", interpolation="bilinear", transform=pc,
              zorder=1)
    ax.contour(flo, fla, fz, levels=[q for q in range(-150, 0, 30)], colors=[P["teal"]], linewidths=.8,
               linestyles=[(0, (5, 3))], alpha=.8, transform=pc, zorder=2)
    ax.contour(flo, fla, fz, levels=[q for q in range(30, 151, 30)], colors=[P["coral"]], linewidths=.8, alpha=.75,
               transform=pc, zorder=2)
    strong = [m for m in marks if abs(m[3]) >= 35]
    for kd, pts in F_._flow_arcs(zp, lat, lon, strong, extent, rings_of=lambda v: [(6.0, 3)]):
        if len(pts) < 8:
            continue
        xs, ys = zip(*pts)
        col = "#13495a" if kd == "L" else P["wine"]
        ax.plot(xs, ys, color=col, linewidth=1.5, alpha=.8, transform=pc, zorder=7, solid_capstyle="round")
        k = max(1, len(pts) // 6)
        ax.annotate("", xy=pts[-1], xytext=pts[-1 - k], xycoords=pc._as_mpl_transform(ax),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.7,head_width=0.38", color=col, lw=1.5, alpha=.85,
                                    mutation_scale=14, shrinkA=0, shrinkB=0), zorder=7)
    for kd, y, x, val in [m[:4] for m in labs]:
        col = P["teal"] if kd == "L" else P["coral"]
        ax.plot([x], [y], marker="o", markersize=6, color="white", markeredgecolor=col, markeredgewidth=1.6,
                transform=pc, zorder=9)
        ax.text(x, y + 1.0, f"{'L' if kd == 'L' else 'H'}  {val:+.0f}".replace("-", "−"), transform=pc, ha="center",
                va="bottom", fontsize=12, fontweight="bold", color="white", zorder=9,
                bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.6", fc=col, ec="none", alpha=.95))
    for name, y, x, kd in F_.WAVE_PLACES:
        if kd != "sea" or not (w + 2 < x < e - 2 and s + 1 < y < n - 1):
            continue
        ax.text(x, y, F.en(name), transform=pc, ha="center", va="center", fontsize=9, color="#7a9aa0", style="italic",
                path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])], zorder=5)
    tk = [-vmax, -vmax / 2, 0, vmax / 2, vmax]
    key(fig, [.06, 1.05 / H, .36, .13 / H], cm, -vmax, vmax, tk, "500 hPa HEIGHT DEPARTURE, m", fmt=lambda q: f"{q:+.0f}"
        .replace("+0", "0"))
    note(fig, .06, .72, ["teal dashed: troughs (L)  ·  coral: ridges (H)  ·  arrows: the flow around the centres"], fs=7.2)
    nm_ = list(at)
    sbars(fig, [.52, .32 / H, .44, .85 / H], [F.en(q) for q in nm_], [at[q] for q in nm_],
          [cm(np.clip((at[q] + vmax) / (2 * vmax), 0, 1)) for q in nm_], "THE KINGDOM'S CITIES",
          "500 hPa height departure (m): up = ridge, down = trough", fmt=lambda q: f"{q:+.0f}".replace("-", "−"))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
    D._shrink(path, 256, True)


# ------------------------------------------------------------------ the warm/cold event around the globe (lowwarm lw*)
# (Fahad 17 Dec 2026: «عجلة التذبذب، الحدث الدافئ والبارد، القلب … جميع خرائط الموقع انقلها للهوية الجديدة … لا تترك
# شيء»): coral = warm event (deep convection favoured), teal = cold event; the four sectors as bars under the map.
GLOBE_HEAD = {"lwG": ("WARM / COLD EVENT", "index (2 m / 800 hPa), 24 h mean"),
              "lwGd": ("WARM / COLD EVENT  ·  24-HOUR CHANGE", "index change since the day before"),
              "lwg": ("WARM / COLD EVENT  ·  7-DAY CHANGE", "index change over the week"),
              "lwc": ("CONVECTIVE ENERGY UNDER THE EVENT", "sqrt CAPE x warm/cold event index")}
GLOBE_SECT = [("MJO-EAST 1", 0, 90), ("MJO-EAST 2", 90, 180), ("MJO-WEST 1", 180, 270), ("MJO-WEST 2", 270, 360)]


def _ll(lo, la):
    return f"{_lon_txt(lo)} {abs(la):.0f}°{'N' if la >= 0 else 'S'}"


def globe(path, field, kind, u=None, v=None, day=None, src="GFS", vmax=30.0, pool=None):
    with plt.rc_context({"font.family": FAM}):
        return _globe(path, field, kind, u, v, day, src, vmax, pool)


def _globe(path, field, kind, u, v, day, src, vmax, pool):
    import cartopy.crs as ccrs
    from matplotlib.axes import Axes
    from scipy.ndimage import gaussian_filter
    ny = field.shape[0]
    la_all = np.linspace(90, -90, ny) if ny == 181 else np.linspace(45, -45, ny)
    f_all = gaussian_filter(np.nan_to_num(field), 2.1, mode=("nearest", "wrap"))
    top = 60 if ny == 181 else 45
    j = (la_all <= top) & (la_all >= -top)
    la, f = la_all[j], f_all[j]
    lo = np.arange(f.shape[1]) * 360.0 / f.shape[1]
    lvl = kind in ("lwG", "lwc")
    # the cards: share of the band in a warm event (or strengthening), the warm and the cold peak (45 N .. 45 S)
    b = (la <= 45) & (la >= -45)
    fb_, lb = field[j][b], la[b]
    w = np.cos(np.radians(lb))[:, None] * np.ones_like(fb_)
    share = round(100 * float((w * (fb_ > 0)).sum() / w.sum()))
    jx, ix = np.unravel_index(int(np.nanargmax(fb_)), fb_.shape)
    jn, i_n = np.unravel_index(int(np.nanargmin(fb_)), fb_.shape)
    fmt = (lambda q: f"{q:+.0f}") if vmax >= 100 else (lambda q: f"{q:+.1f}")
    cards = [("Warm event over" if lvl else "Strengthening over", f"{share} %", "of the band 45°N-45°S", P["ink"]),
             ("Warm peak" if lvl else "Largest rise", fmt(float(fb_[jx, ix])), _ll(lo[ix], lb[jx]), P["coral"]),
             ("Cold peak" if lvl else "Largest fall", fmt(float(fb_[jn, i_n])), _ll(lo[i_n], lb[jn]), P["teal"])]
    if pool is not None:
        cards.append(("Warm pool", fmt(float(pool)), "110-150°E, 10°S-10°N",
                      P["coral"] if pool > 0 else P["teal"]))
    t_, s_ = GLOBE_HEAD.get(kind, (kind, ""))
    sub = (f"{day}   ·   " if day else "") + f"{src}   ·   {s_}"
    width_in, hdr_in, bot_in = 14.0, 1.3, 2.0
    map_w = .96
    map_h_in = width_in * map_w * (2 * top) / 360
    H = hdr_in + map_h_in + bot_in + .15
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    D.header(fig, 18, t_, sub, cards, hdr_in / H)
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .05) / H, map_w, map_h_in / H], projection=pc180)
    ax.set_extent([-180, 179.99, -top, top], crs=pc180)
    _geo_ground(ax, pc, None, "110m")
    cm = ramp(TROUGH_RIDGE)          # teal (cold, negative) -> paper -> coral (warm, positive)
    fw = np.hstack([f, f[:, :1]])
    fine = zoom(fw, 3, order=3)
    rg = cm(np.clip((fine + vmax) / (2 * vmax), 0, 1))
    rg[..., 3] = np.clip(np.abs(fine) / (vmax * .4), 0, 1) * .88
    ax.imshow(rg, extent=[-180, 180, la[-1], la[0]], origin="upper", interpolation="bilinear", transform=pc180, zorder=1)
    if u is not None and u.shape[0] == ny:
        uu, vv = u[j][::-1], v[j][::-1]
        spd = np.hypot(uu, vv)
        lw = np.clip(.25 + 1.1 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .25, 1.3)
        xs = np.arange(uu.shape[1]) * 360.0 / uu.shape[1] - 180.0
        Axes.streamplot(ax, xs, la[::-1], uu, vv, density=(3.6, 1.4), color=(*to_rgb(P["ink"]), .45), linewidth=lw * .6,
                        arrowsize=.45, arrowstyle="-|>", minlength=.12, zorder=3)
    ax.plot([0, 359.9], [0, 0], color=P["muted"], lw=.6, transform=pc, zorder=4)
    for a_, b2, c_, n_ in ((-15, 15, None, None),):
        for y_ in (a_, b2):
            ax.plot([0, 359.9], [y_, y_], color=P["line"], lw=.5, ls=(0, (3, 3)), transform=pc, zorder=4)
    for nm, a_, b2 in GLOBE_SECT:
        ax.plot([a_, a_], [-top, top], color=P["muted"], lw=.5, ls=(0, (4, 3)), alpha=.7, transform=pc, zorder=4)
        ax.text((a_ + b2) / 2 - 180, top - 3, nm, transform=pc180, ha="center", va="top", fontsize=8,
                fontweight="bold", color=P["ink"], zorder=6,
                path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])])
    w_, e_, sb, nb = 110, 150, -10, 10
    ax.plot([w_, e_, e_, w_, w_], [sb, sb, nb, nb, sb], color=P["ink"], lw=.8, ls=(0, (4, 2)), transform=pc, zorder=6)
    ax.text(w_ + 1, nb + 1.5, "warm pool", color=P["ink"], fontsize=7, transform=pc, zorder=6,
            path_effects=[pe.withStroke(linewidth=2.2, foreground=P["paper"])])
    for x_ in range(0, 360, 60):
        ax.text(x_ - 180, -top - 1, _lon_txt(x_), transform=pc180, ha="center", va="top", fontsize=7.5, color=P["muted"])
    for y_ in range(-top + (top % 30), top, 30):
        if abs(y_) < top:
            ax.text(-.004, (y_ + top) / (2 * top), "EQ" if y_ == 0 else f"{abs(y_)}°{'N' if y_ > 0 else 'S'}",
                    transform=ax.transAxes, ha="right", va="center", fontsize=7.5, color=P["muted"])
    ticks = [q for q in np.linspace(-vmax, vmax, 7)]
    labs = {"lwc": "SQRT CAPE x INDEX (m/s x index)"}.get(kind, "WARM / COLD EVENT INDEX (dimensionless)")
    key(fig, [.06, 1.05 / H, .34, .13 / H], cm, -vmax, vmax, ticks, labs, fmt=lambda q: f"{q:g}")
    note(fig, .06, .72, (["coral: warm event, deep convection favoured  ·  teal: cold event, shallow / suppressed"]
                         if lvl else ["coral: the warm event gains  ·  teal: the cold event gains"])
         + ["lines: 800 hPa flow  ·  dashed: 15°S-15°N band and the warm pool"], fs=7.2)
    eq = (la >= -15) & (la <= 15)
    vals = [float(np.nanmean(f[np.ix_(eq, (lo >= a_) & (lo < b2))])) for nm, a_, b2 in GLOBE_SECT]
    sbars(fig, [.52, .32 / H, .44, .8 / H], [q[0] for q in GLOBE_SECT], vals,
          [cm(np.clip((q + vmax) / (2 * vmax), 0, 1)) for q in vals], "THE FOUR SECTORS  (15°S-15°N mean)",
          "up: warm event  ·  down: cold event" if lvl else "up: warming  ·  down: cooling",
          fmt=fmt)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
    D._shrink(path, 256, True)


# ------------------------------------------------------------------ the environment of the core (wcevent wce_KK)
def wce(path, Dd, day, rows, cycle):
    with plt.rc_context({"font.family": FAM}):
        return _wce(path, Dd, day, rows, cycle)


def _wce(path, Dd, day, rows, cycle):
    # (Fahad 19 Dec 2026: «خريطة القلب … ليس فيها ١٣٨ غرب، ١٢٢ غرب، ١٠٤ غرب … لازم نوسعها» -> the whole globe, like the
    # warm/cold event map; the equator strip sits under the map on the same longitudes)
    import cartopy.crs as ccrs
    from datetime import datetime as _dt
    import wcevent as WC
    I, A, pr, cape, u, v = Dd[:6]
    LA = WC.LA
    vmax = 37.5
    cm = ramp(TROUGH_RIDGE)
    r0 = next((r for r in rows if r["d"] == day.isoformat()), {})
    lonc = r0.get("core")
    k0 = next((n for n, r in enumerate(rows) if r["d"] == day.isoformat()), 0)
    last = next((r for r in reversed(rows) if r.get("core") is not None), {})
    mv = None
    if lonc is not None and last.get("core") is not None:
        mv = ((last["core"] - lonc + 180) % 360) - 180
    cards = [("Core", _lon_txt(lonc) if lonc is not None else "—", "centre of the warm event", P["ink"]),
             ("Index over the core", f"{r0.get('mean', 0):+.1f}" if lonc is not None else "—", "mean of its envelope",
              P["coral"]),
             ("By the run's end", (f"{abs(mv):.0f}° {'east' if mv >= 0 else 'west'}" if mv is not None else "—"),
              (f"core at {_lon_txt(last['core'])}, {_dt.strptime(last['d'], '%Y-%m-%d').day} "
               f"{D.MON[int(last['d'][5:7]) - 1]}" if mv is not None else ""), P["teal"] if (mv or 0) < 0 else P["coral"])]
    sub = f"{D.WK[day.weekday()]} {day.day} {D.MON[day.month - 1]} {day.year}   ·   {run_txt('GFS', cycle)}   ·   24 h mean"
    width_in, hdr_in, bot_in = 14.0, 1.3, 1.9
    map_l, map_w = .045, .935
    map_h_in = width_in * map_w * 80 / 360
    gap_in, hov_in = .55, max(1.9, .12 * len(rows))
    H = hdr_in + map_h_in + gap_in + hov_in + bot_in + .25
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    D.header(fig, 18, "THE MJO CORE AND ITS ENVIRONMENT", sub, cards, hdr_in / H)
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    y_map = (bot_in + .05 + hov_in + gap_in) / H
    ax = fig.add_axes([map_l, y_map, map_w, map_h_in / H], projection=pc180)
    ax.set_extent([-180, 179.99, -40, 40], crs=pc180)
    _geo_ground(ax, pc, None, "50m")
    j = np.abs(LA) <= 41
    la = LA[j]
    xs = np.arange(361) - 180.0                       # data longitude 0..360 -> x -180..180 on the 180-centred map
    sm = gaussian_filter(I, 1.0, mode=("nearest", "wrap"))[j]
    sm = np.hstack([sm, sm[:, :1]])
    fine = zoom(sm, 3, order=3)
    rg = cm(np.clip((fine + vmax) / (2 * vmax), 0, 1))
    rg[..., 3] = np.clip(np.abs(fine) / (vmax * .4), 0, 1) * .88
    ax.imshow(rg, extent=[-180, 180, la[-1], la[0]], origin="upper", interpolation="bilinear", transform=pc180,
              zorder=1)
    cp = gaussian_filter(np.sqrt(np.maximum(cape, 0)) * I, 1.0, mode=("nearest", "wrap"))[j]
    cp = np.hstack([cp, cp[:, :1]])
    try:
        ax.contour(xs, la, cp, [500, 1000, 1500], colors=[P["wine"]], linewidths=1.2,
                   linestyles=[(0, (4, 2))], transform=pc180, zorder=4)
    except Exception:  # noqa: BLE001
        pass
    s = 5
    jj = np.where(j)[0][::s]
    ii = np.arange(0, 360, s)
    ax.quiver(ii - 180.0, LA[jj], u[jj][:, ii], v[jj][:, ii], transform=pc180, zorder=5, color=P["ink"], alpha=.6,
              scale=840, width=.0008, headwidth=3.8, headlength=4)
    for y_ in (15, -15):
        ax.plot([-180, 180], [y_, y_], color=P["line"], lw=.6, ls=(0, (3, 3)), transform=pc180, zorder=4)
    ax.plot([-180, 180], [0, 0], color=P["muted"], lw=.6, transform=pc180, zorder=4)
    for nm, a_, b2 in GLOBE_SECT:
        ax.plot([a_ - 180, a_ - 180], [-40, 40], color=P["muted"], lw=.5, ls=(0, (4, 3)), alpha=.7, transform=pc180,
                zorder=4)
        ax.text((a_ + b2) / 2 - 180, 37, nm, transform=pc180, ha="center", va="top", fontsize=8,
                fontweight="bold", color=P["ink"], zorder=6,
                path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])])
    if lonc is not None:
        xc = (lonc % 360) - 180
        ax.scatter([xc], [0], s=200, c="white", edgecolors=P["ink"], linewidths=2.0, transform=pc180, zorder=7)
        ax.text(xc, 3.2, "core", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=P["ink"],
                transform=pc180, zorder=7, path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])])
    for x_ in range(0, 360, 30):
        ax.text(x_ - 180, -41, _lon_txt(x_), transform=pc180, ha="center", va="top", fontsize=7.5, color=P["muted"])
    for y_ in range(-30, 31, 15):
        ax.text(-.004, (y_ + 40) / 80, "EQ" if y_ == 0 else f"{abs(y_)}°{'N' if y_ > 0 else 'S'}",
                transform=ax.transAxes, ha="right", va="center", fontsize=7.5, color=P["muted"])
    for nm, y, x in (("المحيط الهندي", -28, 75), ("المحيط الهادي", -28, 205), ("المحيط الأطلسي", -28, 340)):
        ax.text(x - 180, y, F.en(nm), transform=pc180, ha="center", fontsize=9, color="#7a9aa0", style="italic",
                path_effects=[pe.withStroke(linewidth=2.6, foreground=P["paper"])], zorder=5)
    # (b) the index along the equator over the run's days, with the core's path, on the map's own longitudes
    bx = fig.add_axes([map_l, (bot_in + .05) / H, map_w, hov_in / H])
    bx.set_facecolor(P["paper"])
    pr_ = np.array([r["prof"] for r in rows], float)
    pr_ = np.hstack([pr_, pr_[:, :1]])
    rgb = cm(np.clip((pr_ + vmax) / (2 * vmax), 0, 1))
    rgb[..., 3] = np.clip(np.abs(pr_) / (vmax * .4), 0, 1) * .9
    stp = 360.0 / (pr_.shape[1] - 1)
    bx.imshow(rgb, extent=[-stp / 2, 360 + stp / 2, len(rows) - .5, -.5], aspect="auto", interpolation="bilinear")
    cl = np.array([(r["core"] % 360) if r.get("core") is not None else np.nan for r in rows], float)
    yy = np.arange(len(rows), dtype=float)
    for n in range(1, len(cl)):                      # break the line where the core crosses 0°/360°
        if np.isfinite(cl[n]) and np.isfinite(cl[n - 1]) and abs(cl[n] - cl[n - 1]) > 180:
            cl = np.insert(cl, n, np.nan); yy = np.insert(yy, n, np.nan)
            break
    bx.plot(cl, yy, color=P["ink"], lw=1.8)
    bx.axhline(k0, color=P["coral"], lw=1.4, ls=(0, (4, 3)))
    for nm, a_, b2 in GLOBE_SECT:
        bx.axvline(a_, color=P["muted"], lw=.5, ls=(0, (4, 3)), alpha=.7)
    bx.set_xlim(0, 360); bx.set_ylim(len(rows) - .5, -.5)
    bx.set_xticks(list(range(0, 361, 30)))
    bx.set_xticklabels([_lon_txt(x) for x in range(0, 361, 30)], fontsize=7.5, color=P["muted"])
    lab = list(range(0, len(rows), 2))
    bx.set_yticks(lab)
    bx.set_yticklabels([f"{int(rows[n]['d'][8:10])} {D.MON[int(rows[n]['d'][5:7]) - 1]}" for n in lab], fontsize=7.5,
                       color=P["muted"])
    bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    fig.text(map_l, (bot_in + .05 + hov_in + .12) / H, "ALONG THE EQUATOR  (15°S-15°N)  ·  the run's days",
             fontsize=8.5, fontweight="bold", color=P["ink"])
    key(fig, [.06, 1.0 / H, .34, .13 / H], cm, -vmax, vmax, [-37.5, -25, -12.5, 0, 12.5, 25, 37.5],
        "WARM / COLD EVENT INDEX (2 m / 800 hPa)", fmt=lambda q: f"{q:g}")
    note(fig, .06, .68, ["coral: warm event  ·  teal: cold event  ·  arrows: 800 hPa flow",
                         "wine dashes: CAPE coupled to the event (sqrt CAPE x index, every 500)  ·  white dot: the core"],
         fs=7.2)
    note(fig, .52, 1.25, ["Under the map: the index along the equator for the run's days; ink line = the core,",
                          "coral dashes = this day. The core stays in its envelope until another one is",
                          "twice as strong (mean index x sqrt of its peak latent heating)."], fs=7.2)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
    D._shrink(path, 256, True)
