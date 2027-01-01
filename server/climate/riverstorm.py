"""Thunderstorm outlook along the atmospheric river, ECMWF only (Fahad, 25 Nov 2026, after Dr. Khalid Al-Otaibi's
"Atmospheric River Tracking - Thunderstorm Outlook" from DWD-ICON: «ضيفها لتبويب الجوي لكن باستخدام الأوروبي»).

For every day of the river tab:
  • the chance (%) of a strong storm (PERSIANN 20 mm or more within 25 km in the UTC day) from the ingredients of the
    ECMWF 12 UTC run (stormec_study.py: rain of the day, most-unstable CAPE of 09-21 UTC, deep shear, PW, RH 700/500,
    T500, ground, season), joined by the logistic fit in stormec_coef.json;
  • the core of the river: the strongest transport (IVT smoothed over ~1 degree), followed day to day within 8 degrees
    ("feature continuity"), started near Arabia and the Arabian Sea;
  • around the core (500 km): the largest chance and the mean chance, for the time panel under the map.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_BOX = (3.0, 24.0, 38.0, 75.0)        # south, north, west, east: where the core is looked for and followed (the
                                          # river toward Arabia, not the Bay of Bengal one); the storm panel's core
# the dated line on the river maps follows the branch over the Red Sea and Arabia (Fahad, 29 Nov 2026, Dr. Khalid's
# "Atmospheric River Tracking" map; the Arabian Sea core «لا يهمنا», 28 Nov 2026): its own box and a lower edge, as
# that branch is weaker than the ocean core
ARABIA_BOX = (14.0, 36.0, 33.0, 56.0)
ARABIA_MIN = 180.0
STORM_BOX = (0.0, 37.0, 27.0, 80.0)       # south, north, west, east: the chance is shown only here, around the area
                                          # the fit was made and tested on (2-33 N, 34-75 E);
                                          # to 27 E and 37 N since 1 Jan 2027 for the frame of the moving storms
# the Kingdom's towns on the storm map, soft and small (the main cities are already in river.PLACES)
KSA_TOWNS = [("تبوك", 28.38, 36.57, "e"), ("ضباء", 27.35, 35.70, "w"), ("الوجه", 26.24, 36.45, "w"),
             ("أملج", 25.05, 37.27, "w"), ("ينبع", 24.09, 38.06, "w"), ("رابغ", 22.80, 39.03, "w"),
             ("الطائف", 21.27, 40.42, "s"), ("الليث", 20.15, 40.27, "w"), ("القنفذة", 19.13, 41.08, "e"),
             ("الباحة", 20.01, 41.47, "e"), ("نجران", 17.49, 44.13, "e"),
             ("حائل", 27.52, 41.69, "e"), ("بريدة", 26.33, 43.97, "e"), ("سكاكا", 29.97, 40.21, "e"),
             ("عرعر", 30.98, 41.04, "e"), ("الدمام", 26.43, 50.10, "s"), ("العلا", 26.61, 37.92, "e"),
             ("خيبر", 25.70, 39.29, "e"), ("وادي الدواسر", 20.47, 44.78, "e")]
# the storm map over Arabia only (Fahad, 28 Nov 2026: «احذف ما يخص بحر العرب لأنه لا يهمنا في الجزيرة العربية»): south,
# north, west, east; the time panel follows three fixed stretches of the Hijaz coast (sea + coast + near slopes)
MAP_BOX = (12.0, 33.0, 32.5, 60.0)
# the three stretches = the river's coast gates (Fahad 16 Dec 2026: «في خريطة العواصف أيضا احذف المربعات واعتمد ذات
# المنهج في البوابات»): north Rabigh to Haql, middle Al-Lith to Rabigh, south Jazan to Al-Lith; nothing drawn
SECTORS = [("الشمال: من رابغ إلى حقل", (22.8, 29.5, 34.4, 39.6), "#1f7a80"),
           ("الوسط: من الليث إلى رابغ", (20.15, 22.8, 38.2, 41.0), "#f4a261"),
           ("الجنوب: من جازان إلى الليث", (16.4, 20.15, 39.5, 43.4), "#e05a47")]
GATE_HJ = 200.0
DARK_RST = False   # 11 Dec 2026: back to the light ground of Dr. Khalid's thunderstorm outlook (Fahad «بنفس ألوان الدكتور»); was True   # 4 Dec 2026 (Fahad «جهز معاينه»): dark ground, no chance under 10 %, a readable time panel
BG_D = "#151b22"
PANEL_DAYS = 8                            # the panel shows the first 8 days: the Hijaz storms are a short-range reading                           # river.GATE_IVT["hj"]: the river reaches the Jeddah-Makkah coast


def sector_max(p, lat, lon):
    out = []
    for _, (s_, n_, w_, e_), _c in SECTORS:
        j = (lat >= s_) & (lat <= n_)
        i = (lon >= w_) & (lon <= e_)
        a = p[np.ix_(j, i)] if p is not None else None
        if a is not None:   # the Kingdom's side of the Red Sea only (the coast gates of river.py)
            import river as _RV
            LA, LO = np.meshgrid(lat[j], lon[i], indexing="ij")
            a = np.where(LO > _RV.red_sea_axis(LA), a, np.nan)
        out.append(None if a is None or not np.isfinite(a).any() else round(float(np.nanmax(a))))
    return out


CORE_MIN = 250.0
JUMP_KM = 1200.0                          # the centre moves less than this in a day, or it is another river
RADIUS_KM = 500.0
PAL = [(2, "#e8e6fb", 0), (5, "#c9c3f5", 140), (10, "#7fc8e8", 190), (15, "#27d7d0", 210), (20, "#8cf37a", 225),
       (25, "#f4ee1d", 235), (30, "#ffb000", 240), (40, "#ff5810", 245), (50, "#e20000", 248), (60, "#8a0012", 250),
       (70, "#575757", 250), (85, "#c9c9c9", 250)]


def coef():
    p = os.path.join(HERE, "stormec_coef.json")
    return json.load(open(p)) if os.path.exists(p) else None


# ---------------------------------------------------------------- ingredients
def steps_of(cycle, fh0):
    """the IFS steps inside 09-21 UTC of the day starting fh0 hours after the run, the 15 UTC one, and the rain pair"""
    import ecmwf
    st = ecmwf.steps(cycle)
    inst = [s for s in st if fh0 + 9 <= s <= fh0 + 21]
    mid = min(inst, key=lambda s: abs(s - (fh0 + 15))) if inst else None
    return inst, mid, (fh0, fh0 + 24)


def fetch_day(cycle, fh0, js, is_):
    """raw ingredient fields of one UTC day (bytes fetched in threads, decoded on this thread: pygrib is not
    thread-safe). None when the day runs past the end of the IFS run."""
    import ecmwf
    inst, mid, (a, b) = steps_of(cycle, fh0)
    if not inst or b > ecmwf.steps(cycle)[-1]:
        return None
    return _fetch(cycle, inst, mid, a, b, js, is_)


def fetch_hour(cycle, s, js, is_):
    """the same ingredients around one IFS step s (Fahad, 28 Nov 2026: «العواصف الرعدية على مسار النهر خليها كل ٣
    ساعات»): the instability, shear, moisture and T500 of that hour, and the rain of the 24 h centred on it (the fit
    is for a day's rain), so the chance moves with the hour. None when s +- 12 h leaves the run."""
    import ecmwf
    st = ecmwf.steps(cycle)
    if s - 12 < 0 or s + 12 > st[-1]:
        return None
    a = min(st, key=lambda x: abs(x - (s - 12)))
    b = min(st, key=lambda x: abs(x - (s + 12)))
    return _fetch(cycle, [s], s, a, b, js, is_)


def _fetch(cycle, inst, mid, a, b, js, is_):
    import ecmwf
    jobs = [("mucape", "", s) for s in inst] + [("tp", "", a), ("tp", "", b)]
    jobs += [(p, lv, mid) for p, lv in (("10u", ""), ("10v", ""), ("u", "500"), ("v", "500"), ("r", "700"),
                                         ("r", "500"), ("t", "500"), ("tcwv", ""))]

    def pull(j):
        p, lv, fh = j
        key = (cycle, fh, p, lv)
        if key not in ecmwf._raw:
            it = next(x for x in ecmwf._index(cycle, fh) if x["param"] == p and x.get("levelist", "") == lv)
            ecmwf._raw[key] = ecmwf._get(ecmwf._url(cycle, fh) + ".grib2",
                                         (it["_offset"], it["_offset"] + it["_length"] - 1))
    for fh in sorted({j[2] for j in jobs}):
        ecmwf._index(cycle, fh)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(pull, jobs))
    raw = {}
    for p, lv, fh in jobs:
        raw.setdefault(p + lv, []).append(ecmwf._field(cycle, fh, p, lv)[js, is_].astype(np.float32))
    return raw


