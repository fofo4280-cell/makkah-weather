"""Smooth static maps for the warm/cold event index (equirectangular, coastlines, white streamlines)."""
import os
import numpy as np


# ---- where the map sits inside each picture (Fahad, 20 Nov 2026: «واي خريطة اضغط على اي جزء منها يظهر لي خطوط الطول
# والعرض»): every saved figure records its map panels (figure fractions, left/right/bottom/top) and their lon/lat
# extent, one entry per kind of picture (the file name without its day/hour numbers); daily.py writes GEO to mjo.json
GEO = {}


# the site's mark on every picture (Fahad, 28 Nov 2026: «أضف لجميع الخرائط علامة تحفظ الحقوق لموقعي، لأني وجدت خرائطي
# منتشرة في بعض القروبات»): the credit in a corner and a faint name across the middle, so a crop keeps one of them
MARK = "Fahad AlEissa"
# softer (Fahad, 29 Nov 2026: «اجعل اسمي مكتوب بشكل انعم وحط شعاري بجانب اسمي»): the name in IBM Plex Sans (regular,
# no hard outline, a faint shadow) with the round «fh» badge beside it
_LOGO = []


def _logo():
    if not _LOGO:
        try:
            import matplotlib.image as mi
            _LOGO.append(mi.imread(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "logo.png")))
        except Exception:  # noqa: BLE001
            _LOGO.append(None)
    return _LOGO[0]


CORNER_MARK = False    # name + logo in the picture corner (off: they go in the video strip)


def _mark(fig):
    if getattr(fig, "_marked", False) or os.environ.get("NO_MARK"):
        return
    fig._marked = True
    try:
        import matplotlib.patheffects as pe_
        fam = _ar_font()
        w_in, h_in = fig.get_size_inches()
        fs = max(6.0, w_in * 72 * 0.0105)
        side = fs * 1.75 / 72                          # the badge, in inches
        pad = 0.006 * w_in
        # the name and logo sit in the dark strip above the map in the videos (Fahad 29 Nov 2026: «ما ابغى شيء على
        # الخريطة تحت»): only the soft diagonal watermark stays on the picture
        logo = _logo() if CORNER_MARK else None
        x_txt = 1 - (pad + side + 0.55 * fs / 72) / w_in if logo is not None else 1 - pad / w_in
        # a soft dark pill behind the name, so it reads the same on light and dark maps
        if CORNER_MARK:
            fig.text(x_txt, (pad + side / 2) / h_in, MARK, ha="right", va="center", fontsize=fs, color="#ffffff",
                     alpha=.95, family=fam, fontweight="normal", zorder=1000,
                     bbox=dict(boxstyle="round,pad=0.32,rounding_size=0.8", fc=(0.06, 0.08, 0.11, 0.62), ec="none"))
        if logo is not None:
            ax = fig.add_axes([1 - (pad + side) / w_in, pad / h_in, side / w_in, side / h_in], zorder=1000)
            ax.imshow(logo, interpolation="lanczos")
            ax.set_axis_off()
            ax.patch.set_alpha(0)
            ax.set_label("_mark")
        fig.text(0.5, 0.5, MARK, ha="center", va="center", fontsize=fs * 3.0, color="#ffffff", alpha=.06,
                 family=fam, fontweight="normal", rotation=18, zorder=1000)
    except Exception:  # noqa: BLE001
        pass


def _geo_hook():
    import re
    import matplotlib.figure as mf
    if getattr(mf.Figure.savefig, "_geo", False):
        return
    orig = mf.Figure.savefig

    def savefig(self, fname, *a, **k):
        _mark(self)
        r = orig(self, fname, *a, **k)
        try:
            if isinstance(fname, str):
                W_, H_ = self.get_size_inches()
                ox, oy, sw, sh = 0.0, 0.0, W_, H_      # the saved area in inches (all of it, or the tight box)
                if k.get("bbox_inches") == "tight":
                    pad = k.get("pad_inches", 0.1)
                    tb = self.get_tightbbox(self.canvas.get_renderer())
                    ox, oy, sw, sh = tb.x0 - pad, tb.y0 - pad, tb.width + 2 * pad, tb.height + 2 * pad
                fx = lambda v: (v * W_ - ox) / sw
                fy = lambda v: (v * H_ - oy) / sh
                key = re.sub(r"(_\d+)+(?=\.png$)", "", os.path.basename(fname))
                pans = []
                for ax in self.axes:
                    pr = getattr(ax, "projection", None)
                    if pr is None or not hasattr(ax, "get_extent"):
                        continue
                    if pr.__class__.__name__ != "PlateCarree":
                        continue
                    x0, x1, y0, y1 = ax.get_extent()
                    import cartopy.crs as _cc
                    lon0 = float(_cc.PlateCarree().transform_point(0.0, 0.0, pr)[0])   # the map's central longitude
                    b = ax.get_position()
                    pans.append([round(float(v), 5) for v in (fx(b.x0), fx(b.x1), fy(b.y0), fy(b.y1))]
                                + [round(float(v), 4) for v in (x0 + lon0, x1 + lon0, y0, y1)])
                if pans:
                    GEO[key] = pans
        except Exception:  # noqa: BLE001
            pass
        return r
    savefig._geo = True
    mf.Figure.savefig = savefig


_geo_hook()

# (position 0..1 along the value range, colour)
SCALES = {
    "wc": {"vmin": -12, "vmax": 12, "cols": [(0, "#0c1238"), (.13, "#1a3f99"), (.27, "#3f7fc2"), (.4, "#9cc1df"), (.5, "#eef0f1"),
                                             (.6, "#e8c1b4"), (.73, "#cf765e"), (.87, "#a3202a"), (1, "#3a0612")],
           "label": "Warm / cold event index", "unit": "10⁶ m²/s", "ticks": [-12, -8, -4, 0, 4, 8, 12]},
    "wcd": {"vmin": -6, "vmax": 6, "cols": [(0, "#203f74"), (.2, "#5f8fca"), (.4, "#c9daec"), (.5, "#f6f2ea"), (.62, "#f7dca6"),
                                            (.76, "#ef9a48"), (.9, "#c2441d"), (1, "#5a0c10")],
            "label": "24-hour change of the index", "unit": "10⁶ m²/s", "ticks": [-6, -4, -2, 0, 2, 4, 6]},
    "pw": {"vmin": 0, "vmax": 300, "cols": [(0, "#8c5a2b"), (.17, "#d9b98a"), (.333, "#f4efe6"), (.42, "#bfe6b6"), (.5, "#5cc28a"),
                                            (.6, "#2a9fb5"), (.72, "#2a63d0"), (.85, "#5b2fa8"), (1, "#2b0f55")],
           "label": "Precipitable water, % of normal", "unit": "%", "ticks": [0, 50, 100, 150, 200, 250, 300]},
}


# main cities of the Kingdom, drawn on the regional maps so the lines can be placed at a glance
# main cities of the Kingdom, drawn on the regional maps so the lines can be placed at a glance:
# (name, lat, lon, where the label goes: n/s/e/w, shown on the wide wave map too)
SAUDI_CITIES = [("مكة", 21.42, 39.83, "n", True), ("جدة", 21.54, 39.17, "w", True), ("المدينة", 24.47, 39.61, "n", True),
                ("الرياض", 24.71, 46.68, "n", True), ("الدمام", 26.43, 50.10, "n", True), ("أبها", 18.22, 42.50, "e", True),
                ("جازان", 16.89, 42.55, "w", True), ("تبوك", 28.38, 36.57, "n", True), ("حائل", 27.52, 41.69, "e", True),
                ("سكاكا", 29.97, 40.21, "n", True), ("الطائف", 21.27, 40.42, "s", False), ("نجران", 17.49, 44.13, "e", False),
                ("الباحة", 20.01, 41.47, "s", False), ("بريدة", 26.33, 43.97, "s", False), ("ينبع", 24.09, 38.06, "w", False),
                ("عرعر", 30.98, 41.04, "n", False), ("وادي الدواسر", 20.47, 44.78, "e", False), ("الأحساء", 25.38, 49.59, "s", False)]


def draw_cities(ax, transform, fontsize=6.0, wide=False):
    from matplotlib import patheffects as pe
    halo = [pe.withStroke(linewidth=1.2, foreground=(1, 1, 1, 0.6))]   # soft (Fahad, 18 Nov 2026)
    gap = 0.45 if wide else 0.3
    for name, la, lo, where, on_wide in SAUDI_CITIES:
        if wide and not on_wide:
            continue
        ax.plot(lo, la, marker="o", markersize=2.4, color="#1b1b1b", markeredgecolor="white", markeredgewidth=0.5,
                transform=transform, zorder=7)
        dx, dy, ha, va = {"n": (0, gap, "center", "bottom"), "s": (0, -gap, "center", "top"),
                          "e": (gap, 0, "left", "center"), "w": (-gap, 0, "right", "center")}[where]
        ax.text(lo + dx, la + dy, en(name), transform=transform, ha=ha, va=va, fontsize=fontsize,
                color="#1b1b1b", path_effects=halo, zorder=7)


def _cmap(cols):
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("c", cols, N=512)


def legend(kind):
    sc = SCALES[kind]
    return {"label": sc["label"], "unit": sc["unit"], "vmin": sc["vmin"], "vmax": sc["vmax"], "ticks": sc["ticks"],
            "stops": [{"p": p, "c": c} for p, c in sc["cols"]]}


def _ar(text):
    """Arabic for matplotlib: new versions shape and order Arabic themselves; older ones need help."""
    try:
        import matplotlib
        if tuple(int(x) for x in matplotlib.__version__.split(".")[:2]) >= (3, 10):
            return text
    except Exception:
        pass
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")


def lon_label(x):
    x = ((x + 180) % 360) - 180
    if x == 0 or abs(x) == 180:
        return f"{int(abs(x))}°"
    return f"{int(abs(x))}°{'E' if x > 0 else 'W'}"


def lat_label(y):
    if y == 0:
        return "EQ"
    return f"{int(abs(y))}°{'N' if y > 0 else 'S'}"


def ar_lon(x):
    """«٦٠° ش»، «١٢٠° غ»، «١٨٠°» for the map axes"""
    x = ((x + 180) % 360) - 180
    v = f"{int(abs(x))}°".translate(AR)
    return v if x == 0 or abs(x) == 180 else _rtl(f"{v} {'ش' if x > 0 else 'غ'}")


def ar_lat(y):
    """«٣٠° ش»، «الاستواء»، «١٥° ج»"""
    if y == 0:
        return "الاستواء"
    return _rtl(f"{int(abs(y))}°".translate(AR) + f" {'ش' if y > 0 else 'ج'}")


