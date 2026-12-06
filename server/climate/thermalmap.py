"""Surface temperature maps of a cold or heat wave, one per day of the case (Fahad 4 Dec 2026, 02:38 Makkah: «تهمني
القراءة السطحية وبدلا من وضعها في جدول ارسمها في خريطة للسعودية موضحا فيه درجات الحرارة لأيام الموجة»).

Cold season: the dawn minimum, the lower of GFS 2 m temperature at 00 and 03 UTC (3 and 6 AM Makkah).
Heat season: the afternoon maximum, the higher of 09 and 12 UTC (12 noon and 3 PM Makkah).
GFS 0.25 deg, the cycle of the night. Each map: the field over land, the towns with their values, a colour key.
Also a one-paragraph surface reading: the coldest (hottest) towns of each day and the fall (rise) from the day
before the case.
"""
import math
import os
from datetime import date, datetime, timedelta

import numpy as np

EXTENT = (34.0, 56.5, 15.5, 32.6)       # west, east, south, north
CUT = (13.0, 35.0, 32.0, 59.0)          # south, north, west, east of the data
T2 = [("t2", r":TMP:2 m above ground:")]
LAND = [("land", r":LAND:surface:")]
BG = "#141a21"
# (Arabic name, lat, lon, label side) — the towns the report names, spread over the regions
TOWNS = [("طريف", 31.68, 38.65, "e"), ("القريات", 31.33, 37.34, "e"), ("عرعر", 30.98, 41.04, "e"),
         ("سكاكا", 29.97, 40.21, "w"), ("رفحاء", 29.63, 43.50, "e"), ("حفر الباطن", 28.43, 45.96, "e"),
         ("تبوك", 28.38, 36.57, "e"), ("حائل", 27.52, 41.69, "e"), ("العلا", 26.62, 37.92, "e"),
         ("بريدة", 26.33, 43.97, "e"), ("الدمام", 26.43, 50.10, "w"), ("الأحساء", 25.38, 49.59, "e"),
         ("المدينة", 24.47, 39.61, "e"), ("الرياض", 24.71, 46.68, "e"), ("الدوادمي", 24.51, 44.39, "w"),
         ("ينبع", 24.09, 38.06, "w"), ("جدة", 21.54, 39.17, "w"), ("مكة", 21.42, 39.83, "s"),
         ("الطائف", 21.27, 40.42, "e"), ("الباحة", 20.01, 41.47, "w"), ("بيشة", 20.00, 42.60, "e"),
         ("وادي الدواسر", 20.46, 44.80, "e"), ("أبها", 18.22, 42.50, "e"), ("نجران", 17.49, 44.13, "e"),
         ("جازان", 16.89, 42.55, "e"), ("شرورة", 17.47, 47.11, "e")]
COLD_COLS = [(-4, "#6d3fa8"), (0, "#3f6fd1"), (4, "#4aa3df"), (8, "#7fd0c9"), (12, "#cfe7a6"), (16, "#f2d77e"),
             (20, "#f0a35e"), (26, "#d9603f")]
HEAT_COLS = [(30, "#f6e3a1"), (34, "#f2c46d"), (38, "#ec9a4e"), (42, "#dc6438"), (45, "#b8342f"), (48, "#7e1b33")]


def _cut(f):
    la = np.linspace(90, -90, f.shape[0])
    lo = np.linspace(0, 360, f.shape[1], endpoint=False)
    s, n, w, e = CUT
    j = (la >= s) & (la <= n)
    i = (lo >= w) & (lo <= e)
    return f[np.ix_(j, i)], la[j], lo[i]


