"""One dark style for the oscillation page's regional maps (Fahad, 3 Dec 2026: «نفذها كلها»: the isolated MJO
component, the mid-level Rossby waves and the low-level warm event made nicer, easier and more practical to read):

- the page's own dark background (#171717), so the picture sits in the card without a light frame;
- one diverging scale for all of them: a dark, see-through middle (nothing to say: the land and sea show through),
  growing to a bright blue at one end and a bright orange at the other, so the eye goes straight to the signal;
- the region around the Arabian Peninsula only (the whole picture fits the phone's width), the Kingdom's outline
  drawn in white over faint coasts and borders, a few cities in Arabic;
- nothing written over the map but place names and the centres' values: the title, the verdict line and the colour
  key are on the page, in the same place in every card.
"""
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BG = "#171717"
SEA, LAND = "#161b21", "#2e3237"
COAST, BORDER, KSA = "#9aa3ad", "#5d646c", "#c9d0d8"
INK, MUTED = "#e9edf1", "#8d96a0"
# blue end .. see-through middle .. orange end (colour, alpha) by position 0..1
DIV = [(0.00, "#9fd0ff", 1.0), (0.14, "#4f9bf0", .96), (0.30, "#2f63b0", .86), (0.44, "#22385a", .45),
       (0.50, "#1c1f23", 0.0), (0.56, "#5a3420", .45), (0.70, "#b9501f", .86), (0.86, "#ef7a2c", .96),
       (1.00, "#ffc46b", 1.0)]
# for the noisier low-level fields: a narrower see-through middle, so the zero line does not draw dark rims
DIV_NARROW = [(0.00, "#9fd0ff", 1.0), (0.14, "#4f9bf0", .96), (0.32, "#2f63b0", .88), (0.46, "#2a4a78", .55),
              (0.50, "#1c1f23", 0.0), (0.54, "#7a4426", .55), (0.68, "#b9501f", .88), (0.86, "#ef7a2c", .96),
              (1.00, "#ffc46b", 1.0)]
# the same for rain (brown less, green more)
DIV_RAIN = [(0.00, "#f0b468", 1.0), (0.14, "#d2873a", .96), (0.30, "#94561f", .86), (0.44, "#4d3220", .45),
            (0.50, "#1c1f23", 0.0), (0.56, "#1f4a33", .45), (0.70, "#2f8f57", .86), (0.86, "#4fc77f", .96),
            (1.00, "#a8f0b9", 1.0)]
# Dr. Khalid's light paper (Fahad, 11 Dec 2026: «ارسم خرائطنا بنفس ألوان الدكتور»): cream land, pale blue sea, black
# coasts, dark ink; the same meaning of the colours (blue cold / below, orange warm / above), clear middle.
# LIGHT = False brings the 3 Dec dark style back.
LIGHT = True
DARK = dict(BG=BG, SEA=SEA, LAND=LAND, COAST=COAST, BORDER=BORDER, INK=INK, MUTED=MUTED)
if LIGHT:
    BG, SEA, LAND = "#faf8f3", "#dde9f2", "#f3ecd3"
    COAST, BORDER, KSA = "#111111", "#6d6d6d", "#333333"
    INK, MUTED = "#1d1d1d", "#5f6670"
DIV_L = [(0.00, "#0b1f45", 1.0), (0.14, "#1f4f8f", .95), (0.30, "#4f86c3", .85), (0.44, "#a9c6e3", .55),
         (0.50, "#ffffff", 0.0), (0.56, "#f3c9a2", .55), (0.70, "#e0813f", .85), (0.86, "#c0461b", .95),
         (1.00, "#6e1a0b", 1.0)]
DIV_NARROW_L = [(0.00, "#0b1f45", 1.0), (0.14, "#1f4f8f", .95), (0.32, "#4f86c3", .88), (0.46, "#a9c6e3", .6),
                (0.50, "#ffffff", 0.0), (0.54, "#f3c9a2", .6), (0.68, "#e0813f", .88), (0.86, "#c0461b", .95),
                (1.00, "#6e1a0b", 1.0)]