def draw(path, field, lat, lon, kind, extent, stream=None, width_px=1600):
    """field on lat (descending) x lon (0..359 or a sub-range); extent = (west, east, south, north) in degrees."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sc = SCALES[kind]
    cmap, vmin, vmax = _cmap(sc["cols"]), sc["vmin"], sc["vmax"]
    w, e, s, n = extent
    aspect = (e - w) / (n - s)
    fig_w = width_px / 200
    fig = plt.figure(figsize=(fig_w, fig_w / aspect + 0.45), dpi=200)
    fig.patch.set_facecolor("#f7f5f0")
    try:
        import cartopy.crs as ccrs
        import cartopy.feature as cfeature
        proj = ccrs.PlateCarree(central_longitude=(w + e) / 2)
        lm = 75 / width_px
        ax = fig.add_axes([lm, 0.09, 0.99 - lm, 0.89], projection=proj)
        ax.set_extent([w, e, s, n], crs=ccrs.PlateCarree())
        tr = {"transform": ccrs.PlateCarree()}
        have_cartopy = True
    except Exception:
        lm = 75 / width_px
        ax = fig.add_axes([lm, 0.09, 0.99 - lm, 0.89])
        ax.set_xlim(w, e); ax.set_ylim(s, n)
        tr = {}
        have_cartopy = False
    # wrap so the image is continuous across the 0/360 seam
    if lon[-1] - lon[0] > 350:
        lon_p = np.append(lon, lon[0] + 360)
        f = np.hstack([field, field[:, :1]])
    else:
        lon_p, f = lon, field
    # draw from a finely interpolated copy so the colours blend smoothly at any size
    from scipy.ndimage import zoom
    up = max(1, int(np.ceil(width_px * 1.2 / f.shape[1])))
    fine = zoom(np.nan_to_num(f), up, order=3)
    extra = {"regrid_shape": (fine.shape[0], fine.shape[1])} if tr else {}
    ax.imshow(fine, extent=[lon_p[0], lon_p[-1], lat[-1], lat[0]], origin="upper", cmap=cmap, vmin=vmin, vmax=vmax,
              interpolation="bilinear", **tr, **extra)
    if stream is not None:
        u, v = stream
        if lon[-1] - lon[0] > 350:
            u, v = np.hstack([u, u[:, :1]]), np.hstack([v, v[:, :1]])
        la = lat[::-1]
        uu, vv = u[::-1], v[::-1]
        spd = np.hypot(uu, vv)
        lw = 0.3 + 1.2 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6)
        ax.streamplot(lon_p, la, uu, vv, color=(1, 1, 1, 0.85), linewidth=np.clip(lw, 0.3, 1.5),
                      density=(2.6, 0.85) if e - w > 200 else (1.4, 1.4), arrowsize=0.5, minlength=0.15, **tr)
    if have_cartopy:
        res = "110m" if kind != "pw" else "50m"
        try:  # load now, so a failed download does not break the drawing later
            import cartopy.io.shapereader as shp
            shp.natural_earth(resolution=res, category="physical", name="coastline")
            ax.coastlines(resolution=res, linewidth=0.55, color="#1b1b1b")
            if kind == "pw":
                shp.natural_earth(resolution=res, category="cultural", name="admin_0_boundary_lines_land")
                ax.add_feature(cfeature.BORDERS.with_scale(res), linewidth=0.4, edgecolor="#333333")
        except Exception as ex:
            print("coastlines unavailable:", str(ex)[:80])
        ax.spines["geo"].set_edgecolor("#999999")
    step_x = 60 if e - w > 200 else 10
    step_y = 15 if n - s > 60 else 10
    xt = np.arange(np.ceil(w / step_x) * step_x, e + 0.1, step_x)
    yt = np.arange(np.ceil(s / step_y) * step_y, n + 0.1, step_y)
    ax.set_xticks(xt, **({"crs": ccrs.PlateCarree()} if have_cartopy else {}))
    ax.set_yticks(yt, **({"crs": ccrs.PlateCarree()} if have_cartopy else {}))
    # Arabic labels (the site shows no Latin text but the credit line; these maps still had 60°E, 30°N, EQ)
    try:
        fam_ = _ar_font()
    except Exception:
        fam_ = None
    kw_ = {"fontfamily": fam_} if fam_ else {}
    ax.set_xticklabels([lon_label(x) for x in xt], fontsize=7, color="#555555", **kw_)
    ax.set_yticklabels([lat_label(y) for y in yt], fontsize=7, color="#555555", **kw_)
    ax.tick_params(length=2.5, color="#999999")
    for y in yt:
        ax.plot([w, e], [y, y], color="#000000", alpha=0.08 if y else 0.25, linewidth=0.5, **tr)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    # keep the files small
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:
        pass


SCALES["wave"] = {"vmin": -60, "vmax": 60, "cols": [(0, "#0f3f7a"), (.18, "#2f78c4"), (.36, "#9ec6e8"), (.5, "#f4f2ec"),
                                                   (.64, "#f2b9ab"), (.82, "#d9533b"), (1, "#7a0f12")],
                  "label": "Mid-level waves (500 hPa)", "unit": "gpm", "ticks": [-60, -40, -20, 0, 20, 40, 60]}


def draw_waves(path, zp, fx, fy, lat, lon, extent, marks, width_px=1500):
    """Wave height (filled + contours), H/L marks and wave-activity arrows over a regional map."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from scipy.ndimage import zoom
    sc = SCALES["wave"]
    w, e, s, n = extent
    j = (lat >= s - 2) & (lat <= n + 2)
    i = (lon >= w - 2) & (lon <= e + 2)
    la, lo = lat[j], lon[i]
    z = zp[np.ix_(j, i)]
    u, v = fx[np.ix_(j, i)], fy[np.ix_(j, i)]
    aspect = (e - w) / (n - s)
    fig_w = width_px / 200
    fig = plt.figure(figsize=(fig_w, fig_w / aspect + 0.4), dpi=200)
    fig.patch.set_facecolor("#f7f5f0")
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    pc = ccrs.PlateCarree()
    lm = 75 / width_px
    ax = fig.add_axes([lm, 0.08, 0.99 - lm, 0.9], projection=ccrs.PlateCarree(central_longitude=(w + e) / 2))
    ax.set_extent([w, e, s, n], crs=pc)
    up = 6
    fine = zoom(z, up, order=3)
    ax.imshow(fine, extent=[lo[0], lo[-1], la[-1], la[0]], origin="upper", cmap=_cmap(sc["cols"]), vmin=sc["vmin"],
              vmax=sc["vmax"], interpolation="bilinear", transform=pc, regrid_shape=fine.shape)
    try:
        import cartopy.io.shapereader as shp
        shp.natural_earth(resolution="50m", category="physical", name="coastline")
        ax.coastlines(resolution="50m", linewidth=0.5, color="#2a2a2a")
        shp.natural_earth(resolution="50m", category="cultural", name="admin_0_boundary_lines_land")
        ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.35, edgecolor="#555555")
    except Exception as ex:
        print("coastlines unavailable:", str(ex)[:80])
    levels = [x for x in range(-90, 91, 10) if x != 0]
    cs = ax.contour(lo, la, z, levels=levels, colors=["#1d4f8f" if x < 0 else "#9c2219" for x in levels],
                    linewidths=0.7, alpha=0.8, transform=pc)
    ax.clabel(cs, fmt=lambda x: f"{int(x)}", fontsize=6)
    ax.contour(lo, la, z, levels=[0], colors="#ffffff", linewidths=1.1, linestyles="dashdot", transform=pc)
    # wave-activity arrows, every 4 degrees where the flux matters
    st = 4
    mag = np.hypot(u, v)
    thr = max(float(np.nanpercentile(mag, 70)), 1e-6)
    sub = (slice(None, None, st), slice(None, None, st))
    U, V, M = u[sub], v[sub], mag[sub]
    LO, LA = np.meshgrid(lo[::st], la[::st])
    keep = M >= thr
    if keep.any():
        ref = float(np.nanpercentile(M[keep], 90))
        ax.quiver(LO[keep], LA[keep], U[keep] / ref, V[keep] / ref, transform=pc, color="#263238", alpha=0.75,
                  scale=28, width=0.0022, headwidth=4, headlength=4.5, zorder=4)
    halo = [pe.withStroke(linewidth=2.6, foreground="white")]
    for kind, y, x, val in marks:
        col = "#c62f22" if kind == "H" else "#1f6fc0"
        ax.text(x, y + 0.3, kind, transform=pc, ha="center", va="bottom", fontsize=15, fontweight="bold", color=col,
                path_effects=[pe.withStroke(linewidth=3, foreground="white")], zorder=6)
        ax.text(x, y - 0.2, f"{val:+.0f}", transform=pc, ha="center", va="top", fontsize=7.5, fontweight="bold",
                color=col, path_effects=halo, zorder=6)
    ax.spines["geo"].set_edgecolor("#999999")
    xt = np.arange(np.ceil(w / 10) * 10, e + 0.1, 10)
    yt = np.arange(np.ceil(s / 10) * 10, n + 0.1, 10)
    ax.set_xticks(xt, crs=pc); ax.set_yticks(yt, crs=pc)
    # Arabic labels (the site shows no Latin text but the credit line; these maps still had 60°E, 30°N, EQ)
    try:
        fam_ = _ar_font()
    except Exception:
        fam_ = None
    kw_ = {"fontfamily": fam_} if fam_ else {}
    ax.set_xticklabels([lon_label(x) for x in xt], fontsize=7, color="#555555", **kw_)
    ax.set_yticklabels([lat_label(y) for y in yt], fontsize=7, color="#555555", **kw_)
    ax.tick_params(length=2.5, color="#999999")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=220, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:
        pass


SCALES["conv"] = {"vmin": 0, "vmax": 6, "cols": [(0, "#f6f3ec"), (.15, "#f6f3ec"), (.3, "#f9d77e"), (.5, "#f39a2b"), (.7, "#e04e1f"),
                                                (.85, "#b4162a"), (1, "#5c0a2a")],
                  "label": "Wind convergence at 925 hPa", "unit": "×1e-5 /s", "ticks": [0, 1, 2, 3, 4, 5, 6]}


def draw_conv(path, conv, the, u, v, ground, lat, lon, extent, width_px=1300):
    """Where air meets at 925 hPa: convergence shaded, equivalent potential temperature contours, wind streamlines.
    Where the ground is higher than 925 hPa (the Hijaz highlands) the level is underground and is greyed out."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from scipy.ndimage import zoom
    sc = SCALES["conv"]
    w, e, s, n = extent
    pc = ccrs.PlateCarree()
    fig_w = width_px / 200
    fig = plt.figure(figsize=(fig_w, fig_w * (n - s) / (e - w) + 0.4), dpi=200)
    fig.patch.set_facecolor("#f7f5f0")
    lm = 75 / width_px
    ax = fig.add_axes([lm, 0.08, 0.99 - lm, 0.9], projection=ccrs.PlateCarree(central_longitude=(w + e) / 2))
    ax.set_extent([w, e, s, n], crs=pc)
    c = np.where(ground, np.nan, np.clip(conv, 0, None))
    fine = zoom(np.nan_to_num(c, nan=0), 4, order=1)
    ax.imshow(fine, extent=[lon[0], lon[-1], lat[-1], lat[0]], origin="upper", cmap=_cmap(sc["cols"]), vmin=sc["vmin"],
              vmax=sc["vmax"], interpolation="bilinear", transform=pc, regrid_shape=fine.shape)
    g = np.where(ground, 1.0, np.nan)
    ax.contourf(lon, lat, g, levels=[0.5, 1.5], colors=["#bdbab3"], alpha=0.85, transform=pc, zorder=3)
    try:
        import cartopy.io.shapereader as shp
        shp.natural_earth(resolution="50m", category="physical", name="coastline")
        ax.coastlines(resolution="50m", linewidth=0.6, color="#1b1b1b", zorder=5)
        shp.natural_earth(resolution="50m", category="cultural", name="admin_0_boundary_lines_land")
        ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.35, edgecolor="#555555", zorder=5)
    except Exception as ex:
        print("coastlines unavailable:", str(ex)[:80])
    cs = ax.contour(lon, lat, the, levels=np.arange(300, 372, 4), cmap="viridis", linewidths=0.8, alpha=0.9,
                    transform=pc, zorder=4)
    ax.clabel(cs, fmt=lambda x: f"{int(x)}", fontsize=5.5)
    la, uu, vv = lat[::-1], u[::-1], v[::-1]
    ax.streamplot(lon, la, uu, vv, color="#2b3440", linewidth=0.6, density=(1.6, 1.4), arrowsize=0.6, transform=pc,
                  zorder=6)
    ax.spines["geo"].set_edgecolor("#999999")
    xt = np.arange(np.ceil(w / 5) * 5, e + 0.1, 5)
    yt = np.arange(np.ceil(s / 5) * 5, n + 0.1, 5)
    ax.set_xticks(xt, crs=pc); ax.set_yticks(yt, crs=pc)
    # Arabic labels (the site shows no Latin text but the credit line; these maps still had 60°E, 30°N, EQ)
    try:
        fam_ = _ar_font()
    except Exception:
        fam_ = None
    kw_ = {"fontfamily": fam_} if fam_ else {}
    ax.set_xticklabels([lon_label(x) for x in xt], fontsize=7, color="#555555", **kw_)
    ax.set_yticklabels([lat_label(y) for y in yt], fontsize=7, color="#555555", **kw_)
    ax.tick_params(length=2.5, color="#999999")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=230, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:
        pass


def draw_ar(path, k, data, lat, lon, qu, qv, mag, width_px=1500):
    """Atmospheric river map at step k: transport in categories, its arrows, the tracks of the river cores with
    a date every day, and below it the strength of each core and the largest transport over the Kingdom."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from datetime import datetime
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from scipy.ndimage import zoom
    import ar as AR
    s, n, w, e = AR.BOX[0], AR.BOX[1], AR.BOX[2], AR.BOX[3]
    pc = ccrs.PlateCarree()
    tt = lambda x: datetime.strptime(x, "%Y-%m-%dT%H:%MZ")
    times = [tt(x) for x in data["times"]]
    fig_w = width_px / 200
    map_h = fig_w * 0.97 * (n - s) / (e - w)
    top_h, cbar_h, ser_h = 0.42, 0.42, 1.45
    H = top_h + map_h + cbar_h + ser_h + 0.15
    fig = plt.figure(figsize=(fig_w, H), dpi=200)
    fig.patch.set_facecolor("#ffffff")
    y = lambda inches: inches / H
    ax = fig.add_axes([0.06, y(cbar_h + ser_h + 0.15), 0.92, y(map_h)], projection=ccrs.PlateCarree(central_longitude=(w + e) / 2))
    ax.set_extent([w, e, s, n], crs=pc)
    try:
        import cartopy.io.shapereader as shp
        shp.natural_earth(resolution="50m", category="physical", name="land")
        ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#e9edf1", edgecolor="none", zorder=0)
    except Exception as ex:
        print("land unavailable:", str(ex)[:80])
    m = mag[k]
    fine = zoom(m, max(1, int(round(3 * abs(lon[1] - lon[0]) / 0.5))), order=1)
    la_f = np.linspace(lat[0], lat[-1], fine.shape[0])
    lo_f = np.linspace(lon[0], lon[-1], fine.shape[1])
    cmap = ListedColormap(AR.CAT_COLS)
    norm = BoundaryNorm(AR.CATS + [10000], cmap.N)
    ax.contourf(lo_f, la_f, np.where(fine >= AR.CATS[0], fine, np.nan), levels=AR.CATS + [10000], cmap=cmap, norm=norm,
                transform=pc, zorder=1, alpha=0.92)
    try:
        import cartopy.io.shapereader as shp
        shp.natural_earth(resolution="50m", category="physical", name="coastline")
        ax.coastlines(resolution="50m", linewidth=0.5, color="#4a5560", zorder=3)
        shp.natural_earth(resolution="50m", category="cultural", name="admin_0_boundary_lines_land")
        ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.3, edgecolor="#7a8590", zorder=3)
    except Exception as ex:
        print("coastlines unavailable:", str(ex)[:80])
    # transport arrows every 2 degrees where it is a river or close to one
    st = max(1, int(round(2.0 / abs(lon[1] - lon[0]))))
    LO, LA = np.meshgrid(lon[::st], lat[::st])
    U, V, M = qu[k][::st, ::st], qv[k][::st, ::st], m[::st, ::st]
    keep = M >= 120
    if keep.any():
        ax.quiver(LO[keep], LA[keep], U[keep], V[keep], transform=pc, color="#1b1b1b", scale=26000, width=0.0016,
                      headwidth=3.6, headlength=4, zorder=4, alpha=0.85)
    halo = [pe.withStroke(linewidth=2.2, foreground="white")]
    cols = {"main": "#111111", "near": "#0b7a53"}
    t_now = times[k]
    for tr in data["tracks"]:
        pts = tr["pts"]
        if len(pts) < 2:
            continue
        c = cols.get(tr["kind"], "#111111")
        xs, ys = [p["lon"] for p in pts], [p["lat"] for p in pts]
        ax.plot(xs, ys, color="white", linewidth=3.0, transform=pc, zorder=5, solid_capstyle="round")
        ax.plot(xs, ys, color=c, linewidth=1.5, transform=pc, zorder=6, solid_capstyle="round")
        last_lab = None
        for p in pts:
            t = tt(p["t"])
            if t.hour != times[0].hour:
                continue
            if last_lab and np.hypot(p["lon"] - last_lab[0], p["lat"] - last_lab[1]) < 2.2:
                continue
            ax.plot(p["lon"], p["lat"], marker="o", markersize=2.6, color=c, transform=pc, zorder=7)
            ax.text(p["lon"] + 0.5, p["lat"] + 0.55, f"{t:%b %d}\n{t:%H}Z", transform=pc, fontsize=4.6, ha="left",
                    va="bottom", color="#111111", linespacing=0.95, zorder=8,
                    bbox={"boxstyle": "round,pad=0.18", "fc": "white", "ec": c, "lw": 0.4, "alpha": 0.9})
            last_lab = (p["lon"], p["lat"])
        now = [p for p in pts if p["k"] == k]
        if now:
            ax.plot(now[0]["lon"], now[0]["lat"], marker="*", markersize=11, color="#ffd23f", markeredgecolor="#111111",
                    markeredgewidth=0.7, transform=pc, zorder=9)
    ax.spines["geo"].set_edgecolor("#9aa3ab")
    xt = np.arange(np.ceil(w / 20) * 20, e + 0.1, 20)
    yt = np.arange(np.ceil(s / 10) * 10, n + 0.1, 10)
    ax.set_xticks(xt, crs=pc); ax.set_yticks(yt, crs=pc)
    ax.set_xticklabels([lon_label(x) for x in xt], fontsize=6.5, color="#444444")
    ax.set_yticklabels([lat_label(v) for v in yt], fontsize=6.5, color="#444444")
    ax.tick_params(length=2.5, color="#9aa3ab")
    for v in yt:
        ax.plot([w, e], [v, v], color="#000000", alpha=0.06 if v else 0.2, linewidth=0.5, transform=pc, zorder=2)
    run = datetime.strptime(data["cycle"], "%Y%m%d%H")
    fig.text(0.5, 1 - y(0.16), "Atmospheric River Tracking — Indian Ocean & Arabia", ha="center", va="center",
             fontsize=9, fontweight="bold", color="#1b2a3a")
    fig.text(0.5, 1 - y(0.33), f"GFS {data.get('res', '0p50').replace('0p', '0.')}° · Run {run:%HZ %d %b %Y} · Valid {t_now:%a %d %b %Y %H:%M} UTC (+{k * data['step_h']}h) · "
             "IVT 1000–600 hPa (kg m⁻¹ s⁻¹)", ha="center", va="center", fontsize=5.8, color="#4a5560")
    # category bar
    cax = fig.add_axes([0.12, y(ser_h + 0.15 + 0.17), 0.80, y(0.11)])
    for j, col in enumerate(AR.CAT_COLS):
        cax.add_patch(plt.Rectangle((j, 0), 1, 1, color=col))
        hi = AR.CATS[j + 1] - 1 if j + 1 < len(AR.CATS) else None
        cax.text(j + 0.5, -0.25, f"{AR.CATS[j]}–{hi}" if hi else f"≥{AR.CATS[j]}", ha="center", va="top", fontsize=5.3,
                 color="#333333")
    cax.set_xlim(0, len(AR.CAT_COLS)); cax.set_ylim(0, 1); cax.axis("off")
    # strength of the cores and the largest transport over the Kingdom
    sx = fig.add_axes([0.09, y(0.32), 0.88, y(ser_h - 0.36)])
    names = {"main": "Main river core", "near": "River near Saudi Arabia"}
    for tr in data["tracks"]:
        if len(tr["pts"]) < 2:
            continue
        sx.plot([tt(p["t"]) for p in tr["pts"]], [p["v"] for p in tr["pts"]], color=cols.get(tr["kind"], "#111111"),
                linewidth=1.1, marker="o", markersize=1.2, label=names.get(tr["kind"], tr["kind"]))
    sx.plot(times, [r["v"] for r in data["sa"]], color="#2f6fc0", linewidth=1.0, linestyle="--",
            label="Max over Saudi land")
    sx.axhline(AR.THR_CORE, color="#999999", linewidth=0.6, linestyle=":")
    sx.axvline(t_now, color="#d13b2e", linewidth=0.9)
    sx.set_xlim(times[0], times[-1])
    sx.set_ylim(0, max(700, max([p["v"] for tr in data["tracks"] for p in tr["pts"]] + [r["v"] for r in data["sa"]]) * 1.1))
    import matplotlib.dates as mdates
    sx.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    sx.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    sx.tick_params(labelsize=5.8, length=2, colors="#444444")
    sx.set_ylabel("IVT", fontsize=6, color="#444444")
    for sp in ("top", "right"):
        sx.spines[sp].set_visible(False)
    sx.grid(axis="y", alpha=0.2, linewidth=0.5)
    sx.legend(fontsize=5.3, loc="upper left", frameon=False, ncol=3)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:
        pass


def mjo_scales(zmax, rmax):
    """The MJO component maps (800 hPa height, rain): scales set from the day's range, rounded."""
    def nice(x, steps):
        return next((v for v in steps if v >= x), steps[-1])
    z = nice(zmax, [5, 8, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100])
    r = nice(rmax, [1, 2, 3, 4, 5, 6, 8, 10, 15])
    import mapstyle
    # the colour key of the dark regional maps (Fahad, 3 Dec 2026): the same scale as the picture
    SCALES["mjoz"] = {"vmin": -z, "vmax": z, "cols": mapstyle.stops(),
                      "label": "MJO component at 800 hPa (blue favours convection)", "unit": "m",
                      "ticks": [round(v, 1) for v in np.linspace(-z, z, 5)]}
    SCALES["mjop"] = {"vmin": -r, "vmax": r, "cols": mapstyle.stops(mapstyle.DIV_RAIN),
                      "label": "MJO-related rain", "unit": "mm/day",
                      "ticks": [round(v, 1) for v in np.linspace(-r, r, 5)]}


# the region of the MJO component maps on the page (Fahad, 3 Dec 2026: the whole of Africa was too wide; the
# Arabian Peninsula and what is around it, the Kingdom outlined, the picture as wide as the phone)
MJO_REGION = (5, 85, -10, 40)


def draw_mjo_region(path, field, lat, lon, kind, width_px=1400):
    """the isolated MJO component (mjoz, 800 hPa height, blue favours rain) or its rain (mjop, green more rain) over
    the region, in the dark style of mapstyle.py, with faint contours of the component"""
    import mapstyle
    import cartopy.crs as ccrs
    sc = SCALES[kind]
    fig, ax = mapstyle.frame(MJO_REGION, width_px)
    mapstyle.shade(ax, field, lat, lon, sc["vmax"], mapstyle.DIV if kind == "mjoz" else mapstyle.DIV_RAIN)
    if kind == "mjoz":
        la, f = (lat, field) if lat[0] > lat[-1] else (lat[::-1], field[::-1])
        st = sc["vmax"] / 3
        lv = [v for v in np.arange(-3, 4) * st if abs(v) > 1e-6]
        ax.contour(lon, la, f, levels=lv, colors="#ffffff", linewidths=0.45, alpha=0.28, transform=ccrs.PlateCarree(),
                   linestyles=["dashed" if v < 0 else "solid" for v in lv], zorder=2)
    mapstyle.overlay(ax)
    mapstyle.save(fig, path)

# ------------------------------------------------------------------ the tropical belt panels (0-360, 35S-35N)
# All the belt maps share one frame, so they line up when stacked: the same longitudes under each other and the
# same marker lines (the MJO core, the warm event, the cold event) through all of them.
BELT = (0, 360, -35, 35)
MARKS = {"core": "#d9775a", "warm": "#a3202a", "cold": "#2b4a7f"}
_RDBU = [(0, "#08306b"), (.12, "#1f5fa8"), (.27, "#5e9fd0"), (.42, "#c8dff0"), (.5, "#f7f7f7"), (.58, "#f6d2c0"),
         (.73, "#e0795a"), (.88, "#b3202a"), (1, "#5c0010")]
SCALES["kel"] = {"vmin": -6, "vmax": 6, "cols": _RDBU, "step": 1.5,
                 "label": "Kelvin waves (blue favours convection)", "unit": "10⁶ m²/s",
                 "ticks": [-6, -4, -2, 0, 2, 4, 6]}
SCALES["ros"] = {"vmin": -4, "vmax": 4, "cols": _RDBU, "step": 1.0,
                 "label": "Rossby family (blue favours convection)", "unit": "10⁶ m²/s",
                 "ticks": [-4, -3, -2, -1, 0, 1, 2, 3, 4]}


def _belt_panel(ax, field, lat, lon, kind, marks=None, vectors=None, stream=None, contours=False, width_px=3000,
                tick_labels=True, mark_labels=False):
    """one belt map drawn on ax (PlateCarree centred on 180)"""
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from scipy.ndimage import zoom
    sc = SCALES[kind]
    w, e, s, n = BELT
    j = (lat >= s - 2) & (lat <= n + 2)
    la = lat[j]
    f = np.hstack([field[j], field[j][:, :1]])            # continuous across the 0/360 seam
    lo = np.append(lon, lon[0] + 360)
    pc = ccrs.PlateCarree()
    ax.set_extent([w, e - 0.001, s, n], crs=pc)
    up = max(1, int(np.ceil(width_px * 1.1 / f.shape[1])))
    fine = zoom(np.nan_to_num(f), up, order=3)
    # drawn straight in the map's own coordinates (x = longitude - 180), so nothing is regridded
    ax.imshow(fine, extent=[lo[0] - 180, lo[-1] - 180, la[-1], la[0]], origin="upper", cmap=_cmap(sc["cols"]),
              vmin=sc["vmin"], vmax=sc["vmax"], interpolation="bilinear", transform=ax.projection)
    if contours and sc.get("step"):
        st = sc["step"]
        lv = np.arange(-20 * st, 20 * st + st / 2, st)
        lv = lv[np.abs(lv) > st / 2]
        ax.contour(lo, la, f, levels=lv, colors="white", linewidths=0.45, alpha=0.75, transform=pc,
                   linestyles=["dashed" if x < 0 else "solid" for x in lv])
    try:
        import cartopy.io.shapereader as shp
        shp.natural_earth(resolution="50m", category="physical", name="coastline")
        ax.coastlines(resolution="50m", linewidth=0.5, color="#111111", zorder=4)
        shp.natural_earth(resolution="50m", category="cultural", name="admin_0_boundary_lines_land")
        ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.25, edgecolor="#444444", zorder=4)
    except Exception as ex:
        print("coastlines unavailable:", str(ex)[:80])
    if vectors is not None:
        u, v = vectors
        u = np.hstack([u[j], u[j][:, :1]])
        v = np.hstack([v[j], v[j][:, :1]])
        st = 4
        U, V = u[::st, ::st], v[::st, ::st]
        LO, LA = np.meshgrid(lo[::st], la[::st])
        M = np.hypot(U, V)
        inside = (LA >= s) & (LA <= n) & (LO < e)
        thr = float(np.nanpercentile(M[inside], 45))
        keep = inside & (M >= thr)
        if keep.any():
            ref = max(float(np.nanpercentile(M[keep], 98)), 1e-6)
            ax.quiver(LO[keep], LA[keep], U[keep] / ref, V[keep] / ref, transform=pc, color="white", alpha=0.9,
                      scale=95, width=0.0010, headwidth=4.0, headlength=4.2, headaxislength=3.8, zorder=5)
    if stream is not None:
        u, v = stream
        u = np.hstack([u[j], u[j][:, :1]])[::-1]
        v = np.hstack([v[j], v[j][:, :1]])[::-1]
        spd = np.hypot(u, v)
        lw = 0.3 + 1.2 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6)
        ax.streamplot(lo, la[::-1], u, v, color=(1, 1, 1, 0.85), linewidth=np.clip(lw, 0.3, 1.5), density=(4.2, 0.9),
                      arrowsize=0.55, minlength=0.15, transform=pc, zorder=5)
    for name, x in (marks or {}).items():
        if x is None:
            continue
        c = MARKS[name]
        x = float(x) % 360
        ax.plot([x, x], [s, n], color="white", linewidth=2.6, transform=pc, zorder=6)
        ax.plot([x, x], [s, n], color=c, linewidth=1.5, transform=pc, zorder=7)
        ax.plot([x], [n - 0.6], marker="v", markersize=5.5, color=c, markeredgecolor="white", markeredgewidth=0.5,
                transform=pc, zorder=8, clip_on=False)
    ax.spines["geo"].set_edgecolor("#999999")
    xt = np.arange(0, 361, 30)
    yt = np.arange(-30, 31, 15)
    ax.set_xticks(xt, crs=pc)
    ax.set_yticks(yt, crs=pc)
    ax.set_xticklabels([lon_label(x) for x in xt] if tick_labels else [""] * len(xt), fontsize=6.5, color="#555555")
    ax.set_yticklabels([lat_label(y) for y in yt], fontsize=6.5, color="#555555")
    ax.tick_params(length=2.5, color="#999999")
    for x in xt[1:-1]:
        ax.plot([x, x], [s, n], color="#000000", alpha=0.07, linewidth=0.4, transform=pc, zorder=3)
    for y in yt:
        ax.plot([w, e], [y, y], color="#000000", alpha=0.07 if y else 0.3, linewidth=0.45 if y else 0.6, transform=pc,
                zorder=3)
    im = ax.images[0] if ax.images else None
    return im


