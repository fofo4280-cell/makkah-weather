"""MJO core tool (Fahad 11 Dec 2026: build ours; live in the nightly and maps runs from 12 Dec 2026).

Two pictures from GFS day-mean analyses (00/06/12/18 UTC f000, rain from f006 of each cycle):
  ctA  «MJO core: horizontal and vertical structure»
       (a) column relative humidity, rain > 10 mm/day hatched, the wind and the lows forced by the core's own heating
           (linear damped equatorial wave engine, Gill 1980 / Vallis 2021), the strongest moistening and drying of the day;
       (b) equatorial (5S-5N) pressure-longitude section relative to the core: moistening/drying dq/dt with u/omega
           vectors, and the lower-layer water-vapour curve with the distance between the centre of ascent and the
           strongest lower-layer moisture increase to the east (moisture ahead of the core = ready to move east).
  ctB  «Indo-Pacific warm pool: the MJO core and its waves»: rain, the engine's lows/highs and wind (Kelvin low east,
       Rossby lows west), frictional boundary-layer convergence under the pattern
       (Ek u - f v = -dPhi/dx, Ek v + f u = -dPhi/dy, Ek = 1e-5 s-1), the core and its track.

Core = the maximum of the day's rain smoothed to ~5 deg inside 15S-15N, 40E-160W, kept within 20 deg of yesterday's core
unless that one has faded (< 0.6 of the new maximum); speed = least-squares slope of the last 7 days of core longitude.
"""
import numpy as np

LAT = np.linspace(45, -45, 181)          # the 0.5 deg rows kept (45N..45S)
LON = np.arange(0, 360, 0.5)
LEV = np.array([1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150, 100], float)
PAPER = "#f6f4ef"       # our identity (Fahad 17 Dec 2026: «جميع خرائط الموقع انقلها للهوية الجديدة»)
INK, MUTED, TEAL, CORAL, WINE, SAND = "#13293d", "#5f6b76", "#1f7a80", "#e05a47", "#8f1d3a", "#f4a261"
G = 9.81
OM = 7.292e-5
R_E = 6.371e6


# ----------------------------------------------------------------------------------------------- helpers
def smooth(a, deg=5.0, res=0.5):
    """gaussian smoothing (sigma = deg/2) periodic in longitude"""
    from scipy.ndimage import gaussian_filter
    s = deg / 2 / res
    return gaussian_filter(a, (s, s), mode=("nearest", "wrap"))


def _rows(lo, hi):
    return (LAT >= lo) & (LAT <= hi)


def column(q, lev=LEV):
    """mass-weighted vertical integral of q (kg/kg) over the levels -> kg m-2"""
    p = lev * 100.0
    return np.abs(np.trapezoid(q, p, axis=0)) / G


def qsat(t, lev=LEV):
    p = lev[:, None, None] * 100.0
    tc = t - 273.15
    es = 611.2 * np.exp(17.67 * tc / (tc + 243.5))
    return 0.622 * es / (p - 0.378 * es)


def crh(q, t):
    """column relative humidity (%) = integrated q / integrated saturation q"""
    return 100 * column(q) / np.maximum(column(qsat(t)), 1e-3)


# ----------------------------------------------------------------------------------------------- the core
def core_at(P, lon0):
    """the core's latitude/longitude refined on the day's rain: the maximum of rain smoothed to ~6 deg within 10 deg of
    the tracked longitude (tropverdict.core_track, CFS OLR anomaly) and 12S-12N"""
    s = smooth(P, 6.0)
    d = np.abs(((LON - lon0 + 180) % 360) - 180)
    m = np.where(_rows(-12, 12)[:, None] & (d <= 10)[None, :], s, -1)
    j, i = np.unravel_index(np.argmax(m), m.shape)
    return float(LON[i]), float(LAT[j])


# ----------------------------------------------------------------------------------------------- wave engine
def gill(Q, lat, lon, c=20.0, eps=1 / (2.5 * 86400), kmax=24):
    """steady linear damped shallow-water response on the equatorial beta plane to the mass sink Q (m2 s-3).
    Returns Phi (m2 s-2), u, v (m/s) on (lat, lon). Spectral in longitude, staggered finite differences in latitude,
    v = 0 at the walls (lat edges)."""
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl
    beta = 2 * OM / R_E
    yy = np.radians(lat) * R_E                    # lat increasing order expected
    order = np.argsort(yy)
    y = yy[order]
    N = len(y)
    dy = float(np.mean(np.diff(y)))
    yf = 0.5 * (y[1:] + y[:-1])                   # faces for v (N-1)
    Qh = np.fft.rfft(Q[order], axis=1)
    nx = len(lon)
    Lx = 2 * np.pi * R_E                          # equator circumference
    Ph = np.zeros_like(Qh)
    Uh = np.zeros_like(Qh)
    Vh = np.zeros((N - 1, Qh.shape[1]), complex)
    for m in range(min(kmax + 1, Qh.shape[1])):
        k = 2 * np.pi * m / Lx
        # unknowns: u[0..N-1], v[0..N-2] (faces), phi[0..N-1]
        nu, nv = N, N - 1
        iu = lambda j: j
        iv = lambda j: nu + j
        ip = lambda j: nu + nv + j
        A = sp.lil_matrix((nu + nv + N, nu + nv + N), dtype=complex)
        b = np.zeros(nu + nv + N, complex)
        for j in range(N):                        # u: eps u - beta y v + i k phi = 0   (v averaged to centres)
            A[iu(j), iu(j)] = eps
            for jf in (j - 1, j):
                if 0 <= jf < nv:
                    A[iu(j), iv(jf)] += -beta * y[j] * 0.5
            A[iu(j), ip(j)] = 1j * k
        for j in range(nv):                       # v at faces: eps v + beta y u + dphi/dy = 0
            A[iv(j), iv(j)] = eps
            A[iv(j), iu(j)] += beta * yf[j] * 0.5
            A[iv(j), iu(j + 1)] += beta * yf[j] * 0.5
            A[iv(j), ip(j + 1)] += 1 / dy
            A[iv(j), ip(j)] += -1 / dy
        for j in range(N):                        # phi: eps phi + c2 (i k u + dv/dy) = -Q
            A[ip(j), ip(j)] = eps
            A[ip(j), iu(j)] = c * c * 1j * k
            if j < nv:
                A[ip(j), iv(j)] += c * c / dy
            if j - 1 >= 0:
                A[ip(j), iv(j - 1)] += -c * c / dy
            b[ip(j)] = -Qh[j, m]
        x = spl.spsolve(A.tocsc(), b)
        Uh[:, m] = x[:nu]
        Vh[:, m] = x[nu:nu + nv]
        Ph[:, m] = x[nu + nv:]
    u = np.fft.irfft(Uh, n=nx, axis=1)
    phi = np.fft.irfft(Ph, n=nx, axis=1)
    vf = np.fft.irfft(Vh, n=nx, axis=1)
    v = np.zeros_like(u)
    v[1:-1] = 0.5 * (vf[1:] + vf[:-1])
    inv = np.argsort(order)
    return phi[inv], u[inv], v[inv]


