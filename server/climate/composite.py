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


def _wheel(fig, rect, rows, k, fb, fp):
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
    ax.set_xlabel("PC1 (our wheel's EOFs, run-window departure)", fontsize=7.5, color=L.MUTED)
    ax.set_ylabel("PC2 · eastward = anti-clockwise", fontsize=7.5, color=L.MUTED)
    x = np.array([r["r1"] for r in rows]); y = np.array([r["r2"] for r in rows])
    n0 = max(0, k - 12)                       # the last three days bold, the run before them faint
    ax.plot(x[:k + 1], y[:k + 1], color=C_MARK, lw=.8, alpha=.3, zorder=4)
    ax.plot(x[n0:k + 1], y[n0:k + 1], color=C_MARK, lw=2.0, zorder=5, solid_capstyle="round")
    ax.plot(x[k:], y[k:], color=C_MARK, lw=.7, alpha=.25, ls=(0, (3, 2)), zorder=4)
    ax.scatter([x[k]], [y[k]], s=46, color=C_MARK, zorder=6, edgecolors="white", linewidths=.8)
    r = rows[k]
    ax.text(-3.1, 3.1, f"PHASE {r['phase']}  •  {r['amp']:.2f}" + ("" if r["amp"] >= 1 else "  (weak)"), ha="left",
            va="top", fontsize=8.5, color=C_MARK, fontweight="bold",
            bbox={"boxstyle": "square,pad=0.3", "fc": "white", "ec": C_MARK, "lw": .8})
    ax.text(3.1, -3.1, f"warm {_lon(r['warm'])}\ncold {_lon(r['cold'])}", ha="right", va="bottom", fontsize=7.5,
            color="#111", fontweight="bold", bbox={"boxstyle": "square,pad=0.3", "fc": "white", "ec": C_MARK, "lw": .8})
    return ax


def _hov(fig, rect, six, tk, cycle, fb, fp):
    from scipy.ndimage import zoom
    ax = fig.add_axes(rect)
    T = [_t(r[0]) for r in six]
    M = np.array([r[1:] for r in six], dtype=float)
    Z = zoom(M, (3, 10), order=3)
    hrs = np.array([(t - T[0]).total_seconds() / 3600 for t in T])
    y = np.linspace(hrs[0], hrs[-1], Z.shape[0])
    xs = np.linspace(-.5, 3.5, Z.shape[1])
    v = max(float(np.nanpercentile(np.abs(M), 98)), .5)
    cf = ax.contourf(xs, y, Z, levels=np.linspace(-v, v, 25), cmap="RdBu_r", extend="both")
    ax.set_xticks(range(4))
    ax.set_xticklabels([f"{a}\n{b}" for a, b in zip(SEC, SEC2)], fontsize=6.2, fontweight="bold")
    yt = [h for h in hrs if (T[0] + timedelta(hours=h)).hour == 0 and int(h // 24) % 3 == 0]
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{(T[0] + timedelta(hours=h)).day} {MON[(T[0] + timedelta(hours=h)).month - 1]}" for h in yt],
                       fontsize=7.5)
    h0 = (tk - T[0]).total_seconds() / 3600
    ax.axhline(h0, color=C_MARK, lw=1.6)
    ax.plot([3.5], [h0], marker="<", color=C_MARK, ms=8, clip_on=False)
    ax.text(-.42, hrs[-1] - 6, f"GFS {cycle[8:10]} UTC {cycle[:4]}-{cycle[4:6]}-{cycle[6:8]}  •  "
            f"{tk:%Y-%m-%d %H} UTC", fontsize=7, color="#333", va="top",
            bbox=dict(boxstyle="round,pad=0.25", fc="#f3efe6", ec="#d9d2c3", lw=.6))
    k = int(np.argmin(np.abs(hrs - h0)))
    sv = M[k]
    ax.text(-.42, hrs[0] + 4, f"warm event: {SEC[int(np.argmax(sv))]}  •  cold event: {SEC[int(np.argmin(sv))]}",
            fontsize=7, color="#111", va="bottom", fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", fc="#fbf9f4", ec=C_MARK, lw=.8))
    cb = fig.colorbar(cf, ax=ax, fraction=.05, pad=.02)
    cb.set_ticks([-v, 0, v]); cb.set_ticklabels(["cold", "0", "warm"])
    cb.ax.tick_params(labelsize=7)
    cb.outline.set_edgecolor("#999")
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


def draw(path, field, u, v, day, H, k, cycle, stats):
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
    fig.text(.02, .938, "Warm/Cold Event: 800 hPa convergence potential, 45°N–45°S", fontweight="bold", fontsize=12,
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
    fig.text(.515, .452, "Units: 10⁶ m²/s", fontweight="bold", fontsize=8, color=L.MUTED, ha="center", va="top")
    rows = H["wwin"]
    T = [_t(r["t"]) for r in rows]
    kk = int(np.argmin([abs((t - tk).total_seconds()) for t in T]))
    y0, h = .06, .31
    for x, name in ((.03, "Eight-phase wheel"), (.355, "Four-stage Hovmöller"), (.70, "Warm/Cold Event timeline")):
        fig.text(x, .415, name, fontweight="bold", fontsize=12.5, color=L.INK, va="top")
    fig.text(.03, .388, "run-window departure  •  supportive 7, 8, 1 tinted", fontsize=8,
             color=L.MUTED, va="top", style="italic")
    fig.text(.355, .388, "sectors 15°S–15°N  •  departure from the run's mean  •  + warm  − cold",
             fontsize=8, color=L.MUTED, va="top", style="italic")
    fig.text(.70, .388, "PC1  •  PC2  •  amplitude (each PC scaled by its spread in the run)",
             fontsize=8, color=L.MUTED, va="top", style="italic")
    _wheel(fig, [.035, y0, .27, h], rows, kk, fb, fp)
    _hov(fig, [.375, y0 + .02, .25, h - .02], H["six"], tk, cycle, fb, fp)
    _timeline(fig, [.715, y0 + .02, .265, h - .02], rows, kk, fb, fp)
    L._save(fig, path)
    plt.close(fig)


def run(last, hw, wh, fig_dir, log=print):
    """last = lowwarm.LAST (CH velocity potential per day, G winds, days); hw = wheel.hov_window output"""
    CH, G, days = last.get("CH") or {}, last.get("G") or {}, last.get("days") or []
    if not (hw and hw.get("wwin") and hw.get("six")):
        return None
    t0, t1 = _t(hw["six"][0][0]), _t(hw["six"][-1][0])
    out = []
    for k, d in enumerate(days):
        tk = datetime(d.year, d.month, d.day, 12)
        if d not in CH or not (t0 <= tk <= t1):
            continue
        g = G.get(d)
        try:
            draw(os.path.join(fig_dir, f"oc_{k:02d}.png"), CH[d], g[1] if g else None, g[2] if g else None, d, hw, k,
                 hw.get("cycle", ""), L._cstats(CH[d]))
            out.append(d.isoformat())
        except Exception as e:  # noqa: BLE001
            log("combined picture", d, "failed:", repr(e))
    log("combined picture:", len(out), "days")
    rr = {r["t"][:10]: r for r in hw["wwin"] if r["t"][11:] == "12"}
    return {"days": out, "read": hw.get("wwin_read"),
            "rows": [{"d": x, "phase": rr[x]["phase"], "amp": rr[x]["amp"]} for x in out if x in rr]}