def draw_belt(path, field, lat, lon, kind, marks=None, vectors=None, stream=None, contours=False, width_px=3000):
    """A high-resolution map of the tropical belt (0-360, 35S-35N): the field shaded from a finely interpolated
    copy, coastlines and borders at 1:50 million, optional thin contours, divergent-wind arrows (vectors=(u, v))
    or streamlines (stream=(u, v)), and vertical marker lines: marks = {'core'|'warm'|'cold': longitude}.
    field: on lat (descending) x lon (0..359)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    w, e, s, n = BELT
    fig_w = width_px / 200
    lm, rm, bm, tm = 70 / width_px, 12 / width_px, 0.30, 0.08     # margins (inches for bottom/top)
    map_w = fig_w * (1 - lm - rm)
    map_h = map_w * (n - s) / (e - w)
    fig_h = map_h + bm + tm
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=200)
    fig.patch.set_facecolor("#f7f5f0")
    ax = fig.add_axes([lm, bm / fig_h, 1 - lm - rm, map_h / fig_h], projection=ccrs.PlateCarree(central_longitude=180))
    _belt_panel(ax, field, lat, lon, kind, marks, vectors, stream, contours, width_px)
    _save_png(fig, path)


def _save_png(fig, path):
    import matplotlib.pyplot as plt
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=fig.get_facecolor())
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=240, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:
        pass


MARK_NAMES = {"core": "مركز التذبذب", "warm": "الحدث الدافئ", "cold": "الحدث البارد"}


def draw_belt_stack(path, panels, marks=None, title="", stamp="", width_px=3000):
    """The tropical belt maps stacked one under the other, as in the four-panel charts of the MJO literature:
    a title, the key of the marker lines (each with its longitude), then for every panel its title on the left,
    its level and time on the right, the map, and its colour bar at the right edge. The same marker lines run
    through all the maps. panels: [{field, lat, lon, kind, title, sub, vectors?, stream?, contours?}]"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib.colors import Normalize
    from matplotlib.cm import ScalarMappable
    w, e, s, n = BELT
    fig_w = width_px / 200
    lm, rm = 70 / width_px, 150 / width_px
    map_w = fig_w * (1 - lm - rm)
    map_h = map_w * (n - s) / (e - w)
    head, gap_t, gap_b = 0.62, 0.30, 0.16           # inches: the title block, a panel's title, below a panel
    fig_h = head + len(panels) * (gap_t + map_h + gap_b) + 0.14
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=200)
    fig.patch.set_facecolor("#f7f5f0")
    if title:
        fig.text(lm, 1 - 0.10 / fig_h, en(title), ha="left", va="top", fontsize=11, fontweight="bold", color="#111111")
    if stamp:
        fig.text(1 - rm, 1 - 0.12 / fig_h, stamp, ha="right", va="top", fontsize=7.5, color="#555555", style="italic")
    # the key of the marker lines
    x0 = lm
    for name in ("core", "warm", "cold"):
        x = (marks or {}).get(name)
        if x is None:
            continue
        y = 1 - 0.43 / fig_h
        fig.lines.append(matplotlib.lines.Line2D([x0, x0 + 0.018], [y, y], color=MARKS[name], linewidth=2.2,
                                                 transform=fig.transFigure))
        t = fig.text(x0 + 0.024, y, f"{lon_label(float(x) % 360)}  " + en(MARK_NAMES[name]), ha="left", va="center",
                     fontsize=7.5, fontweight="bold", color="#222222")
        x0 += 0.20
    y_top = 1 - head / fig_h
    for k, pn in enumerate(panels):
        y_map = y_top - (gap_t + map_h) / fig_h
        ax = fig.add_axes([lm, y_map, 1 - lm - rm, map_h / fig_h], projection=ccrs.PlateCarree(central_longitude=180))
        fig.text(lm, y_top - 0.04 / fig_h, en(pn.get("title", "")), ha="left", va="top", fontsize=9, fontweight="bold",
                 color="#111111")
        if pn.get("sub"):
            fig.text(1 - rm, y_top - 0.07 / fig_h, pn["sub"], ha="right", va="top", fontsize=6.5, color="#666666",
                     style="italic")
        _belt_panel(ax, pn["field"], pn["lat"], pn["lon"], pn["kind"], marks, pn.get("vectors"), pn.get("stream"),
                    pn.get("contours", False), width_px, tick_labels=(k == len(panels) - 1))
        sc = SCALES[pn["kind"]]
        cax = fig.add_axes([1 - rm + 12 / width_px, y_map, 14 / width_px, map_h / fig_h])
        cb = fig.colorbar(ScalarMappable(Normalize(sc["vmin"], sc["vmax"]), _cmap(sc["cols"])), cax=cax)
        cb.ax.tick_params(labelsize=5.5, length=2, color="#999999", labelcolor="#444444")
        cb.outline.set_edgecolor("#999999")
        cb.outline.set_linewidth(0.4)
        if sc.get("unit"):
            cb.set_label(en(sc["unit"]), fontsize=6, color="#444444")
        y_top = y_map - gap_b / fig_h
    _save_png(fig, path)




# ------------------------------------------------------------------ the tropical wave maps (as Dr Khalid's SCORPION)
# One map per family (Rossby westward, Kelvin eastward): the filtered 200 hPa velocity potential shaded in the
# red-blue scale, thin white contours (solid above zero, dashed below), the divergent wind as white arrows on a
# regular grid, and nothing else drawn in the image: the titles, the colour bar and the date are on the page, in
# the site's own font. Every frame of a family has the same scale and the same arrow length for the same wind,
# so the days run on smoothly when played.
def _rdbu_stops(n=11):
    import matplotlib
    cm = matplotlib.colormaps["RdBu_r"]
    from matplotlib.colors import to_hex
    return [(round(k / (n - 1), 3), to_hex(cm(k / (n - 1)))) for k in range(n)]


SCALES["twr"] = {"vmin": -3.5, "vmax": 3.5, "cols": __import__("mapstyle").stops(), "step": 0.5,
                 "label": "Rossby family (blue favours convection)", "unit": "10⁶ m²/s",
                 "ticks": [-3, -2, -1, 0, 1, 2, 3]}
SCALES["twk"] = {"vmin": -6.5, "vmax": 6.5, "cols": __import__("mapstyle").stops(), "step": 1.0,
                 "label": "Kelvin waves (blue favours convection)", "unit": "10⁶ m²/s",
                 "ticks": [-6, -4, -2, 0, 2, 4, 6]}
WAVE_BOX = (0, 360, -35, 35)


def wave_vec_ref(vectors_list, lat):
    """the wind that makes a full-length arrow: the 99th percentile of the divergent wind over all the frames"""
    s, n = WAVE_BOX[2], WAVE_BOX[3]
    j = (lat >= s) & (lat <= n)
    return max(float(np.nanpercentile(np.concatenate([np.hypot(u[j], v[j]).ravel() for u, v in vectors_list]), 99)),
               1e-6)