def heating(P, core, half_lon=25.0, half_lat=15.0):
    """the core's own heating: the day's rain inside a smooth window around the core (mm/day)"""
    d = ((LON - core[0] + 180) % 360) - 180
    wx = np.exp(-0.5 * (d / (half_lon / 1.6)) ** 2)
    wy = np.exp(-0.5 * (LAT / (half_lat / 1.6)) ** 2)
    return smooth(P, 3.0) * wy[:, None] * wx[None, :]


KAPPA = 2.3e-4        # m2 s-3 of mass sink per mm/day of rain (scales the pattern to the reanalysis lows, fixed)


def engine(P, core):
    """Phi, u, v of the pattern the core's own heating forces, on the 1 deg grid 40S-40N"""
    lat1 = np.arange(-40, 40.5, 1.0)
    lon1 = np.arange(0, 360, 1.0)
    H = heating(P, core)
    # to 1 deg
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((LAT[::-1], LON), H[::-1], bounds_error=False, fill_value=0)
    LA, LO = np.meshgrid(lat1, lon1, indexing="ij")
    H1 = f(np.stack([LA.ravel(), LO.ravel()], -1)).reshape(LA.shape)
    Q = KAPPA * (H1 - H1.mean())                # mass sink (m2 s-3); no net heating so highs form too
    phi, u, v = gill(Q, lat1, lon1)
    return lat1, lon1, phi, u, v


def bl_convergence(phi, lat, lon, ek=1e-5):
    """frictional boundary-layer convergence (s-1, + = convergence) under the geopotential pattern"""
    y = np.radians(lat) * R_E
    x = np.radians(lon) * R_E                              # beta-plane metric (equatorial)
    px = (np.roll(phi, -1, 1) - np.roll(phi, 1, 1)) / (2 * (x[1] - x[0]))
    py = np.gradient(phi, y, axis=0)
    f = 2 * OM * np.sin(np.radians(lat))[:, None]
    den = ek * ek + f * f
    u = (-ek * px - f * py) / den
    v = (f * px - ek * py) / den
    div = (np.roll(u, -1, 1) - np.roll(u, 1, 1)) / (2 * (x[1] - x[0])) + np.gradient(v, y, axis=0)
    return -div, u, v


# ----------------------------------------------------------------------------------------------- diagnostics
EW_ON = 2.0          # kg m-2 in 3 days
EW_TEST = {"east": 76, "held": 26, "unclear": 58}     # % of cases the core moved east the next week (ERA5 1998-2022)


def ew_word(ew):
    if ew is None:
        return None
    return "east" if ew >= EW_ON else "held" if ew <= -EW_ON else "unclear"