def probability(raw, hgt, land, doy, C):
    import stormec_study as S
    f = S.features(raw, hgt, land, doy)
    z = C["icpt"] + sum(c * f[n] for n, c in zip(C["names"], C["coef"]))
    return 100.0 / (1.0 + np.exp(-z))


def limit(p, lat, lon):
    """the chance outside STORM_BOX set to NaN (not tested there)"""
    s, n, w, e = STORM_BOX
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    return np.where((LA >= s) & (LA <= n) & (LO >= w) & (LO <= e), p, np.nan).astype(np.float32)


# ---------------------------------------------------------------- the core of the river
def _km(la0, lo0, la, lo):
    r = np.radians
    return 6371.0 * np.arccos(np.clip(np.sin(r(la0)) * np.sin(r(la)) + np.cos(r(la0)) * np.cos(r(la)) * np.cos(r(lo - lo0)), -1, 1))


def track(mags, lat, lon, box=None, cmin=None):
    """[(lat, lon, ivt) or None] per day: the centre of the river over the Arabian Sea and its approaches to Arabia
    (SEED_BOX): the transport-weighted centre of the part >= CORE_MIN (smoothed over ~1 degree), so it moves with the
    body of the river instead of jumping between separate maxima; ivt = the largest value there"""
    from scipy.ndimage import gaussian_filter, label
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    s, n, w, e = box or SEED_BOX
    cmin = CORE_MIN if cmin is None else cmin
    prev = None
    inbox = (LA >= s) & (LA <= n) & (LO >= w) & (LO <= e)
    out = []
    for m in mags:
        if m is None:
            out.append(None)
            continue
        sm = gaussian_filter(m, 3)
        wt = np.where(inbox, np.clip(sm - cmin, 0, None), 0.0)
        lab, nl = label(wt > 0)
        new = prev is None
        if nl == 0:
            out.append(None)
            continue
        size = np.bincount(lab.ravel(), weights=wt.ravel())
        size[0] = 0
        if prev is not None:                      # keep with the same body when it is still there
            cen = [(_centre(lab == q, wt, LA, LO), q) for q in range(1, nl + 1) if size[q] > 0.25 * size.max()]
            c, q = min(cen, key=lambda c: _km(prev[0], prev[1], c[0][0], c[0][1]))
            if _km(prev[0], prev[1], c[0], c[1]) > JUMP_KM:   # no body near yesterday's: a new river, a new line
                q, new = int(np.argmax(size)), True
        else:
            q = int(np.argmax(size))
        if (lab == q).sum() < 40:                 # less than ~2.5 square degrees: no river body
            out.append(None)
            prev = None
            continue
        wt = np.where(lab == q, wt, 0.0)
        out.append((float((wt * LA).sum() / wt.sum()), float((wt * LO).sum() / wt.sum()), float(sm[wt > 0].max()),
                    bool(new)))
        prev = out[-1]
    return out


