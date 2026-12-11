"""Two 500 hPa maps of Dr. Khalid's big picture for the «استجابة الغلاف الجوي» tab (Fahad, 11 Dec 2026: «ابنيها
جميعا وضع كل وحدة في تبويبها»), both on his light paper:

  - planetary Rossby waves, zonal wavenumbers 1-3 of the 500 hPa height (waves.band with WEIGHTS_PLANET), the
    northern hemisphere from the Atlantic to the Pacific (40W-150E, 5-75N), H/L of the long waves:
    fig/wvl_KK.png;
  - vertical motion at 500 hPa (GFS omega, mean of the two runs' hours of the day, 1 deg, lightly smoothed): blue
    ascent, red sinking, over the region of the wave map: fig/om_KK.png, and which Kingdom regions lie under ascent.
Ascent at 500 alone is not rain: moisture below decides (the report's doctrine).

planet(z500 by day) -> list of rows; ascent(w500 by day) -> dict for mjo.json["om"].
"""
import os

import numpy as np

PLANET_EXT = (-40, 150, 5, 80)
OM_EXT = (10, 82, 8, 52)
OM_FIELD = ("w500", r":VVEL:500 mb:")
OM_ON = 0.08          # Pa/s: a grid point counts as rising / sinking from this mean omega ...
OM_SHARE = 0.25       # ... and a region is named when a quarter of it does
OM_MAX = 0.6
REGIONS = [("الشمال", 27.0, 32.2, 35.0, 44.5), ("الغرب", 20.0, 26.5, 37.5, 42.0), ("الوسط", 22.5, 27.5, 42.0, 48.0),
           ("الشرق", 22.0, 28.5, 48.0, 55.5), ("الجنوب الغربي", 16.5, 20.5, 41.0, 45.5)]


def _roll(a, lon):
    """global 0..359 -> -180..179 (so the Atlantic is west of Africa)"""
    k = int(np.argmin(np.abs(lon - 180)))
    return np.roll(a, -k, axis=1), np.where(np.roll(lon, -k) >= 180, np.roll(lon, -k) - 360, np.roll(lon, -k))


def planet(days, zs, lat, lon, fig_dir, log=print):
    import figures
    import waves
    rows = []
    for k, (dt, z) in enumerate(zip(days, zs)):
        if z is None:
            continue
        zp = waves.band(z, waves.WEIGHTS_PLANET)
        zr, lr = _roll(zp, lon)
        marks = waves.extremes(zr, lat, lr, (PLANET_EXT[2], PLANET_EXT[3], PLANET_EXT[0], PLANET_EXT[1]),
                               size=25, minimum=25)
        try:
            figures.draw_waves(os.path.join(fig_dir, f"wvl_{k:02d}.png"), zr, None, None, lat, lr, None, marks,
                               ext=PLANET_EXT, vmax=200, width_px=1600)
        except Exception as e:  # noqa: BLE001
            log("planetary wave figure failed", k, repr(e))
            continue
        # the long wave over the Kingdom's longitudes (35-55E, 20-35N): trough or ridge
        jb, ib = (lat >= 20) & (lat <= 35), (lr >= 35) & (lr <= 55)
        m = float(np.mean(zr[np.ix_(jb, ib)]))
        rows.append({"d": dt.strftime("%Y-%m-%d"), "k": k, "v": int(round(m))})
    return rows


def _smooth(a):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(a, 1.0, mode="wrap")


def draw_om(path, w, lat, lon, when=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from scipy.ndimage import zoom
    import lowwarm as lw
    W, E, S, N = OM_EXT
    pc = ccrs.PlateCarree()
    dpi, width_px = 200, 1400
    fw = width_px / dpi
    fig = plt.figure(figsize=(fw, fw * (N - S) / (E - W) + 0.8), dpi=dpi, facecolor=lw.PAPER)
    h = fw * (N - S) / (E - W)
    ax = fig.add_axes([0, 0.8 / (h + 0.8), 1, h / (h + 0.8)], projection=pc)
    ax.set_extent([W, E, S, N], crs=pc)
    ax.set_facecolor(lw.PAPER)
    j = (lat >= S - 3) & (lat <= N + 3)
    i = (lon >= W - 3) & (lon <= E + 3)
    la, lo = lat[j], lon[i]
    z = w[np.ix_(j, i)]
    o = np.argsort(la)
    la, z = la[o], z[o]
    fz = zoom(z, 4, order=1)
    flo = np.linspace(lo[0], lo[-1], fz.shape[1])
    fla = np.linspace(la[0], la[-1], fz.shape[0])
    lev = [-OM_MAX, -0.4, -0.25, -0.15, -OM_ON, OM_ON, 0.15, 0.25, 0.4, OM_MAX]
    cols = ["#1f63b0", "#4a8fd0", "#8fbfe6", "#d7e8f4", lw.PAPER, "#f6d5c8", "#eaa08b", "#d6604d", "#a8261f"]
    cm = ListedColormap(cols)
    cm.set_under("#0b3d7a"); cm.set_over("#6e0f12")
    ax.contourf(flo, fla, fz, levels=lev, cmap=cm, norm=BoundaryNorm(lev, cm.N), extend="both", transform=pc,
                zorder=1, alpha=.92)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), edgecolor="#555", linewidth=.35, alpha=.6, zorder=3)
    ax.coastlines("50m", lw=.55, color="#111", zorder=4)
    fp, fb = lw._fonts()
    for x in range(20, 81, 10):
        ax.plot([x, x], [S, N], color=lw.GRID, lw=.35, alpha=.7, transform=pc, zorder=3)
        ax.text(x, S + .4, f"{x}°E", transform=pc, ha="center", va="bottom", fontproperties=fb, fontsize=7.5,
                color=lw.MUTED, zorder=6)
    for y in range(10, 51, 10):
        ax.plot([W, E], [y, y], color=lw.GRID, lw=.35, alpha=.7, transform=pc, zorder=3)
        ax.text(W + .4, y, f"{y}°N", transform=pc, ha="left", va="center", fontproperties=fb, fontsize=7.5,
                color=lw.MUTED, zorder=6)
    ax.spines["geo"].set_visible(False)
    # colour bar under the map
    cax = fig.add_axes([0.15, 0.22 / (h + 0.8), 0.7, 0.11 / (h + 0.8)])
    import matplotlib.colorbar as cb
    bar = cb.ColorbarBase(cax, cmap=cm, norm=BoundaryNorm(lev, cm.N), boundaries=lev,
                          extend="both", orientation="horizontal", ticks=lev)
    bar.ax.tick_params(labelsize=6.5, colors=lw.INK, length=0)
    bar.outline.set_visible(False)
    for t in bar.ax.get_xticklabels():
        t.set_fontproperties(fb); t.set_fontsize(6.5)
    fig.text(0.5, 0.52 / (h + 0.8), "Vertical motion 500 hPa (Pa/s)  •  blue rising  •  red sinking"
             + (f"  •  GFS {when}" if when else ""), ha="center", va="bottom", fontproperties=fb, fontsize=7.5,
             color=lw.INK)
    lw._save(fig, path)
    plt.close(fig)


def regions(w, lat, lon):
    up, dn = [], []
    for name, s, n, a, b in REGIONS:
        jb, ib = (lat >= s) & (lat <= n), (lon >= a) & (lon <= b)
        sub = w[np.ix_(jb, ib)]
        if np.mean(sub <= -OM_ON) >= OM_SHARE:
            up.append(name)
        elif np.mean(sub >= OM_ON) >= OM_SHARE:
            dn.append(name)
    return up, dn


def ascent(days, ws, lat, lon, fig_dir, cycle=None, log=print):
    rows = []
    for k, (dt, w) in enumerate(zip(days, ws)):
        if w is None:
            continue
        w = _smooth(w)
        try:
            draw_om(os.path.join(fig_dir, f"om_{k:02d}.png"), w, lat, lon, when=dt.strftime("%d %b %Y"))
        except Exception as e:  # noqa: BLE001
            log("ascent 500 figure failed", k, repr(e))
            continue
        up, dn = regions(w, lat, lon)
        rows.append({"d": dt.strftime("%Y-%m-%d"), "k": k, "up": up, "dn": dn})
    return {"rows": rows, "cycle": cycle} if rows else None