def _draw_wave_dark(path, field, lat, lon, kind, vectors, vec_ref, width_px=2400):
    """The tropical belt (0-360, 35S-35N) in the style of the mid-level wave map: grey shaded relief, the filtered
    200 hPa velocity potential as thin contours (blue below zero: divergence aloft that supports convection; gold
    above: convergence that suppresses it) with their values, the zero line dash-dot, every centre marked with its
    word and value (10^6 m2/s), and curved arrows along the divergent wind: out of the blue centres, into the gold.
    field (10^6 m2/s) and vectors (u, v m/s) on lat x lon (0..359, 1 degree); vec_ref is kept for the call."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    import cartopy.crs as ccrs
    from scipy.ndimage import zoom, maximum_filter, minimum_filter
    from scipy.interpolate import RegularGridInterpolator
    fam = _ar_font()
    sc = SCALES[kind]
    w, e, s, n = WAVE_BOX
    dpi = 200
    fig_w = width_px / dpi
    fig_h = fig_w * (n - s) / (e - w)
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)
    import mapstyle
    from matplotlib.colors import LinearSegmentedColormap
    # the dark style of the regional maps (Fahad, 3 Dec 2026: «كلفن وروسبي خرائطها حدث ألوانها»)
    fig.patch.set_facecolor(mapstyle.BG)
    pc = ccrs.PlateCarree()
    ax = fig.add_axes([0, 0, 1, 1], projection=ccrs.PlateCarree(central_longitude=180))
    ax.set_extent([w, e - 0.001, s, n], crs=pc)
    try:
        from PIL import Image
        rel = np.asarray(Image.open(RELIEF_BELT).convert("L"))
        ax.imshow(rel, extent=[-180, 180, -36, 36], origin="upper",
                  cmap=LinearSegmentedColormap.from_list("rel", ["#101317", "#15191e", "#2b2e33", "#3b3e43"]),
                  vmin=40, vmax=230, transform=ax.projection, interpolation="lanczos", zorder=0)
    except Exception as ex:
        print("relief unavailable:", str(ex)[:80])
    if WAVE_SHADE:   # translucent red-blue shading of the field over the relief (blue = divergence aloft, supportive)
        o_ = np.argsort(lat)
        fs_ = np.hstack([field[o_], field[o_][:, :1]])
        ax.imshow(np.clip(zoom(fs_, 3, order=3), sc["vmin"], sc["vmax"]), extent=[-180, 180, lat[o_][0], lat[o_][-1]],
                  origin="lower", cmap=mapstyle.cmap(), vmin=sc["vmin"], vmax=sc["vmax"], transform=ax.projection,
                  interpolation="bilinear", zorder=0.5)
    ax.coastlines(resolution="50m", linewidth=0.6, color=mapstyle.COAST, alpha=0.7, zorder=1)
    order = np.argsort(lat)                                         # ascending for the interpolators
    la = lat[order]
    f = field[order]
    u, v = vectors[0][order], vectors[1][order]
    j = (la >= s - 4) & (la <= n + 4)
    la, f, u, v = la[j], f[j], u[j], v[j]
    fw = np.hstack([f[:, -20:], f, f[:, :20]])                       # wrapped so the contours run on across 0/360
    low = np.concatenate([lon[-20:] - 360, lon, lon[:20] + 360])
    up = 3
    fz = zoom(fw, up, order=3)
    flo = np.linspace(low[0], low[-1], fz.shape[1])
    fla = np.linspace(la[0], la[-1], fz.shape[0])
    st = sc["step"]
    halo_l = [pe.withStroke(linewidth=2.2, foreground=(0.05, 0.08, 0.12, 0.5))]
    dig = (lambda x: f"{x:g}") if st >= 1 else (lambda x: f"{x:.1f}".rstrip("0").rstrip("."))
    for sign, col in ((-1, "#9fd0ff"), (1, "#ffb36b")):     # thin, every other step, no numbers on the lines
        lv = sorted(sign * np.arange(2 * st, 12 * st + st / 2, 2 * st))
        ax.contour(flo, fla, fz, levels=lv, colors=col, linewidths=0.6, alpha=0.5, linestyles="solid", transform=pc,
                   zorder=3)
    ax.contour(flo, fla, fz, levels=[0], colors="#ffffff", linewidths=0.7, alpha=0.4, linestyles=[(0, (5, 3))],
               transform=pc, zorder=3)
    # the centres: the strongest highs and lows of the field, at least 15 degrees apart
    vmax = sc["vmax"]
    jj = (la >= s + 3) & (la <= n - 3)
    sub, sla = f[jj], la[jj]
    marks = []
    for kd, filt, cmp in (("lo", minimum_filter, lambda x: x <= -0.35 * vmax), ("hi", maximum_filter, lambda x: x >= 0.35 * vmax)):
        m = (sub == filt(sub, size=(15, 25), mode=("nearest", "wrap"))) & cmp(sub)
        for a_, b_ in zip(*np.nonzero(m)):
            marks.append((kd, float(sla[a_]), float(lon[b_]), float(sub[a_, b_])))
    marks = sorted([m for m in marks if abs(m[3]) >= 0.45 * vmax], key=lambda m: -abs(m[3]))[:9]
    # curved arrows along the divergent wind (the gradient of chi): out of the blue centres, into the gold ones
    uw = np.hstack([u[:, -20:], u, u[:, :20]]); vw = np.hstack([v[:, -20:], v, v[:, :20]])
    U = RegularGridInterpolator((la, low), uw, bounds_error=False, fill_value=0)
    V = RegularGridInterpolator((la, low), vw, bounds_error=False, fill_value=0)
    for kd, y0, x0, val in marks:
        r0, r1 = (3.0, 10.0) if kd == "lo" else (12.0, 4.5)
        for q in range(6):
            a0 = 2 * np.pi * (q + 0.25) / 6
            x, y = x0 + r0 * np.cos(a0), y0 + r0 * np.sin(a0)
            pts, L = [(x, y)], 0.0
            while L < abs(r1 - r0) + 2:
                uu, vv = float(U((y, x))), float(V((y, x)))
                mm = np.hypot(uu, vv)
                if mm < 0.03:
                    break
                x += 0.2 * uu / mm; y += 0.2 * vv / mm
                L += 0.2
                if not (s + 0.5 < y < n - 0.5):
                    break
                pts.append((x, y))
                if kd == "hi" and np.hypot(x - x0, y - y0) < r1:
                    break
            if L < 4:
                continue
            xs, ys = zip(*pts)
            if q % 2:
                continue                                   # three arrows around a centre, not six
            head = "#bfe0ff" if kd == "lo" else "#ffd2a6"
            ax.plot(xs, ys, color=head, linewidth=1.0, alpha=0.75, transform=pc, zorder=4, solid_capstyle="round")
            k = max(1, len(pts) // 6)
            ax.annotate("", xy=pts[-1], xytext=pts[-1 - k], xycoords=pc._as_mpl_transform(ax),
                        arrowprops=dict(arrowstyle="-|>,head_length=0.7,head_width=0.38", color=head, lw=1.0, alpha=0.9,
                                        mutation_scale=9, shrinkA=0, shrinkB=0), zorder=4.2)
    for name, y, x in BELT_PLACES:
        # soft names (Fahad, 18 Nov 2026): regular weight, thin halo
        ax.text(x, y, en(name), transform=pc, ha="center", va="center", fontsize=6.5, fontfamily=fam,
                fontweight="normal", color="#d9dde2", alpha=0.75,
                path_effects=[pe.withStroke(linewidth=1.0, foreground=(0.23, 0.25, 0.27, 0.6))], zorder=5)
    for kd, y, x, val in marks:      # one label per centre, as on the mid-level wave map
        col = "#7fc0ff" if kd == "lo" else "#ff9a4d"
        word = "Div" if kd == "lo" else "Conv"
        ax.plot([x], [y], marker="o", markersize=4, color=col, markeredgecolor="#0b0e12", markeredgewidth=1.0,
                transform=pc, zorder=6)
        ax.text(x, y + 1.0, f"{word}  {val:+.1f}".replace("-", "−"), transform=pc, ha="center", va="bottom",
                fontsize=7.5, fontfamily=fam, fontweight="bold", color="#0b0e12", zorder=6,
                bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.6", fc=col, ec="none", alpha=0.95))
    ax.plot([w, e], [0, 0], color="#ffffff", alpha=0.25, linewidth=0.6, transform=pc, zorder=2)
    for x in range(30, 360, 30):
        ax.text(x, s + 0.6, lon_label(x), transform=pc, ha="center", va="bottom", fontsize=5.8,
                fontfamily=fam, color="#f1f3f5", alpha=0.8, path_effects=[pe.withStroke(linewidth=1.6, foreground="#2b2f34")],
                zorder=5)
    for y, t in ((30, "30°N"), (15, "15°N"), (0, "EQ"), (-15, "15°S"), (-30, "30°S")):
        ax.text(1.0, y, t, transform=pc, ha="left", va="center", fontsize=5.8, fontfamily=fam, color="#f1f3f5",
                alpha=0.8, path_effects=[pe.withStroke(linewidth=1.6, foreground="#2b2f34")], zorder=5)
    ax.spines["geo"].set_visible(False)
    _save_png(fig, path)


WAVE_TITLE = {"twr": ("Westward planetary chi 200 hPa  •  Rossby family 5-90 d, 0.5-25 m/s, k 1-9", "Rossby"),
              "twk": ("Eastward planetary chi 200 hPa  •  Kelvin family 2-30 d, 8-60 m/s, k 1-9", "Kelvin")}


def draw_wave(path, field, lat, lon, kind, vectors, vec_ref, width_px=2400, day=None, src="GFS"):
    import mapid
    if mapid.ON:
        # our identity with its colours (Fahad 17 Dec 2026, «الهوية كاملة بألوانها»): coral supports, teal suppresses
        try:
            from datetime import date as _d
            dd = _d.fromisoformat(str(day)[:10])
            day = f"{mapid.D.WK[dd.weekday()]} {dd.day} {mapid.D.MON[dd.month - 1]} {dd.year}"
        except Exception:  # noqa: BLE001
            pass
        return mapid.belt(path, field, lat, lon, kind, vectors, vec_ref, day=day, src=src)
    """Dr. Khalid's look for the Kelvin and Rossby families (Fahad, 11 Dec 2026: «نفس ألوان الدكتور ... ما حبيت الألوان
    الداكنة»): cream paper, blue-white-red shading of the filtered 200 hPa velocity potential (blue = divergence aloft,
    supports convection), faint white contours, white divergent-wind arrows, thin black coasts, the whole globe 40 S-40 N
    with the date line in the middle, title and colour bar. field 10^6 m2/s, vectors (u, v) m/s on lat x lon (0..359)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib.axes import Axes
    from matplotlib.colors import Normalize
    from scipy.ndimage import zoom
    import lowwarm as lw
    sc = SCALES[kind]
    vmax = sc["vmax"]
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    o_ = np.argsort(lat)[::-1]                        # rows north to south
    la, f = lat[o_], field[o_]
    j = (la <= 40) & (la >= -40)
    la, f = la[j], f[j]
    u, v = vectors[0][o_][j], vectors[1][o_][j]
    W, H = 12.0, 4.15
    fig = plt.figure(figsize=(W, H), dpi=width_px / W, facecolor=lw.PAPER)
    fp, fb = lw._fonts()
    x0, x1, y0, y1 = .055, .99, .25, .86
    ax = fig.add_axes([x0, y0, x1 - x0, y1 - y0], projection=pc180)
    ax.set_extent([-180, 179.99, -40, 40], crs=pc180)
    ax.set_facecolor(lw.PAPER)
    for sp in ax.spines.values():
        sp.set_edgecolor("#bdb7aa"); sp.set_linewidth(.8)
    cmap = plt.get_cmap("RdBu_r")
    fine = zoom(np.hstack([f, f[:, :1]]), 3, order=3)
    im = ax.imshow(np.clip(fine, -vmax, vmax), extent=[-180, 180, la[-1], la[0]], origin="upper", cmap=cmap,
                   norm=Normalize(-vmax, vmax), interpolation="bilinear", transform=pc180, zorder=1)
    st = sc["step"]
    lv = [x for x in np.arange(-12 * st, 12 * st + st / 2, st) if abs(x) > st / 2]
    fw = np.hstack([f, f[:, :1]])
    ax.contour(np.arange(-180.0, 181.0), la, fw, levels=lv, colors="white", linewidths=.45, alpha=.55,
               transform=pc180, zorder=2)
    # the divergent wind as white arrows every 5 degrees (out of the blue centres, into the red ones)
    sl = slice(2, None, 5)
    jj = np.arange(len(la))[sl]
    ii = np.arange(0, 360, 5)
    X, Y = np.meshgrid(ii - 180.0, la[jj])
    uu, vv = u[np.ix_(jj, ii)], v[np.ix_(jj, ii)]
    ref = max(float(vec_ref), 1e-6)
    Axes.quiver(ax, X, Y, uu / ref, vv / ref, color="white", alpha=.85, scale=60, width=.0012, headwidth=3.8,
                headlength=3.8, headaxislength=3.4, zorder=3)
    ax.coastlines("50m", lw=.5, color="#111", zorder=5)
    ax.plot([0, 359.9], [0, 0], color="#555", lw=.6, transform=pc, zorder=4)
    for l_ in (30, -30):
        ax.plot([0, 359.9], [l_, l_], color=lw.GRID, lw=.4, transform=pc, zorder=4)
    for lo in (60, 120, 180, 240, 300):
        ax.plot([lo, lo], [-40, 40], color=lw.GRID, lw=.4, alpha=.7, transform=pc, zorder=4)
    for l_ in (30, 0, -30):
        ax.text(-.006, (l_ + 40) / 80, "EQ" if l_ == 0 else f"{abs(l_)}°{'N' if l_ > 0 else 'S'}",
                transform=ax.transAxes, ha="right", va="center", fontproperties=fb, fontsize=8.5, color=lw.MUTED)
    for lo in range(0, 361, 60):
        ax.text(lo / 360, -.03, lw._lonE(lo), transform=ax.transAxes, ha="center", va="top", fontproperties=fb,
                fontsize=8.5, color=lw.MUTED)
    t1, _ = WAVE_TITLE.get(kind, (sc["label"], ""))
    fig.text(x0, .955, t1, fontproperties=fb, fontsize=12.5, color=lw.INK, ha="left", va="top")
    if day is not None:
        fig.text(x1, .95, f"GFS  •  {day}", fontproperties=fp, fontsize=9.5, color=lw.MUTED, ha="right", va="top")
    cax = fig.add_axes([.33, .085, .34, .045])
    cb = plt.colorbar(im, cax=cax, orientation="horizontal")
    tk = sc["ticks"]
    cb.set_ticks(tk); cb.set_ticklabels([lw._n(f"{t:g}") for t in tk])
    cb.outline.set_edgecolor("#888"); cb.outline.set_linewidth(.6)
    cax.tick_params(length=2.5, color="#888")
    for t in cax.get_xticklabels():
        t.set_fontproperties(fb); t.set_color(lw.MUTED); t.set_fontsize(8.5)
    fig.text(.32, .107, "Divergence aloft: supports convection", fontproperties=fb, fontsize=8.5,
             color=lw.COLD_INK, ha="right", va="center")
    fig.text(.68, .107, "Convergence aloft: suppresses", fontproperties=fb, fontsize=8.5, color=lw.WARM_INK,
             ha="left", va="center")
    fig.text(.5, .0, "m²/s (×10⁶)", fontproperties=fb, fontsize=8.5, color=lw.MUTED, ha="center", va="bottom")
    lw._save(fig, path)
    plt.close(fig)


WAVE_SHADE = 1.0          # on/off (the see-through middle of mapstyle's scale does the fading); was opacity of the red-blue shading under the contours (0 = contours only)
RELIEF_BELT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "relief_belt.png")
BELT_PLACES = [("المحيط الهندي", -20, 72), ("المحيط الهادي", 2, 200), ("المحيط الأطلسي", 8, 325),
               ("الجزيرة العربية", 23, 46), ("أفريقيا", 3, 22), ("أستراليا", -24, 133), ("الهند", 21, 78),
               ("أمريكا الجنوبية", -10, 300)]


# ------------------------------------------------------------------ the mid-level wave map (as Dr Khalid's wave charts)
# Grey shaded relief (sea dark), the wave height as thin contours (blue below zero, gold above) with their values,
# the zero line dash-dot, each low and high marked with its value, and curved arrows that follow the wind turning
# around every centre (the geostrophic direction of the wave field, so the arrows are the flow itself, not a symbol).
# Arabic in the site's own font (IBM Plex Sans Arabic), Arabic-Indic digits.
RELIEF = {"path": os.path.join(os.path.dirname(os.path.abspath(__file__)), "relief_mid.png"), "box": (5, 95, 5, 55)}
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
AR_DIG = str.maketrans("0123456789-", "٠١٢٣٤٥٦٧٨٩−")
WAVE_PLACES = [  # (name, lat, lon, kind) kind: sea or land
    ("البحر الأحمر", 17.6, 40.4, "sea"), ("الخليج العربي", 27.0, 51.3, "sea"), ("بحر العرب", 15.0, 63.0, "sea"),
    ("البحر المتوسط", 34.0, 19.0, "sea"), ("البحر الأسود", 43.3, 34.5, "sea"), ("بحر قزوين", 42.0, 50.8, "sea"),
    ("خليج البنغال", 15.0, 88.0, "sea"),
    ("مصر", 26.5, 29.5, "land"), ("السودان", 15.5, 30.0, "land"), ("إثيوبيا", 9.0, 39.5, "land"),
    ("اليمن", 15.6, 46.5, "land"), ("العراق", 33.0, 43.5, "land"), ("إيران", 32.5, 54.5, "land"),
    ("تركيا", 39.0, 34.0, "land"), ("باكستان", 29.0, 68.5, "land"), ("الهند", 22.0, 78.5, "land"),
    ("ليبيا", 27.0, 17.5, "land"), ("أفغانستان", 34.0, 65.5, "land"),
]


def _ar_font():
    from matplotlib import font_manager as fm
    for f in ("IBMPlexSansArabic-Bold.ttf", "IBMPlexSansArabic-SemiBold.ttf", "IBMPlexSansArabic-Regular.ttf"):
        p = os.path.join(FONT_DIR, f)
        if os.path.exists(p) and p not in [x.fname for x in fm.fontManager.ttflist]:
            fm.fontManager.addfont(p)
    return "IBM Plex Sans Arabic"


def _mpl_bidi():
    """True when this matplotlib lays out right-to-left text itself (3.11 and later, with libraqm)"""
    try:
        import matplotlib
        return tuple(int(x) for x in matplotlib.__version__.split(".")[:2]) >= (3, 11)
    except Exception:
        return False


def _rtl(text):
    """Arabic words in the right order on the map. Older matplotlib shaped the letters but laid the words left to
    right, so the words were given in reverse; matplotlib 3.11 (what the nightly run installs) orders them itself,
    and the reversal then printed «الأحمر البحر» for «البحر الأحمر» (found 17 Nov 2026)."""
    if _mpl_bidi():
        return text
    return " ".join(reversed(text.split(" ")))


def _flow_arcs(zp, lat, lon, marks, extent, rings_of=None):
    """curved paths along the flow around each centre: [(kind, [(lon, lat), ...])]"""
    from scipy.interpolate import RegularGridInterpolator
    w, e, s, n = extent
    la = lat[::-1] if lat[0] > lat[-1] else lat
    z = zp[::-1] if lat[0] > lat[-1] else zp
    dzdy = np.gradient(z, np.radians(la), axis=0)
    dzdx = np.gradient(z, np.radians(lon), axis=1) / np.cos(np.radians(la))[:, None]
    # the geostrophic direction in the northern hemisphere: the gradient turned 90 degrees to the left
    U = RegularGridInterpolator((la, lon), -dzdy, bounds_error=False, fill_value=0)
    V = RegularGridInterpolator((la, lon), dzdx, bounds_error=False, fill_value=0)
    cen = [(m[1], m[2]) for m in marks]
    out = []
    for kind, y0, x0, val in marks:
        rings = [(3.6, 3), (6.6, 4)] + ([(9.6, 5)] if abs(val) >= 35 else [])
        if rings_of is not None:
            rings = rings_of(val)
        for r, nseg in rings:
            for q in range(nseg):
                a0 = 2 * np.pi * (q + (0.5 if r > 5 and r < 8 else 0.0)) / nseg
                x, y = x0 + r * np.cos(a0) / np.cos(np.radians(y0)), y0 + r * np.sin(a0)
                # a seed nearer another centre belongs to that one
                if min(np.hypot((x - cx) * np.cos(np.radians(y)), y - cy) for cy, cx in cen) < r - 0.5:
                    continue
                if not (w + 1 < x < e - 1 and s + 1 < y < n - 1):
                    continue
                pts, L, Lmax = [(x, y)], 0.0, 0.62 * 2 * np.pi * r / nseg
                while L < Lmax:
                    u, v = float(U((y, x))), float(V((y, x)))
                    m = np.hypot(u, v)
                    if m < 1e-9:
                        break
                    st = 0.18
                    x += st * u / m / np.cos(np.radians(y))
                    y += st * v / m
                    if not (w < x < e and s < y < n):
                        break
                    pts.append((x, y))
                    L += st
                if L >= 0.6 * Lmax:
                    out.append((kind, pts))
    return out


def _draw_waves_relief(path, zp, fx, fy, lat, lon, extent, marks, width_px=2000):
    """The mid-level wave map until 3 Dec 2026 (light relief, dense contours). fx, fy (the wave-activity flux) are kept in the signature but not drawn."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from scipy.ndimage import zoom
    fam = _ar_font()
    w, e, s, n = extent
    j = (lat >= s - 3) & (lat <= n + 3)
    i = (lon >= w - 3) & (lon <= e + 3)
    la, lo = lat[j], lon[i]
    z = zp[np.ix_(j, i)]
    dpi = 200
    fig_w = width_px / dpi
    fig_h = fig_w * (n - s) / (e - w)
    fig = plt.figure(figsize=(fig_w, fig_h), dpi=dpi)
    fig.patch.set_facecolor("#0c1118")
    pc = ccrs.PlateCarree()
    ax = fig.add_axes([0, 0, 1, 1], projection=pc)
    ax.set_extent([w, e, s, n], crs=pc)
    try:
        from PIL import Image
        rw, re_, rs, rn = RELIEF["box"]
        rel = np.asarray(Image.open(RELIEF["path"]).convert("L"))
        ax.imshow(rel, extent=[rw, re_, rs, rn], origin="upper", cmap="gray", vmin=0, vmax=255, transform=pc,
                  interpolation="lanczos", zorder=0)
    except Exception as ex:
        print("relief unavailable:", str(ex)[:80])
        ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#c9c9c9")
        ax.add_feature(cfeature.OCEAN.with_scale("50m"), facecolor="#4f4f4f")
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.45, edgecolor="#3b3b3b", alpha=0.55, zorder=1)
    ax.coastlines(resolution="50m", linewidth=0.5, color="#2b2b2b", alpha=0.8, zorder=1)
    # the wave height: smooth contours every 10 gpm
    up = 4
    fz = zoom(z, up, order=3)
    flo = np.linspace(lo[0], lo[-1], fz.shape[1])
    fla = np.linspace(la[0], la[-1], fz.shape[0])
    halo_l = [pe.withStroke(linewidth=2.4, foreground=(0.05, 0.08, 0.12, 0.55))]
    for sign, col in ((-1, "#6fd0f6"), (1, "#f2c14e")):
        lv = [x for x in range(10, 201, 10)]
        lv = sorted(sign * np.array(lv))
        cs = ax.contour(flo, fla, fz, levels=lv, colors=col, linewidths=1.25, linestyles="solid", transform=pc,
                        zorder=3)
        for c in cs.collections if hasattr(cs, "collections") else []:
            c.set_path_effects(halo_l)
        try:
            cs.set_path_effects(halo_l)
        except Exception:
            pass
        lab = ax.clabel(cs, levels=lv[::1], fmt=lambda x: f"{int(round(x))}".replace("-", "−"), fontsize=7.5,
                        inline=True, inline_spacing=3)
        for t in lab:
            t.set_fontfamily(fam)
            t.set_fontweight("bold")
            t.set_color(col)
            t.set_path_effects([pe.withStroke(linewidth=2.2, foreground="#10161d")])
    cz = ax.contour(flo, fla, fz, levels=[0], colors="#ffffff", linewidths=1.5, linestyles=[(0, (7, 3, 1.5, 3))],
                    transform=pc, zorder=3)
    try:
        cz.set_path_effects([pe.withStroke(linewidth=2.8, foreground=(0, 0, 0, 0.35))])
    except Exception:
        pass
    # the flow around every centre
    for kind, pts in _flow_arcs(zp, lat, lon, marks, extent):
        xs, ys = zip(*pts)
        head = "#86ccef" if kind == "L" else "#f3a06c"
        ax.plot(xs, ys, color="#e9edf1", linewidth=4.0, alpha=0.45, transform=pc, zorder=4, solid_capstyle="round")
        ax.plot(xs, ys, color="#2c333b", linewidth=2.1, transform=pc, zorder=4.1, solid_capstyle="round")
        k = max(1, len(pts) // 6)
        ax.annotate("", xy=pts[-1], xytext=pts[-1 - k], xycoords=pc._as_mpl_transform(ax),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.85,head_width=0.45", color=head, lw=1.2,
                                    mutation_scale=11, shrinkA=0, shrinkB=0,
                                    path_effects=[pe.withStroke(linewidth=2.4, foreground="#2c333b")]), zorder=4.2)
    # place names
    for name, y, x, kd in WAVE_PLACES:
        if not (w + 2 < x < e - 2 and s + 1 < y < n - 1):
            continue
        ax.text(x, y, en(name), transform=pc, ha="center", va="center", fontsize=7 if kd == "sea" else 7.5,
                fontfamily=fam, fontweight="normal", color="#d9dde2" if kd == "sea" else "#2a3036", alpha=0.75,
                path_effects=[pe.withStroke(linewidth=1.1, foreground=(0.23, 0.25, 0.27, 0.5) if kd == "sea"
                                            else (0.93, 0.94, 0.95, 0.5))],
                zorder=5)
    ax.plot([39.83], [21.42], marker="o", markersize=3.5, color="#ffffff", markeredgecolor="#111111",
            markeredgewidth=0.8, transform=pc, zorder=5)
    ax.text(40.35, 21.42, _rtl("مكة"), transform=pc, ha="left", va="center", fontsize=7, fontfamily=fam, fontweight="normal",
            color="#1b1f24", path_effects=[pe.withStroke(linewidth=1.2, foreground=(1, 1, 1, 0.6))], zorder=5)
    # the centres
    for kind, y, x, val in marks:
        if not (w + 1 < x < e - 1 and s + 1 < y < n - 1):
            continue
        col = "#ff6b57" if kind == "H" else "#7cc6f2"
        word = "High" if kind == "H" else "Low"
        ax.plot([x], [y], marker="o", markersize=5, color=col, markeredgecolor="#10161d", markeredgewidth=1.2,
                transform=pc, zorder=6)
        ax.text(x, y + 0.45, word, transform=pc, ha="center", va="bottom", fontsize=11, fontfamily=fam,
                fontweight="bold", color=col, path_effects=[pe.withStroke(linewidth=3.2, foreground="#10161d")],
                zorder=6)
        ax.text(x, y - 0.45, f"{val:+.0f}".replace("-", "−"), transform=pc, ha="center", va="top",
                fontsize=9.5, fontfamily=fam, fontweight="bold", color="#ffffff",
                path_effects=[pe.withStroke(linewidth=3, foreground="#10161d")], zorder=6)
    ax.spines["geo"].set_visible(False)
    _save_png(fig, path)


# the mid-level wave map since 3 Dec 2026 (Fahad: «الخطوط والأسهم كثيرة ومتراكبة، وأرقام المراكز فوق بعضها»): the
# wave height shaded softly (blue trough, orange ridge, nothing in between) over the dark relief, thin contours every
# 30 gpm only, one label per centre (centres closer than 8 degrees to a stronger one are not labelled), and the flow
# shown by three arrows around the strong centres only. Region: the Kingdom and the troughs that reach it.
WAVE_REGION = (10, 82, 8, 52)
import mapstyle as _ms  # noqa: E402
SCALES["wave"] = {"vmin": -100, "vmax": 100, "cols": [(round(k / 10, 2), __import__("matplotlib").colors.to_hex(__import__("matplotlib").colormaps["RdBu_r"](k / 10))) for k in range(11)],
                  "label": "Mid-level wave height (500 hPa, wavenumbers 4–8)",
                  "unit": "gpm", "ticks": [-100, -50, 0, 50, 100]}


def _wave_labels(marks, extent):
    w, e, s, n = extent
    ins = [m for m in marks if w + 1 < m[2] < e - 1 and s + 1 < m[1] < n - 1]
    ins.sort(key=lambda m: -abs(m[3]))
    keep = []
    for m in ins:
        if all(np.hypot((m[2] - k[2]) * np.cos(np.radians(m[1])), m[1] - k[1]) >= 8 for k in keep):
            keep.append(m)
    return keep


def _draw_waves_dark(path, zp, fx, fy, lat, lon, extent, marks, width_px=1400):
    """see above; extent is ignored (WAVE_REGION), fx, fy kept in the signature"""
    import mapstyle
    import cartopy.crs as ccrs
    from scipy.ndimage import zoom
    from matplotlib import patheffects as pe
    ext = WAVE_REGION
    w, e, s, n = ext
    pc = ccrs.PlateCarree()
    fig, ax = mapstyle.frame(ext, width_px, relief=True)
    mapstyle.shade(ax, zp, lat, lon, 100.0)
    j = (lat >= s - 3) & (lat <= n + 3)
    i = (lon >= w - 3) & (lon <= e + 3)
    la, lo = lat[j], lon[i]
    z = zp[np.ix_(j, i)]
    fz = zoom(z, 4, order=3)
    flo = np.linspace(lo[0], lo[-1], fz.shape[1])
    fla = np.linspace(la[0], la[-1], fz.shape[0])
    for lv, col in (([-v for v in range(150, 0, -30)], "#9fd0ff"), (list(range(30, 151, 30)), "#ffb36b")):
        ax.contour(flo, fla, fz, levels=lv, colors=col, linewidths=1.0, alpha=0.55, transform=pc, zorder=3)
    ax.contour(flo, fla, fz, levels=[0], colors="#ffffff", linewidths=0.8, alpha=0.45, linestyles=[(0, (5, 3))],
               transform=pc, zorder=3)
    labs = _wave_labels(marks, ext)
    mapstyle.overlay(ax, avoid=[(m[2], m[1] + 1.6) for m in labs])
    # the flow around the strong centres: one ring of three arrows each
    strong = [m for m in marks if abs(m[3]) >= 35]
    for kind, pts in _flow_arcs(zp, lat, lon, strong, ext, rings_of=lambda v: [(6.0, 3)]):
        if len(pts) < 8:
            continue
        xs, ys = zip(*pts)
        col = "#bfe0ff" if kind == "L" else "#ffd2a6"
        ax.plot(xs, ys, color=col, linewidth=1.6, alpha=0.8, transform=pc, zorder=7, solid_capstyle="round")
        k = max(1, len(pts) // 6)
        ax.annotate("", xy=pts[-1], xytext=pts[-1 - k], xycoords=pc._as_mpl_transform(ax),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.7,head_width=0.38", color=col, lw=1.6, alpha=0.9,
                                    mutation_scale=14, shrinkA=0, shrinkB=0), zorder=7)
    fp, fb = mapstyle.fonts()
    for kind, y, x, val in labs:
        col = "#7fc0ff" if kind == "L" else "#ff9a4d"
        ax.plot([x], [y], marker="o", markersize=6, color=col, markeredgecolor="#0b0e12", markeredgewidth=1.2,
                transform=pc, zorder=9)
        ax.text(x, y + 1.0, f"{'L' if kind == 'L' else 'H'}  {val:+.0f}".replace("-", "−"), transform=pc, ha="center",
                va="bottom", fontproperties=fb, fontsize=13, color="#0b0e12", zorder=9,
                bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.6", fc=col, ec="none", alpha=0.95))
    for name, y, x, kd in WAVE_PLACES:
        if kd != "sea" or not (w + 2 < x < e - 2 and s + 1 < y < n - 1):
            continue
        ax.text(x, y, en(name), transform=pc, ha="center", va="center", fontsize=9, fontproperties=fp,
                color="#aeb7c1", alpha=0.6, zorder=4)
    mapstyle.save(fig, path)

# Fahad 11 Dec 2026 night («حتى الاخدود على طبقة 500 لا زالت الاحمر والازرق»): the paper alone, the troughs dashed and
# the ridges solid in ink, no red/blue shading (as the jet map); False brings the RdBu shading back
WAVE_PAPER = False
WAVE_INK = "#2b2b2b"


def draw_waves(path, zp, fx, fy, lat, lon, extent, marks, width_px=1400, ext=None, vmax=None, title=None, day=None,
               src="GFS"):
    import mapid
    if mapid.ON and os.path.basename(path).startswith("wave_"):
        # our identity (Fahad 17 Dec 2026: «كلها بنفس الهوية الجديدة حتى موجات روسبي في الطبقة المتوسطة»)
        return mapid.midwave(path, zp, lat, lon, marks, ext or WAVE_REGION, vmax or SCALES["wave"]["vmax"],
                             day=day, src=src)
    """the mid-level wave map on Dr. Khalid's light paper with the Kelvin/Rossby colours (Fahad, 11 Dec 2026: «غير
    ألوان موجات روسبي بنفس ألوان كلفن وروسبي، الأحمر والأزرق»): blue troughs, red ridges (RdBu), thin coloured
    contours, black coasts, the flow arrows around the strong centres, L/H boxes. extent ignored (WAVE_REGION)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from matplotlib.colors import Normalize
    from scipy.ndimage import zoom
    import lowwarm as lw
    ext = ext or WAVE_REGION
    w, e, s, n = ext
    pc = ccrs.PlateCarree()
    dpi = 200
    fw = width_px / dpi
    fig = plt.figure(figsize=(fw, fw * (n - s) / (e - w)), dpi=dpi, facecolor=lw.PAPER)
    ax = fig.add_axes([0, 0, 1, 1], projection=pc)
    ax.set_extent([w, e, s, n], crs=pc)
    ax.set_facecolor(lw.PAPER)
    j = (lat >= s - 3) & (lat <= n + 3)
    i = (lon >= w - 3) & (lon <= e + 3)
    la, lo = lat[j], lon[i]
    z = zp[np.ix_(j, i)]
    o = np.argsort(la)
    la, z = la[o], z[o]
    fz = zoom(z, 4, order=3)
    flo = np.linspace(lo[0], lo[-1], fz.shape[1])
    fla = np.linspace(la[0], la[-1], fz.shape[0])
    vmax = vmax or SCALES["wave"]["vmax"]
    if WAVE_PAPER:   # the plain paper: cream land, pale sea, the waves as ink lines only
        ax.set_facecolor("#dde9f2")
        ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#f3ecd3", edgecolor="none", zorder=0)
        lvn = [v for v in range(-150, 0, 30)]
        lvp = [v for v in range(30, 151, 30)]
        ax.contour(flo, fla, fz, levels=lvn, colors=WAVE_INK, linewidths=[1.5 if v <= -60 else .9 for v in lvn],
                   linestyles=[(0, (5, 3))], alpha=.85, transform=pc, zorder=2)
        ax.contour(flo, fla, fz, levels=lvp, colors=WAVE_INK, linewidths=[1.5 if v >= 60 else .9 for v in lvp],
                   alpha=.7, transform=pc, zorder=2)
    else:
        ax.imshow(np.clip(fz, -vmax, vmax), extent=[flo[0], flo[-1], fla[0], fla[-1]], origin="lower",
                  cmap=plt.get_cmap("RdBu_r"), norm=Normalize(-vmax, vmax), interpolation="bilinear", transform=pc,
                  zorder=1)
        ax.contour(flo, fla, fz, levels=[v for v in range(-150, 151, 30) if v], colors="white", linewidths=.6,
                   alpha=.6, transform=pc, zorder=2)
        ax.contour(flo, fla, fz, levels=[0], colors="#555", linewidths=.6, alpha=.6, linestyles=[(0, (5, 3))],
                   transform=pc, zorder=2)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), edgecolor="#555", linewidth=.35, alpha=.6, zorder=3)
    ax.coastlines("50m", lw=.55, color="#111", zorder=4)
    gx = 10 if e - w <= 90 else 30
    xs_ = [x for x in range(int(np.ceil(w / gx)) * gx, int(e) + 1, gx) if w < x < e]
    ys_ = [y for y in range(10, 81, 10) if s < y < n]
    for x in xs_:
        ax.plot([x, x], [s, n], color=lw.GRID, lw=.35, alpha=.7, transform=pc, zorder=3)
    for y in ys_:
        ax.plot([w, e], [y, y], color=lw.GRID, lw=.35, alpha=.7, transform=pc, zorder=3)
    fp, fb = lw._fonts()
    for x in xs_:
        ax.text(x, s + .4, f"{abs(x)}°{'E' if x >= 0 else 'W'}", transform=pc, ha="center", va="bottom",
                fontproperties=fb, fontsize=7.5, color=lw.MUTED, zorder=6)
    if title:
        ax.text(w + 1, n - 1, title, transform=pc, ha="left", va="top", fontproperties=fb, fontsize=9, color=lw.INK,
                zorder=10, bbox=dict(boxstyle="round,pad=0.3", fc=lw.PAPER, ec="none", alpha=.85))
    for y in ys_:
        ax.text(w + .4, y, f"{y}°N", transform=pc, ha="left", va="center", fontproperties=fb, fontsize=7.5,
                color=lw.MUTED, zorder=6)
    labs = _wave_labels(marks, ext)
    strong = [m for m in marks if abs(m[3]) >= 35]
    for kind, pts in _flow_arcs(zp, lat, lon, strong, ext, rings_of=lambda v: [(6.0, 3)]):
        if len(pts) < 8:
            continue
        xs, ys = zip(*pts)
        col = WAVE_INK if WAVE_PAPER else ("#13305e" if kind == "L" else "#7a0f12")
        ax.plot(xs, ys, color=col, linewidth=1.5, alpha=.85, transform=pc, zorder=7, solid_capstyle="round")
        k = max(1, len(pts) // 6)
        ax.annotate("", xy=pts[-1], xytext=pts[-1 - k], xycoords=pc._as_mpl_transform(ax),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.7,head_width=0.38", color=col, lw=1.5, alpha=.9,
                                    mutation_scale=14, shrinkA=0, shrinkB=0), zorder=7)
    for kind, y, x, val in labs:
        col = WAVE_INK if WAVE_PAPER else ("#2a568f" if kind == "L" else "#b2301f")
        ax.plot([x], [y], marker="o", markersize=6, color="white", markeredgecolor=col, markeredgewidth=1.6,
                transform=pc, zorder=9)
        ax.text(x, y + 1.0, f"{'L' if kind == 'L' else 'H'}  {val:+.0f}".replace("-", "−"), transform=pc, ha="center",
                va="bottom", fontproperties=fb, fontsize=13, color="white", zorder=9,
                bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.6", fc=col, ec="none", alpha=.95))
    for name, y, x, kd in WAVE_PLACES:
        if kd != "sea" or not (w + 2 < x < e - 2 and s + 1 < y < n - 1):
            continue
        ax.text(x, y, en(name), transform=pc, ha="center", va="center", fontsize=9, fontproperties=fp,
                color="#33404d", alpha=.7, zorder=5)
    ax.spines["geo"].set_visible(False)
    lw._save(fig, path)
    plt.close(fig)

# ------------------------------------------------------------------ the card style (Fahad, 19 Nov 2026: «الصور مع
# الشرح جميلة جدا عملية اجعلها هكذا»): a dark box top right with the title, the model, the day and hour in Makkah time
# and an explanation line; cities with their names; a dark legend box bottom left with a caption over the colour bar.
CARD_BG = (0.06, 0.08, 0.11, 0.86)
CARD_INK, CARD_MUTED = "#eef2f6", "#b9c3cd"
# the light paper for the card maps too (Fahad, 11 Dec 2026 night: «التبويبات وخرائطه بشكلها الجديد»): a paper
# legend box with dark ink, dark names with a paper halo; False brings the dark card back
CARD_LIGHT = True
if CARD_LIGHT:
    CARD_BG = (0.98, 0.973, 0.953, 0.92)
    CARD_INK, CARD_MUTED = "#1d1d1d", "#5f6670"
CARD_CITIES = ["عرعر", "سكاكا", "تبوك", "حائل", "بريدة", "الرياض", "الدمام", "الأحساء", "المدينة", "ينبع", "جدة", "مكة",
               "الطائف", "الباحة", "أبها", "نجران", "جازان", "وادي الدواسر"]
AR_DIG = str.maketrans("0123456789.-", "٠١٢٣٤٥٦٧٨٩٫−")
WEEK_AR = ["الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MONTH_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
HOUR_AR = {0: "منتصف الليل", 3: "الساعة ٣ فجرًا", 6: "الساعة ٦ صباحًا", 9: "الساعة ٩ صباحًا", 11: "الساعة ١١ صباحًا",
           12: "الساعة ١٢ ظهرًا", 13: "الساعة ١ ظهرًا", 15: "الساعة ٣ عصرًا", 18: "الساعة ٦ مساءً", 21: "الساعة ٩ ليلًا"}


# ---- every word on the pictures in English (Fahad, 29 Nov 2026: «أريد بيانات الخرائط كلها باللغة الانجليزية»): the
# names stay Arabic in the data (the page and report sentences use them) and are turned into English where drawn
EN = {
    "أبها": "Abha", "أبوظبي": "Abu Dhabi", "أديس أبابا": "Addis Ababa", "أستراليا": "Australia", "أسمرة": "Asmara",
    "أسوان": "Aswan", "أفريقيا": "Africa", "أفغانستان": "Afghanistan", "أمريكا الجنوبية": "South America",
    "أملج": "Umluj", "إثيوبيا": "Ethiopia", "إيران": "Iran", "الأحساء": "Al-Ahsa", "الاستواء": "Equator",
    "خط الاستواء": "Equator", "الباحة": "Al-Baha", "البحر الأحمر": "Red Sea", "البحر الأسود": "Black Sea",
    "البحر المتوسط": "Mediterranean", "البصرة": "Basra", "الجبيل": "Jubail", "الجزيرة العربية": "Arabia",
    "الجعرانة": "Al-Ji'ranah", "الجموم": "Al-Jumum", "الجوف": "Al-Jouf", "الحديدة": "Hodeidah",
    "الحناكية": "Al-Hanakiyah", "الحوية": "Al-Hawiyah", "الخرج": "Al-Kharj", "الخرطوم": "Khartoum",
    "الخليج العربي": "Arabian Gulf", "الدمام": "Dammam", "الدوادمي": "Dawadmi", "الرياض": "Riyadh",
    "الزيمة": "Az-Zaymah", "السودان": "Sudan", "السيل": "As-Sail", "السيل الصغير": "As-Sail As-Saghir",
    "السيل الكبير": "As-Sail Al-Kabir", "الشرائع": "Ash-Sharai", "الشفا": "Ash-Shafa", "الشقيق": "Ash-Shuqaiq",
    "الطائف": "Taif", "العراق": "Iraq", "العرفاء": "Al-Urafa", "العلا": "AlUla", "الغردقة": "Hurghada",
    "القاهرة": "Cairo", "القرشيات": "Al-Qurashiyat", "القريات": "Al-Qurayyat", "القنفذة": "Al-Qunfudhah",
    "الكامل": "Al-Kamil", "الكويت": "Kuwait", "الليث": "Al-Lith", "المحيط الأطلسي": "Atlantic Ocean",
    "المحيط الهادي": "Pacific Ocean", "المحيط الهندي": "Indian Ocean", "المدينة": "Madinah", "المضيق": "Al-Madiq",
    "المكلا": "Mukalla", "الهدا": "Al-Hada", "الهند": "India", "الوجه": "Al-Wajh", "الوهيط": "Al-Wuhait",
    "اليمن": "Yemen", "باكستان": "Pakistan", "بحر العرب": "Arabian Sea", "بحر قزوين": "Caspian Sea",
    "بحرة": "Bahrah", "بريدة": "Buraydah", "بغداد": "Baghdad", "بورتسودان": "Port Sudan", "بيشة": "Bisha",
    "تبوك": "Tabuk", "تركيا": "Turkey", "تيماء": "Tayma", "جازان": "Jazan", "جدة": "Jeddah", "حائل": "Hail",
    "حاذة": "Hadhah", "حرة رهاط": "Harrat Rahat", "حرة شمنصير": "Harrat Shamnasir", "حفر الباطن": "Hafr Al-Batin",
    "حقل": "Haql", "خليج البنغال": "Bay of Bengal", "خليج عدن": "Gulf of Aden", "خيبر": "Khaybar",
    "دار السلام": "Dar es Salaam", "دلهي": "Delhi", "رابغ": "Rabigh", "رفحاء": "Rafha", "رهاط": "Rahat",
    "سقطرى": "Socotra", "سكاكا": "Sakaka", "سيئون": "Seiyun", "شرورة": "Sharurah",
    "شمال البحر الأحمر": "Northern Red Sea", "صبيا": "Sabya", "صنعاء": "Sanaa", "ضباء": "Duba", "طريف": "Turaif",
    "طهران": "Tehran", "عدن": "Aden", "عرعر": "Arar", "عرفة": "Arafat", "عشيرة": "Ushayrah", "عمّان": "Amman",
    "عنيزة": "Unaizah", "قيا": "Qiya", "كابل": "Kabul", "كراتشي": "Karachi", "كولومبو": "Colombo", "ليبيا": "Libya",
    "ماليه": "Male", "محايل": "Muhayil", "مدركة": "Mudrikah", "مسقط": "Muscat", "مصر": "Egypt", "مقديشو": "Mogadishu",
    "مكة": "Makkah", "مومباي": "Mumbai", "ميسان": "Maysan", "نجران": "Najran", "نيروبي": "Nairobi",
    "وادي الدواسر": "Wadi Al-Dawasir", "وادي ملكان": "Wadi Malkan", "ينبع": "Yanbu",
    "الأمريكي": "GFS", "الأوروبي": "ECMWF",
    # units and marker names
    "مليون م²/ث": "10⁶ m²/s", "٪": "%", "متر": "m", "ملم في اليوم": "mm/day", "متر جيوديناميكي": "gpm",
    "×١٠⁻⁵ /ث": "×1e-5 /s", "جول/كجم": "J/kg", "م/ث": "m/s", "°م": "°C",
    "النهر يبلغ الحجاز": "River reaches the Hijaz",
    "مركز التذبذب": "MJO centre", "الحدث الدافئ": "Warm event", "الحدث البارد": "Cold event",
}
MONTH_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEK_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
EN_MISSING = set()
# Fahad, 29 Nov 2026 (later): «أسماء المدن والدول في الخرائط لا خلها بالعربي»: the names of places stay Arabic; only
# the map's data (titles, keys, units, dates, marks) are English
PLACE_AR = {k for k in list(EN)[:list(EN).index("الأمريكي")]}


def en(text):
    """the English of a name or label drawn on a picture; one not in EN is kept (and noted) so nothing is lost"""
    t = str(text)
    if t in PLACE_AR:
        return _rtl(t)
    if t in EN:
        return EN[t]
    if any("\u0600" <= c <= "\u06ff" for c in t):
        EN_MISSING.add(t)
        return _rtl(t)
    return t


def num_en(x, nd=0):
    """«1,200», «-3.5» (a true minus) for the pictures"""
    s = f"{x:,.{nd}f}" if nd else f"{int(round(x)):,}"
    return s.replace("-", "−")


def en_day(d):
    """«Nov 29» for a date"""
    return f"{MONTH_EN[d.month - 1]} {d.day}"


def when_en(d, hour):
    """«Thu Nov 19, 15:00 Makkah» for a date and a Makkah hour"""
    return f"{WEEK_EN[d.weekday()]} {MONTH_EN[d.month - 1]} {d.day}, {int(hour):02d}:00 Makkah time"


def ar_num(x, nd=0):
    """a number in Arabic digits; a minus kept in front of the digits"""
    s = f"{x:.{nd}f}" if nd else f"{int(round(x))}"
    neg = s.startswith("-")
    s = s.lstrip("-").translate(AR_DIG)
    return ("‎−" + s) if neg and s.strip("٠٫") else s


def when_ar(d, hour):
    """«الخميس ١٩ نوفمبر، الساعة ٣ عصرًا بتوقيت مكة» for a date and a Makkah hour"""
    return f"{WEEK_AR[d.weekday()]} {ar_num(d.day)} {MONTH_AR[d.month - 1]}، {HOUR_AR.get(hour, 'الساعة ' + ar_num(hour))} بتوقيت مكة"


def city_points(names=None):
    keep = names or CARD_CITIES
    return [c for c in SAUDI_CITIES if c[0] in keep]


def card_cities(ax, transform=None, names=None, fontsize=None, skip=()):
    """white dots and soft light names with a dark halo, readable on any colour of the map"""
    from matplotlib import patheffects as pe
    fam = _ar_font()
    fs = fontsize or ax.figure.get_figwidth() * 1.2
    kw = {"transform": transform} if transform is not None else {}
    halo = [pe.withStroke(linewidth=1.5, foreground=(0.05, 0.07, 0.09, 0.7))]   # softer (Fahad, 23 Nov 2026)
    dot, dot_e, ink = "#dfe5ea", "#0c1118", "#cfd7de"
    if CARD_LIGHT:
        halo = [pe.withStroke(linewidth=1.8, foreground=(0.98, 0.973, 0.953, 0.8))]
        dot, dot_e, ink = "#ffffff", "#1d1d1d", "#1d1d1d"
    gap = 0.22
    for name, la, lo, where, _ in city_points(names):
        if name in skip:
            continue
        ax.plot(lo, la, marker="o", markersize=fs * 0.30, color=dot, markeredgecolor=dot_e,
                markeredgewidth=0.5, zorder=8, **kw)
        dx, dy, ha, va = {"n": (0, gap, "center", "bottom"), "s": (0, -gap, "center", "top"),
                          "e": (gap, 0, "left", "center"), "w": (-gap, 0, "right", "center")}[where]
        ax.text(lo + dx, la + dy, en(name), ha=ha, va=va, fontsize=fs * 0.92, color=ink, family=fam,
                fontweight="normal", path_effects=halo, zorder=8, **kw)


TITLE_BOX = False   # Fahad, 28 Nov 2026: no title box over any map


def card_frame(fig, title, when, lines=(), legend=None):
    """the title box (top right) and the legend box (bottom left) over the whole figure.
    legend = {"cols": [(p, colour)], "vmin", "vmax", "ticks", "caption", "fmt": callable}"""
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.colors import LinearSegmentedColormap, to_rgba
    fam = _ar_font()
    W, H = fig.get_size_inches() * fig.dpi
    base = fig.get_figwidth() * 1.45          # 10 pt on a 7-inch (1400 px) map
    r = fig.canvas.get_renderer()
    # ---- title box: REMOVED from every map (Fahad, 28 Nov 2026, circling it: «احذفها من كل الخرائط»); the page card
    # already shows the map's name, day, hour and reading. Only the legend box stays.
    m, pad = 14, base * 1.1
    if not TITLE_BOX:
        title, when, lines = None, None, ()
    x0 = 1 - (m + pad) / W
    y = 1 - (m + pad) / H
    texts = []
    # the page card already carries the map's name (Fahad, 20 Nov 2026: «لا تعيد تكرار ما هو موجود»): the box keeps
    # the model, the day and hour, and the day's own reading
    if title and " — " in title:
        title = title.split(" — ", 1)[1].strip()
    rows = [(title, base, CARD_INK, "semibold"), (when, base * 0.86, CARD_INK, "normal")] if TITLE_BOX else []
    rows += [(t, base * 0.8, CARD_MUTED, "normal") for t in lines if t]
    for k, (t, fs, col, wt) in enumerate(rows):
        tx = fig.text(x0, y, _rtl(t), ha="right", va="top", fontsize=fs, color=col, family=fam, fontweight=wt, zorder=20)
        texts.append(tx)
        y -= (tx.get_window_extent(r).height + fs * (1.0 if k == 0 else 0.7)) / H
    bbs = [t.get_window_extent(r) for t in texts]
    left = min(b.x0 for b in bbs) - pad if bbs else 0
    bottom = min(b.y0 for b in bbs) - pad * 0.8 if bbs else 0
    if bbs:
        fig.patches.append(FancyBboxPatch((left / W, bottom / H), (W - m - left) / W, (H - m - bottom) / H,
                                          boxstyle="round,pad=0,rounding_size=0.008", transform=fig.transFigure,
                                          fc=CARD_BG, ec=(0, 0, 0, 0.12) if CARD_LIGHT else (1, 1, 1, 0.06), lw=0.6, zorder=19))
    # ---- legend box
    if legend:
        lw_, lh = 0.40, 0.065 * W / H
        lx, ly = m / W, m / H
        fig.patches.append(FancyBboxPatch((lx, ly), lw_, lh, boxstyle="round,pad=0,rounding_size=0.008",
                                          transform=fig.transFigure, fc=CARD_BG,
                                          ec=(0, 0, 0, 0.12) if CARD_LIGHT else (1, 1, 1, 0.06), lw=0.6, zorder=19))
        cap = fig.text(lx + lw_ / 2, ly + lh * 0.80, en(legend["caption"]), ha="center", va="center",
                       fontsize=base * 0.78, color=CARD_MUTED, family=fam, zorder=21)
        cw = cap.get_window_extent(r).width
        if cw > lw_ * W * 0.94:          # a long caption shrinks to fit inside its box
            cap.set_fontsize(base * 0.78 * lw_ * W * 0.94 / cw)
        bx = fig.add_axes([lx + lw_ * 0.07, ly + lh * 0.40, lw_ * 0.86, lh * 0.18], zorder=21)
        cm = LinearSegmentedColormap.from_list("lg", [(p, to_rgba(c)) for p, c in legend["cols"]], N=256)
        bx.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap=cm, vmin=0, vmax=1, extent=[0, 1, 0, 1])
        bx.set_axis_off()
        fmt = legend.get("fmt") or num_en
        v0, v1 = legend["vmin"], legend["vmax"]
        for t in legend["ticks"]:
            px = lx + lw_ * 0.07 + lw_ * 0.86 * (t - v0) / (v1 - v0)
            fig.text(px, ly + lh * 0.17, fmt(t), ha="center", va="center", fontsize=base * 0.72, color=CARD_INK,
                     family=fam, zorder=21)
            fig.add_artist(__import__("matplotlib").lines.Line2D([px, px], [ly + lh * 0.33, ly + lh * 0.40],
                                                                 color=CARD_MUTED, lw=0.6, transform=fig.transFigure,
                                                                 zorder=21))


def nearest_vals(field, lat, lon, names=None, radius=0.0, mode="mean"):
    """{city: value} read off a lat x lon field at each card city (max/min/mean within radius deg)"""
    out = {}
    for name, la, lo, _, _ in city_points(names):
        if radius:
            j = np.abs(lat - la) <= radius
            i = np.abs(lon - lo) <= radius
            sub = field[np.ix_(j, i)]
            if not sub.size:
                continue
            out[name] = float({"max": np.nanmax, "min": np.nanmin, "mean": np.nanmean}[mode](sub))
        else:
            out[name] = float(field[int(np.argmin(np.abs(lat - la))), int(np.argmin(np.abs(lon - lo)))])
    return out


def ar_list(names, n=6):
    names = list(names)[:n]
    if len(names) <= 1:
        return "".join(names)
    return "، ".join(names[:-1]) + " و" + names[-1]
