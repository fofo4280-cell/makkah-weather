"""Tropical convection map (Fahad, 19 Nov 2026: «الصورة الأولى والثانية جميلة جدا» → «نعم مع الإشارة بخط مستقيم
عمودي بمكان mjo على الخريطة»): outgoing longwave radiation at the top of the atmosphere, mean of the last 24 hours of
GFS analyses (four cycles, 0-6 h averages), Africa to the central Pacific, with a vertical line at the MJO centre
from JMA's index (the same index the page uses): its phase angle placed on the belts drawn on the map, 20 degrees of
longitude a phase (phase 1 from 40 E, 2-3 Indian Ocean 60-100, 4-5 Maritime Continent 100-140, 6-7 western Pacific
140-180, 8 east of the date line). JMA's own `lon` column (135 + angle) does not match the usual belts, so not used.

    run(gfs_fields, cycle, fig_dir, jma_last) -> {"t0", "t1", "days", "phase", "amp", "d", ...};\n    writes fig/olr_00.png (analyses) and olr_01..15.png (forecast days)
"""
import os
from datetime import datetime, timedelta, timezone

import numpy as np

from sa_geo import ar

MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
FIELD = [("olr", r":ULWRF:top of atmosphere:0-6 hour ave")]


def _ar(t):
    try:
        from figures import _ar as f
        return f(t)
    except Exception:  # noqa: BLE001
        return t


SPEED = 8.0          # degrees of RMM angle a day, as season.py (tested)
FC_DAYS = 15


