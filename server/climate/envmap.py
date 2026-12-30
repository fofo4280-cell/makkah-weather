"""The environment map: how much water the air column holds (colours) and the path of the air at 500 hPa (black lines), from
ECMWF alone (Fahad, 30 Dec 2026, on the map of the teaching video: «جميلة الخريطة واعتقد أننا نحتاجها»). The colours and the
plain paper look are the video's own.

envmap.py <out>    draws the newest complete IFS 00/12 UTC run: every 3 hours to 144 h, then every 6 hours to 360 h, on the
                   Makkah days from the run's first full day. Writes <out>/fig/env_KK_HH.webp and <out>/env.json for pubmaps.py
                   lay ({"env": ..., "env_cycle": run}). EC_CYCLE=YYYYMMDDHH: a given run.

It is the environment, never the rain: the page says how moist each region is against its own normal (pwreg.py) and
where the upper air comes from, no chance of rain. No fallback to another model: a frame that cannot be read is left out.
"""
import json
import math
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# the video's bands, mm (kg/m2)
COLS = ["#f1e7d6", "#e6e3d3", "#cfe3da", "#a9d8cd", "#79c5ba", "#48a9a4", "#23848c"]
LEVELS = [0, 12, 16, 20, 25, 30, 35, 90]
HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
DAYS = 16
F_RX = re.compile(r"^env_\d\d_\d\d\.webp$")
MOIST = 120          # % of the region's own normal: moister than usual
SMOOTH = 2.5         # grid cells (~0.6 degree) on the 500 hPa heights: the raw lines are ragged over the mountains
_S = {}


def flow(z, lat, lon, la0, la1, lo0, lo1):
    """the mean geostrophic wind of a box from the 500 hPa heights (m): (direction it comes from in degrees, speed m/s)"""
    j = np.nonzero((lat >= la0) & (lat <= la1))[0]
    i = np.nonzero((lon >= lo0) & (lon <= lo1))[0]
    dy = np.gradient(z, np.radians(lat) * 6.371e6, axis=0)
    dx = np.gradient(z, np.radians(lon) * 6.371e6, axis=1) / np.cos(np.radians(lat))[:, None]
    f = 2 * 7.292e-5 * np.sin(np.radians(lat))[:, None]
    u, v = -9.81 / f * dy, 9.81 / f * dx
    u, v = float(u[np.ix_(j, i)].mean()), float(v[np.ix_(j, i)].mean())
    return (math.degrees(math.atan2(-u, -v)) + 360) % 360, math.hypot(u, v)


# the two parts of the Kingdom the page reads the upper air over: (south, north, west, east)
PARTS = {"n": (25.5, 31.5, 36.5, 46.0), "c": (19.5, 25.5, 39.5, 49.0)}


def read(run, fh, la, lo):
    """the numbers of one frame: PW of each region in % of its normal, the upper wind of the two parts"""
    import pwreg
    f = _S["get"](run, fh)
    t = datetime.strptime(run, "%Y%m%d%H") + timedelta(hours=fh)
    doy = min(364, t.timetuple().tm_yday - 1)
    r = pwreg.row(f["pw"], la, lo, doy, "ecmwf")
    pct = {k: v["pct"] for k, v in r.items() if isinstance(v, dict) and v.get("pct") is not None}
    fl = {k: [int(round(q)) for q in flow(f["z"], f["lat"], f["lon"], *b)] for k, b in PARTS.items()}
    return f, pct, fl


def fields(run, fh):
    """PW on the globe; the 500 hPa heights smoothed and cut around the map"""
    import ecmwf
    from scipy.ndimage import gaussian_filter
    la, lo = np.linspace(90, -90, 721), np.arange(1440) * 0.25
    pw, z = ecmwf._at(run, fh, "tcwv", ""), ecmwf._at(run, fh, "gh", "500")
    if not (0 <= np.nanmin(pw) and 20 < np.nanmax(pw) < 110 and 4500 < np.nanmin(z) and np.nanmax(z) < 6200):
        raise ValueError(f"values out of range: PW {np.nanmin(pw)}..{np.nanmax(pw)}, z500 {np.nanmin(z)}..{np.nanmax(z)}")
    j, i = (la >= 5) & (la <= 45), (lo >= 20) & (lo <= 72)
    return {"pw": pw, "z": gaussian_filter(z[np.ix_(j, i)].astype(float), SMOOTH), "lat": la[j], "lon": lo[i]}


