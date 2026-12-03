#!/usr/bin/env python3
"""The rain that fell on the Kingdom on the Makkah day that just ended, for the midnight report (Fahad 29 Nov 2026:
«الخريطة الأولى جميلة أتمنى تضيفها نهاية اليوم منتصف الليل مع التقرير كقياس لكميات المطر التي نزلت على الارض ثم جدول
اسفلها بالكميات المرصودة في اعلى 5 محطات», then «جدول اعلى المواقع ارسمه في نفس الخريطة لكي تكون صورة واحدة»).

Source: PERSIANN PDIR-Now 3-hourly (satellite, 0.04 deg; obs_rain.pdir_3h), from 21 UTC of the day before (midnight
Makkah) through the last file published. No gauge network is reachable, so the "stations" are the five wettest
satellite places of the Kingdom (3 x 3 pixel means) at least 75 km apart, named by the nearest known place (sa_geo.locate).
One picture: the map with the five places marked and their table drawn inside it (data in English, places in Arabic).

    run(day, out_dir) -> {"img", "window": [start, end], "frames", "top": [{name, region, mm, lat, lon}], "cover"} or None
    obsday.py OUT YYYY-MM-DD    (test)
"""
import os
import sys
from datetime import date, datetime, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import obs_rain as OR  # noqa: E402

LV = [1, 2, 5, 10, 20, 40, 80, 1000]
COLS = ["#c6dbef", "#6baed6", "#2171b5", "#41ab5d", "#fec44f", "#f03b20", "#7a0177"]


def grid(day):
    t0 = datetime(day.year, day.month, day.day) - timedelta(hours=3)
    tot, n, t = None, 0, t0
    while n < 8:
        a = OR.pdir_3h(t)
        if a is None:
            break
        tot = np.nan_to_num(a) if tot is None else tot + np.nan_to_num(a)
        n += 1
        t += timedelta(hours=3)
    if tot is None:
        return None
    j = np.arange(OR._J0, OR._J1); i = np.arange(OR._I0, OR._I1)
    lat = 60.0 - 0.04 * (j + 0.5)
    lon = 0.04 * i + 0.02
    tot, chk = mw_check(tot, lat, lon, t0, t)
    return tot, lat, lon, t0, t, n, chk


def mw_check(tot, lat, lon, t0, t1):
    """PDIR reads rain from cold cloud tops, so it puts rain under cold high cloud that does not rain (Fahad 29 Nov:
    south of Madinah and Riyadh). CMORPH2 (microwave blend, 0.25 deg) sees the rain itself: a PDIR pixel stays only
    where CMORPH2 (bilinear onto the pixel) has at least 1 mm over the same hours."""
    cm, la, lo, k, t = None, None, None, 0, t0
    want = int((t1 - t0).total_seconds() // 1800)
    while t < t1:
        r = OR.cmorph_30m(t)
        if r is not None:
            a, la, lo = r
            cm = np.nan_to_num(a) if cm is None else cm + np.nan_to_num(a)
            k += 1
        t += timedelta(minutes=30)
    if cm is None or k < 0.75 * want:
        print("cmorph2: only", k, "of", want, "half hours; no check", flush=True)
        return tot, {"used": False, "halfhours": k, "want": want}
    # CMORPH2 smoothly onto the 4 km pixels (bilinear: no 25 km squares), rain kept where it reaches 1 mm
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((la, lo), cm, bounds_error=False, fill_value=0.0)
    LA_, LO_ = np.meshgrid(lat, lon, indexing="ij")
    cmi = f(np.stack([LA_.ravel(), LO_.ravel()], -1)).reshape(LA_.shape)
    m = cmi >= 1.0
    for nm_, (y0, y1, x0, x1) in {"south of Madinah": (23, 24.6, 39, 41.5), "Riyadh": (23.8, 25.5, 45.5, 48)}.items():
        b = cm[np.ix_((la >= y0) & (la <= y1), (lo >= x0) & (lo <= x1))]
        print(f"cmorph2 {nm_}: max {b.max():.1f} mm, cells >= 1 mm {int((b >= 1).sum())}/{b.size}", flush=True)
    was = int((tot >= 1).sum())
    out = np.where(m, tot, 0.0)
    kept = int((out >= 1).sum())
    print(f"cmorph2 {k}/{want} half hours: rain pixels {was} -> {kept}", flush=True)
    return out, {"used": True, "halfhours": k, "want": want, "removed": round(1 - kept / max(1, was), 3)}


def run(day, out_dir):
    import sa_geo
    g = grid(day)
    if g is None:
        return None
    a, lat, lon, t0, t1, n, chk = g
    regs = sa_geo.regions()
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    ri = sa_geo.region_of_points(regs, LA.ravel(), LO.ravel()).reshape(a.shape)
    ksa = ri >= 0
    v = np.where(ksa, a, 0.0)
    cover = float((v >= 1).sum() / max(1, ksa.sum()))
    # the areal verification (charter 3 Dec 2026 09:05): the share of each region with 1 mm or more and 5 mm or
    # more, never its wettest point alone
    regions = {}
    for k, rg in enumerate(regs):
        m = ri == k
        if m.any():
            x = np.nan_to_num(a[m])
            regions[rg["name"].removeprefix("منطقة ")] = {"wet1": round(float((x >= 1).mean()), 4),
                                                          "wet5": round(float((x >= 5).mean()), 4)}
    # a place reading = the mean of its 3 x 3 pixels (about 12 km): one hot pixel is not a station
    from scipy.ndimage import uniform_filter
    v = np.where(ksa, uniform_filter(np.nan_to_num(a), size=3, mode="nearest"), 0.0)
    top, order = [], np.argsort(v.ravel())[::-1]
    for k in order[:200000]:
        mm = float(v.ravel()[k])
        if mm < 1 or len(top) >= 5:
            break
        y, x = LA.ravel()[k], LO.ravel()[k]
        if any(111.2 * np.hypot(y - p["lat"], (x - p["lon"]) * np.cos(np.radians(y))) < 75 for p in top):
            continue
        reg = regs[ri.ravel()[k]]
        try:
            nm = sa_geo.locate(y, x).get("short") or sa_geo.nearest_place(y, x)[0]
        except Exception:  # noqa: BLE001
            nm = sa_geo.nearest_place(y, x)[0]
        if any(p["name"] == nm for p in top):
            continue
        top.append({"name": nm, "region": reg["name"].removeprefix("منطقة "), "mm": round(mm, 1), "lat": float(y),
                    "lon": float(x)})
    os.makedirs(os.path.join(out_dir, "fig"), exist_ok=True)
    img = "obsrain.png"
    draw(os.path.join(out_dir, "fig", img), a, lat, lon, regs, top, t0, t1, cover, chk.get("used"))
    return {"img": img, "window": [t0.isoformat(), t1.isoformat()], "frames": n, "top": top, "cover": cover,
            "mw": chk, "regions": regions}


def draw(path, a, lat, lon, regs, top, t0, t1, cover, mw=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    import figures as F
    F._geo_hook()
    import river as RV
    pc = ccrs.PlateCarree()
    fam = F._ar_font() if hasattr(F, "_ar_font") else None
    fig = plt.figure(figsize=(11, 9.6))
    ax = fig.add_axes([0.02, 0.1, 0.96, 0.8], projection=pc)
    ax.set_extent((34.3, 56.2, 15.6, 32.8), pc)
    ax.add_feature(cf.LAND, facecolor=RV.LAND, zorder=0)
    ax.add_feature(cf.OCEAN, facecolor=RV.SEA, zorder=0)
    ax.add_feature(cf.COASTLINE, linewidth=.6, edgecolor="#5d6670", zorder=3)
    ax.add_feature(cf.BORDERS, linewidth=.4, edgecolor="#8a8f96", zorder=3)
    for r in regs:
        ax.add_geometries([r["geom"]], pc, facecolor="none", edgecolor="#a7a08a", linewidth=.4, zorder=3)
    cm, nm = ListedColormap(COLS), BoundaryNorm(LV, len(COLS))
    im = ax.pcolormesh(lon, lat, np.where(a >= 1, a, np.nan), cmap=cm, norm=nm, transform=pc, zorder=2)
    F.draw_cities(ax, pc, fontsize=7.5, wide=True)
    from matplotlib import patheffects as pe
    halo = [pe.withStroke(linewidth=2.2, foreground="white")]
    for k, p in enumerate(top, 1):
        ax.plot(p["lon"], p["lat"], "o", ms=13, mfc="#1b2733", mec="white", mew=1.4, transform=pc, zorder=8)
        ax.text(p["lon"], p["lat"], str(k), ha="center", va="center", fontsize=8.5, color="white", fontweight="bold",
                transform=pc, zorder=9)
    # the table of the five wettest places, inside the map (bottom left, over the Arabian Sea side)
    if top:
        rows = [[str(k), F.en(p["name"]), F.en(p["region"]), f"{p['mm']:.1f}"] for k, p in enumerate(top, 1)]
        tb = ax.table(cellText=rows, colLabels=["#", "Place", "Region", "mm"], loc="lower right",
                      colWidths=[.04, .2, .15, .06], bbox=[0.56, 0.012, 0.43, 0.042 * (len(rows) + 1)], zorder=10)
        tb.auto_set_font_size(False)
        for (r_, c_), cell in tb.get_celld().items():
            cell.set_edgecolor("#c9cfd6"); cell.set_linewidth(.5)
            cell.set_facecolor("#1b2733" if r_ == 0 else (1, 1, 1, .92))
            t = cell.get_text()
            t.set_fontsize(8.5)
            t.set_color("white" if r_ == 0 else "#1b2733")
            if r_ == 0:
                t.set_fontweight("bold")
            if fam and c_ in (1, 2) and r_ > 0:
                t.set_fontfamily(fam)
    mo = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m0, m1 = t0 + timedelta(hours=3), t1 + timedelta(hours=3)
    hh = lambda h: "12 AM" if h == 0 else "12 PM" if h == 12 else f"{h % 12} {'AM' if h < 12 else 'PM'}"
    when = (f"{m0:%a} {mo[m0.month - 1]} {m0.day}, 12 AM to " +
            ("midnight" if m1.hour == 0 else hh(m1.hour)) + " Makkah time")
    # the name and the logo in the top corner (Fahad 29 Nov 2026); the soft diagonal watermark comes from figures
    lg = F._logo()
    if lg is not None:
        lax = fig.add_axes([0.925, 0.917, 0.05, 0.05 * 11 / 9.6])
        lax.imshow(lg, interpolation="lanczos"); lax.set_axis_off()
    fig.text(0.918, 0.945, F.MARK, ha="right", va="center", fontsize=11, color="#33414f", family=fam or None)
    fig.text(0.03, 0.955, "Observed rain over the Kingdom (mm)", fontsize=15, fontweight="bold", color="#1b2733")
    fig.text(0.03, 0.925, f"{when} · satellite (PDIR-Now 4 km" + (" + CMORPH2 microwave check" if mw else "") + ") · rain ≥1 mm on "
                          f"{100 * cover:.1f}% of the Kingdom", fontsize=9.5, color="#4a5562")
    cax = fig.add_axes([0.25, 0.06, 0.5, 0.016])
    cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=LV[:-1])
    cb.ax.tick_params(labelsize=8.5)
    fig.text(0.5, 0.02, "Satellite rain is an estimate: it can miss small mountain storms and misjudge light rain.",
             ha="center", fontsize=8, color="#6b7480")
    fig.savefig(path, dpi=150)
    plt.close(fig)


def patch(cd):
    """after midnight: redraw the picture of the day that ended with all its 3-hour files and update the report's
    caption in the published mjo.json (climate-data clone cd). Returns True when something changed."""
    import json
    import report6
    p = os.path.join(cd, "mjo.json")
    st = json.load(open(p))
    rep = st.get("report") or {}
    day = date.fromisoformat(rep.get("day") or "1970-01-01") - timedelta(days=1)
    old = st.get("obsday") or {}
    if old.get("frames") == 8 and old.get("window", [""])[0].startswith((day - timedelta(days=1)).isoformat()):
        print("already complete"); return False
    r = run(day, cd)
    if not r or (old and r["frames"] <= (old.get("frames") or 0)):
        print("nothing newer", r and r["frames"]); return False
    st["obsday"] = r
    from datetime import datetime as _dt
    for s_ in rep.get("sections") or []:
        bl = s_.get("blocks") or []
        for k, b in enumerate(bl):
            if b.get("img") == r["img"]:
                b["v"] = _dt.utcnow().strftime("%Y%m%d%H%M%S")
                if k + 1 < len(bl) and "note" in bl[k + 1]:
                    bl[k + 1]["note"] = report6.obs_text(day, r)
        for k, b in enumerate(bl):     # layout 7: our call by region against the now complete day (report7)
            if "table" in b and (b["table"].get("head") or ["", ""])[1:2] in (["حكمنا"], ["توقعنا"]):
                try:
                    import report7
                    rows, _o, (ok, no) = report7.yesterday_rows(st, day + timedelta(days=1))
                    if rows:
                        b["table"] = {"head": report7.YHEAD, "rows": rows}
                        fc = ((st.get("verif") or {}).get("fc") or {}).get(day.isoformat()) or {}
                        if k + 1 < len(bl) and (bl[k + 1].get("note") or "").startswith("توقعنا من"):
                            bl[k + 1]["note"] = report7.yesterday_note(fc, r, ok, no)
                except Exception as e:  # noqa: BLE001
                    print("yesterday table not refreshed:", repr(e), flush=True)
    json.dump(st, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    print("patched", r["window"], r["frames"]); return True


if __name__ == "__main__":
    if sys.argv[1] == "patch":
        sys.exit(0 if patch(sys.argv[2]) else 3)
    out, d = sys.argv[1], date.fromisoformat(sys.argv[2])
    r = run(d, out)
    import json
    print(json.dumps(r, ensure_ascii=False, indent=1))