def _centre(mask, wt, LA, LO):
    w = np.where(mask, wt, 0.0)
    return float((w * LA).sum() / w.sum()), float((w * LO).sum() / w.sum())


def around(p, core, lat, lon):
    """(largest, mean) chance within 500 km of the core"""
    if p is None or core is None:
        return None, None
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    v = p[_km(core[0], core[1], LA, LO) <= RADIUS_KM]
    v = v[np.isfinite(v)]
    return (float(v.max()), float(v.mean())) if v.size else (None, None)


# ---------------------------------------------------------------- pictures
def colour(p):
    vs = np.array([s[0] for s in PAL], float)
    rgb = np.array([[int(s[1][i:i + 2], 16) / 255 for i in (1, 3, 5)] for s in PAL], float)
    al = np.array([s[2] for s in PAL], float) / 255
    out = np.zeros(p.shape + (4,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(p, vs, rgb[:, ch])
    a = np.interp(p, vs, al)
    a[p < vs[0]] = 0
    out[..., 3] = a
    return out


def draw_track(ax, cores, days, k, fam, F, colour_="#1d2530", dark=False):
    """the path of the core up to the shown day (Fahad, 29 Nov 2026: the line grows day by day with its dates, like
    Dr. Khalid's "Atmospheric River Tracking" map): a dark line with a dot and an English date at every day it has
    passed, and a ringed dot where the core is on the shown day"""
    from matplotlib import patheffects as pe
    pts = [(i, c) for i, c in enumerate(cores) if c is not None and i <= k]
    if not pts:
        return
    halo = [pe.withStroke(linewidth=2.6, foreground=(1, 1, 1, 0.85))]
    ink = "#1d2530"
    if dark:   # the dark river map (4 Dec 2026): a light line with a dark halo
        colour_, ink = "#f4f6f8", "#f4f6f8"
        halo = [pe.withStroke(linewidth=2.6, foreground=(0.07, 0.09, 0.11, 0.85))]
    seg = []
    for i, c in pts:
        if seg and (i - seg[-1][0] > 1 or (len(c) > 3 and c[3])):
            if len(seg) > 1:
                ax.plot([q[1][1] for q in seg], [q[1][0] for q in seg], color=colour_, lw=1.7, zorder=7,
                        path_effects=halo, solid_capstyle="round", solid_joinstyle="round")
            seg = []
        seg.append((i, c))
    if len(seg) > 1:
        ax.plot([q[1][1] for q in seg], [q[1][0] for q in seg], color=colour_, lw=1.7, zorder=7, path_effects=halo,
                solid_capstyle="round", solid_joinstyle="round")
    now = cores[k] if 0 <= k < len(cores) else None
    placed = [now[:2]] if now is not None else []
    lab = dict(fontsize=7.4 if dark else 6.4, color=ink, family=fam, path_effects=halo, zorder=8)
    for i, c in reversed(pts):                    # the newest dates first, so they win the room
        if i == k:
            continue
        ax.plot(c[1], c[0], "o", ms=3.0, color=colour_, mec="#111" if dark else "white", mew=0.6, zorder=8)
        if all(abs(c[0] - p[0]) > 1.4 or abs(c[1] - p[1]) > 4.0 for p in placed):   # no piled-up dates
            placed.append(c[:2])
            ax.text(c[1] + 0.6, c[0], F.en_day(days[i]), ha="left", va="center", **lab)
    if now is not None:
        ax.plot(now[1], now[0], "o", ms=9, color="none", mec=colour_, mew=1.3, zorder=9)
        ax.plot(now[1], now[0], "o", ms=4.2, color="#e8423f", mec="white", mew=0.7, zorder=9)
        ax.text(now[1] + 0.8, now[0] + 0.25, F.en_day(days[k]), ha="left", va="bottom", fontsize=8.4 if dark else 7.2,
                color=ink, family=fam, fontweight="bold", path_effects=halo, zorder=9)


def hijaz_panel(fig, rect, series, now, gate, fam, F):
    """the time panel: the largest chance in each Hijaz stretch every 3 hours (6 after day 6), faint bars where the
    river reaches the Hijaz gate (IVT >= 200), the shown time marked"""
    from datetime import datetime, timedelta
    ax = fig.add_axes(rect)
    ink, grid_, lw_ = ("#dfe5ea", "#2c3540", 2.4) if DARK_RST else ("#5b6673", "#eef1f4", 1.5)
    if DARK_RST:
        ax.set_facecolor(BG_D)
    t = series["t"]
    if not t:
        ax.axis("off")
        return
    t0 = datetime(t[0].year, t[0].month, t[0].day)
    x = np.array([(q - t0).total_seconds() / 86400 for q in t])
    xmax = float(min(PANEL_DAYS, np.ceil(x[-1] + 1e-6)))
    for d_, ivt in (gate or []):
        if ivt is None or ivt < GATE_HJ:
            continue
        xd = (datetime(d_.year, d_.month, d_.day) - t0).days
        if 0 <= xd < xmax:
            a = min(.32, .1 + .22 * (ivt - GATE_HJ) / 300)
            ax.axvspan(xd, xd + 1, ymin=0, ymax=1, color="#5ba6e8", alpha=a, lw=0, zorder=0)
    for i, (nm_, _b, c_) in enumerate(SECTORS):
        y = np.array([np.nan if v is None or v[i] is None else v[i] for v in series["v"]], float)
        ax.plot(x, y, color=c_, lw=lw_, zorder=3)
    if now is not None:
        xn = (now - t0).total_seconds() / 86400
        ax.axvline(xn, color="#ffffff" if DARK_RST else "#1d2530", lw=.9, alpha=.75, zorder=4)
    ax.set_xlim(0, xmax)
    if DARK_RST:   # the scale follows the values (Fahad 4 Dec 2026: flat lines on a 0-100 axis said nothing)
        top = max([v for vv in series["v"] for v in (vv or []) if v is not None] + [0])
        ym = int(min(100, max(20, np.ceil(top * 1.3 / 10) * 10)))
        tk = [0, ym // 2, ym]
    else:
        ym, tk = 100, [0, 25, 50, 75, 100]
    ax.set_ylim(0, ym)
    ax.set_yticks(tk)
    ax.set_yticklabels([f"{v}%" if DARK_RST else str(v) for v in tk], fontsize=8 if DARK_RST else 6.5, color=ink, family=fam)
    days_ = [t0 + timedelta(days=k) for k in range(int(xmax))]
    ax.set_xticks([k + .5 for k in range(len(days_))])
    ax.set_xticklabels([str(d.day) for d in days_], fontsize=8 if DARK_RST else 6.5, color=ink, family=fam)
    ax.set_xticks(range(len(days_) + 1), minor=True)
    ax.tick_params(which="major", length=0)
    ax.tick_params(which="minor", length=3, color="#c5ccd3")
    ax.grid(axis="x", which="minor", color=grid_, lw=.6)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#4a5562" if DARK_RST else "#c5ccd3")
    # the key, right to left, above the panel
    items = [(nm_, c_) for nm_, _b, c_ in SECTORS] + [("النهر يبلغ الحجاز", "#5ba6e8")]
    xk = 1.0
    rend = fig.canvas.get_renderer() if DARK_RST else None
    for nm_, c_ in items:
        t_ = ax.text(xk, 1.08, F.en(nm_), transform=ax.transAxes, ha="right", va="bottom",
                     fontsize=7.6 if DARK_RST else 6.3, color="#eef2f5" if DARK_RST else "#33414f", family=fam)
        ax.plot([xk + .006, xk + .026], [1.115, 1.115], transform=ax.transAxes, color=c_, lw=2.2 if c_ != "#5ba6e8" else 5,
                alpha=1 if c_ != "#5ba6e8" else .35, clip_on=False)
        if DARK_RST:   # measured width: the guessed one ran the last name off the picture
            bb = t_.get_window_extent(rend).transformed(ax.transAxes.inverted())
            xk -= .05 + (bb.x1 - bb.x0)
        else:
            xk -= .04 + .0098 * len(F.en(nm_))


def draw_panel(fig, rect, days, peak, mean, k, fam, F):
    """the time panel under the map: the largest and the mean chance within 500 km of the core, the shown day marked"""
    ax = fig.add_axes(rect)
    x = np.arange(len(days))
    pk = np.array([np.nan if v is None else v for v in peak])
    mn = np.array([np.nan if v is None else v for v in mean])
    ax.fill_between(x, 0, np.nan_to_num(pk), where=np.isfinite(pk), color="#ffd9c7", alpha=0.6, lw=0)
    ax.plot(x, pk, color="#1d2530", lw=1.6)
    ax.plot(x, mn, color="#7a8794", lw=1.2, ls=(0, (4, 2)))
    if 0 <= k < len(days):
        ax.axvline(k, color="#e0535a", lw=1, alpha=0.7)
        if not np.isnan(pk[k]):
            ax.plot(k, pk[k], "o", ms=5, color="#e0535a", mec="white", mew=0.8, zorder=5)
    ax.set_xlim(-0.3, len(days) - 0.7)
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_yticklabels([str(v) for v in (0, 25, 50, 75, 100)], fontsize=6.5, color="#5b6673", family=fam)
    ax.set_xticks(x)
    ax.set_xticklabels([str(d.day) for d in days], fontsize=6.5, color="#5b6673", family=fam)
    ax.tick_params(length=2, color="#c5ccd3")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#c5ccd3")
    ax.grid(axis="y", color="#e6eaee", lw=0.6)
    ax.set_facecolor("#ffffff")
    fig.text(rect[0] + rect[2], rect[1] + rect[3] * 1.12,
             "Along the river core (within 500 km): solid = highest chance, dashed = mean",
             ha="right", va="bottom", fontsize=7, color="#33414f", family=fam)


CYC = ""            # the run named under the picture's title (river.py sets it before the pictures)
NEW_DESIGN = True   # 16 Dec 2026: our own coral & teal design (rivdesign.storm_map, Fahad «انشر»)


def draw(path, p, lat, lon, land, series, now, mag=None, gate=None, width_px=1400, daily=False):
    if NEW_DESIGN:
        import rivdesign
        return rivdesign.storm_map(path, p, lat, lon, land, mag, series, now, gate, cycle_txt=CYC, daily=daily)
    return draw_old(path, p, lat, lon, land, series, now, mag, gate, width_px)


def draw_old(path, p, lat, lon, land, series, now, mag=None, gate=None, width_px=1400):
    """series = {"t": [Makkah datetimes], "v": [[north, middle, south] chance]}, now = the shown Makkah time,
    gate = [(date, IVT at the Hijaz gate)]"""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import to_rgb
    from scipy.ndimage import gaussian_filter, zoom
    import figures as F
    import river as RV
    fam = RV._font()
    S, N, W, E = MAP_BOX                      # Arabia and its seas only
    j = (lat >= S) & (lat <= N)
    i = (lon >= W) & (lon <= E)
    la, lo = lat[j], lon[i]
    sb = lambda a: a[np.ix_(j, i)]  # noqa: E731
    kx = math.cos(math.radians((S + N) / 2))
    asp = (N - S) / ((E - W) * kx)
    key_h, pan_h = 0.12, 0.26                     # fractions of the map height: colour key, time panel
    tot = 1 + key_h + pan_h
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * asp * tot), dpi=200)
    fig.patch.set_facecolor(BG_D if DARK_RST else "#ffffff")
    ax = fig.add_axes([0, (key_h + pan_h) / tot, 1, 1 / tot])
    up = 4
    ext = [lo[0], lo[-1], la[-1], la[0]]
    lf = np.clip(gaussian_filter(zoom(sb(land).astype(float), up, order=1), 1.0), 0, 1)
    sea, ground = np.array(to_rgb(RV.SEA)), np.array(to_rgb(RV.LAND))
    if DARK_RST:
        sea, ground = np.array([0.12, 0.16, 0.21]), np.array([0.22, 0.22, 0.21])
    rgb = sea[None, None, :] * (1 - lf[..., None]) + ground[None, None, :] * lf[..., None]
    ax.imshow(rgb, extent=ext, interpolation="bilinear", zorder=0)
    if p is not None:
        pp = np.clip(gaussian_filter(zoom(np.nan_to_num(sb(p)), up, order=1), 1.0), 0, 100)
        if DARK_RST:   # under 10 % says nothing and only stains the sea
            pp = np.where(pp < 10, 0, pp)
        ax.imshow(colour(pp), extent=ext, interpolation="bilinear", zorder=1)
    flo, fla = np.linspace(lo[0], lo[-1], lf.shape[1]), np.linspace(la[0], la[-1], lf.shape[0])
    if mag is not None:                       # the river itself: its 260 and 480 outlines (the ARIP yellow and coral)
        mm = gaussian_filter(zoom(sb(mag), up, order=1), 1.2)
        if DARK_RST:   # one white dashed edge of the river
            ax.contour(flo, fla, mm, levels=[260], colors=["#ffffff"], linewidths=[1.2], linestyles=[(0, (5, 3))],
                       alpha=.85, zorder=4)
        else:
            ax.contour(flo, fla, mm, levels=[260, 480], colors=["#2b5f93", "#17324f"], linewidths=[1.0, 1.4], alpha=.9,
                       zorder=4)
    ax.contour(flo, fla, lf, levels=[0.5], colors=["#8a96a3" if DARK_RST else "#5d6670"], linewidths=[.5], zorder=3)
    txt = [pe.withStroke(linewidth=1.4, foreground=(1, 1, 1, 0.75))]
    dk = [pe.withStroke(linewidth=2.6, foreground=BG_D)]
    inside = lambda y, x: S + 1 < y < N - 1 and W + 1 < x < E - 1  # noqa: E731
    for nm, y, x in [q for q in RV.SEAS if inside(q[1], q[2])]:
        ax.text(x, y, F.en(nm), ha="center", va="center", fontsize=8.5 if DARK_RST else 8,
                color="#7f93a8" if DARK_RST else "#7a93ab", family=fam, zorder=5,
                path_effects=dk if DARK_RST else txt, fontweight="normal", alpha=0.9)
    for nm, y, x, side in [q for q in RV.PLACES if inside(q[1], q[2])]:
        if DARK_RST:
            dx, dy, ha = {"e": (.4, .05, "left"), "w": (-.4, .05, "right"), "n": (.15, .5, "center"), "s": (0, -.5, "center")}[side]
            ax.plot(x, y, "o", ms=3, color="#ffffff", mec=BG_D, mew=.5, zorder=6)
            ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=9, color="#f2f5f8", family=fam,
                    path_effects=dk, zorder=6)
            continue
        # the main cities in the same soft hand as the Kingdom's towns (Fahad, 28 Nov 2026), a touch larger
        ax.plot(x, y, "o", ms=1.8, color="#7b8590", mec="none", zorder=6)
        # Makkah's name above its dot, clear of Taif (Fahad, 3 Dec 2026: «مكة مزاحمه الطائف»)
        dx, dy, ha = {"e": (.45, .05, "left"), "w": (-.45, .05, "right"), "n": (0, .5, "center"), "s": (0, -.5, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=6.2,
                color="#69737e", family=fam, path_effects=[pe.withStroke(linewidth=1.2, foreground=(1, 1, 1, 0.7))],
                zorder=6, fontweight="normal", alpha=.95)
    # the Kingdom's regions and its towns in a soft hand (Fahad, 28 Nov 2026: «حسن الخريطة بتقسيمها إلى مناطق مع ذكر
    # أسماء المدن بخط ناعم»)
    try:
        import sa_geo
        for r_ in sa_geo.regions():
            g_ = r_["geom"]
            for poly in getattr(g_, "geoms", [g_]):
                xs, ys = poly.exterior.xy
                ax.plot(xs, ys, color="#8b949e", lw=.35, alpha=.45 if DARK_RST else .75, zorder=3)
    except Exception as e:  # noqa: BLE001
        print("storm map regions failed", repr(e)[:100], flush=True)
    soft = [pe.withStroke(linewidth=1.2, foreground=(1, 1, 1, 0.7))]
    for nm, y, x, side in KSA_TOWNS:
        if DARK_RST:
            dx, dy, ha = {"e": (.35, 0, "left"), "w": (-.35, 0, "right"), "s": (0, -.5, "center"), "n": (0, .5, "center")}[side]
            ax.plot(x, y, "o", ms=2.4, color="#cfd6dd", mec="none", zorder=6)
            ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=7.6, color="#cfd6dd", family=fam,
                    path_effects=dk, zorder=6)
            continue
        ax.plot(x, y, "o", ms=1.6, color="#7b8590", mec="none", zorder=6)
        dx, dy, ha = {"e": (.4, 0, "left"), "w": (-.4, 0, "right"), "s": (0, -.55, "center"), "n": (0, .55, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=5.6, color="#69737e", family=fam,
                path_effects=soft, zorder=6, fontweight="normal", alpha=.95)
    ax.set_xlim(W, E)
    ax.set_ylim(S, N)
    ax.set_aspect(1 / kx)
    ax.axis("off")
    # colour key strip
    y0 = (pan_h + 0.42 * key_h) / tot
    bx = fig.add_axes([0.12, y0, 0.76, 0.2 * key_h / tot])
    k0 = 10 if DARK_RST else 2   # the dark map hides under 10 %, so the key starts there
    vv = np.linspace(k0, 90, 400)[None, :]
    c = colour(vv)
    c[..., 3] = np.maximum(c[..., 3], 0.25)
    if DARK_RST:
        c[..., 3] = 1.0
    bx.imshow(c, aspect="auto", extent=[k0, 90, 0, 1])
    bx.set_xlim(k0, 90)
    bx.set_yticks([])
    bx.set_xticks([10, 20, 30, 40, 50, 60, 70, 80])
    bx.set_xticklabels([str(v) for v in (10, 20, 30, 40, 50, 60, 70, 80)], fontsize=8 if DARK_RST else 6.5,
                       color="#dfe5ea" if DARK_RST else "#5b6673", family=fam)
    bx.tick_params(length=2, color="#c5ccd3")
    for s in bx.spines.values():
        s.set_visible(False)
    fig.text(0.5, (pan_h + 0.83 * key_h) / tot, "Chance of a severe thunderstorm (%)   ·   white dashed line: "
             "edge of the atmospheric river" if DARK_RST else "Chance of a severe thunderstorm (%)", ha="center",
             va="center", fontsize=8.5 if DARK_RST else 7.5, color="#eef2f5" if DARK_RST else "#33414f", family=fam)
    if not DARK_RST:
        fig.text(0.5, (pan_h + 0.06 * key_h) / tot, "Blue lines: atmospheric river edge, 260 and 480",
                 ha="center", va="center", fontsize=6.8, color="#5b6673", family=fam)
    hijaz_panel(fig, [0.07, 0.17 * pan_h / tot, 0.88, 0.6 * pan_h / tot], series, now, gate, fam, F)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=BG_D if DARK_RST else "#ffffff")
    b = ax.get_position()        # the map's place in the picture, for tap-a-point coordinates on the page (both the
    pan = [round(float(v), 5) for v in (b.x0, b.x1, b.y0, b.y1)] + [W, E, S, N]   # day maps and the 3-hourly ones)
    F.GEO["rst.png"] = F.GEO["rsth.png"] = [pan]
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- every 3 hours (28 Nov 2026)
_H = {}