DIV_RAIN_L = [(0.00, "#6b3a12", 1.0), (0.14, "#a5652a", .95), (0.30, "#d29a5c", .85), (0.44, "#ecd2ad", .55),
              (0.50, "#ffffff", 0.0), (0.56, "#b9e0c2", .55), (0.70, "#4fae6e", .85), (0.86, "#1f7a43", .95),
              (1.00, "#0b4422", 1.0)]


def _l(div):
    """the light twin of a dark scale"""
    if not LIGHT:
        return div
    return {id(DIV): DIV_L, id(DIV_NARROW): DIV_NARROW_L, id(DIV_RAIN): DIV_RAIN_L}.get(id(div), div)


CITIES = [("مكة", 21.42, 39.83, "e"), ("الرياض", 24.71, 46.68, "e"), ("المدينة", 24.47, 39.61, "w"),
          ("جدة", 21.54, 39.17, "w"), ("الدمام", 26.43, 50.10, "e"), ("أبها", 18.22, 42.50, "e"),
          ("تبوك", 28.38, 36.57, "w"), ("حائل", 27.52, 41.69, "e")]


def stops(div=DIV):
    """the scale for the page's colour key (solid colours: the key sits on the dark card)"""
    return [(p, c) for p, c, _ in _l(div)]


def cmap(div=DIV):
    from matplotlib.colors import LinearSegmentedColormap, to_rgb
    return LinearSegmentedColormap.from_list("darkdiv", [(p, (*to_rgb(c), a)) for p, c, a in _l(div)], N=512)