def diagnose(day, prev, nxt, ct, hgt=None, dt=1.0, pw3=None):
    """day/prev/nxt = dicts of day-mean fields (SPFH TMP VVEL UGRD VGRD [lev,LAT,LON], PWAT, P);
    ct = the core tracker of the day {"lon", "spd" (m/s, + east), "track": [lon ... oldest first, ending on the day]}.
    Returns everything the two pictures need."""
    core = core_at(day["P"], ct["lon"])
    D = {"track": list(ct.get("track") or [])[-10:], "speed": ct.get("spd"), "core": core, "ct_lon": ct["lon"]}
    D["crh"] = crh(day["SPFH"], day["TMP"])
    D["P"] = day["P"]
    dpw = (nxt["PWAT"] - prev["PWAT"]) / dt                 # kg m-2 per day (live: yesterday -> today, dt 1)
    D["dpw"] = smooth(dpw, 4.0)
    dq = (nxt["SPFH"] - prev["SPFH"]) / dt * 1000           # g/kg per day
    D["dq"] = dq
    eq = _rows(-5, 5)
    D["sec_dq"] = dq[:, eq].mean(1)
    D["sec_u"] = day["UGRD"][:, eq].mean(1)
    D["sec_w"] = day["VVEL"][:, eq].mean(1)                 # Pa/s
    low = LEV >= 700
    D["sec_q"] = column(day["SPFH"][low][:, eq].mean(1)[:, None, :], LEV[low])[0]      # lower-layer vapour kg m-2
    dql = column(dq[low][:, eq].mean(1)[:, None, :] / 1000, LEV[low])[0]                 # kg m-2 per day
    D["sec_dql"] = dql
    rel = ((LON - core[0] + 180) % 360) - 180
    D["rel"] = rel
    w5 = D["sec_w"][list(LEV).index(500)]
    near = np.abs(rel) <= 15
    ia = np.argmin(np.where(near, w5, 9))
    D["x_ascent"] = float(rel[ia])
    from scipy.ndimage import uniform_filter1d
    dqs = uniform_filter1d(dql, 21, mode="wrap")            # ~10 deg running mean
    east = (rel >= 10) & (rel <= 140)
    ie = np.argmax(np.where(east, dqs, -9))
    D["x_moist"] = float(rel[ie])
    D["dX"] = D["x_moist"] - D["x_ascent"]
    # moistening east vs west of the core over the last 3 days (tested on ERA5 Nov-Mar 1998-2022, 2,8xx days):
    # E-W >= +2 kg m-2 -> the core moved east the next week 76 % (mean +18 deg), <= -2 -> 26 %; between 58 %;
    # true in 25 of 26 seasons and in every sector. Measured past speed and dX had no skill (corr 0.02-0.16, -0.06).
    D["ew"] = None
    if pw3 is not None:
        ch = (day["PWAT"] - pw3)[_rows(-10, 10)].mean(0)
        e = (rel >= 10) & (rel <= 60)
        w_ = (rel >= -60) & (rel <= -10)
        D["ew"] = float(ch[e].mean() - ch[w_].mean())
        D["sec_pw"] = day["PWAT"][_rows(-10, 10)].mean(0)
        D["sec_pw3"] = pw3[_rows(-10, 10)].mean(0)
    D["ew_word"] = ew_word(D["ew"])
    lat1, lon1, phi, u, v = engine(day["P"], core)
    D.update(elat=lat1, elon=lon1, phi=phi, eu=u, ev=v)
    conv, _, _ = bl_convergence(phi, lat1, lon1)
    D["conv"] = conv
    # agreement of the engine with the reanalysis: engine u vs u850 minus its zonal mean, 25S-25N within 40 deg of the core
    from scipy.interpolate import RegularGridInterpolator
    u8 = day["UGRD"][list(LEV).index(850)]
    u8 = u8 - u8.mean(1, keepdims=True)
    f = RegularGridInterpolator((LAT[::-1], LON), u8[::-1], bounds_error=False, fill_value=np.nan)
    LA, LO = np.meshgrid(lat1, lon1, indexing="ij")
    u8i = f(np.stack([LA.ravel(), np.mod(LO.ravel(), 360)], -1)).reshape(LA.shape)
    dl1 = np.abs(((lon1 - core[0] + 180) % 360) - 180)
    box = (np.abs(lat1)[:, None] <= 25) & (dl1 <= 40)[None, :]
    a, b = u[box], u8i[box]
    D["r"] = float(np.corrcoef(a, b)[0, 1])
    # strongest moistening / drying of the day (35S-35N, inside the picture)
    dl = np.abs(((LON - core[0] + 180) % 360) - 180)
    m = _rows(-25, 25)[:, None] & (dl <= 60)[None, :]
    i1 = np.unravel_index(np.argmax(np.where(m, D["dpw"], -99)), m.shape)
    i2 = np.unravel_index(np.argmin(np.where(m, D["dpw"], 99)), m.shape)
    D["moist"] = (float(LON[i1[1]]), float(LAT[i1[0]]), float(D["dpw"][i1]))
    D["dry"] = (float(LON[i2[1]]), float(LAT[i2[0]]), float(D["dpw"][i2]))
    D["hgt"] = hgt
    D["day"] = day
    return D


# ----------------------------------------------------------------------------------------------- drawing
RH_COLS = ["#eef0e6", "#d3ebe7", "#a9d8d3", "#86c6c0", "#5aa9a6", "#2f8f8f", "#1f7a80", "#186673", "#13495a", "#0f3a4a",
           "#0b2a38"]
RAIN_LEV = [4, 6, 8, 10, 15, 20, 25, 30, 40, 50, 60]
RAIN_COLS = ["#fbe6cf", "#f7d3ae", "#f7c99b", "#f4a261", "#ee8a55", "#e05a47", "#c9434a", "#b8344a", "#8f1d3a", "#5a1030",
             "#2e0a22"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _cont(a, lon, lo0):
    """re-index a (.., lon) field to continuous longitudes lo0 .. lo0+360"""
    k = int(np.argmin(np.abs(((lon - lo0) % 360))))
    a2 = np.roll(a, -k, axis=-1)
    l2 = np.roll(lon, -k)
    l2 = lo0 + ((l2 - lo0) % 360)
    return a2, l2


def _base(ax, D, lat, lon, lo0, pc):
    """grey relief land (from the GFS model ground height) and pale sea, as the doctor's base map"""
    import cartopy.feature as cfeature
    ax.set_facecolor("#f8f7f3")
    h = D.get("hgt")
    if h is not None:
        from matplotlib.colors import LightSource
        hl = np.linspace(90, -90, h.shape[0])
        hl0 = np.arange(0, 360, 360 / h.shape[1])
        h2, l2 = _cont(h, hl0, lo0)
        ls = LightSource(azdeg=315, altdeg=40)
        sh = ls.hillshade(np.maximum(h2, 0), vert_exag=0.004, dx=1, dy=1)
        land = h2 > 1
        from matplotlib.colors import to_rgb
        base = np.array(to_rgb("#efe9dc"))
        g = np.clip(base[None, None, :] * (0.9 + 0.12 * sh[..., None]), 0, 1)
        rgba = np.concatenate([g, np.where(land, 1.0, 0.0)[..., None]], axis=-1)
        ax.imshow(rgba, extent=[l2[0], l2[-1], hl[-1], hl[0]], origin="upper",
                  transform=pc, interpolation="bilinear", zorder=0.5)
    else:
        ax.add_feature(cfeature.LAND.with_scale("110m"), facecolor="#efe9dc", edgecolor="none", zorder=0.5)
    ax.coastlines(resolution="50m", linewidth=0.5, color="#8a8f94", zorder=6)
    for sp_ in ax.spines.values():
        sp_.set_visible(False)


def _ticks(ax, ext, pc, dx, dy):
    from matplotlib.ticker import FixedLocator
    w, e, s, n = ext
    xs = np.arange(np.ceil(w / dx) * dx, e + 0.1, dx)
    ys = np.arange(np.ceil(s / dy) * dy, n + 0.1, dy)
    def fx(x):
        x = ((x + 180) % 360) - 180
        return "180°" if abs(x) == 180 else f"{abs(x):.0f}°{'E' if x > 0 else 'W' if x < 0 else ''}"
    def fy(y):
        return "EQ" if y == 0 else f"{abs(y):.0f}°{'N' if y > 0 else 'S'}"
    ax.set_xticks(xs, crs=pc)
    ax.set_yticks(ys, crs=pc)
    ax.set_xticklabels([fx(x) for x in xs], fontsize=8)
    ax.set_yticklabels([fy(y) for y in ys], fontsize=8)
    ax.tick_params(length=0, colors=MUTED)


def _date(d):
    return f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}"