def _prob(job):
    k, h, s, path = job
    g = _H
    try:
        raw = (icon_fetch_hour if g.get("icon") else fetch_hour)(g["cycle"], s, g["js"], g["is_"])
        if raw is None:
            return job, None
        p = limit(probability(raw, g["hgt"], g["land"], g["doy"][k], g["C"]), *g["grid"])
        return job, p.astype(np.float16)
    except Exception as e:  # noqa: BLE001
        print("river storms hourly failed", k, h, repr(e)[:160], flush=True)
        return job, None


def _draw(job):
    (k, h, s, path), p, now = job
    g = _H
    try:
        draw(path + ".png", p.astype(np.float32), *g["grid"], g["land"], g["series"], now, mag=g["mags"][k],
             gate=g["gate"])
        from PIL import Image
        Image.open(path + ".png").convert("RGB").save(path + ".webp", "WEBP", quality=80, method=4)
        os.remove(path + ".png")
        return True
    except Exception as e:  # noqa: BLE001
        print("river storms picture failed", k, repr(e)[:160], flush=True)
        return False


def hourly(cycle, out_fig, days, grid, land, hgt, mags, C, js, is_, gate=None, procs=2, log=print, use_icon=False):
    """rsth_KK_HH.webp at every IFS step (3-hourly to 144 h, 6-hourly after), HH = Makkah hour, KK = the river day
    of that Makkah date; two passes: the chance of every step, then the pictures with the whole Hijaz panel.
    Returns hrs[k] = [{h, z: [north, middle, south]}]"""
    import time
    from datetime import datetime, timedelta
    from multiprocessing import get_context
    import ecmwf
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    di = {d: k for k, d in enumerate(days)}
    jobs = []
    for s in (range(0, 241, 3) if use_icon else ecmwf.steps(cycle)):
        mk = t0 + timedelta(hours=s + 3)
        k = di.get(mk.date())
        if k is None or mk.hour % 3:
            continue
        jobs.append((k, mk.hour, s, os.path.join(out_fig, f"rsth_{k:02d}_{mk.hour:02d}")))
    _H.update(icon=use_icon, cycle=cycle, js=js, is_=is_, grid=grid, land=land, hgt=hgt, mags=mags, C=C, gate=gate,
              doy=[d.timetuple().tm_yday for d in days])
    ts = time.time()
    with get_context("fork").Pool(procs) as pool:
        got = [r for r in pool.imap(_prob, jobs) if r[1] is not None]
    when = lambda j: t0 + timedelta(hours=j[2] + 3)  # noqa: E731
    _H["series"] = {"t": [when(j) for j, _ in got], "v": [sector_max(p.astype(np.float32), *grid) for _, p in got]}
    _H["move"] = [(when(j), p) for j, p in got]       # the moving storms of the page (stormmove.py)
    with get_context("fork").Pool(procs) as pool:
        ok = list(pool.imap(_draw, [(j, p, when(j)) for j, p in got]))
    res = {}
    for (j, _p), v, o in zip(got, _H["series"]["v"], ok):
        if o:
            res.setdefault(j[0], []).append({"h": j[1], "z": v})
    log("river storms hourly:", sum(ok), "of", len(jobs), "frames in", int(time.time() - ts), "s", flush=True)
    return [sorted(res.get(k, []), key=lambda x: x["h"]) for k in range(len(days))]