def fetch(cycle, days, cold, gfs_fields=None, log=print):
    """{date: 2 m field (C)} for the case's days, plus the day before; lat, lon, land"""
    if gfs_fields is None:
        import daily
        gfs_fields = daily.gfs_fields
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    hours = (0, 3) if cold else (9, 12)
    out, lat, lon, land = {}, None, None, None
    for d in days:
        vals = []
        for h in hours:
            fh = int((datetime(d.year, d.month, d.day, h) - t0).total_seconds() // 3600)
            if fh < 0 or fh > 384:
                continue
            try:
                a, lat, lon = _cut(gfs_fields(cycle, fh, res="0p25", fields=T2)["t2"] - 273.15)
                vals.append(a)
            except Exception as e:  # noqa: BLE001
                log("thermal map: GFS 2 m not read", d, fh, repr(e)[:120], flush=True)
        if vals:
            out[d] = np.minimum.reduce(vals) if cold else np.maximum.reduce(vals)
    if out:
        try:
            fh = int((datetime(days[0].year, days[0].month, days[0].day, hours[0]) - t0).total_seconds() // 3600)
            land = _cut(gfs_fields(cycle, max(fh, 3), res="0p25", fields=LAND)["land"])[0] > 0.5
        except Exception as e:  # noqa: BLE001
            log("thermal map: land mask not read", repr(e)[:120], flush=True)
    return out, lat, lon, land


def at(f, lat, lon, la, lo):
    """bilinear value of a field at a town"""
    fj = (lat[0] - la) / (lat[0] - lat[1])
    fi = (lo - lon[0]) / (lon[1] - lon[0])
    j0, i0 = int(math.floor(fj)), int(math.floor(fi))
    a, b = fj - j0, fi - i0
    return float((1 - a) * ((1 - b) * f[j0, i0] + b * f[j0, i0 + 1]) + a * ((1 - b) * f[j0 + 1, i0] + b * f[j0 + 1, i0 + 1]))


def draw(path, f, lat, lon, land, cold, label, width_px=1400):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import LinearSegmentedColormap
    from scipy.ndimage import zoom, gaussian_filter
    import figures as F
    fam = F._ar_font()
    W, E, S, N = EXTENT
    cols = COLD_COLS if cold else HEAT_COLS
    vmin, vmax = cols[0][0], cols[-1][0]
    cm = LinearSegmentedColormap.from_list("t", [((v - vmin) / (vmax - vmin), c) for v, c in cols], N=256)
    asp = (N - S) / ((E - W) * math.cos(math.radians((S + N) / 2)))
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * asp), dpi=200)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(BG)
    up = 4
    ext = [lon[0], lon[-1], lat[-1], lat[0]]
    ff = gaussian_filter(zoom(f, up, order=1), 1.5)
    lf = gaussian_filter(zoom((land if land is not None else np.ones_like(f, bool)).astype(float), up, order=1), 1.5)
    sea = np.array([0.13, 0.17, 0.22])
    rgb = cm(np.clip((ff - vmin) / (vmax - vmin), 0, 1))[..., :3]
    ax.imshow(np.where((lf > 0.5)[..., None], rgb, sea), extent=ext, interpolation="bilinear", zorder=0)
    flo = np.linspace(lon[0], lon[-1], ff.shape[1])
    fla = np.linspace(lat[0], lat[-1], ff.shape[0])
    ax.contour(flo, fla, lf, levels=[0.5], colors=["#8a96a3"], linewidths=[.6], zorder=2)
    lv = [0, 5, 10, 15, 20] if cold else [35, 40, 45]
    cs = ax.contour(flo, fla, np.where(lf > 0.5, ff, np.nan), levels=lv, colors=["#ffffff"], linewidths=[.5],
                    alpha=.45, zorder=2)
    ax.clabel(cs, fmt="%d°", fontsize=6.5, colors="#ffffff")
    halo = [pe.withStroke(linewidth=3, foreground=BG)]
    for nm, la, lo, side in TOWNS:
        if not (W < lo < E and S < la < N):
            continue
        v = at(f, lat, lon, la, lo)
        # the value and the name as two texts, so the bidi of a mixed string never flips the degree sign
        ax.plot(lo, la, "o", ms=3.4, color="#ffffff", mec=BG, mew=.7, zorder=6)
        if side == "s":     # under the dot (Makkah, between Jeddah and Taif)
            ax.text(lo, la - .12, f"{round(v):d}°", ha="center", va="top", fontsize=11, fontweight="bold",
                    color="#ffffff", family=fam, path_effects=halo, zorder=7)
            ax.text(lo, la - .55, F.en(nm), ha="center", va="top", fontsize=8.5, color="#dfe5ea", family=fam,
                    path_effects=halo, zorder=7)
            continue
        dx, ha = {"e": (.17, "left"), "w": (-.17, "right")}[side]
        ax.text(lo + dx, la + .05, f"{round(v):d}°", ha=ha, va="bottom", fontsize=11, fontweight="bold",
                color="#ffffff", family=fam, path_effects=halo, zorder=7)
        ax.text(lo + dx, la + .02, F.en(nm), ha=ha, va="top", fontsize=8.5, color="#dfe5ea", family=fam,
                path_effects=halo, zorder=7)
    # the colour key and the day, bottom left over the sea (English data words, Arabic names: Fahad 29 Nov 2026)
    kx, ky, kw = W + .4, S + .45, 5.6
    ax.imshow(np.linspace(0, 1, 200)[None, :], extent=[kx, kx + kw, ky, ky + .3], cmap=cm, vmin=0, vmax=1, zorder=8,
              aspect="auto")
    for v, _c in cols:
        ax.text(kx + kw * (v - vmin) / (vmax - vmin), ky - .1, f"{v}°", ha="center", va="top", fontsize=7.5,
                color="#e6ebf0", family=fam, path_effects=halo, zorder=8)
    ax.text(kx, ky + .5, ("Dawn minimum, 2 m (°C)" if cold else "Afternoon maximum, 2 m (°C)") + f"  •  {label}",
            ha="left", va="bottom", fontsize=8.5, color="#e6ebf0", family=fam, path_effects=halo, zorder=8)
    ax.set_xlim(W, E)
    ax.set_ylim(S, N)
    ax.set_aspect(1 / math.cos(math.radians((S + N) / 2)))
    ax.axis("off")
    fig.savefig(path, dpi=200, facecolor=BG)
    plt.close(fig)
    try:
        from PIL import Image
        Image.open(path).convert("RGB").quantize(colors=200, method=Image.Quantize.MEDIANCUT,
                                                 dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


EN_WEEK = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
EN_MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def blocks(st, r, out_dir, log=print):
    """the surface reading and one map per day of the case, as report blocks (empty when nothing is read)"""
    from report2 import ar, ar_date
    if not r.get("kind") or not r.get("a"):
        return []
    cold = r["kind"] == "cold"
    a = r["a"]
    end = r.get("end") or (r.get("b") or a) + timedelta(days=1)
    days = [a + timedelta(days=k) for k in range(min(5, max(1, (end - a).days + 1)))]
    cyc = str((st.get("thermal") or {}).get("cycle") or st.get("cycle") or "")
    if len(cyc) != 10:
        return []
    fs, lat, lon, land = fetch(cyc, [a - timedelta(days=1)] + days, cold, log=log)
    if not any(d in fs for d in days):
        return []
    base = fs.get(a - timedelta(days=1))
    fig = os.path.join(out_dir, "fig") if out_dir else None
    B, lines, said = [], [], set()
    for k, d in enumerate(d for d in days if d in fs):
        f = fs[d]
        tv = [(at(f, lat, lon, la, lo), nm) for nm, la, lo, _s in TOWNS]
        ext = sorted(tv, reverse=not cold)[:3]
        line = f"{'فجر' if cold else 'عصر'} {ar_date(d, False)}: {'أبرد' if cold else 'أحر'} المدن " + "، ".join(
            f"{nm} {ar(round(v))}°" for v, nm in ext)
        if base is not None:
            ch = [((at(f, lat, lon, la, lo) - at(base, lat, lon, la, lo)), nm) for nm, la, lo, _s in TOWNS]
            big = [x for x in sorted(ch, reverse=not cold)[:2] if (x[1], round(x[0])) not in said]
            said.update((nm, round(v)) for v, nm in big)   # a drop said for one day is not said again (7 Dec 2026)
            if big and (big[0][0] <= -3) if cold else (big[0][0] >= 3):
                line += ((f"، وأكبر {'هبوط' if cold else 'ارتفاع'} عن اليوم السابق للحالة في " if not lines else
                          f"، و{'الهبوط' if cold else 'الارتفاع'} الأكبر في ")
                         + " و".join(f"{nm} ({ar(abs(round(v)))} {'درجات' if 3 <= abs(round(v)) <= 10 else 'درجة'})" for v, nm in big))
        lines.append(line)
        if fig:
            os.makedirs(fig, exist_ok=True)
            name = f"thmap_{k + 1}.png"
            try:
                draw(os.path.join(fig, name), f, lat, lon, land, cold,
                     f"{EN_WEEK[d.weekday()]} {d.day} {EN_MON[d.month - 1]}")
                B.append({"img": name, "v": cyc + f"{k}", "alt": f"{'الصغرى' if cold else 'العظمى'} {ar_date(d, False)}"})
                B.append({"note": f"{'الصغرى فجر' if cold else 'العظمى عصر'} {ar_date(d)} عند السطح (جي إف إس، "
                                  f"ربع درجة)، وقيم المدن من الشبكة لا من المحطات."})
            except Exception as e:  # noqa: BLE001
                log("thermal map not drawn", d, repr(e)[:160], flush=True)
    head = {"p": "القراءة السطحية: " + "؛ و".join(lines) + "."}
    return [head, {"h": "خرائط " + ("الصغرى" if cold else "العظمى") + " لأيام الحالة"}] + B