def _proj(jma, when):
    """the JMA phase carried east at the usual speed to date `when` (as the seasonal outlook)"""
    import math
    ang = math.degrees(math.atan2(jma["r2"], jma["r1"])) % 360
    lead = (when - datetime.strptime(jma["d"], "%Y-%m-%d").date()).days
    a = (ang + SPEED * max(lead, 0)) % 360
    return {**jma, "r1": math.cos(math.radians(a)), "r2": math.sin(math.radians(a)),
            "phase": int(((a - 180) % 360) // 45) + 1, "proj": lead > 0, "on": when.isoformat()}


def _tv_row(tvf, d):
    """our index on date d from state/tv_fields.npz (tropverdict.py): (envelope lon, amplitude, phase, u850 row) or None"""
    if not tvf:
        return None
    s = d.isoformat()
    days = [str(x) for x in tvf["days"]]
    if s not in days:
        return None
    i = days.index(s)
    return float(tvf["env"][i]), float(tvf["amp"][i]), int(tvf["phase"][i]), tvf["u8"][i] if i < len(tvf["u8"]) else None


def run(gfs_fields, cycle, fig_dir, jma_last, log=print, tvf=None, fir_lon=None):
    """day 0: the last 24 h of analyses; days 1-15 (Fahad, 19 Nov 2026: «زر الأيام المستقبلية لها وتتغير معها حتى
    آخر تاريخ ممكن»): 24 h means of this run, forecast hours (24k-18, 24k+6], with the MJO line projected"""
    t_end = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    acc, used = None, []
    for k in range(4):
        c = (t_end - timedelta(hours=6 * k)).strftime("%Y%m%d%H")
        try:
            a = gfs_fields(c, 6, res="0p25", fields=FIELD)["olr"]
        except Exception as e:  # noqa: BLE001
            log("olr cycle", c, "failed:", repr(e))
            continue
        acc = a if acc is None else acc + a
        used.append(c)
    if not used:
        return None
    t1 = datetime.strptime(max(used), "%Y%m%d%H").replace(tzinfo=timezone.utc) + timedelta(hours=6)
    t0 = datetime.strptime(min(used), "%Y%m%d%H").replace(tzinfo=timezone.utc)
    tv0 = _tv_row(tvf, (t1 - timedelta(hours=12)).date())
    draw(acc / len(used), t1, None if tvf else jma_last, os.path.join(fig_dir, "olr_00.png"), fc=False, tv=tv0, fir_lon=fir_lon,
         tv_on=bool(tvf))
    days = [t1.strftime("%Y-%m-%dT%H:%MZ")]
    cent = [centre(acc / len(used))]
    for k in range(1, FC_DAYS + 1):
        acc, n = None, 0
        for h in range(24 * k - 12, 24 * k + 7, 6):
            try:
                a = gfs_fields(cycle, h, res="0p25", fields=[("olr", rf":ULWRF:top of atmosphere:{h - 6}-{h} hour ave")])["olr"]
            except Exception as e:  # noqa: BLE001
                log("olr f", h, "failed:", repr(e))
                continue
            acc = a if acc is None else acc + a
            n += 1
        if n < 3:
            break
        te = t_end + timedelta(hours=24 * k + 6)
        j = _proj(jma_last, (te + timedelta(hours=3)).date()) if jma_last and jma_last.get("r1") is not None else None
        cent.append(centre(acc / n))
        draw(acc / n, te, None if tvf else j, os.path.join(fig_dir, f"olr_{k:02d}.png"), fc=True,
             tv=_tv_row(tvf, (te - timedelta(hours=12)).date()), lead=k, tv_on=bool(tvf))
        days.append(te.strftime("%Y-%m-%dT%H:%MZ"))
    out = {"t0": t0.strftime("%Y-%m-%dT%H:%MZ"), "t1": t1.strftime("%Y-%m-%dT%H:%MZ"), "cycles": len(used), "days": days,
           "cent": cent}
    if jma_last:
        out.update({"r1": jma_last.get("r1"), "r2": jma_last.get("r2"), "phase": jma_last["phase"], "amp": jma_last["amp"], "d": jma_last["d"]})
    log("olr maps:", len(days))
    return out


def centre(olr):
    """the deep tropical convection band of one day (stage 1 of the nearest-wave study, 9 Dec 2026): the 10S-10N mean
    OLR smoothed over 30 degrees of longitude; its minimum = [longitude E, W/m2]. Actual (day 0) and GFS forecast"""
    try:
        ny, nx = olr.shape
        lat = np.linspace(90, -90, ny)
        e = olr[np.abs(lat) <= 10].mean(0)
        w = max(1, int(round(30 * nx / 360))) | 1
        sm = np.convolve(np.concatenate([e[-w:], e, e[:w]]), np.ones(w) / w, "same")[w:-w]
        i = int(np.argmin(sm))
        return [round(i * 360.0 / nx), round(float(sm[i]))]
    except Exception:  # noqa: BLE001
        return None


def draw(olr, t1, jma, path, fc=False, tv=None, fir_lon=None, lead=0, tv_on=False):
    import lowwarm
    if not lowwarm.DRAW_HIDDEN:      # the card is off the page; its numbers (centre) are still read
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    from matplotlib import font_manager as fm
    from matplotlib.colors import LinearSegmentedColormap
    here = os.path.dirname(os.path.abspath(__file__))
    fp = fm.FontProperties(fname=os.path.join(here, "fonts", "IBMPlexSansArabic-SemiBold.ttf"))
    fb = fm.FontProperties(fname=os.path.join(here, "fonts", "IBMPlexSansArabic-Bold.ttf"))
    ny, nx = olr.shape
    lat = np.linspace(90, -90, ny)
    lon = np.arange(nx) * 360.0 / nx
    j = (lat <= 40) & (lat >= -30)
    lat, v = lat[j], olr[j]
    fig = plt.figure(figsize=(15, 5.2), dpi=150, facecolor="#faf8f3")
    ax = plt.axes(projection=ccrs.PlateCarree(central_longitude=110))
    ax.set_facecolor("#dde9f2")
    ax.set_extent([15, 215, -25, 38], ccrs.PlateCarree())
    ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#f3ecd3", zorder=0)
    lev = [120, 140, 160, 180, 200, 220, 240]
    cmap = LinearSegmentedColormap.from_list("c", ["#e0306a", "#a01f8f", "#5a2a9e", "#2b4fb0", "#3a7fd8", "#7fb8f0", "#cfe8ff"])
    cm = ax.contourf(lon, lat, v, levels=lev, cmap=cmap, extend="min", transform=ccrs.PlateCarree(), alpha=.95)
    ax.coastlines("50m", lw=.6, color="#111")
    ax.add_feature(cf.BORDERS.with_scale("50m"), lw=.3, edgecolor="#6d6d6d")
    ax.plot([0, 200], [0, 0], color="#666", lw=.6, ls="--", transform=ccrs.PlateCarree())
    # English on the picture (Fahad, 29 Nov 2026: «أريد بيانات الخرائط كلها باللغة الانجليزية»)
    for a, b, t in [(40, 60, "Phase 1"), (60, 100, "Phases 2-3: Indian Ocean"),
                    (100, 140, "Phases 4-5: Maritime Continent"), (140, 180, "Phases 6-7: West Pacific"), (180, 214, "Phase 8")]:
        ax.plot([a, a], [-25, -18], color="#1d1d1d", lw=.8, transform=ccrs.PlateCarree())
        ax.text((a + b) / 2, -22, t, fontproperties=fp, fontsize=10.5, color="#1d1d1d", ha="center", va="center",
                transform=ccrs.PlateCarree())
    sub = "The deeper the colour, the deeper and higher the convective clouds"
    if jma and jma.get("r1") is not None:
        import math
        ang = math.degrees(math.atan2(jma["r2"], jma["r1"])) % 360
        x = 40 + ((ang - 180) % 360) * 20 / 45
        d = datetime.strptime(jma["d"], "%Y-%m-%d")
        ax.plot([x, x], [-17, 37], color="#b45309", lw=2.2, transform=ccrs.PlateCarree(), zorder=6)
        ax.text(x, 34.5, f"{'Projected ' if jma.get('proj') else ''}MJO centre: phase {jma['phase']}", fontproperties=fb,
                fontsize=12, color="#b45309", ha="right", va="center", transform=ccrs.PlateCarree(), zorder=7,
                bbox=dict(boxstyle="round,pad=0.25", fc="#faf8f3", ec="none", alpha=.75))
        if jma.get("proj"):
            sub = (f"Amber line: MJO centre carried at its usual speed from JMA's last index ({d:%b} {d.day}), "
                   f"phase {jma['phase']}. " + sub)
        else:
            sub = (f"Amber line: MJO centre from the JMA index on {d:%b} {d.day}, phase {jma['phase']}, "
                   f"amplitude {round(float(jma['amp']), 1)}. " + sub)
    # our index (tropverdict.py; Fahad, 9 Dec 2026): the MJO cloud-envelope centre of the day, the 850 hPa wind anomaly
    # along the equator as arrows, and the FIR beat centre (day 0 only) as a faint dashed reference
    if tv_on:
        sub = "The deeper the colour, the deeper and higher the convective clouds"
        if tv:
            env, amp, ph, u8 = tv
            if u8 is not None:
                xs = np.arange(20, 211, 7.5)
                us = np.interp(xs % 360, np.arange(144) * 2.5, u8, period=360)
                ax.quiver(xs, np.zeros_like(xs), us, np.zeros_like(xs), transform=ccrs.PlateCarree(), color="#222222",
                          scale=70, width=.0022, headwidth=4, headlength=4.5, zorder=6, alpha=.9)
                sub = "Arrows on the equator: 850 hPa wind anomaly (right = westerly). " + sub
            x = env if env >= 15 else env + 360
            if amp >= 1 and 15 <= x <= 215:
                ax.plot([x, x], [-17, 37], color="#b45309", lw=2.2, transform=ccrs.PlateCarree(), zorder=6)
                ax.text(x, 34.5, f"MJO envelope: phase {ph}, amplitude {amp:.1f}", fontproperties=fb, fontsize=12, color="#b45309",
                        ha="right", va="center", transform=ccrs.PlateCarree(), zorder=7,
                        bbox=dict(boxstyle="round,pad=0.25", fc="#faf8f3", ec="none", alpha=.75))
                sub = "Amber line: centre of the MJO cloud envelope from our index. " + sub
            elif amp >= 1:
                side = "east of the map (Americas)" if x > 215 else "west of the map (Africa)"
                ax.text(212 if x > 215 else 18, 34.5, f"MJO envelope {side}: phase {ph}, amplitude {amp:.1f}", fontproperties=fb,
                        fontsize=12, color="#b45309", ha="right" if x > 215 else "left", va="center", transform=ccrs.PlateCarree(),
                        zorder=7, bbox=dict(boxstyle="round,pad=0.25", fc="#faf8f3", ec="none", alpha=.75))
            else:
                ax.text(212, 34.5, f"MJO weak (amplitude {amp:.1f}): no centre drawn", fontproperties=fb, fontsize=12,
                        color="#1d1d1d", ha="right", va="center", transform=ccrs.PlateCarree(), zorder=7,
                        bbox=dict(boxstyle="round,pad=0.25", fc="#faf8f3", ec="none", alpha=.75))
        if fir_lon is not None and not fc and 15 <= (fir_lon if fir_lon >= 15 else fir_lon + 360) <= 215:
            xf = fir_lon if fir_lon >= 15 else fir_lon + 360
            ax.plot([xf, xf], [-17, 37], color="#333333", lw=1.2, ls="--", alpha=.45, transform=ccrs.PlateCarree(), zorder=5)
        if fc and lead > 7:
            ax.text(18, 34.5, f"Day {lead}: lower confidence", fontproperties=fb, fontsize=12, color="#b91c1c", ha="left",
                    va="center", transform=ccrs.PlateCarree(), zorder=7, bbox=dict(boxstyle="round,pad=0.25", fc="#faf8f3", ec="none", alpha=.75))
    mk = t1 + timedelta(hours=3)
    stamp = f"{mk:%H}:00 Makkah time, {mk:%a %b} {mk.day}"
    if fc:
        title = f"Forecast tropical convection: 24 hours to {stamp}"
    else:
        title = f"Tropical convection, last 24 hours to {stamp}"
    fig.text(.5, .93, title, fontproperties=fb, fontsize=17, color="#1d1d1d", ha="center")
    fig.text(.5, .875, sub, fontproperties=fp, fontsize=11.5, color="#555", ha="center")
    cax = fig.add_axes([.3, .075, .4, .022])
    cb = plt.colorbar(cm, cax=cax, orientation="horizontal")
    cb.set_ticks(lev)
    cb.set_ticklabels([str(x) for x in lev])
    cb.outline.set_edgecolor("#555")
    for t in cb.ax.get_xticklabels():
        t.set_fontproperties(fp); t.set_color("#1d1d1d")
    foot = ("Outgoing longwave radiation at the cloud tops (W/m²), GFS " + ("forecast" if fc else "analyses")
            + "; below 240 convection, below 180 deep convection")
    fig.text(.5, -.005, foot, fontproperties=fp, fontsize=10.5, color="#666", ha="center")
    fig.savefig(path, facecolor="#faf8f3", bbox_inches="tight")
    plt.close(fig)