# ---------------------------------------------------------------- German ICON (Fahad, 19 Dec 2026)
# «احتمال العواصف على مسار النهر ... حوله للألماني ودعه كما الأنهار الجوية ٨ أيام»: the same ingredients from ICON
# (CAPE_ML for the most-unstable CAPE, TOT_PREC, U/V_10M, U/V/RELHUM/T at 500/700, TQV), up to the end of the ICON run;
# the logistic fit stays the one trained on ECMWF (no ICON archive to refit on: DWD keeps one day of runs).
ICON_PARS = {"mucape": ("CAPE_ML", ""), "tp": ("TOT_PREC", ""), "10u": ("U_10M", ""), "10v": ("V_10M", ""),
             "u500": ("U", "500"), "v500": ("V", "500"), "r700": ("RELHUM", "700"), "r500": ("RELHUM", "500"),
             "t500": ("T", "500"), "tcwv": ("TQV", "")}


def _icon_fetch(cycle, inst, mid, a, b, js, is_):
    import icon
    pre = [("CAPE_ML", "")] + [ICON_PARS[k] for k in ("tp", "10u", "10v", "u500", "v500", "r700", "r500", "t500", "tcwv")]
    icon.prefetch(cycle, sorted(set(inst) | {mid, a, b}), pre)
    raw = {"mucape": [icon.field(cycle, s, "CAPE_ML")[js, is_].astype(np.float32) for s in inst],
           "tp": [icon.field(cycle, s, "TOT_PREC")[js, is_].astype(np.float32) / 1000.0 for s in (a, b)]}  # mm -> m
    for k in ("10u", "10v", "u500", "v500", "r700", "r500", "t500", "tcwv"):
        var, lev = ICON_PARS[k]
        raw[k] = [icon.field(cycle, mid, var, lev)[js, is_].astype(np.float32)]
    return raw


def icon_fetch_day(cycle, fh0, js, is_):
    """the ingredients of one UTC day from ICON (3-hourly instants 09-21 UTC); None past the end of the ICON run"""
    import icon
    if not icon.covers(cycle, fh0) or not icon.covers(cycle, fh0 + 24):
        return None
    inst = [s for s in range(fh0 + 9, fh0 + 22, 3)]
    return _icon_fetch(cycle, inst, fh0 + 15, fh0, fh0 + 24, js, is_)


def icon_fetch_hour(cycle, s, js, is_):
    import icon
    if not icon.covers(cycle, s):
        return None
    a, b = s - 12, s + 12
    if not icon.covers(cycle, b):
        # the last 12 hours of the run (Fahad, 21 Dec 2026: reach the end of the ICON run): the 24 h rain window
        # ends at the run's end instead of 12 h after the hour
        run, off = icon.run_for(cycle)
        b = icon.steps(run)[-1] - off
        a = b - 24
    if not icon.covers(cycle, a):
        return None
    return _icon_fetch(cycle, [s], s, a, b, js, is_)