def draw(path, f, d, h, run, pct, fl):
    """one picture in the site's frame, the map itself as in the video"""
    import matplotlib.pyplot as plt
    import mapid as I
    with plt.rc_context({"font.family": I.FAM}):
        return _draw(path, f, d, h, run, pct, fl, plt, I)


def _draw(path, f, d, h, run, pct, fl, plt, I):
    from matplotlib import patheffects as pe
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from scipy.ndimage import gaussian_filter, zoom
    P, F = I.P, I.F
    W, E, S, N = I.EXTENT
    la, lo = np.linspace(90, -90, 721), np.arange(1440) * 0.25
    j, i = (la >= S - 1) & (la <= N + 1), (lo >= W - 1) & (lo <= E + 1)
    lat, lon, pw = la[j], lo[i], f["pw"][np.ix_(j, i)]
    cities = [c for c in I.STRIP if I._city(c)]
    vals = {c: I._at(pw, lat, lon, I._city(c)[1], I._city(c)[2]) for c in cities}
    top = max(cities, key=vals.get)
    wet = sum(v >= 25 for v in vals.values())
    side = lambda q: I.DIR16[int((fl[q][0] + 11.25) // 22.5) % 16]  # noqa: E731
    cards = [("Moistest city", F.en(top), f"{vals[top]:.0f} mm", P["teal"]),
             ("Moist cities", f"{wet} of {len(cities)}", "25 mm or more", P["teal"] if wet else P["muted"]),
             ("Air aloft, north", f"from {side('n')}", f"{fl['n'][1]} m/s · 500 hPa", P["ink"]),
             ("Air aloft, centre", f"from {side('c')}", f"{fl['c'][1]} m/s · 500 hPa", P["ink"])]
    fig, ax, H = I.frame(I.EXTENT, "ENVIRONMENT", I.when_txt(d, h) + f"   ·   {I.run_txt('ECMWF', run)}", cards)
    cm, nm = ListedColormap(COLS), BoundaryNorm(LEVELS, len(COLS))
    up = 6
    fine = zoom(pw.astype(float), up, order=1)
    fla, flo = np.linspace(lat[0], lat[-1], fine.shape[0]), np.linspace(lon[0], lon[-1], fine.shape[1])
    ax.contourf(flo, fla, gaussian_filter(fine, up * .5), LEVELS, cmap=cm, norm=nm, zorder=1)
    if _S.get("land") is not None:
        lf = zoom(_S["land"][np.ix_(j, i)].astype(float), up, order=1)
        ax.contour(flo, fla, gaussian_filter(lf, 2), levels=[.5], colors=["#77807f"], linewidths=[.8], zorder=2.3)
    I.draw_borders(ax, W, E, S, N)
    cs = ax.contour(f["lon"], f["lat"], f["z"], levels=np.arange(4800, 6060, 30), colors=["#0b2029"], linewidths=1.5, zorder=4)
    for t in ax.clabel(cs, levels=[v for v in cs.levels if v % 60 == 0], fmt=lambda v: f"{v:.0f}", fontsize=7.5, inline=True,
                       inline_spacing=3):
        t.set_path_effects([pe.withStroke(linewidth=2, foreground=P["paper"])])
    I.names(ax, I.NAMES, I.EXTENT, I.SIDE, fs=10.5)
    I.fix(ax, I.EXTENT)
    # the strip: the video's bands on the left, the cities on the right
    bx = fig.add_axes([.06, .95 / H, .36, .13 / H])
    bx.imshow(np.arange(len(COLS))[None, :], aspect="auto", cmap=cm, extent=[0, len(COLS), 0, 1])
    bx.set_xticks(range(1, len(COLS)))
    bx.set_xticklabels([str(v) for v in LEVELS[1:-1]], fontsize=7.5, color=P["muted"])
    bx.set_yticks([])
    bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    fig.text(.06, 1.38 / H, "WATER VAPOUR IN THE WHOLE COLUMN, mm", fontsize=8.5, fontweight="bold", color=P["ink"])
    I.note(fig, .06, .62, ["darker green: more moisture available",
                           "black lines: 500 hPa height every 30 m; the air aloft follows them"], fs=7)
    bc = [cm(nm(min(vals[c], 89))) for c in cities]
    I.bars(fig, [.52, .3 / H, .44, .78 / H], cities, [vals[c] for c in cities], bc, "THE CITIES",
           "water vapour in the column over the city (mm)", top=max(45, max(vals.values()) * 1.2))
    b = ax.get_position()
    fig.savefig(path, facecolor=P["paper"], pil_kwargs={"quality": 78, "method": 4})
    plt.close(fig)
    return [round(float(q), 5) for q in (b.x0, b.x1, b.y0, b.y1)] + list(I.EXTENT)


def jobs(run, days=DAYS):
    """(day index, Makkah day, Makkah hour, step) of every frame, whole days from the run's first one"""
    import ecmwf
    t0 = datetime.strptime(run, "%Y%m%d%H")
    d0 = (t0 + timedelta(days=1)).date() if t0.hour >= 12 else t0.date()
    st, out = set(ecmwf.steps(run)), []
    for k in range(days):
        d = d0 + timedelta(days=k)
        for h in HOURS:
            fh = int((datetime(d.year, d.month, d.day) + timedelta(hours=h - 3) - t0).total_seconds() // 3600)
            if fh in st:
                out.append((k, d, h, fh))
    return out


def frame(job):
    k, d, h, fh = job
    try:
        la, lo = np.linspace(90, -90, 721), np.arange(1440) * 0.25
        f, pct, fl = read(_S["run"], fh, la, lo)
        geo = draw(os.path.join(_S["fig"], f"env_{k:02d}_{h:02d}.webp"), f, d, h, _S["run"], pct, fl)
        return k, {"h": h, "p": pct, "f": fl}, geo
    except Exception as e:  # noqa: BLE001
        print("environment frame failed", d, h, repr(e)[:200], flush=True)
        return k, None, None


def main():
    import time
    from multiprocessing import get_context
    import ecmwf
    import pwreg
    out = sys.argv[1]
    run = os.environ.get("EC_CYCLE") or ecmwf.latest_full(datetime.now(timezone.utc))
    if not run:
        sys.exit("no complete ECMWF run")
    fig = os.path.join(out, "fig")
    os.makedirs(fig, exist_ok=True)
    for f in os.listdir(fig):
        if F_RX.match(f):
            os.remove(os.path.join(fig, f))
    pwreg.masks()
    _S.update(run=run, fig=fig, get=fields)
    try:
        _S["land"] = ecmwf._field(run, 0, "lsm", "")
    except Exception as e:  # noqa: BLE001
        sys.exit("environment: no land mask, " + repr(e)[:150])
    J, ts = jobs(run), time.time()
    J = J[:int(os.environ.get("ENV_MAX", len(J)))]
    rows, geo = {}, None
    with get_context("fork").Pool(int(os.environ.get("ENV_PROCS", "4"))) as pool:
        for k, r, g in pool.imap_unordered(frame, J):
            if r:
                rows.setdefault(k, []).append(r)
                geo = g
    n = sum(map(len, rows.values()))
    print("environment", run, n, "of", len(J), "frames in", int(time.time() - ts), "s", flush=True)
    if n < len(J) * .95:
        sys.exit("too many frames missing: not published")
    days = sorted({(k, d.isoformat()) for k, d, _h, _f in J})
    env = {"model": "ecmwf", "days": [d for _k, d in days], "geo": geo,
           "names": {k: n_ for k, n_, *_ in pwreg.ROWS},
           "rows": [{"d": d, "hours": sorted(rows.get(k, []), key=lambda x: x["h"])} for k, d in days]}
    with open(os.path.join(out, "env.json"), "w") as f:
        json.dump({"env": env, "env_cycle": run}, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