def _move(spd):
    if spd is None:
        return "new core", "new core forming"
    w = "east" if spd >= 0.5 else "west" if spd <= -0.5 else "stalled"
    return f"moved {w} {abs(spd):.1f} m/s" if w != "stalled" else "stalled", w


def _next(D):
    w = D.get("ew_word")
    if w is None:
        return ""
    return {"east": f"moisture builds east: next week east ({EW_TEST['east']} % in 25 seasons)",
            "held": f"moisture builds west: core held back (east only {EW_TEST['held']} %)",
            "unclear": "no clear moisture lead"}[w]


def _header(fig, D, d, title, hfrac):
    """our identity's dark strip with the day's numbers (core, last week's move, next week's tested lean)"""
    import rivdesign as RD
    cx, cy = D["core"]
    mv, wdir = _move(D["speed"])
    w = D.get("ew_word")
    nxt = {"east": ("east", f"{EW_TEST['east']} % in 25 seasons", TEAL), "held": ("held back", f"east only {EW_TEST['held']} %", CORAL),
           "unclear": ("unclear", "no clear moisture lead", MUTED)}.get(w, ("—", "", MUTED))
    cards = [("Core", f"{cx:.0f}°E", f"{abs(cy):.0f}°{'N' if cy >= 0 else 'S'}", INK),
             ("Last 7 days", wdir if wdir in ("east", "west") else mv.split(" ")[0], "past only", MUTED),
             ("Next week", nxt[0], nxt[1], nxt[2])]
    sub = f"{RD.WK[d.weekday()]} {d.day} {RD.MON[d.month - 1]} {d.year}   ·   GFS analyses, mean of the day"
    RD.header(fig, 18, title, sub, cards, hfrac)