def fonts():
    from matplotlib import font_manager as fm
    return (fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-SemiBold.ttf")),
            fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-Bold.ttf")))


def frame(extent, width_px=1400, dpi=200, relief=False, base=True):
    """a figure the shape of the extent (west, east, south, north), the map filling it, dark land and sea"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    w, e, s, n = extent
    fw = width_px / dpi
    fig = plt.figure(figsize=(fw, fw * (n - s) / (e - w)), dpi=dpi)
    fig.patch.set_facecolor(BG)
    pc = ccrs.PlateCarree()
    ax = fig.add_axes([0, 0, 1, 1], projection=pc)
    ax.set_extent([w, e, s, n], crs=pc)
    if not base:                            # a see-through overlay of the same frame
        fig.patch.set_alpha(0)
        ax.patch.set_alpha(0)
        ax.spines["geo"].set_visible(False)
        return fig, ax
    ax.set_facecolor(SEA)
    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor=LAND, edgecolor="none", zorder=0)
    if relief:
        try:
            from PIL import Image
            import figures
            rw, re_, rs, rn = figures.RELIEF["box"]
            rel = np.asarray(Image.open(figures.RELIEF["path"]).convert("L")).astype(float)
            from matplotlib.colors import LinearSegmentedColormap
            cm = LinearSegmentedColormap.from_list("rel", ["#101317", "#15191e", "#2b2e33", "#3b3e43"] if not LIGHT
                                                   else ["#cfc6ad", "#e2dbc4", "#efe8d3", "#f6f1e2"])
            ax.imshow(rel, extent=[rw, re_, rs, rn], origin="upper", cmap=cm, vmin=40, vmax=230, transform=pc,
                      interpolation="lanczos", zorder=0.5)
        except Exception as ex:  # noqa: BLE001
            print("relief unavailable:", str(ex)[:80])
    ax.spines["geo"].set_visible(False)
    return fig, ax


def shade(ax, field, lat, lon, vmax, div=DIV, up=4):
    """the field smooth, on the see-through diverging scale; lat descending or ascending, lon 0..359 or a sub-range"""
    import cartopy.crs as ccrs
    from scipy.ndimage import zoom
    from matplotlib.colors import Normalize
    w, e, s, n = ax.get_extent(ccrs.PlateCarree())
    la, f = (lat, field) if lat[0] > lat[-1] else (lat[::-1], field[::-1])
    lo = np.asarray(lon, float)
    j = (la >= s - 4) & (la <= n + 4)
    i = (lo >= w - 4) & (lo <= e + 4)
    f = np.nan_to_num(f[np.ix_(j, i)])
    la, lo = la[j], lo[i]
    fine = zoom(f, up, order=3)
    d_la, d_lo = abs(la[1] - la[0]), abs(lo[1] - lo[0])
    ext = [lo[0] - d_lo / 2, lo[-1] + d_lo / 2, la[-1] - d_la / 2, la[0] + d_la / 2]
    return ax.imshow(np.clip(fine, -vmax, vmax), extent=ext, origin="upper", cmap=cmap(div),
                     norm=Normalize(-vmax, vmax), interpolation="bilinear", transform=ccrs.PlateCarree(), zorder=1)


_KSA = []


def ksa_geom():
    if not _KSA:
        try:
            import cartopy.io.shapereader as shp
            rd = shp.Reader(shp.natural_earth("50m", "cultural", "admin_0_countries"))
            _KSA.append(next(r.geometry for r in rd.records() if r.attributes.get("ADM0_A3") == "SAU"))
        except Exception as ex:  # noqa: BLE001
            print("Kingdom outline unavailable:", str(ex)[:80])
            _KSA.append(None)
    return _KSA[0]


def overlay(ax, cities=False, grid=True, avoid=()):   # no city names (Fahad, 3 Dec 2026: «احذف اسماء المدن»)
    """coasts, borders, the Kingdom in white, a faint 10 degree grid with small labels, a few cities"""
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from matplotlib import patheffects as pe
    pc = ccrs.PlateCarree()
    w, e, s, n = ax.get_extent(pc)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.6, edgecolor=BORDER, alpha=0.85, zorder=5)
    ax.coastlines(resolution="50m", linewidth=0.6 if LIGHT else 0.8, color=COAST, alpha=0.9 if LIGHT else 0.8, zorder=5)
    # no Kingdom outline (Fahad, 3 Dec 2026: «أي خريطة ... حدود للمملكة بيضاء ... احذفها»): its borders are drawn like the others
    fp, fb = fonts()
    if grid:
        for x in range(int(np.ceil(w / 10) * 10), int(e) + 1, 10):
            ax.plot([x, x], [s, n], color="#000000" if LIGHT else "#ffffff", alpha=0.1 if LIGHT else 0.06, linewidth=0.5, transform=pc, zorder=4)
            ax.text(x + 0.3, s + 0.35, f"{x}°E", transform=pc, fontproperties=fp, fontsize=8, color=MUTED,
                    alpha=0.8, ha="left", va="bottom", zorder=7)
        for y in range(int(np.ceil(s / 10) * 10), int(n) + 1, 10):
            ax.plot([w, e], [y, y], color="#000000" if LIGHT else "#ffffff", alpha=(0.2 if y == 0 else 0.1) if LIGHT else (0.12 if y == 0 else 0.06), linewidth=0.5, transform=pc,
                    zorder=4)
            ax.text(w + 0.3, y + 0.3, "Eq" if y == 0 else f"{abs(y)}°{'N' if y > 0 else 'S'}", transform=pc,
                    fontproperties=fp, fontsize=8, color=MUTED, alpha=0.8, ha="left", va="bottom", zorder=7)
    if cities:
        import figures
        halo = [pe.withStroke(linewidth=2.6, foreground=(1, 1, 1, 0.8) if LIGHT else (0, 0, 0, 0.75))]
        for name, y, x, side in CITIES:
            if not (w < x < e and s < y < n):
                continue
            if any(abs(x - ax_) < 6 and abs(y - ay_) < 2.6 for ax_, ay_ in avoid):
                continue          # a centre's label sits here
            ax.plot([x], [y], marker="o", markersize=4, color="#ffffff", markeredgecolor="#111111",
                    markeredgewidth=0.8, transform=pc, zorder=8)
            dx = 0.75 if side == "e" else -0.75
            ax.text(x + dx, y, figures._rtl(name), transform=pc, ha="left" if side == "e" else "right", va="center",
                    fontproperties=fb, fontsize=10, color=INK, alpha=0.95, path_effects=halo, zorder=8)


def save(fig, path, transparent=False):
    import matplotlib.pyplot as plt
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if transparent:
        fig._marked = True                   # the overlay carries no watermark of its own
        fig.savefig(path, dpi=fig.dpi, transparent=True)
        plt.close(fig)
        return
    fig.savefig(path, dpi=fig.dpi, facecolor=BG)
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass
