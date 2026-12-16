"""The combined oscillation picture, one per day of the run (Fahad 12 Dec 2026: «جهز صورة نفس صورة الدكتور في تطوير
التذبذب وتكون اول شيء تدمج فيها كل شيء معا لكي تقرأ بشكل واضح»).

His layout (from the stills of his video, GFS 00 UTC 11 Dec 2026): the warm/cold event map 45 N-45 S with the 800 hPa
streamlines and the figures of the moment on top; below it the eight-phase wheel of the run, the four-stage Hovmoller
with the moment marked, and the timeline of the two components and the amplitude. Ours draws the same four from the
numbers the page already shows: the 800 hPa velocity potential map (lwG, matched to his 0.90), the run-window
Hovmoller (wheel.hov_window, 0.93) and the run's wheel (wheel.run_wheel: our EOFs on the run-window departure,
his phase path 13-24 Dec reproduced). English on the picture, light paper, no name.
Output fig/oc_KK.png (KK = index of the day in lowwarm days, as lwG_KK).
"""
import os
from datetime import datetime, timedelta

import numpy as np

import lowwarm as L

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEC = ["MJO-EAST 1", "MJO-EAST 2", "MJO-WEST 1", "MJO-WEST 2"]
SEC2 = ["Africa / W Indian", "E Indian / Maritime", "Central Pacific", "Atlantic"]
C_AMP, C_PC1, C_PC2, C_MARK = "#d9705a", "#4f86c6", "#8e1f1f", "#c8643c"


def _t(s):
    return datetime.strptime(s, "%Y-%m-%dT%H")


def _lon(x):
    x = x % 360
    return "0°" if x == 0 else "180°" if x == 180 else f"{x:.0f}°E" if x < 180 else f"{360 - x:.0f}°W"


def _globe(fig, rect, field, u, v, fb):
    import cartopy.crs as ccrs
    from matplotlib.axes import Axes
    from matplotlib.colors import Normalize
    from scipy.ndimage import gaussian_filter, zoom
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    la = np.linspace(90, -90, field.shape[0])
    j = (la <= 45.5) & (la >= -45.5)
    la = la[j]
    ax = fig.add_axes(rect, projection=pc180)
    ax.set_extent([-180, 179.99, -45, 45], crs=pc180)
    ax.set_facecolor(L.PAPER)
    for sp in ax.spines.values():
        sp.set_edgecolor("#bdb7aa"); sp.set_linewidth(.8)
    vmax = L.GLOBAL_VMAX["lwG"]
    f = gaussian_filter(np.nan_to_num(field), L.GLOBAL_SIGMA * .7, mode=("nearest", "wrap"))[j]
    im = ax.imshow(np.clip(zoom(f, 3, order=3), -vmax, vmax), extent=[-180.5, 179.5, la[-1] - .5, la[0] + .5],
                   origin="upper", cmap=L._cmap(), norm=Normalize(-vmax, vmax), interpolation="bilinear",
                   transform=pc180, zorder=1)
    if u is not None:
        uu, vv = u[j][::-1], v[j][::-1]
        spd = np.hypot(uu, vv)
        lw = np.clip(.3 + 1.5 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .3, 1.7)
        Axes.streamplot(ax, np.arange(-180.0, 180.0), la[::-1], uu, vv, density=(6, 1.6), color=(1, 1, 1, .85),
                        linewidth=lw, arrowsize=.4, arrowstyle="-|>", minlength=.1, zorder=2)
    gx, gy = np.meshgrid(np.arange(-177.0, 180, 6), np.arange(-42.0, 45, 6))
    Axes.scatter(ax, gx.ravel(), gy.ravel(), s=1.4, c="white", alpha=.9, linewidths=0, zorder=3)
    ax.coastlines("50m", lw=.5, color="#111", zorder=5)
    for l_ in (30, 15, -15, -30):
        ax.plot([0, 359.9], [l_, l_], color=L.GRID, lw=.45, transform=pc, zorder=4)
    ax.plot([0, 359.9], [0, 0], color="#555", lw=.7, transform=pc, zorder=4)
    for lo in (90, 180, 270):
        ax.plot([lo, lo], [-45, 45], color="#9a958a", lw=.6, ls=(0, (4, 3)), transform=pc, zorder=4)
    for l_ in (45, 30, 15, 0, -15, -30, -45):
        ax.text(-.006, (l_ + 45) / 90, "EQ" if l_ == 0 else f"{abs(l_)}°{'N' if l_ > 0 else 'S'}",
                transform=ax.transAxes, ha="right", va="center", fontweight="bold", fontsize=8.5, color=L.MUTED)
    for lo in range(0, 361, 60):
        ax.text(lo / 360, -.03, _lon(lo), transform=ax.transAxes, ha="center", va="top", fontweight="bold",
                fontsize=8.5, color=L.MUTED)
    for k, lo in enumerate((45, 135, 225, 315)):
        c = L.COLD_INK if k < 2 else L.WARM_INK
        ax.text(lo / 360, .975, SEC[k], transform=ax.transAxes, ha="center", va="top", fontweight="bold", fontsize=8,
                color=c, zorder=9, bbox={"boxstyle": "square,pad=0.25", "fc": (1, 1, 1, .8), "ec": c, "lw": .7})
    w_, e_, sb, nb = L.POOL_BOX
    ax.plot([w_, e_, e_, w_, w_], [sb, sb, nb, nb, sb], color="#1d1d1d", lw=.8, ls=(0, (4, 2)), transform=pc, zorder=8)
    return ax, im


def _wheel(fig, rect, rows, k, fb, fp, trail=12, wc=None):
    from matplotlib.patches import Circle, Wedge
    ax = fig.add_axes(rect)
    ax.set_xlim(-3.2, 3.2); ax.set_ylim(-3.2, 3.2); ax.set_aspect("equal")
    ax.set_facecolor(L.PAPER)
    for a0 in range(0, 360, 45):     # the supportive phases 7, 8 and 1 tinted (same as the page's wheel)
        ph = int(((a0 - 180) % 360) // 45) + 1
        ax.add_patch(Wedge((0, 0), 3.0, a0, a0 + 45, fc="#f3d9c9" if ph in (7, 8, 1) else "#ecebe7", ec="none",
                           alpha=.75 if ph in (7, 8, 1) else .55, zorder=0))
    for a in np.radians(np.arange(0, 360, 45)):
        ax.plot([np.cos(a) * 1, np.cos(a) * 3.0], [np.sin(a) * 1, np.sin(a) * 3.0], color="#d4cfc4", lw=.6, zorder=1)
    ax.add_patch(Circle((0, 0), 1, fc="#d9d6cf", ec="#b9b4a8", lw=.6, alpha=.8, zorder=2))
    ax.text(0, 0, "weak", ha="center", va="center", fontsize=9, color="#555", zorder=3)
    for ph in range(1, 9):
        a = np.radians(180 + 45 * (ph - 1) + 22.5)
        ax.text(2.62 * np.cos(a), 2.62 * np.sin(a), f"P{ph}", ha="center", va="center", fontsize=9, color="#555", fontweight="bold")
    for x, y, t in ((0, 1.7, "WESTERN PACIFIC"), (0, -1.7, "INDIAN OCEAN"), (1.95, 0, "MARITIME\nCONTINENT"),
                    (-1.95, 0, "W. HEMISPHERE\n& AFRICA")):
        ax.text(x, y, t, ha="center", va="center", fontsize=6.5, color="#444", fontweight="bold", linespacing=1.0)
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_color("#bdb7aa")
    ax.tick_params(labelsize=7, colors=L.MUTED)
    ax.set_xlabel("PC1 (tested wheel: departure from the previous 15 days)", fontsize=7.5, color=L.MUTED)
    ax.set_ylabel("PC2 · eastward = anti-clockwise", fontsize=7.5, color=L.MUTED)
    x = np.array([r["r1"] for r in rows]); y = np.array([r["r2"] for r in rows])
    n0 = max(0, k - trail)                    # the last three days bold, the days before them faint
    ax.plot(x[:k + 1], y[:k + 1], color=C_MARK, lw=.8, alpha=.3, zorder=4)
    ax.plot(x[n0:k + 1], y[n0:k + 1], color=C_MARK, lw=2.0, zorder=5, solid_capstyle="round")
    ax.plot(x[k:], y[k:], color=C_MARK, lw=.7, alpha=.25, ls=(0, (3, 2)), zorder=4)
    ax.scatter([x[k]], [y[k]], s=46, color=C_MARK, zorder=6, edgecolors="white", linewidths=.8)
    r = rows[k]
    ax.text(-3.1, 3.1, f"PHASE {r['phase']}  •  {r['amp']:.2f}" + ("" if r["amp"] >= 1 else "  (weak)"), ha="left",
            va="top", fontsize=8.5, color=C_MARK, fontweight="bold",
            bbox={"boxstyle": "square,pad=0.3", "fc": "white", "ec": C_MARK, "lw": .8})
    if wc is None and "warm" in r:
        wc = (r["warm"], r["cold"])
    if wc is not None:
        ax.text(3.1, -3.1, f"warm {_lon(wc[0])}\ncold {_lon(wc[1])}", ha="right", va="bottom", fontsize=7.5,
                color="#111", fontweight="bold", bbox={"boxstyle": "square,pad=0.3", "fc": "white", "ec": C_MARK, "lw": .8})
    return ax


def _hov(fig, rect, H, tk, cycle, fb, fp):
    """the same drawing as the tab's own Hovmoller (wheel.hov_panel, Fahad 16 Dec 2026 «اجعلهما متطابقين»)"""
    import wheel
    ax = fig.add_axes(rect)
    rows = H.get("rows") or []
    d0 = datetime.strptime(rows[0]["d"], "%Y-%m-%d").date() if rows else _t(H["six"][0][0]).date()
    wheel.hov_panel(fig, ax, wheel.hov_six(H), d0, tk, cycle, fs=.9, cbar={"fraction": .06, "pad": .02})
    return ax


def _timeline(fig, rect, rows, k, fb, fp):
    ax = fig.add_axes(rect)
    ax.set_facecolor(L.PAPER)
    T = [_t(r["t"]) for r in rows]
    x = np.array([(t - T[0]).total_seconds() / 86400 for t in T])
    for key, c, nm in (("amp", C_AMP, "amplitude"), ("pc1", C_PC1, "PC1"), ("pc2", C_PC2, "PC2")):
        y = np.array([r[key] for r in rows])
        ax.plot(x[:k + 1], y[:k + 1], color=c, lw=1.7, label=nm)
        ax.plot(x[k:], y[k:], color=c, lw=.8, alpha=.25)
        ax.scatter([x[k]], [y[k]], s=22, color=c, zorder=5, edgecolors="white", linewidths=.6)
    ax.axvline(x[k], color="#333", lw=.9)
    ax.axhline(0, color="#bbb", lw=.7)
    ax.axhline(1, color="#ddd", lw=.6, ls=(0, (3, 3)))
    ticks = [d for d in range(int(x[-1]) + 1) if (T[0] + timedelta(days=d)).hour == 0 or True][::4]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{(T[0] + timedelta(days=d)).day} {MON[(T[0] + timedelta(days=d)).month - 1]}" for d in ticks],
                       fontsize=7.5)
    ax.tick_params(labelsize=7.5, colors=L.MUTED)
    ax.grid(color="#e4e0d6", lw=.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bdb7aa")
    lg = ax.legend(loc="upper right", fontsize=7, frameon=True, facecolor="white", edgecolor="#ddd")
    for t in lg.get_texts():
        t.set_fontweight("bold"); t.set_fontsize(7)
    return ax


def draw_classic(path, field, u, v, day, H, k, cycle, stats):
    """the first layout (12 Dec 2026), kept; no longer drawn"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for f in ("IBMPlexSansArabic-SemiBold.ttf", "IBMPlexSansArabic-Bold.ttf"):
        fm.fontManager.addfont(os.path.join(L.HERE, "fonts", f))
    plt.rcParams["font.family"] = fm.FontProperties(fname=os.path.join(L.HERE, "fonts", "IBMPlexSansArabic-SemiBold.ttf")).get_name()
    fp = fb = None
    fig = plt.figure(figsize=(14, 9.6), dpi=140, facecolor=L.PAPER)
    tk = datetime(day.year, day.month, day.day, 12)
    fig.text(.02, .975, f"GFS  •  {tk:%Y-%m-%d} 12:00 UTC", fontweight="bold", fontsize=17, color=L.INK, va="top")
    fig.text(.02, .938, "Warm/Cold Event Index (2 m / 800 hPa), 45°N–45°S", fontweight="bold", fontsize=12,
             color=L.INK, va="top")
    fig.text(.98, .94, f"run {cycle[:4]}-{cycle[4:6]}-{cycle[6:8]} {cycle[8:10]} UTC  •  800 hPa streamlines", fontsize=9, color=L.MUTED, ha="right", va="top", style="italic")
    ax, im = _globe(fig, [.045, .535, .935, .385], field, u, v, fb)
    if stats:
        txt = (f"WARM-EVENT COVERAGE {stats['cov']}% of ±45°  •  band mean {stats['mean']:+.2f}\n"
               f"warm peak {stats['max'][0]:+.1f} at {_lon(stats['max'][1])} {abs(stats['max'][2]):g}°"
               f"{'N' if stats['max'][2] >= 0 else 'S'}  •  cold peak {stats['min'][0]:+.1f} at {_lon(stats['min'][1])} "
               f"{abs(stats['min'][2]):g}°{'N' if stats['min'][2] >= 0 else 'S'}")
        ax.text(.006, .04, txt, transform=ax.transAxes, fontweight="bold", fontsize=7.4, color=L.INK, ha="left",
                va="bottom", zorder=10, linespacing=1.35,
                bbox={"boxstyle": "square,pad=0.4", "fc": (1, 1, 1, .92), "ec": L.WARM_INK, "lw": .7})
    cax = fig.add_axes([.25, .488, .53, .013])
    cb = plt.colorbar(im, cax=cax, orientation="horizontal")
    t = L._ticks(L.GLOBAL_VMAX["lwG"]); cb.set_ticks(t)
    cb.set_ticklabels([f"{x:g}".replace("-", "−") for x in t])
    cb.outline.set_edgecolor("#888"); cb.outline.set_linewidth(.6)
    for tl in cax.get_xticklabels():
        tl.set_fontweight("bold"); tl.set_color(L.MUTED); tl.set_fontsize(8)
    fig.text(.25, .452, "Shallow / Suppressed Convection (Cold Event)", fontweight="bold", fontsize=8, color=L.COLD_INK,
             va="top")
    fig.text(.78, .452, "Deep Convection Favored (Warm Event)", fontweight="bold", fontsize=8, color=L.WARM_INK,
             ha="right", va="top")
    fig.text(.515, .452, "Units: dimensionless", fontweight="bold", fontsize=8, color=L.MUTED, ha="center", va="top")
    # ONE wheel in the tab (Fahad 16 Dec 2026 chose «نعم، عجلة واحدة»): the tested daily wheel (departure from the previous
    # 15 days), not the run-window wheel, which subtracts a warm event that stays all 16 days and so read phase 6 on
    # 16 Dec while the warm event sat at 94 E; the warm/cold longitudes are the map's own peaks
    rows = H.get("wt") or H["wwin"]
    T = [_t(r["t"]) for r in rows]
    kk = int(np.argmin([abs((t - tk).total_seconds()) for t in T]))
    y0, h = .06, .31
    for x, name in ((.03, "Eight-phase wheel"), (.355, "Four-stage Hovmöller"), (.70, "Warm/Cold Event timeline")):
        fig.text(x, .415, name, fontweight="bold", fontsize=12.5, color=L.INK, va="top")
    fig.text(.03, .388, "tested wheel (15-day departure)  •  supportive 7, 8, 1 tinted", fontsize=8,
             color=L.MUTED, va="top", style="italic")
    fig.text(.355, .388, "sectors 15°S–15°N  •  departure from the run's mean  •  fixed classes",
             fontsize=8, color=L.MUTED, va="top", style="italic")
    fig.text(.70, .388, "PC1  •  PC2  •  amplitude of the tested wheel (faint: forecast)",
             fontsize=8, color=L.MUTED, va="top", style="italic")
    wt = bool(H.get("wt"))
    _wheel(fig, [.035, y0, .27, h], rows, kk, fb, fp, trail=3 if wt else 12,
           wc=(stats["max"][1], stats["min"][1]) if (wt and stats) else None)
    _hov(fig, [.375, y0 + .02, .25, h - .045], H, tk, cycle, fb, fp)
    _timeline(fig, [.715, y0 + .02, .265, h - .02], rows, kk, fb, fp)
    L._save(fig, path)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------------
# OUR OWN LAYOUT (Fahad 16 Dec 2026 chose «الأول: المرجاني والفيروزي»: the first layout looked like the doctor's
# picture, he wanted a design of our own): coral/teal palette, header band with figure tiles, the map with the warm
# and cold cores marked, four sector chips, a phase dial, and the sector strips (time across) over the daily strength
# bars on one date axis. Same numbers as before: the published index, the tested daily wheel, the run's sector rows.
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, BoundaryNorm, ListedColormap, Normalize  # noqa: E402
from matplotlib.patches import Wedge, Circle, FancyBboxPatch  # noqa: E402

import wheel  # noqa: E402

SECT = ("Africa · W Indian", "E Indian · Maritime", "Central Pacific", "Atlantic · Americas")
SUPP = (7, 8, 1)
PAL = {
    "A": dict(name="Coral & Teal", cold=["#0b3c49", "#1f7a80", "#7cc4c0", "#d3ebe7"], mid="#f6f3ec",
              warm=["#fbd9b9", "#f4a261", "#e05a47", "#8f1d3a"], paper="#f6f4ef", ink="#13293d", muted="#5f6b76",
              card="#ffffff", line="#e2ddd2", acc="#e05a47", acc2="#1f7a80", stream=(1, 1, 1, .8)),
}


def cmap(p):
    cols = p["cold"] + [p["mid"]] + p["warm"]
    return LinearSegmentedColormap.from_list("x", cols, 256)


def classes(p):
    """seven fixed classes for the sector strip: strong cold .. strong warm"""
    return [p["cold"][0], p["cold"][1], p["cold"][3], p["mid"], p["warm"][0], p["warm"][2], p["warm"][3]]


def _lat(y):
    return "EQ" if y == 0 else f"{abs(y):g}°{'N' if y > 0 else 'S'}"


# ---------------------------------------------------------------- map
def globe(fig, rect, field, u, v, p, stepped=False, frame=True, ticks=True, streams="white"):
    import cartopy.crs as ccrs
    from matplotlib.axes import Axes
    from scipy.ndimage import gaussian_filter, zoom
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    la = np.linspace(90, -90, field.shape[0])
    j = (la <= 45.5) & (la >= -45.5)
    la = la[j]
    ax = fig.add_axes(rect, projection=pc180)
    ax.set_extent([-180, 179.99, -45, 45], crs=pc180)
    ax.set_facecolor(p["paper"])
    for sp in ax.spines.values():
        sp.set_visible(frame); sp.set_edgecolor(p["line"]); sp.set_linewidth(1)
    vmax = L.GLOBAL_VMAX["lwG"]
    f = gaussian_filter(np.nan_to_num(field), L.GLOBAL_SIGMA * .7, mode=("nearest", "wrap"))[j]
    F = np.clip(zoom(f, 3, order=3), -vmax, vmax)
    cm = cmap(p)
    if stepped:
        lv = [-30, -22, -15, -9, -4, 4, 9, 15, 22, 30]
        xs = np.linspace(-180.5, 179.5, F.shape[1]); ys = np.linspace(la[0] + .5, la[-1] - .5, F.shape[0])
        im = ax.contourf(xs, ys, F, levels=lv, cmap=cm, norm=Normalize(-vmax, vmax), extend="both",
                         transform=pc180, zorder=1)
        ax.contour(xs, ys, F, levels=[l for l in lv if l != 0], colors=[p["ink"]], linewidths=.25, alpha=.35,
                   transform=pc180, zorder=1.5)
    else:
        im = ax.imshow(F, extent=[-180.5, 179.5, la[-1] - .5, la[0] + .5], origin="upper", cmap=cm,
                       norm=Normalize(-vmax, vmax), interpolation="bilinear", transform=pc180, zorder=1)
    if u is not None and streams:
        uu, vv = u[j][::-1], v[j][::-1]
        spd = np.hypot(uu, vv)
        lw = np.clip(.25 + 1.3 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .25, 1.4)
        Axes.streamplot(ax, np.arange(-180.0, 180.0), la[::-1], uu, vv, density=(4.2, 1.2), color=p["stream"],
                        linewidth=lw, arrowsize=.5, arrowstyle="-|>", minlength=.15, zorder=2)
    ax.add_feature(__import__("cartopy.feature", fromlist=["x"]).LAND.with_scale("110m"), fc="none", ec="none")
    ax.coastlines("50m", lw=.45, color=p["ink"], alpha=.75, zorder=5)
    ax.plot([0, 359.9], [0, 0], color=p["ink"], lw=.6, alpha=.5, transform=pc, zorder=4)
    for l_ in (15, -15):
        ax.plot([0, 359.9], [l_, l_], color=p["ink"], lw=.4, alpha=.25, ls=(0, (2, 3)), transform=pc, zorder=4)
    if ticks:
        for l_ in (30, 15, 0, -15, -30):
            ax.text(-.006, (l_ + 45) / 90, _lat(l_), transform=ax.transAxes, ha="right", va="center", fontsize=8,
                    color=p["muted"])
        for lo in range(0, 360, 60):
            ax.text(lo / 360, -.025, _lon(lo), transform=ax.transAxes, ha="center", va="top", fontsize=8,
                    color=p["muted"])
    return ax, im


def peak_marks(ax, st, p):
    import cartopy.crs as ccrs
    pc = ccrs.PlateCarree()
    for (v, lo, la), c, s in ((st["max"], p["warm"][3], "W"), (st["min"], p["cold"][0], "C")):
        ax.plot(lo, la, marker="o", ms=13, mfc="white", mec=c, mew=2, transform=pc, zorder=9)
        ax.text(lo, la, s, ha="center", va="center", fontsize=7.5, fontweight="bold", color=c, transform=pc,
                zorder=10)


def sector_bar(fig, rect, sec, p):
    """four sector chips under the map, each tinted by its own index"""
    ax = fig.add_axes(rect); ax.axis("off"); ax.set_xlim(0, 4); ax.set_ylim(0, 1)
    vals = [sec["E1"], sec["E2"], sec["W1"], sec["W2"]]
    cm = cmap(p)
    for k, (n, x) in enumerate(zip(SECT, vals)):
        c = cm(Normalize(-15, 15)(x))
        ax.add_patch(FancyBboxPatch((k + .02, .1), .96, .8, boxstyle="round,pad=0,rounding_size=.12",
                                    fc=c, ec="none", mutation_aspect=.25))
        dark = abs(x) > 8
        ax.text(k + .5, .5, f"{n}   {x:+.1f}", ha="center", va="center", fontsize=8.2, fontweight="bold",
                color="white" if dark else p["ink"])
    return ax


def colorbar(fig, rect, im, p, labels=True):
    cax = fig.add_axes(rect)
    cb = plt.colorbar(im, cax=cax, orientation="horizontal")
    cb.set_ticks([-30, -20, -10, 0, 10, 20, 30]); cb.set_ticklabels(["−30", "−20", "−10", "0", "10", "20", "30"])
    cb.outline.set_visible(False)
    cax.tick_params(labelsize=7.5, colors=p["muted"], length=0)
    if labels:
        cax.text(0, 1.6, "← suppressed (cold event)", transform=cax.transAxes, fontsize=8, color=p["cold"][1],
                 fontweight="bold", va="bottom")
        cax.text(1, 1.6, "deep convection (warm event) →", transform=cax.transAxes, fontsize=8, color=p["warm"][2],
                 fontweight="bold", va="bottom", ha="right")
    return cb


# ---------------------------------------------------------------- dial (phase wheel as a clock)
def dial(fig, rect, rows, k, p, title=True, track=4):
    ax = fig.add_axes(rect); ax.set_aspect("equal"); ax.axis("off")
    R0, R1 = 2.55, 3.05
    ax.set_xlim(-3.9, 3.9); ax.set_ylim(-3.9, 3.9)
    cur = rows[k]["phase"]
    for ph in range(1, 9):
        a0 = 180 + 45 * (ph - 1)
        sup = ph in SUPP
        fc = p["acc2"] if sup else p["line"]
        if ph == cur:
            fc = p["acc"]
        ax.add_patch(Wedge((0, 0), R1, a0 + 1.2, a0 + 45 - 1.2, width=R1 - R0, fc=fc, ec="none",
                           alpha=1 if ph == cur else (.55 if sup else 1)))
        a = np.radians(a0 + 22.5)
        ax.text(2.8 * np.cos(a), 2.8 * np.sin(a), str(ph), ha="center", va="center", fontsize=10, fontweight="bold",
                color="white" if (ph == cur or sup) else p["muted"])
    ax.add_patch(Circle((0, 0), R0 - .05, fc=p["card"], ec="none"))
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r, fc="none", ec=p["line"], lw=.8, ls=(0, (2, 2)) if r == 2 else "-"))
    ax.add_patch(Circle((0, 0), 1, fc=p["paper"], ec=p["line"], lw=.8))
    for t, x, y, rot in (("INDIAN OCEAN", 0, -3.4, 0), ("MARITIME", 3.4, 0, -90), ("W PACIFIC", 0, 3.4, 0),
                         ("AFRICA · W HEM.", -3.4, 0, 90)):
        ax.text(x, y, t, ha="center", va="center", fontsize=6.8, color=p["muted"], rotation=rot, fontweight="bold")
    ax.text(0, 0, "weak", ha="center", va="center", fontsize=7, color=p["muted"], alpha=.7)
    x = np.array([r["r1"] for r in rows]); y = np.array([r["r2"] for r in rows])
    rr = np.hypot(x, y); s = np.where(rr > 2.45, 2.45 / np.maximum(rr, 1e-6), 1)   # keep inside the ring
    x, y = x * s, y * s
    ax.plot(x[k:], y[k:], color=p["ink"], lw=1, alpha=.35, ls=(0, (2, 2)))
    ax.scatter(x[k + 1:], y[k + 1:], s=9, color=p["ink"], alpha=.35, zorder=4)
    n0 = max(0, k - track)
    ax.plot(x[n0:k + 1], y[n0:k + 1], color=p["acc"], lw=2.4, solid_capstyle="round", zorder=5)
    ax.scatter(x[n0:k], y[n0:k], s=14, color=p["acc"], zorder=5)
    ax.scatter([x[k]], [y[k]], s=110, color=p["acc"], edgecolors="white", linewidths=2, zorder=6)
    if title:
        r = rows[k]
        ax.text(0, -.05, "", ha="center")
    return ax


# ---------------------------------------------------------------- sector strip (time across, four sectors down)
def strips(fig, rect, six, mark, p, x0, x1, labels=True):
    from scipy.ndimage import zoom
    ax = fig.add_axes(rect)
    T = [_t(r[0]) for r in six]
    M = np.array([r[1:] for r in six], dtype=float)
    xx = np.array([(t - x0).total_seconds() / 86400 for t in T])
    Z = zoom(M, (3, 8), order=3)
    x = np.linspace(xx[0], xx[-1], Z.shape[0])
    y = np.linspace(-.5, 3.5, Z.shape[1])
    lv = [-99] + list(wheel.HOV_BOUNDS) + [99]
    cm = ListedColormap(classes(p))
    ax.contourf(x, y, Z.T, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N))
    for s in (.5, 1.5, 2.5):
        ax.axhline(s, color="white", lw=2.2 if s == 1.5 else 1)
    ax.set_ylim(3.5, -.5)
    ax.set_xlim(0, (x1 - x0).total_seconds() / 86400)
    ax.set_yticks(range(4))
    ax.set_yticklabels(SECT if labels else [""] * 4, fontsize=7.5, color=p["ink"])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    if xx[0] > 0:      # days before the run: the wheel only
        ax.axvspan(0, xx[0], color=p["line"], alpha=.5, lw=0)
        ax.text(xx[0] / 2, 1.5, "before\nthis run", ha="center", va="center", fontsize=7, color=p["muted"])
    xm = (mark - x0).total_seconds() / 86400
    ax.axvline(xm, color=p["ink"], lw=1.6)
    return ax, cm


def date_axis(ax, x0, x1, p, every=3):
    n = int((x1 - x0).total_seconds() // 86400)
    tk = list(range(0, n + 1, every))
    ax.set_xticks([t + .5 for t in tk])
    ax.set_xticklabels([f"{(x0 + timedelta(days=d)).day} {MON[(x0 + timedelta(days=d)).month - 1]}" for d in tk],
                       fontsize=7.5, color=p["muted"])


# ---------------------------------------------------------------- pulse: strength per day, tinted by phase
def pulse(fig, rect, rows, k, p, x0, x1):
    ax = fig.add_axes(rect)
    T = [_t(r["t"]) for r in rows]
    xs = np.array([(t - x0).total_seconds() / 86400 for t in T])
    amp = np.array([r["amp"] for r in rows])
    for i, (x, a, r) in enumerate(zip(xs, amp, rows)):
        sup = r["phase"] in SUPP
        c = p["acc2"] if sup else p["warm"][1] if a >= 1 else p["line"]
        if i == k:
            c = p["acc"]
        ax.bar(x, a, width=.72, color=c, alpha=1 if i <= k else .45, zorder=3)
        if a >= .35:
            ax.text(x, a + .05, str(r["phase"]), ha="center", va="bottom", fontsize=6.5,
                    color=p["ink"] if i <= k else p["muted"], fontweight="bold")
    ax.axhline(1, color=p["ink"], lw=.7, ls=(0, (3, 3)), alpha=.5)
    ax.text((x1 - x0).total_seconds() / 86400, 1.02, "active ≥ 1", ha="right", va="bottom", fontsize=6.5,
            color=p["muted"])
    xm = xs[k]
    ax.axvline(xm, color=p["ink"], lw=1.2, zorder=1)
    ax.set_xlim(0, (x1 - x0).total_seconds() / 86400)
    ax.set_ylim(0, max(2.4, amp.max() + .4))
    ax.tick_params(labelsize=7, colors=p["muted"], length=0)
    ax.set_yticks([1]); ax.set_yticklabels([""])
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(p["line"])
    ax.grid(axis="y", color=p["line"], lw=.6)
    ax.set_axisbelow(True)
    return ax


def tile(fig, x, y, w, h, label, value, sub, p, vc=None):
    ax = fig.add_axes([x, y, w, h]); ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.add_patch(FancyBboxPatch((0, 0), 1, 1, boxstyle="round,pad=0,rounding_size=.08", fc=p["card"],
                                ec=p["line"], lw=1, mutation_aspect=w / h * .5, transform=ax.transAxes))
    ax.text(.08, .8, label.upper(), fontsize=7, color=p["muted"], va="top", fontweight="bold")
    ax.text(.08, .42, value, fontsize=15, color=vc or p["ink"], va="center", fontweight="bold")
    ax.text(.08, .13, sub, fontsize=7, color=p["muted"], va="center")
    return ax


def phase_word(r):
    if r["amp"] < 1:
        return "weak"
    return "supportive" if r["phase"] in SUPP else "not supportive"




def _fonts():
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for f in ("IBMPlexSansArabic-Regular.ttf", "IBMPlexSansArabic-SemiBold.ttf", "IBMPlexSansArabic-Bold.ttf"):
        fm.fontManager.addfont(os.path.join(L.HERE, "fonts", f))
    plt.rcParams["font.family"] = "IBM Plex Sans Arabic"


def _common(hw, day):
    """the wheel rows from five days before the run's first day (one fixed window for all the days of the run)
    and the index of the day shown"""
    tk = datetime(day.year, day.month, day.day, 12)
    s0 = _t(hw["six"][0][0])
    a = datetime(s0.year, s0.month, s0.day) - timedelta(days=5)
    rows = [r for r in (hw.get("wt") or hw["wwin"]) if _t(r["t"]) >= a] or (hw.get("wt") or hw["wwin"])
    T = [_t(r["t"]) for r in rows]
    k = int(np.argmin([abs((t - tk).total_seconds()) for t in T]))
    return rows, k, tk


def draw(path, field, u, v, day, H, k, cycle, stats):
    import matplotlib
    matplotlib.use("Agg")
    _fonts()
    hw = dict(H, cycle=cycle)
    st = stats or L._cstats(field)
    draw_A(path, field, u, v, day, hw, st, L.chi_sectors(field))


# ================================================================ A: dashboard, landscape
def draw_A(path, field, u, v, day, hw, st, sec):
    p = PAL["A"]
    rows, k, tk = _common(hw, day)
    fig = plt.figure(figsize=(14, 9.4), dpi=140, facecolor=p["paper"])
    # header band
    fig.patches.append(FancyBboxPatch((0, .905), 1, .095, boxstyle="square,pad=0", fc=p["ink"], ec="none",
                                      transform=fig.transFigure, figure=fig, zorder=-5))
    fig.text(.025, .968, "TROPICAL SOURCE", fontsize=19, fontweight="bold", color="white", va="center")
    fig.text(.025, .928, f"warm / cold event · phase · sector strips   |   {tk:%d %b %Y} · 12 UTC   |   GFS run "
             f"{hw['cycle'][6:8]} {MON[int(hw['cycle'][4:6]) - 1]} {hw['cycle'][8:10]} UTC", fontsize=9.5,
             color="#c9d6e2", va="center")
    r = rows[k]
    tw, th, ty = .118, .07, .918
    xs = [.47 + i * (tw + .007) for i in range(4)]
    for x, (lab, val, sub, c) in zip(xs, (
            ("phase", f"P{r['phase']}", phase_word(r), p["acc"]),
            ("strength", f"{r['amp']:.2f}", "active" if r["amp"] >= 1 else "weak", None),
            ("warm core", _lon(st["max"][1]), f"peak {st['max'][0]:+.0f}", p["warm"][3]),
            ("cold core", _lon(st["min"][1]), f"peak {st['min'][0]:+.0f}", p["cold"][0]))):
        tile(fig, x, ty, tw, th, lab, val, sub, p, c)
    # map card
    ax, im = globe(fig, [.035, .525, .935, .355], field, u, v, p)
    peak_marks(ax, st, p)
    sector_bar(fig, [.035, .468, .935, .032], sec, p)
    colorbar(fig, [.30, .425, .40, .011], im, p)
    # lower row: dial left, strips + pulse right sharing time
    fig.text(.035, .37, "PHASE DIAL", fontsize=11, fontweight="bold", color=p["ink"])
    fig.text(.035, .353, "where the signal sits · teal = supportive for us", fontsize=7.8, color=p["muted"])
    dial(fig, [.02, .015, .3, .33], rows, k, p)
    x0 = _t(rows[0]["t"]).replace(hour=0); x1 = _t(hw["six"][-1][0])
    fig.text(.33, .37, "SECTOR STRIPS", fontsize=11, fontweight="bold", color=p["ink"])
    fig.text(.33, .353, "four sectors along the equator (15°S–15°N), departure from the run's mean",
             fontsize=7.8, color=p["muted"])
    a1, cm = strips(fig, [.43, .17, .54, .165], hw["six"], tk, p, x0, x1)
    a1.set_xticks([])
    a2 = pulse(fig, [.43, .045, .54, .11], rows, k, p, x0, x1)
    date_axis(a2, x0, x1, p)
    a2.text(-.01, .5, "STRENGTH\n& phase", transform=a2.transAxes, ha="right", va="center", fontsize=7.5,
            color=p["ink"], fontweight="bold")
    # mini class key
    for i, (c, n) in enumerate(zip(classes(p), ("strong cold", "", "", "neutral", "", "", "strong warm"))):
        fig.patches.append(plt.Rectangle((.72 + i * .035, .362), .033, .008, fc=c, ec="none",
                                         transform=fig.transFigure, figure=fig))
    fig.text(.715, .366, "cold", fontsize=7.5, color=p["muted"], va="center", ha="right")
    fig.text(.72 + 7 * .035 + .005, .366, "warm", fontsize=7.5, color=p["muted"], va="center")
    L._save(fig, path)
    plt.close(fig)


def run(last, hw, wh, fig_dir, log=print):
    """last = lowwarm.LAST (CH velocity potential per day, G winds, days); hw = wheel.hov_window output"""
    CH, G, days = last.get("CH") or {}, last.get("G") or {}, last.get("days") or []
    if not (hw and hw.get("wwin") and hw.get("six")):
        return None
    t0, t1 = _t(hw["six"][0][0]), _t(hw["six"][-1][0])
    # the tested daily wheel drawn in the picture (Fahad 16 Dec 2026 «نعم، عجلة واحدة»): ten days before the run, then
    # its forecast; pc1/pc2 = the wheel's two axes
    wt = [{"t": r["d"] + "T12", "r1": r["r1"], "r2": r["r2"], "pc1": r["r1"], "pc2": r["r2"], "amp": r["amp"],
           "phase": r["phase"]} for r in (wh or {}).get("obs", [])[-10:] + (wh or {}).get("fc", [])]
    hw = dict(hw, wt=wt) if len(wt) >= 5 else hw
    out = []
    for k, d in enumerate(days):
        tk = datetime(d.year, d.month, d.day, 12)
        if d not in CH or not (t0 <= tk <= t1):
            continue
        g = G.get(d)
        try:
            fld = (last.get("NI") or {}).get(d)      # the published index (16 Dec 2026); its scale is GLOBAL_VMAX
            if fld is None:
                continue
            draw(os.path.join(fig_dir, f"oc_{k:02d}.png"), fld, g[1] if g else None, g[2] if g else None, d, hw, k,
                 hw.get("cycle", ""), L._cstats(fld))
            out.append(d.isoformat())
        except Exception as e:  # noqa: BLE001
            log("combined picture", d, "failed:", repr(e))
    log("combined picture:", len(out), "days")
    rr = {r["t"][:10]: r for r in (hw.get("wt") or hw["wwin"]) if r["t"][11:] == "12"}
    return {"days": out, "read": None if hw.get("wt") else hw.get("wwin_read"),
            "rows": [{"d": x, "phase": rr[x]["phase"], "amp": rr[x]["amp"]} for x in out if x in rr]}