def draw_structure(D, d, path):
    """ctA: (a) horizontal structure, (b) vertical structure along the equator, q curve"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib.colors import ListedColormap, BoundaryNorm
    pc = ccrs.PlateCarree()
    ext = (-25, 224, -35, 35)
    lo0 = ext[0] - 55
    fig = plt.figure(figsize=(13.33, 7.5), dpi=150)
    fig.patch.set_facecolor(PAPER)
    cx, cy = D["core"]
    mv, wdir = _move(D["speed"])
    _header(fig, D, d, "THE MJO CORE  ·  STRUCTURE", 0.095)
    # (a)
    ax = fig.add_axes([0.065, 0.455, 0.84, 0.405], projection=ccrs.PlateCarree(central_longitude=100))
    ax.set_extent(ext, crs=pc)
    ax.set_aspect("auto")
    _base(ax, D, LAT, LON, lo0, pc)
    cr, l2 = _cont(D["crh"], LON, lo0)
    lev = np.arange(60, 97.5, 2.5)
    cm = ListedColormap(RH_COLS[:len(lev) - 1] if len(RH_COLS) >= len(lev) - 1 else
                        plt.get_cmap("BuPu")(np.linspace(0.2, 1, len(lev) - 1)))
    cm = matplotlib.colors.LinearSegmentedColormap.from_list("crh", RH_COLS)
    cs = ax.contourf(l2, LAT, smooth(cr, 1.5), levels=lev, cmap=cm, extend="max", transform=pc, zorder=1)
    P, _ = _cont(D["P"], LON, lo0)
    Ps = smooth(P, 1.5)
    matplotlib.rcParams["hatch.color"] = CORAL
    matplotlib.rcParams["hatch.linewidth"] = 0.5
    ax.contourf(l2, LAT, Ps, levels=[10, 1e4], colors="none", hatches=["xxxx"], transform=pc, zorder=2)
    ax.contour(l2, LAT, Ps, levels=[10], colors=CORAL, linewidths=0.6, transform=pc, zorder=2)
    # engine pattern
    el, eo = D["elat"], D["elon"]
    ph, o2 = _cont(D["phi"], eo, lo0)
    u, _ = _cont(D["eu"], eo, lo0)
    v, _ = _cont(D["ev"], eo, lo0)
    lows = np.arange(-1000, -1, 50)
    ax.contour(o2, el, ph, levels=lows, colors=TEAL, linewidths=0.8, linestyles="--", transform=pc, zorder=3)
    hi = np.arange(5, 200, 5)
    ax.contour(o2, el, ph, levels=hi, colors=CORAL, linewidths=0.6, linestyles=":", transform=pc, zorder=3)
    sp = np.hypot(u, v)
    weak = sp < 0.08 * sp.max()
    u, v = np.where(weak, np.nan, u), np.where(weak, np.nan, v)
    m = (o2 >= ext[0] - 2) & (o2 <= ext[1] + 2)
    ax.streamplot(o2[m], el, u[:, m], v[:, m], color=INK, density=(2.2, 1.1),
                  linewidth=0.4 + 1.8 * sp[:, m] / max(sp.max(), 1e-6), arrowsize=0.8, transform=pc, zorder=4)
    ax.plot(cx, cy, "o", ms=11, mfc="white", mec=INK, mew=1.8, transform=pc, zorder=8)
    for key, col, lab, dy in (("moist", TEAL, "Moistening", 1), ("dry", CORAL, "Drying", -1)):
        x, y, val = D[key]
        ax.plot(x, y, "o", ms=5.5, mfc=col, mec="white", mew=0.8, transform=pc, zorder=8)
        ty = 29 if dy > 0 else -29
        ax.annotate(f"{lab}  {val:+.1f} kg/m2 per day", xy=(x, y), xycoords=pc._as_mpl_transform(ax),
                    xytext=(x, ty), textcoords=pc._as_mpl_transform(ax), ha="center", va="center", fontsize=9,
                    weight="bold", color=col, zorder=9,
                    bbox=dict(boxstyle="round,pad=0.3", fc="white", ec=col, lw=0.8),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.0))
    _ticks(ax, ext, pc, 20, 10)
    ax.set_xticks(np.arange(-16, 225, 20), crs=pc)
    ax.set_xticklabels([(lambda x: f"{abs(((x + 180) % 360) - 180):.0f}°{'E' if ((x + 180) % 360) - 180 > 0 else 'W'}")(x)
                        for x in np.arange(-16, 225, 20)], fontsize=8)
    ax.text(0.0, 1.02, "(a)  horizontal structure", transform=ax.transAxes, fontsize=11.5, weight="bold")
    cb = fig.add_axes([0.915, 0.475, 0.011, 0.365])
    c = fig.colorbar(cs, cax=cb)
    c.ax.tick_params(labelsize=8)
    c.set_label("Column relative humidity (%)\n(below 60 % unpainted)", fontsize=8, color=INK)
    c.outline.set_visible(False)
    fig.text(0.07, 0.41, "coral hatch: rain > 10 mm/day   ·   teal dashes: engine lows, every 50 m2/s2   ·   coral dots: "
             "highs   ·   ink lines: engine wind (core heating only)   ·   white dot: the core", fontsize=8.3, color=MUTED)
    # (b) section
    rel = D["rel"]
    o = np.argsort(rel)
    x = rel[o]
    keep = (x >= -110) & (x <= 140)
    x = x[keep]
    ax2 = fig.add_axes([0.065, 0.222, 0.84, 0.148])
    dq = D["sec_dq"][:, o][:, keep]
    from scipy.ndimage import gaussian_filter
    dqs = gaussian_filter(dq, (0.6, 3), mode="nearest")
    from matplotlib.colors import LinearSegmentedColormap as _LSC
    _dq = _LSC.from_list("dq", ["#8f1d3a", "#e05a47", "#f4a261", "#fbe6cf", "#f6f4ef", "#d3ebe7", "#86c6c0", "#2f8f8f", "#13495a"])
    c2 = ax2.contourf(x, LEV, dqs, levels=np.linspace(-0.8, 0.8, 17), cmap=_dq, extend="both", zorder=1)
    w = D["sec_w"][:, o][:, keep]
    matplotlib.rcParams["hatch.color"] = INK
    ax2.contourf(x, LEV, gaussian_filter(w, (0.5, 2)), levels=[-9, -0.12], colors="none", hatches=["////"], zorder=2)
    uu = D["sec_u"][:, o][:, keep]
    st = 6
    ax2.quiver(x[::st], LEV, uu[:, ::st], -w[:, ::st] * 60, color=INK, alpha=.7, scale=650, width=0.0015, headwidth=3.5,
               zorder=3)
    ax2.axvline(0, color="#333", lw=0.8, ls="--", zorder=4)
    ax2.set_ylim(1000, 100)
    ax2.set_xlim(-110, 140)
    ax2.set_yticks([1000, 850, 700, 500, 400, 300, 200, 100])
    ax2.tick_params(labelsize=8)
    ax2.set_xticklabels([])
    ax2.set_ylabel("Pressure (hPa)", fontsize=8.5)
    ax2.set_facecolor(PAPER)
    for sp_ in ax2.spines.values():
        sp_.set_edgecolor("#e2ddd2")
    ax2.text(0.0, 1.04, "(b)  vertical structure along the equator (5S-5N)", transform=ax2.transAxes, fontsize=11.5,
             weight="bold")
    col = CORAL
    if wdir in ("east", "west"):
        ax2.text(1.0, 1.04, f"Last 7 days: {wdir}ward {abs(D['speed']):.1f} m/s (past only, no skill for next week)  "
                 f"{'◀- - - -' if wdir == 'west' else '- - - -▶'}", transform=ax2.transAxes, ha="right", fontsize=10,
                 weight="bold", color=col)
    cb2 = fig.add_axes([0.915, 0.222, 0.011, 0.148])
    c = fig.colorbar(c2, cax=cb2, ticks=[-0.5, 0, 0.5])
    c.ax.tick_params(labelsize=8)
    c.set_label("teal moistening / coral drying\ng/kg per day", fontsize=8)
    # column water vapour along the equator now and 3 days ago, the east and west windows (the tested signal)
    ax3 = fig.add_axes([0.065, 0.098, 0.84, 0.085])
    if D.get("sec_pw") is not None:
        q = D["sec_pw"][o][keep]
        q3 = D["sec_pw3"][o][keep]
        lo_, hi_ = min(q.min(), q3.min()) - 6, max(q.max(), q3.max()) + 2
        ax3.axvspan(10, 60, color="#d3ebe7", zorder=0)
        ax3.axvspan(-60, -10, color="#fbe6cf", zorder=0)
        ax3.plot(x, q3, color=MUTED, lw=1.0, ls="--", zorder=2)
        ax3.plot(x, q, color=TEAL, lw=1.8, zorder=3)
        ax3.set_ylim(lo_, hi_)
        ew = D["ew"]
        ax3.text(0.0, 1.06, "Column water vapour 10S-10N (kg/m2): now (teal), 3 days ago (dashed)", transform=ax3.transAxes,
                 fontsize=8.3, color=TEAL, weight="bold")
        ax3.text(35, lo_ + 0.8, "east window", ha="center", va="bottom", fontsize=7.5, color=TEAL)
        ax3.text(-35, lo_ + 0.8, "west window", ha="center", va="bottom", fontsize=7.5, color=CORAL)
        ax3.text(1.0, 1.06, f"moistening east - west in 3 days: {ew:+.1f} kg/m2  ->  {_next(D)}", transform=ax3.transAxes,
                 ha="right", fontsize=8.3, weight="bold",
                 color=TEAL if D["ew_word"] == "east" else CORAL if D["ew_word"] == "held" else INK)
    ax3.set_xlim(-110, 140)
    ax3.tick_params(labelsize=8, length=0, colors=MUTED)
    ax3.set_facecolor(PAPER)
    for sp_ in ax3.spines.values():
        sp_.set_edgecolor("#e2ddd2")
    ax3.set_xticks(np.arange(-100, 141, 20))
    ax3.set_xticklabels([f"{t:+d}°" if t else "0" for t in np.arange(-100, 141, 20)])
    ax3.set_xlabel("Longitude relative to the centre of the core (east positive)", fontsize=9, labelpad=1)
    fig.text(0.07, 0.004, "From the analyses: humidity, rain, moistening and drying, section (b) and the vapour curve. Tested on ERA5 "
             "Nov-Mar 1998-2022: moistening east of the core (>= +2 kg/m2 in 3 days) -> core east the next week 76 %.\n"
             f"From the wave engine (damped equatorial waves forced by the core's rain, Gill 1980): geopotential and wind "
             f"of (a); agreement of the engine wind with the 850 hPa wind near the core r = {D['r']:.2f}.",
             fontsize=7.3, color=MUTED)
    fig.savefig(path, dpi=150, facecolor=PAPER)
    plt.close(fig)


def draw_pool(D, d, path):
    """ctB: the warm pool, the core and its waves"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib.colors import ListedColormap, BoundaryNorm
    pc = ccrs.PlateCarree()
    ext = (30, 210, -40, 40)
    lo0 = -60
    fig = plt.figure(figsize=(13.33, 7.5), dpi=150)
    fig.patch.set_facecolor(PAPER)
    cx, cy = D["core"]
    mv, _ = _move(D["speed"])
    _header(fig, D, d, "THE MJO CORE AND ITS WAVES", 0.095)
    ax = fig.add_axes([0.055, 0.17, 0.85, 0.695], projection=ccrs.PlateCarree(central_longitude=120))
    ax.set_extent(ext, crs=pc)
    ax.set_aspect("auto")
    _base(ax, D, LAT, LON, lo0, pc)
    P, l2 = _cont(D["P"], LON, lo0)
    cm = ListedColormap(RAIN_COLS[:-1])
    cm.set_over(RAIN_COLS[-1])
    nm = BoundaryNorm(RAIN_LEV, cm.N)
    cs = ax.contourf(l2, LAT, smooth(P, 1.2), levels=RAIN_LEV, cmap=cm, norm=nm, extend="max", transform=pc, zorder=1)
    el, eo = D["elat"], D["elon"]
    ph, o2 = _cont(D["phi"], eo, lo0)
    u, _ = _cont(D["eu"], eo, lo0)
    v, _ = _cont(D["ev"], eo, lo0)
    ax.contour(o2, el, ph, levels=np.arange(-1000, -1, 50), colors=TEAL, linewidths=1.0, linestyles="--",
               transform=pc, zorder=3)
    ax.contour(o2, el, ph, levels=np.arange(5, 200, 5), colors=CORAL, linewidths=0.8, transform=pc, zorder=3)
    cv, _ = _cont(D["conv"], eo, lo0)
    dl = np.abs(((eo - cx + 180) % 360) - 180)
    near = (np.abs(el)[:, None] <= 15) & (dl <= 40)[None, :]
    thr = 0.15 * np.nanmax(np.where(near, D["conv"], np.nan))
    from scipy.ndimage import gaussian_filter
    ax.contour(o2, el, gaussian_filter(cv, 1.0), levels=[thr], colors=INK, linewidths=1.8, linestyles=[(0, (5, 2))], transform=pc,
               zorder=4)
    sk = 3
    sel = (o2 >= ext[0]) & (o2 <= ext[1])
    oo = o2[sel][::sk]
    LA, LO = np.meshgrid(el[::sk], oo, indexing="ij")
    uq, vq = u[::sk][:, sel][:, ::sk], v[::sk][:, sel][:, ::sk]
    wk = np.hypot(uq, vq) < 0.4
    uq, vq = np.where(wk, np.nan, uq), np.where(wk, np.nan, vq)
    q = ax.quiver(LO, LA, uq, vq, transform=pc, color=INK, alpha=.75, scale=230,
                  width=0.0016, headwidth=3.8, zorder=5)
    ax.quiverkey(q, 0.955, 0.06, 6, "6 m/s", labelpos="S", fontproperties={"size": 8},
                 coordinates="axes", zorder=9)
    # labels at the engine's lows: Kelvin low east on the equator, Rossby lows west off the equator
    rel = ((eo - cx + 180) % 360) - 180
    def lowat(mlat, mrel):
        mm = np.where(mlat[:, None] & mrel[None, :], D["phi"], np.inf)
        j, i = np.unravel_index(np.argmin(mm), mm.shape)
        return float(eo[i]), float(el[j]), float(mm[j, i])
    kx, ky, kv = lowat(np.abs(el) <= 3, (rel >= 9) & (rel <= 40))
    for lab, (x, y, val) in (("K-Low", (kx, ky, kv)),
                             ("R-Low", lowat((el >= 4) & (el <= 22), (rel <= -8) & (rel >= -45))),
                             ("R-Low", lowat((el <= -4) & (el >= -22), (rel <= -8) & (rel >= -45)))):
        import matplotlib.patheffects as pe
        ax.text(x, y, lab, transform=pc, ha="center", va="center", fontsize=12, weight="bold", color=TEAL,
                path_effects=[pe.withStroke(linewidth=3, foreground="white")], zorder=8)
    tr = D["track"]
    if len(tr) >= 2:
        xs = np.degrees(np.unwrap(np.radians(tr)))
        ax.plot(xs, np.full(len(xs), cy), "-", color=INK, lw=1.6, transform=pc, zorder=7)
        ax.plot(xs, np.full(len(xs), cy), "o", ms=2.5, color=INK, transform=pc, zorder=7)
    ax.plot(cx, cy, "o", ms=12, mfc="white", mec=INK, mew=1.8, transform=pc, zorder=8)
    _ticks(ax, ext, pc, 15, 10)
    cb = fig.add_axes([0.915, 0.21, 0.011, 0.615])
    c = fig.colorbar(cs, cax=cb, ticks=RAIN_LEV)
    c.ax.tick_params(labelsize=8)
    c.set_label("Rain of the analyses (mm/day, below 4 unpainted)", fontsize=8.5, color=INK)
    c.outline.set_visible(False)
    fig.text(0.06, 0.105, "teal dashes: engine lows of the core pattern, every 50 m2/s2   ·   coral lines: highs   ·   "
             "ink dashes: frictional boundary-layer convergence   ·   white dot: the core and its track",
             fontsize=8.6, color=MUTED)
    fig.text(0.06, 0.045, "Shading: rain of the GFS analyses. Contours and arrows: the pattern the wave engine gives for the "
             "core's own heating (Kelvin low to the east, Rossby lows to the west; Gill 1980, Vallis 2021).\nBoundary layer: "
             "Ek u - f v = -dPhi/dx, Ek v + f u = -dPhi/dy with Ek = 1.0e-05 /s. Track: the core tracker of the last 10 days.",
             fontsize=7.6, color=MUTED)
    fig.savefig(path, dpi=150, facecolor=PAPER)
    plt.close(fig)


# ----------------------------------------------------------------------------------------------- live (daily.py)
# Fahad 11 Dec 2026 «انشر كل شيء وابني كل شيء بشكل متوافق»: the two pictures every run, the tested east-west moistening
# verdict in the oscillation page and inside the one tropical verdict (wheel.unified). Day-mean GFS analyses of the last
# complete day, the day before, and today's cycles so far (centred moistening); the column PW change over 3 days.
AWS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
VARS = ("SPFH", "TMP", "VVEL", "UGRD", "VGRD")
J0, J1 = 90, 271          # 45N..45S rows of the 0.5 deg grid (90N first)


def _get(url, h=None, tries=5):
    import urllib.request
    import time
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h or {}), timeout=90) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            if k == tries - 1:
                raise
            time.sleep(2 + 3 * k)


def _grab(d, c, fh, pats):
    base = f"{AWS}/gfs.{d:%Y%m%d}/{c:02d}/atmos/gfs.t{c:02d}z.pgrb2.0p50.f{fh:03d}"
    idx = _get(base + ".idx").decode().splitlines()
    st = [int(x.split(":")[1]) for x in idx]
    out = {}
    for p in pats:
        k = next(i for i, x in enumerate(idx) if p in x)
        out[p] = _get(base, {"Range": f"bytes={st[k]}-{st[k + 1] - 1}"})
    return out


def _dec(b):
    import pygrib
    g = pygrib.fromstring(b)
    return np.asarray(g.values, dtype=np.float32)[J0:J1]


def latest_run(today):
    """(date, cycle) of the newest GFS run whose forecast reaches the end of the next day (f048 posted), else None"""
    from datetime import timedelta
    for back in range(0, 8):
        k = 18 - 6 * back
        dd, c = today + timedelta(days=k // 24 if k >= 0 else -((-k + 23) // 24)), k % 24
        try:
            _get(f"{AWS}/gfs.{dd:%Y%m%d}/{c:02d}/atmos/gfs.t{c:02d}z.pgrb2.0p50.f048.idx", tries=1)
            return dd, c
        except Exception:  # noqa: BLE001
            continue
    return None


def fetch_day(d, cycles=(0, 6, 12, 18), pw_only=False, run=None):
    """day-mean fields of day d from the cycles given (bytes fetched in threads, decoded on one thread: pygrib).
    run=(date, cycle) of the newest GFS run: the hours of day d after it come from its forecast (n counts analyses
    only, so a day filled from a forecast is never cached as complete)"""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timedelta
    pats = [":PWAT:entire atmosphere"] if pw_only else (
        [f":{v}:{int(lv)} mb:" for v in VARS for lv in LEV] + [":PWAT:entire atmosphere"])
    src = []                      # (run date, run cycle, forecast hour) for each hour of the day
    r0 = datetime(run[0].year, run[0].month, run[0].day, run[1]) if run else None
    for c in cycles:
        t = datetime(d.year, d.month, d.day, c)
        if r0 is None or t <= r0:
            src.append((d, c, 0))
        else:
            src.append((r0.date(), r0.hour, int((t - r0) / timedelta(hours=1))))
    jobs = [(a, c, fh, pats) for a, c, fh in src]
    if not pw_only:
        jobs += [(a, c, fh + 6, [f":APCP:surface:{fh}-{fh + 6} hour acc"]) for a, c, fh in src]

    def safe(j):
        try:
            return _grab(*j)
        except Exception:  # noqa: BLE001
            return None
    with ThreadPoolExecutor(8) as ex:
        R = list(ex.map(safe, jobs))
    A = [r for r in R[:len(src)] if r]
    if not A:
        return None
    F = {}
    for r in A:
        for p, b in r.items():
            F.setdefault(p, []).append(_dec(b))
    out = {"PWAT": np.mean(F[":PWAT:entire atmosphere"], 0),
           "n": sum(1 for r, s_ in zip(R[:len(src)], src) if r and s_[2] == 0)}
    if not pw_only:
        for v in VARS:
            out[v] = np.stack([np.mean(F[f":{v}:{int(lv)} mb:"], 0) for lv in LEV])
        rr = [_dec(next(iter(r.values()))) for r in R[len(src):] if r]
        out["P"] = np.sum(rr, 0) * 4 / len(rr) if rr else np.zeros_like(out["PWAT"])
    return out


def _cached(cache, key, make, need=4):
    import os
    p = os.path.join(cache, f"core_{key}.npz") if cache else None
    if p and os.path.exists(p):
        z = {k: (v.astype(np.float32) if v.dtype == np.float16 else v) for k, v in np.load(p).items()}
        if int(z.get("n", 0)) >= need:
            return z
    x = make()
    if x is not None and p and int(x.get("n", 0)) >= need:
        try:
            np.savez_compressed(p, **{k: (v.astype(np.float16) if getattr(v, "dtype", None) == np.float32 and k != "SPFH"
                                          else v) for k, v in x.items()})
        except Exception:  # noqa: BLE001
            pass
    return x


def read_ar(D, d):
    """the Arabic reading under the pictures and in the verdict"""
    from report2 import ar
    from lowwarm import AR_MONTHS
    lon = D["core"][0] % 360
    where = f"{ar(int(round(lon)))}° شرقًا" if lon <= 180 else f"{ar(int(round(360 - lon)))}° غربًا"
    t = f"قلب التذبذب يوم {ar(d.day)} {AR_MONTHS[d.month - 1]} عند {where}"
    ew, w = D.get("ew"), D.get("ew_word")
    if ew is None:
        return t + "."
    v = f"{abs(ew):.1f}".replace(".", "٫")
    if w == "east":
        t += (f"، وترطّب العمود شرقه أكثر من غربه في الأيام الثلاثة الماضية (+{ar(v)} كغ/م²)، فالمرجح أن يتقدم شرقًا في "
              f"الأسبوع القادم: تحقق مثله في {ar(EW_TEST['east'])}٪ من المرات في ٢٥ موسمًا.")
    elif w == "held":
        t += (f"، وترطّب العمود غربه أكثر من شرقه في الأيام الثلاثة الماضية (−{ar(v)} كغ/م²)، فالمرجح أن يتأخر تقدمه شرقًا: "
              f"لم يتقدم مثله إلا في {ar(EW_TEST['held'])}٪ من المرات.")
    else:
        t += (f"، ولا فرق واضح بين ترطّب شرقه وغربه في الأيام الثلاثة الماضية، فتقدمه شرقًا متوسط الاحتمال "
              f"({ar(EW_TEST['unclear'])}٪).")
    return t


def live(tv, today, fig_dir, cache=None, log=print, lon0=None):
    """the core tool of the last complete day; returns the page/report dict or None. lon0: the core of the warm/cold
    event on the published formula (wcevent.py, 16 Dec 2026), the one core of the site; else the OLR tracker's"""
    import os
    from datetime import timedelta
    ct = ((tv or {}).get("verdict") or {}).get("core") or {}
    trk = list(ct.get("track") or [])
    if not trk:
        log("core tool: no core track")
        return None
    # the day shown = the day of the newest GFS run (Fahad 21 Dec 2026: the card stayed two days behind): its
    # analyses so far, its later hours from that run's forecast; tomorrow from the same forecast (centred moistening)
    run = latest_run(today)
    d = run[0] if run else today - timedelta(days=1)
    if cache:   # keep the cache small: only the days this run can use
        import glob
        keep = {(d - timedelta(days=k)).isoformat() for k in range(0, 4)}
        for f in glob.glob(os.path.join(cache, "core_*.npz")):
            if not any(k in f for k in keep):
                try:
                    os.remove(f)
                except OSError:
                    pass
    prev = _cached(cache, (d - timedelta(days=1)).isoformat(), lambda: fetch_day(d - timedelta(days=1)))
    day = _cached(cache, d.isoformat(), lambda: fetch_day(d, run=run))
    nxt = fetch_day(d + timedelta(days=1), run=run) if run else fetch_day(today)
    pw3 = _cached(cache, "pw_" + (d - timedelta(days=3)).isoformat(),
                  lambda: fetch_day(d - timedelta(days=3), pw_only=True))
    if callable(lon0):           # the warm/cold event core on the day shown
        try:
            lon0 = lon0(d)
        except Exception as e:  # noqa: BLE001
            log("core tool: warm/cold event core failed", repr(e)[:80])
            lon0 = None
    if day is None or prev is None:
        log("core tool: day fields missing")
        return None
    if nxt is None:
        nxt, dt = day, 1.0
        prev_ = prev
    else:
        prev_, dt = prev, 2.0
    hgt = None
    try:
        hp = os.path.join(cache, "core_hgt.npy") if cache else None
        if hp and os.path.exists(hp):
            hgt = np.load(hp)
        else:
            hgt = _dec(_grab(d, 0, 0, [":HGT:surface:"])[":HGT:surface:"])
            if hp:
                np.save(hp, hgt)
    except Exception as e:  # noqa: BLE001
        log("core tool: terrain not read", repr(e)[:80])
    seg = np.degrees(np.unwrap(np.radians(trk[-7:])))
    spd = round(float(np.polyfit(range(len(seg)), seg, 1)[0] * 111320 / 86400), 1) if len(seg) >= 3 else None
    D = diagnose(day, prev_, nxt, {"lon": trk[-1] if lon0 is None else lon0, "spd": spd, "track": trk}, hgt, dt=dt,
                 pw3=(pw3 or {}).get("PWAT"))
    os.makedirs(fig_dir, exist_ok=True)
    import matplotlib.pyplot as plt
    try:
        import rivdesign as RD
        fam = {"font.family": RD.FAM}
    except Exception:  # noqa: BLE001
        fam = {}
    with plt.rc_context(fam):
        draw_structure(D, d, os.path.join(fig_dir, "core_s.png"))
        draw_pool(D, d, os.path.join(fig_dir, "core_p.png"))
    out = {"d": d.isoformat(), "lon": round(float(D["core"][0]), 1), "lat": round(float(D["core"][1]), 1),
           "spd": spd, "ew": None if D["ew"] is None else round(D["ew"], 2), "ew_word": D["ew_word"],
           "test": EW_TEST, "read": read_ar(D, d)}
    log("core tool:", out["d"], out["lon"], out["ew"], out["ew_word"])
    return out
