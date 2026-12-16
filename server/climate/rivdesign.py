"""Our own design of the river maps (riv_KK globe, rsa_KK Kingdom) and the thunderstorms on the river (rst_KK, rsth_KK_HH)
(Fahad 16 Dec 2026, thread «تصميم جديد لخرائط النهر والعواصف»: «نفس هذا الجمال في التصميم الذي قمت به لخريطتنا الجامعة»):
the coral & teal palette of the combined tropical picture, a dark top strip with number cards, no gate boxes on the
map (the coast gates are measured, not drawn), the equator map with oceans and seas only, and a strip of the days the
river at the coast meets the warm event and the MJO signal (the fertility index's own components).
Data labels English, place names Arabic, no name or logo at the bottom."""
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patheffects as pe
from matplotlib.colors import BoundaryNorm, ListedColormap, LinearSegmentedColormap, to_rgb
from matplotlib.patches import FancyBboxPatch
from scipy.ndimage import gaussian_filter, zoom
import figures as F
import river as RV
import riverstorm as RS

P = dict(paper="#f6f4ef", ink="#13293d", muted="#5f6b76", card="#ffffff", line="#e2ddd2", sub="#c9d6e2",
         teal="#1f7a80", teal_l="#7cc4c0", teal_xl="#d3ebe7", coral="#e05a47", sand="#f4a261", wine="#8f1d3a",
         land="#efe9dc", sea="#f8f7f3", coast="#8a8f94")
# the river bands 150..670: cool (teal) when weak, warm (coral, wine) when strong: our own ramp
RIV_COLS = ["#cfe7e3", "#86c6c0", "#2f8f8f", "#f4a261", "#e05a47", "#8f1d3a"]
# storm chance: sand -> coral -> wine -> deep plum, nothing under 10 %
STM = [(10, "#fbe6cf", .55), (15, "#f7c99b", .75), (20, "#f4a261", .85), (30, "#ea7a4f", .9), (40, "#e05a47", .92),
       (50, "#b8344a", .95), (60, "#8f1d3a", .96), (75, "#5a1030", .97), (90, "#2e0a22", .98)]
SECT_COLS = ["#1f7a80", "#f4a261", "#e05a47"]
SECT_SHORT = ["North gate", "Middle gate", "South gate"]
SECT_AR = ["من رابغ إلى حقل", "من الليث إلى رابغ", "من جازان إلى الليث"]
FAM = RV._font()
import matplotlib.ticker  # noqa: E402,F401
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _day(d):
    return f"{WK[d.weekday()]} {d.day} {MON[d.month - 1]}"


def header(fig, top, title, sub, cards, hfrac):
    """the dark strip: title, a line under it, and the number cards on the right"""
    fig.patches.append(FancyBboxPatch((0, 1 - hfrac), 1, hfrac, boxstyle="square,pad=0", fc=P["ink"], ec="none",
                                      transform=fig.transFigure, figure=fig, zorder=-5))
    fig.text(.022, 1 - hfrac * .36, title, fontsize=top, fontweight="bold", color="white", va="center")
    fig.text(.022, 1 - hfrac * .72, sub, fontsize=top * .48, color=P["sub"], va="center")
    n = len(cards)
    tw, gap, x1 = .108, .007, .978
    th = hfrac * .74
    ty = 1 - hfrac + hfrac * .13
    for i, (lab, val, sub_, col) in enumerate(cards):
        x = x1 - (n - i) * (tw + gap) + gap
        ax = fig.add_axes([x, ty, tw, th]); ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=.06", fc=P["card"],
                                    ec=P["line"], lw=1, mutation_aspect=.5, transform=ax.transAxes))
        ax.text(.08, .80, lab.upper(), fontsize=top * .33, color=P["muted"], va="top", fontweight="bold")
        ax.text(.08, .44, val, fontsize=top * .72, color=col or P["ink"], va="center", fontweight="bold")
        ax.text(.08, .13, sub_, fontsize=top * .33, color=P["muted"], va="center")


def _ground(ax, lf, ext):
    sea, ground = np.array(to_rgb(P["sea"])), np.array(to_rgb(P["land"]))
    rgb = sea[None, None, :] * (1 - lf[..., None]) + ground[None, None, :] * lf[..., None]
    ax.imshow(rgb, extent=ext, interpolation="bilinear", zorder=0)


def _names(ax, W, E, S, N, glob, big, fs=9.5):
    halo = [pe.withStroke(linewidth=2.6, foreground=P["paper"])]
    for nm, y, x in (GLOBE_SEAS if glob else RV.SEAS):
        if W < x < E and S < y < N:
            ax.text(x, y, F.en(nm), ha="center", va="center", fontsize=fs * .85, color="#7a9aa0", zorder=5,
                    path_effects=halo, style="italic")
    for nm, y, x, side in RV.PLACES:
        if nm not in big or not (W < x < E and S < y < N):
            continue
        ax.plot(x, y, "o", ms=3.4, color=P["ink"], mec="white", mew=.8, zorder=6)
        dx, dy, ha = {"e": (.45, .05, "left"), "w": (-.45, -.35, "right"), "n": (.2, .95, "center"),
                      "s": (0, -.55, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=fs, color=P["ink"], path_effects=halo, zorder=6)


GLOBE_SEAS = [("المحيط الهندي", -12.0, 88.0), ("المحيط الهادي", 22.0, 200.0), ("المحيط الأطلسي", 30.0, 318.0),
              ("المحيط الهادي", -42.0, 220.0), ("المحيط الأطلسي", -42.0, 340.0), ("بحر العرب", 13.0, 63.0),
              ("البحر الأحمر", 21.0, 37.5), ("خليج البنغال", 14.0, 88.0), ("الخليج العربي", 28.5, 52.0),
              ("البحر المتوسط", 34.5, 18.0)]


def _band_col(v):
    return RIV_COLS[max(0, min(5, int(np.searchsorted(RV.CATS, v, "right")) - 1))] if v >= RV.CATS[0] else P["muted"]


def _barax(fig, rect, days, k, title, sub):
    ax = fig.add_axes(rect); ax.set_facecolor(P["paper"])
    for s_ in ("top", "right", "left"):
        ax.spines[s_].set_visible(False)
    ax.spines["bottom"].set_color(P["line"]); ax.tick_params(length=0)
    ax.set_xticks(range(len(days)))
    ax.set_xticklabels([f"{d.day} {MON[d.month - 1]}" if i in (0, k) else f"{d.day}" for i, d in enumerate(days)],
                       fontsize=7.5, color=P["muted"])
    fig.text(rect[0], rect[1] + rect[3] * 1.36, title.upper(), fontsize=8.5, fontweight="bold", color=P["ink"])
    fig.text(rect[0], rect[1] + rect[3] * 1.3, sub, fontsize=7, color=P["muted"], va="top")
    return ax


def entry_bars(fig, rect, rows, days, k):
    """the river entering the Arabian Sea from the equator, day by day, in the map's own colours"""
    ax = _barax(fig, rect, days, k, "Entry to the Arabian Sea", "strength of the river entering from the equator, "
                "day by day (kg/m/s, 90th pct)")
    v = [((r.get("g") or {}).get(RV.ENTRY) or 0) for r in rows]
    top = max(v + [300]) * 1.25
    ax.add_patch(plt.Rectangle((k - .48, 0), .96, top, fc=P["ink"], alpha=.06, zorder=1))
    ax.bar(range(len(v)), v, width=.72, color=[_band_col(x) if x >= 150 else "#e4e0d6" for x in v], zorder=2)
    for i, x in enumerate(v):
        ax.text(i, x + top * .02, f"{int(x)}", ha="center", va="bottom", fontsize=7,
                color=P["ink"] if i == k else P["muted"], fontweight="bold" if i == k else "normal")
    ax.set_ylim(0, top); ax.set_xlim(-.6, len(v) - .4); ax.set_yticks([])


def gate_lines(fig, rect, rows, days, k):
    """the three coast gates day by day: south, middle, north, the reach line dashed"""
    ax = _barax(fig, rect, days, k, "The Kingdom's Red Sea coast", "river strength at each gate, day by day "
                "(kg/m/s, 90th pct)")
    x = np.arange(len(days))
    top = 200
    for key, c, lab in (("gs", P["coral"], "S"), ("gm", P["sand"], "M"), ("gn", P["teal"], "N")):
        y = [((r.get("g") or {}).get(key) or 0) for r in rows]
        top = max(top, max(y))
        ax.plot(x, y, "-o", color=c, lw=2, ms=4, mec="white", mew=.8, zorder=3)
    top *= 1.25
    ax.add_patch(plt.Rectangle((k - .48, 0), .96, top, fc=P["ink"], alpha=.06, zorder=1))
    ax.axhline(200, color=P["wine"], lw=.9, ls=(0, (4, 3)), zorder=2)
    ax.text(-.55, 200, "reach 200 ", color=P["wine"], fontsize=7.5, va="center", ha="right")
    ax.set_ylim(0, top); ax.set_xlim(-.6, len(days) - .4); ax.set_yticks([])
    leg = [(P["coral"], "South", "من جازان إلى الليث"), (P["sand"], "Middle", "من الليث إلى رابغ"),
           (P["teal"], "North", "من رابغ إلى حقل")]
    yk = rect[1] + rect[3] * 1.12
    for i, (c, a, b) in enumerate(leg):
        x0 = rect[0] + rect[2] * (.0 + i * .34)
        fig.patches.append(plt.Circle((x0 + .004, yk), .004, color=c, transform=fig.transFigure, figure=fig))
        fig.text(x0 + .012, yk, f"{a}  {_ar(b)}", fontsize=7.3, color=P["ink"], va="center")


def align_strip(fig, rect, rows, days, k, fert):
    """the day-by-day meeting of the three: the river at the Kingdom's coast, the low-level warm event and the MJO
    signal (the fertility index's own 0-20 components); a day where all three support is marked"""
    fd = {r["d"]: r["drv"] for r in fert or []}
    ax = fig.add_axes(rect); ax.set_xlim(-.5, len(days) - .5); ax.set_ylim(-.5, 3.1); ax.axis("off")
    labs = [("River at the coast", "river"), ("Warm event", "warm"), ("MJO signal", "mjo")]
    ramp = LinearSegmentedColormap.from_list("sup", ["#ece7dc", P["sand"], P["coral"], P["wine"]])
    met = []
    for i, (r, d) in enumerate(zip(rows, days)):
        g = r.get("g") or {}
        rv = max((g.get(q) or 0) / RV.GATE_IVT[q] for q in RV.COAST)
        dv = fd.get(d.isoformat(), {})
        vals = [min(rv, 1.6) / 1.6, (dv.get("warm") or 0) / 20, (dv.get("mjo") or 0) / 20]
        ok = [rv >= 1, (dv.get("warm") or 0) >= 10, (dv.get("mjo") or 0) >= 10]
        met.append(all(ok))
        for j, (v, o) in enumerate(zip(vals, ok)):
            y = 2 - j
            ax.add_patch(FancyBboxPatch((i - .42, y - .36), .84, .72, boxstyle="round,pad=0,rounding_size=.12",
                                        fc=ramp(v) if v > 0.02 else "#ece7dc", ec=P["ink"] if o else "none",
                                        lw=1.2 if o else 0, zorder=2))
        if all(ok):
            ax.add_patch(FancyBboxPatch((i - .48, -.45), .96, 3.4, boxstyle="round,pad=0,rounding_size=.15",
                                        fc="none", ec=P["coral"], lw=2, zorder=3))
    ax.add_patch(plt.Rectangle((k - .5, -.5), 1, 3.5, fc=P["ink"], alpha=.06, zorder=1))
    for j, (lab, _) in enumerate(labs):
        ax.text(-.6, 2 - j, lab, ha="right", va="center", fontsize=8, color=P["ink"])
    for i, d in enumerate(days):
        ax.text(i, 2.75, f"{d.day} {MON[d.month - 1]}" if i in (0, k) else f"{d.day}", ha="center", va="center",
                fontsize=7.5, color=P["ink"] if i == k else P["muted"], fontweight="bold" if i == k else "normal")
    n = sum(met)
    word = ("all three meet on " + ", ".join(f"{d.day} {MON[d.month - 1]}" for d, m in zip(days, met) if m)) if n \
        else "they do not meet in these days: the river comes without tropical support"
    H_ = fig.get_figheight()
    fig.text(rect[0] - .11, rect[1] + rect[3] + .42 / H_, "WHEN THE RIVER MEETS TROPICAL SUPPORT", fontsize=8.5,
             fontweight="bold", color=P["ink"])
    fig.text(rect[0] - .11, rect[1] + rect[3] + .32 / H_, "deeper colour = stronger support  ·  outlined = supports  ·  "
             + word, fontsize=7.2, color=P["coral"] if n else P["muted"], va="top")
    return met


def _ar(t):
    return F._rtl(t)


def track(ax, cores, days, k, fs=7.6):
    halo = [pe.withStroke(linewidth=3, foreground=(1, 1, 1, .9))]
    pts = [(i, c) for i, c in enumerate(cores) if c is not None and i <= k]
    if not pts:
        return
    seg = []
    for i, c in pts + [(10 ** 6, None)]:
        if c is None or (seg and i - seg[-1][0] > 1):
            if len(seg) > 1:
                ax.plot([q[1][1] for q in seg], [q[1][0] for q in seg], color=P["ink"], lw=1.6, ls=(0, (1, 2.2)),
                        zorder=7, solid_capstyle="round", dash_capstyle="round")
            seg = []
        if c is not None:
            seg.append((i, c))
    placed = [cores[k][:2]] if cores[k] is not None else []
    for i, c in reversed(pts):
        if i == k:
            continue
        ax.plot(c[1], c[0], "o", ms=3.6, color="white", mec=P["ink"], mew=1, zorder=8)
        if all(abs(c[0] - p[0]) > 1.4 or abs(c[1] - p[1]) > 4.0 for p in placed):
            placed.append(c[:2])
            ax.text(c[1] + .6, c[0], F.en_day(days[i]), ha="left", va="center", fontsize=fs, color=P["ink"],
                    path_effects=halo, zorder=8)
    now = cores[k]
    if now is not None:
        ax.plot(now[1], now[0], "o", ms=13, color=P["coral"], alpha=.25, mec="none", zorder=9)
        ax.plot(now[1], now[0], "o", ms=6, color=P["coral"], mec="white", mew=1.2, zorder=9)
        ax.text(now[1] + .9, now[0] + .3, F.en_day(days[k]), ha="left", va="bottom", fontsize=fs * 1.15,
                color=P["ink"], fontweight="bold", path_effects=halo, zorder=9)


def legend_river(fig, rect):
    n = len(RV.CATS)
    for i, (c, v) in enumerate(zip(RIV_COLS, RV.CATS)):
        bx = fig.add_axes([rect[0] + rect[2] * i / n, rect[1], rect[2] / n - .002, rect[3]])
        bx.set_facecolor(c); bx.set_xticks([]); bx.set_yticks([])
        for s in bx.spines.values():
            s.set_visible(False)
        rng = f"{v}–{RV.CATS[i + 1] - 1}" if i + 1 < n else f"{v}+"
        fig.text(rect[0] + rect[2] * (i + .5) / n, rect[1] - .012, rng, ha="center", va="top", fontsize=7.5,
                 color=P["muted"])
    fig.text(rect[0] - .006, rect[1] + rect[3] / 2, "weak", ha="right", va="center", fontsize=7.5, color=P["teal"])
    fig.text(rect[0] + rect[2] + .006, rect[1] + rect[3] / 2, "strong", ha="left", va="center", fontsize=7.5,
             color=P["wine"])


def _river_map(path, mag, lat, lon, land, extent, flow, cores, days, k, rows, cycle_txt, width_in=14.0, variant=1,
              fert=None):
    """rows = the river block's day rows (their "g" gates), cores = the core path (riverstorm.track), k = the shown
    day; fert = tabx fertility rows (the warm event and MJO signal of each day) or None for no support strip"""
    W, E, S, N = extent
    glob = (E - W) >= 180
    j = (lat >= S) & (lat <= N); i = (lon >= W) & (lon <= E)
    la, lo = lat[j], lon[i]
    sb = lambda a: a[np.ix_(j, i)]  # noqa: E731
    kx = math.cos(math.radians((S + N) / 2)) if not glob else 1.0
    map_w = .95
    map_h_in = width_in * map_w * (N - S) / ((E - W) * kx)
    hdr_in, bot_in = 1.25, (2.15 if variant == 1 else .85) + (1.55 if fert is not None else 0)
    H = hdr_in + map_h_in + bot_in + .25
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    g = rows[k].get("g") or {}
    first = None
    for r, d in zip(rows, days):
        if any(((r.get("g") or {}).get(q) or 0) >= RV.GATE_IVT[q] for q in RV.COAST):
            first = d; break
    fcard = ("First reach", "none" if first is None else f"{first.day} {MON[first.month - 1]}",
             "in the coming days" if first is None else _day(first), P["ink"] if first is None else P["coral"])
    if glob:
        ent = [((r.get("g") or {}).get(RV.ENTRY) or 0) for r in rows]
        e = g.get(RV.ENTRY) or 0
        kb = int(np.argmax(ent))
        cards = [("Entry to the Arabian Sea", f"{int(e)}", RV.entry_word(e), _band_col(e)),
                 ("Strongest entry", f"{int(ent[kb])}", _day(days[kb]), _band_col(ent[kb])),
                 ("Into the Red Sea (south gate)", f"{int(g.get('gs') or 0)}",
                  ("reached" if (g.get("gs") or 0) >= 200 else "below") + " · reach 200",
                  P["coral"] if (g.get("gs") or 0) >= 200 else P["teal"]), fcard]
    else:
        def card(key, lab):
            v = g.get(key); thr = RV.GATE_IVT[key]
            hit = v is not None and v >= thr
            return (lab, "—" if v is None else f"{int(v)}", f"{'reached' if hit else 'below'} · reach {int(thr)}",
                    P["coral"] if hit else P["teal"])
        cards = [card("gs", "South gate"), card("gm", "Middle gate"), card("gn", "North gate"), fcard]
    header(fig, 19, "ATMOSPHERIC RIVER" + ("  ·  EQUATOR" if glob else "  ·  ARABIA"),
           f"{_day(days[k])} 2026 · 12 UTC   ·   {cycle_txt}",
           cards, hdr_in / H)
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .1) / H, map_w, map_h_in / H])
    up = 2 if glob else 4
    ext = [lo[0], lo[-1], la[-1], la[0]]
    lf = np.clip(gaussian_filter(zoom(sb(land).astype(float), up, order=1), 1.0), 0, 1)
    _ground(ax, lf, ext)
    flo, fla = np.linspace(lo[0], lo[-1], lf.shape[1]), np.linspace(la[0], la[-1], lf.shape[0])
    m = gaussian_filter(zoom(sb(mag), up, order=1), 1.2)
    cm = ListedColormap(RIV_COLS); lv = RV.CATS + [5000]
    ax.contourf(flo, fla, m, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N), zorder=1, alpha=.95)
    ax.contour(flo, fla, m, levels=[RV.CATS[0]], colors=[P["teal"]], linewidths=[.6], alpha=.7, zorder=2)
    ax.contour(flo, fla, lf, levels=[.5], colors=[P["coast"]], linewidths=[.6], zorder=3)
    if flow is not None:   # flow lines on the river only (white, thicker where it is stronger)
        qu, qv = flow
        st = 2 if not glob else 2
        U, V, M = sb(qu)[::-st, ::st], sb(qv)[::-st, ::st], sb(mag)[::-st, ::st]
        U = np.where(M >= RV.CATS[0], U, np.nan); V = np.where(M >= RV.CATS[0], V, np.nan)
        lw = np.clip(.4 + 1.4 * (M - 150) / 500, .4, 1.8)
        ax.streamplot(lo[::st], la[::st][::-1], U, V, density=(2.2, 1.6) if not glob else (5.5, 1.4),
                      color=(1, 1, 1, .85), linewidth=lw, arrowsize=.7, arrowstyle="-|>", zorder=4,
                      broken_streamlines=True)
    if glob:
        for y_ in (-30, 0, 30):
            ax.axhline(y_, color=P["muted"], lw=.5 if y_ else .7, ls=(0, (4, 4)) if y_ else "-", alpha=.5, zorder=2)
        for x_ in (90, 180, 270):
            ax.axvline(x_, color=P["muted"], lw=.5, ls=(0, (4, 4)), alpha=.5, zorder=2)
    _names(ax, W, E, S, N, glob, set() if glob else RV.DARK_BIG, fs=9.5 if glob else 10)
    track(ax, cores, days, k, fs=7 if glob else 8.2)
    ax.set_xlim(W, E); ax.set_ylim(S, N); ax.set_aspect(1 / kx); ax.axis("off")
    if fert is not None:
        align_strip(fig, [.18, 2.3 / H, .78, .82 / H], rows, days, k, fert)
    if variant == 1:
        legend_river(fig, [.07, 1.2 / H, .36, .14 / H])
        fig.text(.07, 1.78 / H, "RIVER STRENGTH  (kg/m/s, surface to 600 hPa)", fontsize=8.5, fontweight="bold",
                 color=P["ink"])
        fig.text(.07, 1.66 / H, "white lines: where the vapour flows   ·   dotted line: path of the river core",
                 fontsize=7.2, color=P["muted"], va="top")
        if glob:
            entry_bars(fig, [.55, .32 / H, .41, 1.1 / H], rows, days, k)
        else:
            gate_lines(fig, [.55, .32 / H, .41, 1.1 / H], rows, days, k)
    else:
        legend_river(fig, [.25, .45 / H, .5, .14 / H])
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
    _shrink(path)


def stm_colour(p):
    vs = np.array([s[0] for s in STM], float)
    rgb = np.array([to_rgb(s[1]) for s in STM]); al = np.array([s[2] for s in STM])
    out = np.zeros(p.shape + (4,), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(p, vs, rgb[:, ch])
    out[..., 3] = np.where(p < 10, 0, np.interp(p, vs, al))
    return out


def _storm_map(path, p, lat, lon, land, mag, series, now, gate, cycle_txt="", daily=False, width_in=12.0):
    """series = {"t": [Makkah datetimes], "v": [[north, middle, south] chance]}; gate = [(date, IVT at the middle
    gate)]; now = the shown Makkah time"""
    from datetime import datetime, timedelta
    S, N, W, E = RS.MAP_BOX
    j = (lat >= S) & (lat <= N); i = (lon >= W) & (lon <= E)
    la, lo = lat[j], lon[i]
    sb = lambda a: a[np.ix_(j, i)]  # noqa: E731
    kx = math.cos(math.radians((S + N) / 2))
    map_w = .96
    map_h_in = width_in * map_w * (N - S) / ((E - W) * kx)
    hdr_in, bot_in = 1.25, 2.55
    H = hdr_in + map_h_in + bot_in + .2
    fig = plt.figure(figsize=(width_in, H), dpi=140, facecolor=P["paper"])
    sk = RS.sector_max(p, lat, lon) if p is not None else [None] * 3
    gd = {d: v for d, v in (gate or [])}
    hj = gd.get(now.date())

    def cc(v):
        return P["coral"] if (v or 0) >= 20 else P["sand"] if (v or 0) >= 10 else P["teal"]
    cards = [(SECT_SHORT[q], f"{sk[q] or 0}%", _ar(SECT_AR[q]), cc(sk[q])) for q in (2, 1, 0)]
    thr = RV.GATE_IVT["gm"]
    cards.append(("River at middle gate", "—" if hj is None else f"{int(hj)}",
                  ("reached" if (hj or 0) >= thr else "below") + f" · reach {int(thr)}",
                  P["coral"] if (hj or 0) >= thr else P["teal"]))
    when = f"{_day(now)} {now.year}" + ("  ·  whole day" if daily else f"  ·  {now.hour:02d}:00 Makkah time")
    header(fig, 18, "THUNDERSTORMS  ·  ON THE RIVER", when + (f"   ·   {cycle_txt}" if cycle_txt else ""), cards,
           hdr_in / H)
    ax = fig.add_axes([(1 - map_w) / 2, (bot_in + .05) / H, map_w, map_h_in / H])
    up = 4
    ext = [lo[0], lo[-1], la[-1], la[0]]
    lf = np.clip(gaussian_filter(zoom(sb(land).astype(float), up, order=1), 1.0), 0, 1)
    _ground(ax, lf, ext)
    flo, fla = np.linspace(lo[0], lo[-1], lf.shape[1]), np.linspace(la[0], la[-1], lf.shape[0])
    if mag is not None:     # the river as a soft teal wash with its edge, the storms sit on top in warm colours
        mm = gaussian_filter(zoom(sb(mag), up, order=1), 1.2)
        if np.nanmax(mm) >= 260:
            ax.contourf(flo, fla, mm, levels=[260, 480, 5000], colors=[P["teal_xl"], "#a9d8d3"], alpha=.85, zorder=1)
            ax.contour(flo, fla, mm, levels=[260], colors=[P["teal"]], linewidths=[1.1], linestyles=[(0, (5, 2.5))],
                       zorder=4)
    if p is not None:
        pp = np.clip(gaussian_filter(zoom(np.nan_to_num(sb(p)), up, order=1), 1.0), 0, 100)
        ax.imshow(stm_colour(pp), extent=ext, interpolation="bilinear", zorder=2)
        if np.nanmax(pp) >= 20:
            ax.contour(flo, fla, pp, levels=[20], colors=[P["wine"]], linewidths=[.6], alpha=.6, zorder=3)
    ax.contour(flo, fla, lf, levels=[.5], colors=[P["coast"]], linewidths=[.6], zorder=3)
    try:
        import sa_geo
        for r_ in sa_geo.regions():
            for poly in getattr(r_["geom"], "geoms", [r_["geom"]]):
                xs, ys = poly.exterior.xy
                ax.plot(xs, ys, color="#b9b2a3", lw=.45, zorder=3)
    except Exception as e:  # noqa: BLE001
        print("storm map regions failed", repr(e)[:100], flush=True)
    halo = [pe.withStroke(linewidth=2.4, foreground=P["paper"])]
    inside = lambda y, x: S + .6 < y < N - .6 and W + .6 < x < E - .6  # noqa: E731
    for nm, y, x in [q for q in RV.SEAS if inside(q[1], q[2])]:
        ax.text(x, y, F.en(nm), ha="center", va="center", fontsize=9, color="#7a9aa0", style="italic", zorder=5,
                path_effects=halo)
    for nm, y, x, side in [q for q in RV.PLACES if inside(q[1], q[2])] + [q for q in RS.KSA_TOWNS]:
        big = nm in ("مكة", "جدة", "الرياض", "المدينة", "جازان", "أبها", "الطائف", "تبوك", "الدمام")
        ax.plot(x, y, "o", ms=3.2 if big else 2.2, color=P["ink"] if big else P["muted"], mec="white", mew=.6, zorder=6)
        dx, dy, ha = {"e": (.35, .02, "left"), "w": (-.35, .02, "right"), "n": (0, .5, "center"),
                      "s": (0, -.5, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=9.5 if big else 7.6,
                color=P["ink"] if big else P["muted"], path_effects=halo, zorder=6)
    ax.set_xlim(W, E); ax.set_ylim(S, N); ax.set_aspect(1 / kx); ax.axis("off")
    # key
    bx = fig.add_axes([.06, 1.85 / H, .38, .13 / H])
    vv = np.linspace(10, 90, 400)[None, :]
    c = stm_colour(vv); c[..., 3] = 1
    bx.imshow(c, aspect="auto", extent=[10, 90, 0, 1]); bx.set_yticks([])
    bx.set_xticks(list(range(10, 90, 10)))
    bx.set_xticklabels([f"{v}%" for v in range(10, 90, 10)], fontsize=7.5, color=P["muted"])
    bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    fig.text(.06, 2.3 / H, "STORM CHANCE", fontsize=8.5, fontweight="bold", color=P["ink"])
    fig.text(.06, 2.2 / H, "warm colours: storms  ·  teal wash + dashed edge: the atmospheric river (≥260)",
             fontsize=7, color=P["muted"], va="top")
    # panel: the largest chance at each coast gate through time, the river at the middle gate as teal days behind
    a = fig.add_axes([.06, .35 / H, .9, 1.25 / H]); a.set_facecolor(P["paper"])
    t = series.get("t") or []
    if t:
        t0 = datetime(t[0].year, t[0].month, t[0].day)
        x = np.array([(q - t0).total_seconds() / 86400 for q in t])
        xmax = float(min(RS.PANEL_DAYS, np.ceil(x[-1] + 1e-6)))
        for d_, v in (gate or []):
            xd = (datetime(d_.year, d_.month, d_.day) - t0).days
            if v is not None and v >= thr and 0 <= xd < xmax:
                a.axvspan(xd, xd + 1, color=P["teal_l"], alpha=.35, lw=0, zorder=0)
        top = 10
        for q in range(3):
            y = np.array([np.nan if v is None or v[q] is None else v[q] for v in series["v"]], float)
            if np.isfinite(y).any():
                top = max(top, np.nanmax(y[x < xmax]) if (x < xmax).any() else 0)
            a.plot(x, y, color=SECT_COLS[q], lw=2, zorder=3)
        xn = (now - t0).total_seconds() / 86400
        a.axvline(xn, color=P["ink"], lw=1, alpha=.7, zorder=4)
        a.set_xlim(0, xmax)
        a.set_ylim(0, max(20, math.ceil(top * 1.3 / 10) * 10))
        days_ = [t0 + timedelta(days=q) for q in range(int(xmax))]
        a.set_xticks([q + .5 for q in range(len(days_))])
        a.set_xticklabels([f"{d.day} {MON[d.month - 1]}" for d in days_], fontsize=7.5, color=P["muted"])
        a.set_xticks(range(len(days_) + 1), minor=True)
        a.grid(axis="x", which="minor", color=P["line"], lw=.6)
    a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v)}%"))
    a.tick_params(labelsize=7.5, colors=P["muted"], length=0, which="both")
    a.grid(axis="y", color=P["line"], lw=.6)
    for s_ in ("top", "right", "left"):
        a.spines[s_].set_visible(False)
    a.spines["bottom"].set_color(P["line"])
    fig.text(.52, 2.3 / H, "THE THREE COAST GATES, HOUR BY HOUR", fontsize=8.5, fontweight="bold", color=P["ink"])
    xk = .52
    for q in range(3):
        fig.patches.append(plt.Circle((xk + .004, 2.13 / H), .004, color=SECT_COLS[q], transform=fig.transFigure,
                                      figure=fig))
        fig.text(xk + .014, 2.13 / H, SECT_SHORT[q].split()[0] + "  " + _ar(SECT_AR[q]), fontsize=7.5, color=P["ink"],
                 va="center")
        xk += .15
    fig.patches.append(plt.Rectangle((.52, 1.95 / H), .009, .06 / H, color="#b9dcd8", transform=fig.transFigure,
                                     figure=fig))
    fig.text(.534, 1.98 / H, f"river reaches the middle gate (≥{int(thr)})", fontsize=7.5, color=P["ink"], va="center")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, facecolor=P["paper"])
    b = ax.get_position()        # the map's place in the picture, for tap-a-point coordinates on the page
    F.GEO["rst.png"] = F.GEO["rsth.png"] = [[round(float(v), 5) for v in (b.x0, b.x1, b.y0, b.y1)] + [W, E, S, N]]
    plt.close(fig)
    _shrink(path)


def _shrink(path):
    try:
        from PIL import Image
        Image.open(path).convert("RGB").quantize(colors=160, method=Image.Quantize.MEDIANCUT,
                                                 dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


def river_map(*a, **k):
    with plt.rc_context({"font.family": FAM}):
        return _river_map(*a, **k)


def storm_map(*a, **k):
    with plt.rc_context({"font.family": FAM}):
        return _storm_map(*a, **k)
