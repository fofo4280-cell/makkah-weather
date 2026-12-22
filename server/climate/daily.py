#!/usr/bin/env python3
"""Daily MJO / warm-cold event / moisture-surge products for the website.

daily.py <clim_dir> <state_dir> <out_dir>

Data:
  - RMM index (Wheeler and Hendon) from the Australian Bureau of Meteorology, observed.
  - GFS 1 degree analyses (00 UTC, last ~125 days) and the latest forecast to 15 days, from the NOAA archive
    on AWS: 200 hPa wind and precipitable water.
  - NCEP/NCAR reanalysis climatology (build_clim.py).

Warm/cold event index: minus the 200 hPa velocity potential anomaly (10^6 m^2/s), after removing the
climatology and the mean of the previous 120 days (as done for RMM). Positive (warm event) = upper-level
outflow over deep convection; negative (cold event) = convergence aloft, suppressed convection.
RMM forecast: the observed RMM is regressed on the zonal wave-1 of the equatorial index over the last
90 days, the fit is applied to the GFS forecast and anchored to the latest observation.
"""
import json, math, os, re, sys, urllib.request
from datetime import date, datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sphere  # noqa: E402
import figures
import ar as rivers  # noqa: E402
import waves  # noqa: E402
import sa_geo  # noqa: E402
import outlook as long_range  # noqa: E402,F401
import troughs  # noqa: E402
import coldwave  # noqa: E402
import rainreport  # noqa: E402
import bigreport  # noqa: E402
import mjofilt  # noqa: E402
import wkfilt  # noqa: E402
import ingredients as ING  # noqa: E402
import diag  # noqa: E402
import collide  # noqa: E402
import plains  # noqa: E402
import pattern  # noqa: E402

AWS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
CPC = "https://ftp.cpc.ncep.noaa.gov/cwlinks/"
RMM_URL = "https://www.bom.gov.au/clim_data/IDCKGEM000/rmm.74toRealtime.txt"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
HIST_DAYS = 400       # more than a year: the Rossby family (periods to 90 days) needs a long series (wkfilt)
MEAN_DAYS = 120
FC_DAYS = 15
LAT1 = np.linspace(90, -90, 181)
LON1 = np.arange(0, 360, 1.0)

# Saudi regions for the moisture check: south, north, west, east
BOXES = {
    "west": ("الحجاز وغرب المملكة", 19, 26, 38, 43),
    "southwest": ("جنوب غرب المملكة", 16, 20, 41, 45),
    "central": ("وسط المملكة", 22, 27, 43, 48),
    "east": ("شرق المملكة", 23, 28, 48, 51),
    "north": ("شمال المملكة", 27, 32, 37, 44),
}
# Wheeler-Hendon phases: where the enhanced convection is
PHASE_AREA = {1: "غرب نصف الكرة الغربي وأفريقيا", 2: "غرب المحيط الهندي", 3: "شرق المحيط الهندي",
              4: "القارة البحرية (إندونيسيا)", 5: "القارة البحرية (إندونيسيا)", 6: "غرب المحيط الهادئ",
              7: "غرب المحيط الهادئ", 8: "نصف الكرة الغربي وأفريقيا"}
WET_PHASES = {1, 2, 7, 8}      # Nov-Apr, Saudi Arabia (Alsaqr et al. / UEA study, 26 stations 1985-2021)
DRY_PHASES = {3, 4, 5, 6}


def region_name(lon):
    lon = lon % 360
    for a, b, n in [(0, 15, "غرب أفريقيا والأطلسي"), (15, 45, "شرق أفريقيا"), (45, 75, "غرب المحيط الهندي وبحر العرب"),
                    (75, 100, "وسط وشرق المحيط الهندي"), (100, 145, "القارة البحرية (إندونيسيا)"),
                    (145, 180, "غرب المحيط الهادئ"), (180, 240, "وسط المحيط الهادئ"), (240, 290, "شرق المحيط الهادئ"),
                    (290, 360, "الأمريكتان والأطلسي")]:
        if a <= lon < b:
            return n
    return ""


def get(url, headers=None, tries=3):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:
            if k == tries - 1:
                raise
            print(f"retry {url}: {e}", flush=True)
    return None


# ------------------------------------------------------------------ GFS
FIELDS = [("u", r":UGRD:200 mb:"), ("v", r":VGRD:200 mb:"), ("pw", r":PWAT:entire atmosphere \(considered as a single layer\):")]


Z500 = ("z500", r":HGT:500 mb:")
T500 = ("t500", r":TMP:500 mb:")
WAVE_DAYS = 15


def gfs_fields(cycle, fh, extra=(), res="1p00", fields=None):
    """Fields from one GFS file by byte ranges, on its grid (lat 90..-90, lon 0..): u200, v200, pw by default."""
    import pygrib
    d, hh = cycle[:8], cycle[8:10]
    base = f"{AWS}/gfs.{d}/{hh}/atmos/gfs.t{hh}z.pgrb2.{res}.f{fh:03d}"
    idx = get(base + ".idx").decode().splitlines()
    starts = [int(l.split(":")[1]) for l in idx]
    out = {}
    for name, pat in list(FIELDS if fields is None else fields) + list(extra):
        k = next(i for i, l in enumerate(idx) if re.search(pat, l))
        end = starts[k + 1] - 1 if k + 1 < len(starts) else ""
        blob = get(base, {"Range": f"bytes={starts[k]}-{end}"})
        # one file per thread: the hour-by-hour readers (timing.py) call this from several threads of one process,
        # and a shared name let one thread read another's field (RH 863 %, ascent 1285 Pa/s in the 28 Nov reading)
        import threading
        tmp = f"/tmp/gfs_{os.getpid()}_{threading.get_ident()}.grb"
        open(tmp, "wb").write(blob)
        with pygrib.open(tmp) as g:
            m = g.message(1)
            a = np.ma.filled(np.ma.asarray(m.values, dtype=np.float32), np.nan)
            a[np.abs(a) > 1e6] = np.nan
            la = m.latlons()[0][:, 0]
        if la[0] < la[-1]:
            a = a[::-1]
        if not np.isfinite(a).all():
            raise ValueError(f"{name}: {int((~np.isfinite(a)).sum())} missing values")
        out[name] = a
    return out


def latest_cycle():
    now = datetime.now(timezone.utc)
    for k in range(0, 4):  # newest 00 or 12 UTC run that reaches 15 days
        d = (now - timedelta(days=k)).strftime("%Y%m%d")
        for hh in ("12", "00"):
            try:
                get(f"{AWS}/gfs.{d}/{hh}/atmos/gfs.t{hh}z.pgrb2.1p00.f{FC_DAYS * 24:03d}.idx")
                return d + hh
            except Exception:
                continue
    raise RuntimeError("no GFS forecast found")


def maps_cycle():
    """the maps refresh (MAPS_ONLY=1, maps.yml): the newest GFS cycle of the four (00/06/12/18 UTC) whose 15-day
    1 degree and 16-day 0.25 degree files are out (Fahad, 28 Nov 2026)"""
    if os.environ.get("MAPS_CYCLE"):
        return os.environ["MAPS_CYCLE"]
    now = datetime.now(timezone.utc)
    t = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    for _ in range(8):
        d, hh = t.strftime("%Y%m%d"), t.strftime("%H")
        try:
            get(f"{AWS}/gfs.{d}/{hh}/atmos/gfs.t{hh}z.pgrb2.1p00.f{FC_DAYS * 24:03d}.idx")
            get(f"{AWS}/gfs.{d}/{hh}/atmos/gfs.t{hh}z.pgrb2.0p25.f384.idx")
            return d + hh
        except Exception:
            t -= timedelta(hours=6)
    raise RuntimeError("no GFS forecast found")


# the keys of mjo.json that the maps refresh replaces (the page's maps and their tables); the report and everything
# it reads stay as the night run wrote them (Fahad: the report once a day at midnight)
MAP_KEYS = ("rmm_now", "rmm_obs", "rmm_fc", "fit", "rmm_today", "waves", "rmm_jma", "tb", "tc", "olr", "tv", "core", "lowwarm", "pw", "pw_ec",
            "pw_model", "pw_reg", "days", "legends", "bounds", "geo", "figs", "marks", "tw", "twf", "ksa", "taifc",
            "rsflow", "river", "belt_stack", "mjof", "fig_count", "jet", "fir")


# ------------------------------------------------------------------ helpers
def doy(dt):
    """0..364, 29 February counted as 28 February."""
    d = dt.timetuple().tm_yday - 1
    if dt.month > 2 and (dt.year % 4 == 0 and (dt.year % 100 != 0 or dt.year % 400 == 0)):
        d -= 1
    return min(max(d, 0), 364)


def clim_chi_1deg(clim, dt):
    """Climatological chi for a date, interpolated from 2.5 to 1 degree."""
    from scipy.ndimage import map_coordinates
    c = clim["chi"][doy(dt)]
    jj = (90 - LAT1) / 2.5
    ii = LON1 / 2.5
    J, I = np.meshgrid(jj, ii, indexing="ij")
    return map_coordinates(np.hstack([c, c[:, :1]]), [J, I], order=1, mode="nearest")


def box_mean(field, lat, lon, s, n, w, e):
    j = (lat >= s) & (lat <= n)
    i = (lon >= w) & (lon <= e)
    return float(np.mean(field[np.ix_(j, i)]))


def rmm_phase(r1, r2):
    a = math.degrees(math.atan2(r2, r1))
    return int(((a + 180) // 45) % 8) + 1


RMM_JMA_URL = "https://ds.data.jma.go.jp/tcc/tcc/products/clisys/mjo/figs/olr0-sst1_1991-2021/rmm8.csv"


def read_rmm():
    """The MJO index of the whole page: JMA's (OLR + u850 + u200, ENSO removed), the one Dr. Khalid reads (Fahad,
    19 Nov 2026: «اجعل التذبذب كما لدى الدكتور تمامًا»; tested on 25 wet seasons, a little better than BoM's).
    The Bureau of Meteorology's RMM only when JMA cannot be read."""
    try:
        out = []
        for l in get(RMM_JMA_URL).decode("latin-1").splitlines():
            if l.startswith("#") or not l.strip():
                continue
            p = [x.strip() for x in l.split(",")]
            r1, r2, amp = float(p[3]), float(p[4]), float(p[7])
            if all(math.isfinite(x) for x in (r1, r2, amp)) and abs(r1) < 90:
                out.append((date(int(p[0]), int(p[1]), int(p[2])), r1, r2, int(p[5]), amp))
        if len(out) > 1000:
            print("rmm source: JMA, last", out[-1], flush=True)
            return out
    except Exception as e:  # noqa: BLE001
        print("rmm JMA failed, using BoM:", repr(e), flush=True)
    txt = get(RMM_URL).decode("latin-1").splitlines()
    out = []
    for l in txt:
        p = l.split()
        if len(p) >= 7 and p[0].isdigit() and len(p[0]) == 4:
            try:
                r1, r2, amp = float(p[3]), float(p[4]), float(p[6])
            except ValueError:
                continue
            if not all(math.isfinite(x) for x in (r1, r2, amp)) or abs(r1) > 900 or abs(amp) > 900:
                continue
            out.append((date(int(p[0]), int(p[1]), int(p[2])), r1, r2, int(p[5]), amp))
    return out


def read_ao(t0):
    """Arctic Oscillation (CPC, 1000 hPa): observed daily values and the latest GEFS forecast (31 members)."""
    import csv, io
    obs = []
    for row in csv.DictReader(io.StringIO(get(CPC + "norm.daily.ao.cdas.z1000.19500101_current.csv").decode())):
        try:
            d = date(int(row["year"]), int(row["month"]), int(row["day"]))
            v = float(row["ao_index_cdas"])
        except (ValueError, KeyError):
            continue
        if d >= t0.date() - timedelta(days=90) and math.isfinite(v):
            obs.append({"d": d.isoformat(), "v": round(v, 2)})
    rows = list(csv.DictReader(io.StringIO(get(CPC + "norm.daily.ao.gefs.z1000.120days.csv").decode())))
    init = max(r["time"] for r in rows)
    by = {}
    for r in rows:
        if r["time"] == init:
            try:
                by.setdefault(r["valid_time"], []).append(float(r["ao_index"]))
            except ValueError:
                pass
    fc = []
    for vt in sorted(by):
        a = np.array(by[vt])
        fc.append({"d": vt, "mean": round(float(a.mean()), 2), "p10": round(float(np.percentile(a, 10)), 2),
                   "p90": round(float(np.percentile(a, 90)), 2), "n": int(a.size)})
    return {"obs": obs, "fc": fc, "init": init}


def trough_area(lat, lon):
    if lat >= 28:
        return "شرق المتوسط وسيناء" if lon < 35 else "شمال المملكة والأردن" if lon < 44 else "شمال شرق المملكة والعراق"
    if lon < 34:
        return "مصر والسودان"
    if lon < 41:
        return "البحر الأحمر وغرب المملكة"
    return "وسط المملكة"


def ao_words(v):
    if v <= -2: return "سالب قوي"
    if v <= -1: return "سالب"
    if v < -0.5: return "سالب ضعيف"
    if v < 0.5: return "قريب من الحياد"
    if v < 1: return "موجب ضعيف"
    if v < 2: return "موجب"
    return "موجب قوي"


# ------------------------------------------------------------------ images
def mercator_png(path, field, lat, lon, stops, south=-45, north=45, west=0, east=360, w=720):
    """Field on a regular lat/lon grid -> palette PNG whose rows follow Web Mercator (for a Leaflet overlay)."""
    from PIL import Image
    from scipy.ndimage import map_coordinates
    merc = lambda p: math.log(math.tan(math.pi / 4 + math.radians(p) / 2))
    ys, yn = merc(south), merc(north)
    step = math.radians(east - west) / w
    h = int(round((yn - ys) / step))
    lons = west + (np.arange(w) + 0.5) * (east - west) / w
    my = yn - (np.arange(h) + 0.5) * (yn - ys) / h
    lats = np.degrees(2 * np.arctan(np.exp(my)) - np.pi / 2)
    dlat, dlon = lat[1] - lat[0], lon[1] - lon[0]
    f = np.hstack([field, field[:, :1]]) if east - west >= 359 else field
    J, I = np.meshgrid((lats - lat[0]) / dlat, ((lons - lon[0]) % 360) / dlon, indexing="ij")
    v = map_coordinates(f, [J, I], order=1, mode="nearest")
    vals = np.array([s[0] for s in stops], float)
    cols = np.array([[int(s[1][i:i + 2], 16) for i in (1, 3, 5)] for s in stops], float)
    t = np.linspace(vals[0], vals[-1], 255)
    pal = np.stack([np.interp(t, vals, cols[:, k]) for k in range(3)], 1)
    alpha = np.interp(t, vals, [s[2] for s in stops])
    idx = 1 + np.clip(np.rint((v - vals[0]) / (vals[-1] - vals[0]) * 254), 0, 254)
    img = Image.fromarray(idx.astype(np.uint8), "P")
    img.putpalette([0, 0, 0] + [int(round(x)) for x in pal.reshape(-1)])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path, transparency=bytes([0] + [int(round(a)) for a in alpha]), optimize=True)


WARM = [(-12, "#0b1440", 225), (-8, "#1d4fa8", 215), (-4, "#5f9fd0", 190), (-1.5, "#d5e4ef", 110), (0, "#f2f2f2", 60),
        (1.5, "#efd8d2", 110), (4, "#df8a6c", 190), (8, "#b5292a", 215), (12, "#4a0716", 225)]
CHANGE = [(-6, "#1f3f78", 215), (-3, "#6f9fd2", 190), (-1, "#dde8f1", 110), (0, "#f4f1ea", 60), (1, "#f5dfb5", 110),
          (3, "#ef9a4c", 190), (6, "#b8321b", 215), (9, "#5e0d10", 225)]
PWA = [(-100, "#8a5a2b", 0), (110, "#e9f6e5", 0), (125, "#bfe6b6", 150), (150, "#5cc28a", 200), (175, "#2a9fb5", 215),
       (200, "#2a63d0", 225), (250, "#5b2fa8", 235), (300, "#2b0f55", 240)]


def legend(stops, label, unit, lo, hi):
    return {"label": label, "unit": unit, "vmin": lo, "vmax": hi,
            "stops": [{"p": round((s[0] - lo) / (hi - lo), 4), "v": s[0], "c": s[1], "a": s[2]} for s in stops]}


def arrows(u, v, lat, lon, every=6, south=-40, north=40, scale=1.0, vmin=0.8):
    out = []
    for j in range(0, len(lat), every):
        if not south <= lat[j] <= north:
            continue
        for i in range(0, len(lon), every):
            a, b = float(u[j, i]) * scale, float(v[j, i]) * scale
            if math.hypot(a, b) >= vmin:
                out.append([round(float(lat[j]), 1), round(float(lon[i]), 1), round(a, 1), round(b, 1)])
    return out


def ksa_legend(k):
    import ksa
    return ksa.legend(k)


# ------------------------------------------------------------------ main
def main():
    clim_dir, state, out = sys.argv[1:4]
    # every map is drawn afresh each night: last night's maps are removed first, so a map that fails is missing
    # (and named in the log and in status["fig_count"]) instead of showing a stale day (Fahad, 14 Nov 2026)
    fig_dir = os.path.join(out, "fig")
    if os.path.isdir(fig_dir):
        old = [f for f in os.listdir(fig_dir) if f.endswith(".png")]
        for f in old:
            os.remove(os.path.join(fig_dir, f))
        print("old maps removed:", len(old), flush=True)
    os.makedirs(state, exist_ok=True)
    os.makedirs(out, exist_ok=True)
    clim = dict(np.load(os.path.join(clim_dir, "clim.npz")))
    print("climatology finite:", float(np.isfinite(clim["chi"]).mean()), float(np.nanmax(np.abs(clim["chi"]))), flush=True)
    hist_dir = os.path.join(state, "hist")
    os.makedirs(hist_dir, exist_ok=True)

    maps_only = os.environ.get("MAPS_ONLY") == "1"
    cycle = maps_cycle() if maps_only else latest_cycle()
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    print("GFS cycle", cycle, "(maps only)" if maps_only else "", flush=True)
    ec_cycle = cycle
    if maps_only:
        import ecmwf
        ec_cycle = ecmwf.latest_full(t0) or cycle
        if ec_cycle != cycle:
            ecmwf.ALIAS[cycle] = (ec_cycle, int((t0 - datetime.strptime(ec_cycle, "%Y%m%d%H").replace(
                tzinfo=timezone.utc)).total_seconds() // 3600))
        print("ECMWF cycle", ec_cycle, ecmwf.ALIAS.get(cycle), flush=True)

    # Arabian Sea tropical systems (tropic.py; Fahad, 2 Dec 2026: «هذا احد اهم المؤثرات ع طقس الجزيرة.. مثله مثل
    # الاخاديد.. المفترض ما نغفل عنه»): GFS and ECMWF each alone, 15 days, read beside the rest of the run
    tc_box = {}

    def _tropic():
        try:
            import tropic
            tc_box["tc"] = tropic.run(cycle, os.path.join(out, "fig"), log=lambda *a: print(*a, flush=True),
                                      ec_cycle=ec_cycle if maps_only else None)
        except Exception as e:  # noqa: BLE001
            print("tropic failed:", repr(e), flush=True)
    import threading as _th
    # both loaded before the thread: two threads importing cartopy at once stopped the maps run of 22 Dec 2026 ("partially
    # initialized module 'cartopy'")
    import cartopy.crs  # noqa: F401
    import cartopy.feature  # noqa: F401
    import pyshtools  # noqa: F401
    tc_thread = _th.Thread(target=_tropic, daemon=True)
    if os.environ.get("TROPIC", "1") == "1":
        tc_thread.start()

    # 1. analyses of the last HIST_DAYS days (cached)
    hist = {}
    for k in range(HIST_DAYS, 0, -1):
        dt = t0 - timedelta(days=k)
        p = os.path.join(hist_dir, dt.strftime("%Y%m%d") + ".npz")
        if not os.path.exists(p):
            try:
                f = gfs_fields(dt.strftime("%Y%m%d00"), 0)
                chi = sphere.velocity_potential(f["u"], f["v"], LAT1, LON1)
                np.savez_compressed(p, chi=(chi / 1e6).astype(np.float16), pw=f["pw"].astype(np.float16))
            except Exception as e:
                print("skip", dt.date(), e, flush=True)
                continue
        z = np.load(p)
        rec = {"chi": z["chi"].astype(np.float32) * 1e6, "pw": z["pw"].astype(np.float32)}
        if not (np.isfinite(rec["chi"]).all() and np.isfinite(rec["pw"]).all()):
            print("bad cached day", dt.date(), flush=True)
            os.remove(p)
            continue
        hist[dt] = rec
    for f in os.listdir(hist_dir):  # keep the cache small
        try:
            if datetime.strptime(f[:8], "%Y%m%d").replace(tzinfo=timezone.utc) < t0 - timedelta(days=HIST_DAYS + 2):
                os.remove(os.path.join(hist_dir, f))
        except ValueError:
            pass
    print("analyses", len(hist), flush=True)

    # 2. the forecast: day 0 (analysis) to FC_DAYS
    fc = {}
    for d in range(0, FC_DAYS + 1):
        base = ((Z500, T500) if d <= WAVE_DAYS else ()) + (mjofilt.Z800,) + ((mjofilt.APCP,) if d else ())
        have = {"u", "v", "pw"} | {n for n, _ in base}
        ing = tuple(x for x in ING.FIELDS if x[0] not in have) if ING.coef() else ()
        f = gfs_fields(cycle, d * 24, base)
        if ing:   # the ingredients apart, so a failed download never stops the night's run
            for t_ in range(2):
                try:
                    f.update(gfs_fields(cycle, d * 24, fields=list(ing)))
                    break
                except Exception as e:  # noqa: BLE001
                    print("ingredients download failed", d, repr(e)[:120], flush=True)
        fc[t0 + timedelta(days=d)] = {"chi": sphere.velocity_potential(f["u"], f["v"], LAT1, LON1), "pw": f["pw"],
                                      "z500": f.get("z500"), "t500": f.get("t500"),
                                      "z800": f.get("z800"), "apcp": f.get("apcp"),
                                      "ingr": {n: ING.cut(f[n]) for n, _ in ING.FIELDS if n in f}
                                      if ing and all(n in f for n, _ in ING.FIELDS) else None}
    print("forecast days", len(fc), flush=True)

    # 3. anomalies: minus climatology, minus the mean anomaly of the previous MEAN_DAYS days
    def anom(dt, rec):
        return rec["chi"] - clim_chi_1deg(clim, dt)
    past = [anom(dt, r) for dt, r in hist.items() if dt >= t0 - timedelta(days=MEAN_DAYS)]
    bias = np.mean(past, axis=0) if past else 0.0
    print("bias finite:", float(np.isfinite(bias).mean()) if not np.isscalar(bias) else bias,
          "forecast chi finite:", float(np.isfinite(fc[t0]["chi"]).mean()), flush=True)
    series = {}
    for dt, r in sorted({**hist, **fc}.items()):
        series[dt] = sphere.smooth(-(anom(dt, r) - bias) / 1e6)   # warm event positive, 10^6 m^2/s, planetary scales

    # 4. the forecast days. The upper (200 hPa) warm/cold event map, its 24 h change, its Hovmoller and its use in the
    #    report were removed on 25 Nov 2026 (Fahad, after Dr. Khalid: «نحتاج فقط السطحية»); only the low-level event
    #    (lowwarm.py) is kept. The 200 hPa velocity potential series stays: the Kelvin/Rossby filter and the RMM
    #    projection are built on it.
    days = sorted(fc)

    band = (LAT1 >= -15) & (LAT1 <= 15)

    # 6. RMM: observed, and a forecast through the wave-1 of the equatorial index
    rmm = read_rmm()
    rmm_by = {d: (r1, r2) for d, r1, r2, ph, amp in rmm}
    lam = np.radians(LON1)

    def wave1(dt):
        prof = series[dt][band].mean(0)
        return np.mean(prof * np.cos(lam)), np.mean(prof * np.sin(lam))
    X, Y = [], []
    for dt in sorted(series):
        if dt > t0 or dt < t0 - timedelta(days=90):
            continue
        if dt.date() in rmm_by:
            c, s = wave1(dt)
            X.append([c, s, 1.0]); Y.append(rmm_by[dt.date()])
    fit = None
    fc_rmm = []
    X, Y = np.array(X, dtype=float).reshape(-1, 3), np.array(Y, dtype=float).reshape(-1, 2)
    ok = np.isfinite(X).all(1) & np.isfinite(Y).all(1)
    X, Y = X[ok], Y[ok]
    print("rmm fit rows", len(X), flush=True)
    if len(X) >= 30:
        coef, *_ = np.linalg.lstsq(X, Y, rcond=None)
        pred = X @ coef
        r = [float(np.corrcoef(pred[:, k], Y[:, k])[0, 1]) for k in (0, 1)]
        fit = {"days": len(X), "r1": round(r[0], 2), "r2": round(r[1], 2)}
        last_obs = max(d for d in rmm_by if d <= t0.date()) if rmm_by else None
        off = np.zeros(2)
        if last_obs:
            dt_lo = datetime(last_obs.year, last_obs.month, last_obs.day, tzinfo=timezone.utc)
            if dt_lo in series:
                c, s = wave1(dt_lo)
                off = np.array(rmm_by[last_obs]) - np.array([c, s, 1.0]) @ coef
        for dt in days:
            c, s = wave1(dt)
            lead = (dt.date() - (last_obs or t0.date())).days
            if lead <= 0:
                continue
            p = np.array([c, s, 1.0]) @ coef + off * math.exp(-lead / 7.0)
            amp = float(math.hypot(*p))
            fc_rmm.append({"d": dt.strftime("%Y-%m-%d"), "r1": round(float(p[0]), 2), "r2": round(float(p[1]), 2),
                           "phase": rmm_phase(*p), "amp": round(amp, 2)})
    # with the JMA index the GFS wave-1 fit can be weak (19 Nov 2026 test: r2 0.32, the projection went back from
    # phase 5 to 4 against the observed eastward march): then the 15 days are the tested projection of season.py,
    # the last observed value carried east at the usual speed (8 degrees a day), amplitude kept
    if rmm and (fit is None or min(fit["r1"], fit["r2"]) < 0.6):
        d_l, r1_l, r2_l, _ph, amp_l = max((x for x in rmm if x[0] <= t0.date()), key=lambda x: x[0])
        a_l = math.degrees(math.atan2(r2_l, r1_l))
        fc_rmm = []
        for dt in days:
            lead = (dt.date() - d_l).days
            if lead <= 0:
                continue
            a = math.radians(a_l + 8.0 * lead)
            p = (amp_l * math.cos(a), amp_l * math.sin(a))
            fc_rmm.append({"d": dt.strftime("%Y-%m-%d"), "r1": round(p[0], 2), "r2": round(p[1], 2),
                           "phase": rmm_phase(*p), "amp": round(amp_l, 2)})
        fit = dict(fit or {}, method="speed")
        print("rmm forecast: usual-speed projection (GFS fit weak)", flush=True)
    obs = [{"d": d.isoformat(), "r1": round(r1, 2), "r2": round(r2, 2), "phase": ph, "amp": round(amp, 2)}
           for d, r1, r2, ph, amp in rmm if d >= t0.date() - timedelta(days=60)]

    # the marker line of the belt maps: the MJO core (the component's equatorial minimum); the upper warm/cold event
    # lines were removed on 25 Nov 2026 with the upper index
    def marks_for(dt):
        m = {"core": None}
        if mjof and dt.date().isoformat() in mjof["days"]:
            m["core"] = mjof["core"][mjof["days"].index(dt.date().isoformat())]
        return m

    # 7b. the MJO component of the 800 hPa height and of the rain (Wheeler-Kiladis filter, as in Dr Khalid's maps)
    mjof = None
    mjoz_by_d = {}
    fir_out = None   # the MJO component of each day, for the stacked belt chart
    try:
        mh = mjofilt.history(state, t0, mjofilt.HIST_DAYS, gfs_fields)
        ds = sorted(fc)
        fcl = []
        for k, dt in enumerate(ds):
            rain = None
            if k + 1 < len(ds) and fc[ds[k + 1]].get("apcp") is not None:
                prev_acc = fc[dt]["apcp"] if fc[dt].get("apcp") is not None else 0.0
                rain = mjofilt.band(np.maximum(fc[ds[k + 1]]["apcp"] - prev_acc, 0))
            fcl.append((dt.date(), mjofilt.band(fc[dt]["z800"]), rain))
        full, zf, rf, mjof = mjofilt.run(mh, fcl, t0.date())
        mjof["episodes"] = mjofilt.episodes(mjof, t0.date().isoformat())
        # the MJO beat in four sectors, Dr. Khalid's new FIR method (firbeat.py; Fahad, 5 Dec 2026: «طبق المنهج الجديد»)
        try:
            import firbeat
            fir_out = firbeat.run(mh, state, t0, gfs_fields)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("fir beat failed:", repr(e), flush=True)
        idx = [full.index(dt.date()) for dt in ds]
        trop = (mjofilt.LAT >= -35) & (mjofilt.LAT <= 35)
        zmax = float(np.percentile(np.abs(zf[idx][:, trop]), 99.5))
        rmax = float(np.percentile(np.abs(rf[idx][:, trop]), 99.5))
        figures.mjo_scales(zmax, rmax)
        for k, i in enumerate(idx):
            mk = marks_for(ds[k])
            mjoz_by_d[ds[k].date()] = zf[i]
            for kind, arr in (("mjoz", zf[i]), ("mjop", rf[i])):
                try:
                    # the region around the Arabian Peninsula in the dark style (Fahad, 3 Dec 2026)
                    figures.draw_mjo_region(os.path.join(out, "fig", f"{kind}_{k:02d}.png"), arr, mjofilt.LAT,
                                            mjofilt.LON, kind)
                except Exception as e:  # noqa: BLE001
                    print("figure failed", kind, k, repr(e), flush=True)
        print("mjo component episodes:", mjof["episodes"], flush=True)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("mjo component failed:", repr(e), flush=True)

    # 7c. the tropical waves in the 200 hPa velocity potential (Kelvin and Rossby families) and the belt maps of
    # the warm/cold event, all on one frame with the same marker lines
    tw = None
    belt_marks = []
    try:
        seq = sorted(series)
        byd = {dt.date(): -series[dt] * 1e6 for dt in seq}            # the chi anomaly, m^2/s
        d0, d1 = seq[0].date(), seq[-1].date()
        full_d = [d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)]
        have = sorted(byd)
        ser = []
        for d in full_d:                                             # a gap: linear between the neighbours
            if d in byd:
                ser.append((d, byd[d]))
                continue
            a = max(x for x in have if x < d)
            b = min(x for x in have if x > d)
            f_ = (d - a).days / (b - a).days
            ser.append((d, (1 - f_) * byd[a] + f_ * byd[b]))
        wk, wla, tw = wkfilt.run(ser, LAT1)
        past = [k for k, d in enumerate(full_d) if d < t0.date()]
        for fam in ("kel", "ros"):
            tw[fam + "_ref"] = round(float(np.std([tw[fam + "_ksa"][k] for k in past])) or 1.0, 2)
        tw["t0"] = t0.date().isoformat()
        print("tropical waves: days", len(full_d), "kel/ros over the Kingdom today",
              tw["kel_ksa"][full_d.index(t0.date())], tw["ros_ksa"][full_d.index(t0.date())], flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("tropical waves failed:", repr(e), flush=True)
        wk = None
    # 7d. the Kelvin and Rossby maps as in Dr Khalid's charts: a week of analyses and the forecast, one frame a day
    # (fig/twr_KK.png westward Rossby family, fig/twk_KK.png eastward Kelvin), the same scale and arrows in every frame
    twf = None
    if wk is not None:
        try:
            i0 = tw["days"].index(t0.date().isoformat())
            rng = [i for i in range(i0 - 7, len(tw["days"])) if i >= 0]
            for fam, kd in (("ros", "twr"), ("kel", "twk")):
                vecs = {i: sphere.divergent_wind(wk[fam][i], wla) for i in rng}
                ref = figures.wave_vec_ref(list(vecs.values()), wla)
                for k, i in enumerate(rng):
                    figures.draw_wave(os.path.join(out, "fig", f"{kd}_{k:02d}.png"), wk[fam][i] / 1e6, wla, LON1, kd,
                                      vecs[i], ref, day=tw["days"][i])
            twf = {"days": [tw["days"][i] for i in rng], "t0": rng.index(i0)}
            print("wave frames:", len(rng), flush=True)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("wave frames failed:", repr(e), flush=True)
    for k, dt in enumerate(days):
        mk = marks_for(dt)
        belt_marks.append({"d": dt.strftime("%Y-%m-%d"), **mk})
        try:
            if wk is not None:
                i = tw["days"].index(dt.date().isoformat())
                for fam in ("kel", "ros"):
                    a = wk[fam][i]
                    figures.draw_belt(os.path.join(out, "fig", f"{fam}_{k:02d}.png"), a / 1e6, wla, LON1, fam, marks=mk,
                                      vectors=sphere.divergent_wind(a, wla), contours=True)
        except Exception as e:  # noqa: BLE001
            print("figure failed", k, repr(e), flush=True)
        # the four maps stacked in one chart, with their colour bars and the same marker lines (Fahad, 14 Nov 2026)
        try:
            if wk is not None and dt.date() in mjoz_by_d:
                i = tw["days"].index(dt.date().isoformat())
                stamp = f"GFS  •  35°S–35°N  •  {dt:%Y-%m-%d} 12:00 UTC" + ("" if dt <= t0 else "  •  forecast")
                pans = [{"field": mjoz_by_d[dt.date()], "lat": mjofilt.LAT, "lon": mjofilt.LON, "kind": "mjoz",
                         "title": "1. MJO component at 800 hPa (blue favours convection)",
                         "sub": "MJO component  •  z800, eastward k 1–3, 20–100 d"}]
                for fam, t_ in (("kel", "2. Kelvin family, eastward (blue favours convection)"),
                                ("ros", "3. Rossby family, westward (blue favours convection)")):
                    p_ = wkfilt.FAMILIES[fam]
                    a = wk[fam][i]
                    pans.append({"field": a / 1e6, "lat": wla, "lon": LON1, "kind": fam, "contours": True,
                                 "vectors": sphere.divergent_wind(a, wla), "title": t_,
                                 "sub": f"{'eastward' if p_['east'] else 'westward'} χ200  •  "
                                        f"{p_['pmin']:g}–{p_['pmax']:g} d, {p_['cmin']:g}–{p_['cmax']:g} m/s, k {p_['kmin']}–{p_['kmax']}"
                                        "  •  divergent wind vectors"})
                figures.draw_belt_stack(os.path.join(out, "fig", f"belt_{k:02d}.png"), pans, marks=mk,
                                        title="Tropical belt overview", stamp=stamp)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("belt stack failed", k, repr(e), flush=True)

    # 8. moisture over Saudi Arabia: precipitable water against the climatology. The report reads GFS (st.pw);
    #    the page's table and Arabia map are ECMWF when its run is there (Fahad, 20 Nov 2026: «جدول الماء القابل
    #    للهطول مع الخريطة اسفله في نفس الصفحة نكتفي بالاوروبي»), 16 days (IFS open data reaches 360 h)
    plat, plon = clim["pw_lat"], clim["pw_lon"]
    from scipy.ndimage import map_coordinates

    def pw_rows_of(get):
        rows_ = []
        for k, dt in enumerate(days):
            g_ = get(dt)
            if g_ is None:
                continue
            row = {"d": dt.strftime("%Y-%m-%d")}
            for key, (name, s, n, w, e) in BOXES.items():
                g = box_mean(g_, LAT1, LON1, s, n, w, e)
                c = box_mean(clim["pw"][doy(dt)], plat, plon, s, n, w, e)
                row[key] = {"pw": round(g, 1), "clim": round(c, 1), "pct": int(round(100 * g / max(c, 1)))}
            rows_.append(row)
        return rows_

    def pw_maps(get):
        for k, dt in enumerate(days):
            g_ = get(dt)
            if g_ is None:
                continue
            cl = clim["pw"][doy(dt)]
            J = (LAT1[:, None] - plat[0]) / (plat[1] - plat[0]) * np.ones((1, len(LON1)))
            I = (LON1[None, :] - plon[0]) / (plon[1] - plon[0]) * np.ones((len(LAT1), 1))
            clim1 = map_coordinates(cl, [J, I], order=1, mode="nearest")
            pct = 100 * g_ / np.maximum(clim1, 1)
            sub_j = (LAT1 >= 5) & (LAT1 <= 40)
            sub_i = (LON1 >= 25) & (LON1 <= 65)
            mercator_png(os.path.join(out, "pw", f"{k:02d}.png"), pct[np.ix_(sub_j, sub_i)], LAT1[sub_j], LON1[sub_i], PWA,
                         south=6, north=39, west=25, east=65, w=400)
            try:
                figures.draw(os.path.join(out, "fig", f"pw_{k:02d}.png"), pct[np.ix_(sub_j, sub_i)], LAT1[sub_j],
                             LON1[sub_i], "pw", (25, 65, 6, 39), width_px=1100)
            except Exception as e:
                print("figure failed pw", k, e, flush=True)

    pw_rows = pw_rows_of(lambda dt: fc[dt]["pw"])
    ecpw_q = {}
    pw_ec, pw_model = None, "gfs"
    try:
        import ecmwf
        if ecmwf.available(cycle, 360):
            ecpw = {}
            for dt in days:
                fh_ = int((dt - t0).total_seconds() // 3600)
                try:
                    a_ = ecmwf._at(cycle, fh_, "tcwv", "")
                    ecpw[dt] = np.asarray(a_, dtype=np.float32)[::4, ::4]   # 0.25 -> the 1 degree grid (same points)
                    ecpw_q[dt] = np.asarray(a_, dtype=np.float32)          # 0.25 for the regions' table (pwreg)
                except Exception as e:  # noqa: BLE001
                    print("ECMWF PW failed", dt, repr(e)[:120], flush=True)
            if len(ecpw) >= len(days) - 1:
                pw_ec = pw_rows_of(lambda dt: ecpw.get(dt))
                pw_model = "ecmwf"
                pw_maps(lambda dt: ecpw.get(dt) if dt in ecpw else fc[dt]["pw"])
    except Exception as e:  # noqa: BLE001
        print("ECMWF PW failed", repr(e)[:160], flush=True)
    if pw_ec is None:
        pw_maps(lambda dt: fc[dt]["pw"])
    print("PW table and map:", pw_model, flush=True)
    # the page's table by region (Fahad, 25 Nov 2026: «قسمها الى مناطق افضل»): the thirteen regions, Makkah and
    # Madinah split into coast and inland; ECMWF 0.25 when the table is ECMWF, else GFS 1 degree; the boxes above stay
    pw_reg = None
    try:
        import pwreg
        lat_q, lon_q = np.linspace(90, -90, 721), np.arange(0, 360, 0.25)
        rows_ = []
        for dt in days:
            if pw_model == "ecmwf" and dt in ecpw_q:
                f_, la_, lo_ = ecpw_q[dt], lat_q, lon_q
            elif pw_model == "gfs" and fc.get(dt) is not None:
                f_, la_, lo_ = fc[dt]["pw"], LAT1, LON1
            else:
                continue
            rows_.append({"d": dt.strftime("%Y-%m-%d"), **pwreg.row(f_, la_, lo_, doy(dt), pw_model)})
        if rows_:
            pw_reg = {"model": pw_model, "names": pwreg.names(), "rows": rows_}
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("PW by region failed", repr(e)[:160], flush=True)

    # 8a2. the Kingdom maps (Fahad, 17 Nov 2026): humidity at 700 and 500 hPa, where the surface winds meet with any
    #      surface low over the Red Sea or land, and the 500 hPa temperature; GFS 0.25, 12 UTC of every day of the page
    # the German ICON (Fahad, 19 Dec 2026: «غير الأنهار الجوية إلى الألماني، وغير درجات الحرارة السطحية برضو إلى
    # الألماني، وغير أماكن تصادم الرياح في الجزيرة العربية والبحر الأحمر إلى الألماني»): the 2 m temperature map, the
    # winds of the collision maps, and the river (river.py) read ICON to 7.5 days, the old model after
    icon_ok = False
    try:
        import icon
        icon_ok = icon.prepare(cycle)
    except Exception as e:  # noqa: BLE001
        print("ICON reader failed:", repr(e)[:160], flush=True)
    ksa_out = {"days": [], "lows": [], "rst": [], "extent": [33.0, 57.5, 14.0, 33.5]}
    wind_days, wmeta_, vals_days, vmeta_ = {}, None, {}, None
    try:
        import ksa
        import ecmwf
        # ECMWF since 19 Nov 2026 (Fahad: «غيرها في الموقع كلها الى الاوروبي»); GFS answers any field IFS lacks
        ec_ok = ecmwf.available(cycle, 360)
        src = ecmwf.fields_like_gfs(gfs_fields) if ec_ok else gfs_fields
        if icon_ok:      # the 2 m temperature (kt2) from ICON
            src = icon.fields_like_gfs(src, allow=icon.TEMP2M)
            ksa_out["t2_model"] = "icon"
        ksa_out["model"] = "ecmwf" if ec_ok else "gfs"
        ksa_out["wind_model"] = "gfs"
        print("kingdom maps source:", ksa_out["model"], flush=True)
        stat = None
        for k, dt in enumerate(days):
            try:
                n0 = ecmwf.FALLBACK["n"]
                fh_k = int((dt - t0).total_seconds() // 3600)
                if icon_ok:
                    icon.LAST.icon = False
                f_ = ksa.fields(src, cycle, fh_k, stat)
                t2_icon = icon_ok and icon.last_icon()
                model_ = "الأوروبي" if ec_ok and ecmwf.FALLBACK["n"] == n0 else "الأمريكي"
                # winds at 700 and 500 hPa from GFS (Fahad, 20 Nov 2026: «الرياح الدكتور دائما يقول الأمريكي ادق
                # فيها»): the kw7/kw5 maps and the page's arrows; humidity and T500 stay ECMWF
                if ec_ok or icon_ok:
                    ksa.gfs_winds(f_, gfs_fields, cycle, fh_k)
                if stat is None:
                    stat = {"hgt": f_["hgt"], "land": f_["land"]}
                lw_ = ksa.lows(f_)
                try:
                    rs_ = ksa.rst(f_)
                except Exception as e:  # noqa: BLE001
                    print("red sea trough failed", k, repr(e)[:120], flush=True)
                    rs_ = None
                for kd in ksa.KINDS:
                    if kd == "kt2" and icon_ok and not t2_icon:
                        continue    # the 2 m temperature is ICON alone, to the end of its run (Fahad 19 Dec 2026)
                    ksa.draw(os.path.join(out, "fig", f"{kd}_{k:02d}.png"), kd, f_, lw_, rs_, width_px=1400,
                             when=dt.date(), model="الأمريكي" if kd in ksa.GFS_KINDS else
                             ("الألماني" if kd == "kt2" and t2_icon else model_), run=cycle)
                try:
                    wp_, wmeta_ = ksa.wind_pack(f_)
                    wind_days[k] = wp_
                    vals_days[k], vmeta_ = ksa.vals_pack(f_)
                except Exception as e:  # noqa: BLE001
                    print("kingdom winds failed", k, repr(e)[:120], flush=True)
            except Exception as e:  # noqa: BLE001
                print("kingdom maps failed", k, repr(e)[:160], flush=True)
                lw_, rs_ = None, None
            ksa_out["days"].append(dt.strftime("%Y-%m-%d"))
            ksa_out["lows"].append(lw_)
            ksa_out["rst"].append({"north": rs_["north"], "reach": rs_["reach"]} if rs_ else (None if lw_ is None else False))
        # the winds at 700 and 500 hPa for the page's arrows: one file, day after day, zeros for a missing day
        if wind_days:
            blank = np.zeros_like(next(iter(wind_days.values())))
            with open(os.path.join(out, "ksa_wind.bin"), "wb") as fh_:
                for k in range(len(days)):
                    fh_.write(wind_days.get(k, blank).tobytes())
            ksa_out["wind"] = {**wmeta_, "file": "ksa_wind.bin", "days": len(days),
                               "missing": [k for k in range(len(days)) if k not in wind_days]}
        if vals_days:
            blank = np.zeros_like(next(iter(vals_days.values())))
            with open(os.path.join(out, "ksa_vals.bin"), "wb") as fh_:
                for k in range(len(days)):
                    fh_.write(vals_days.get(k, blank).tobytes())
            ksa_out["vals"] = {**vmeta_, "file": "ksa_vals.bin", "days": len(days),
                               "missing": [k for k in range(len(days)) if k not in vals_days]}
        # our identity (mapid.py, 17 Dec 2026): names and wind arrows are in the pictures, and the map panel sits inside
        # the picture under the header strip: the page's tap reads it from "box" (fractions x0, x1, y0, y1 from the bottom)
        try:
            import mapid
            if mapid.ON:
                ksa_out["baked"] = True
                ksa_out["box"] = {kd: mapid.BOX[kd] for kd in ksa.KINDS if kd in mapid.BOX}
        except Exception as e:  # noqa: BLE001
            print("kingdom map boxes failed", repr(e)[:120], flush=True)
        # 8a2b. RH700/RH500/T500 every 3 hours, ECMWF (Fahad, 28 Nov 2026: «حتى هذه انقلها بالساعات»)
        if True:   # GFS frames when ECMWF is not complete (ksa.hourly), never the daily picture alone
            try:
                import glob
                for f_old in glob.glob(os.path.join(out, "fig", "k*h_??_??.webp")):
                    os.remove(f_old)
                ksa.hourly(gfs_fields, cycle, os.path.join(out, "fig"), ksa_out)
            except Exception as e:  # noqa: BLE001
                print("kingdom hourly failed:", repr(e), flush=True)
        print("kingdom surface lows:", [[(x["where"], x["p"]) for x in l] if l else l for l in ksa_out["lows"]], flush=True)
        print("red sea trough reach:", [r["north"] if r else r for r in ksa_out["rst"]], flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("kingdom maps failed:", repr(e), flush=True)

    # 8a3. where the afternoon winds collide around Taif (Fahad, 17 Nov 2026): the Al-Hada / Ash-Shafa edge or east and
    #      north-east of Taif; 7 days before today, today and 7 after, timeline + one map per day (taifconv.py)
    taifc_out = None
    try:
        import taifconv
        # GFS (Fahad, 19 Nov 2026 evening, after Dr. Khalid: «معطيات GFS المخصصة لسحب الحمل الحراري "بيئات العواصف
        # الرعدية" أفضل من ECMWF لكن رقعة الأمطار لا»): the storm-environment maps (surface collision, CAPE) stay on GFS;
        # humidity, T500, winds and the Red Sea flow stay on ECMWF
        # since 19 Dec 2026 the winds from ICON (Fahad: «أماكن تصادم الرياح ... إلى الألماني»), CAPE and rain GFS
        coll_src = icon.fields_like_gfs(gfs_fields, allow=icon.WINDS) if icon_ok else gfs_fields
        taifconv.ICON_ONLY = icon_ok
        taifc_out = taifconv.run(coll_src, cycle, os.path.join(out, "fig"), model="الألماني" if icon_ok else "الأمريكي")
        taifc_out["model"] = "icon" if icon_ok else "gfs"
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("taif collision failed:", repr(e), flush=True)
    # 8a3b. the collision map every 3 hours, day and night (Fahad, 27 Nov 2026): tconvh_KK_HH.webp, rows[k]["hours"]
    if taifc_out:
        try:
            import glob
            for f in glob.glob(os.path.join(out, "fig", "tconvh_??_??.webp")):
                os.remove(f)   # frames of the previous night
            taifconv.hourly(coll_src, cycle, os.path.join(out, "fig"), taifc_out)
        except Exception as e:  # noqa: BLE001
            print("collision hourly failed:", repr(e), flush=True)
    # the nightly report's Makkah reading keeps the GFS collision (report logic unchanged, 19 Nov 2026)
    taifc_gfs = None
    try:
        import taifconv
        if (taifc_out or {}).get("model") == "gfs":
            taifc_gfs = taifc_out
        else:
            taifconv.ICON_ONLY = False      # the report reads every day, from GFS
            taifc_gfs = taifconv.run(gfs_fields, cycle, os.path.join(out, "fig"), draw=False)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("taif collision failed:", repr(e), flush=True)

    # 8a4. the Red Sea flow toward the coasts (Fahad, 19 Nov 2026: «نضيفها لقسم الرياح خاصة لتوقع السواحل»): low-level
    #      wind along the sea, where the southerly meets the northerly, sea CAPE; today and 7 days after (redsea.py)
    rsflow_out = None
    try:
        import redsea
        # GFS alone, winds and energy, all its days (Fahad, 22 Dec 2026, on both Red Sea maps: «الأمريكي افضل فيهما كما
        # كان سابقا»); from 19 to 22 Dec 2026 the winds were ICON
        rsflow_out = redsea.run(gfs_fields, cycle, os.path.join(out, "fig"))
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("red sea flow failed:", repr(e), flush=True)
    # 8a4b. both maps of the «الحمل الحراري» tab every 3 hours (Fahad, 27 Nov 2026: «أبيها بالساعات تتحرك وليست
    #       بالايام.. أمامنا موجات ليلية»): rsf_KK_HH.webp / rsc_KK_HH.webp, rows[k]["hours"] (redsea.hourly)
    if rsflow_out:
        try:
            import glob
            for f in glob.glob(os.path.join(out, "fig", "rs[fc]_??_??.webp")):
                os.remove(f)   # frames of the previous night
            redsea.hourly(gfs_fields, cycle, os.path.join(out, "fig"), rsflow_out)
        except Exception as e:  # noqa: BLE001
            print("red sea hourly failed:", repr(e), flush=True)

    # 8a4c. the upper jet and where it lifts the air, every 3 hours, GFS 0.25 (jetmap.py; Fahad, 5 Dec 2026: «الرفع أمام
    #       اللون الأخضر مباشرة»): jet speed 250 hPa, divergence 200-300 hPa, 500 hPa heights; fig/jet_KK_HH.webp
    jet_out = None
    try:
        import jetmap
        jet_out = jetmap.run(gfs_fields, cycle, os.path.join(out, "fig"), log=print)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("jet map failed:", repr(e), flush=True)

    # 8a5. the atmospheric river from the Arabian Sea toward the Red Sea and the south-west, ECMWF only (river.py;
    #      Fahad, 22 Nov 2026: «اعتمد ع الأوروبي فقط توضح فيها النهر المتدفق بلون مميز يتحرك بتقدم الأيام»)
    river_out = None
    try:
        import river
        # the river pictures carry the days the river meets the warm event and the MJO signal (tabx fertility rows,
        # Fahad 16 Dec 2026): the night run draws them after tabx, the maps refresh now with the published rows
        # already on the page from this same ICON run (iconmaps.py draws it the moment the run is complete, 22 Dec 2026)
        if maps_only and icon_ok and icon_published(out) >= icon.run_for(cycle)[0]:
            print("river: ICON run", icon.run_for(cycle)[0], "is already on the page", flush=True)
        else:
            river_out = river.run(cycle, os.path.join(out, "fig"), log=lambda *a, **k: print(*a, flush=True),
                                  gfs_fields=gfs_fields, defer=True, use_icon=icon_ok)
            if maps_only:
                river.draw_rivers(river_fert_prev(out))
    except Exception as e:  # noqa: BLE001
        print("river failed:", repr(e), flush=True)
    if icon_ok:      # the ICON files of this run (~3 GB) leave the runner's disk; the grid index stays
        try:
            import glob
            for f_old in glob.glob(os.path.join(icon.CACHE, "*.grib2")):
                os.remove(f_old)
            print("ICON fallbacks to the old model:", icon.FALLBACK["n"], flush=True)
        except Exception as e:  # noqa: BLE001
            print("ICON cache cleanup failed:", repr(e)[:120], flush=True)

    # 8a6. chance of a severe storm, the next 8 Makkah days, GFS 0.25 ingredients (Fahad, 22 Nov 2026; svrprob.py):
    #      svr.json + fig/svr_KK.png, read by the model page's «احتمال العاصفة الشديدة» layer
    try:
        import svrprob
        svr_out = svrprob.run(cycle, os.path.join(out, "fig"))
        with open(os.path.join(out, "svr.json"), "w") as fh_:
            json.dump(svr_out, fh_, ensure_ascii=False, separators=(",", ":"))
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("severe storm chance failed:", repr(e), flush=True)
    # 8a7. the same layer from ECMWF for the model page's ECMWF tab (Fahad, 29 Nov 2026: each model its own; svrec.py):
    #      svr_ec.json + fig/svre_KK.png
    try:
        import ecmwf
        import svrec
        if ecmwf.available(cycle, 198):
            sve = svrec.run(cycle, os.path.join(out, "fig"))
            if sve["days"]:
                with open(os.path.join(out, "svr_ec.json"), "w") as fh_:
                    json.dump(sve, fh_, ensure_ascii=False, separators=(",", ":"))
        else:
            print("severe storm chance ECMWF: run not complete, skipped", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("severe storm chance ECMWF failed:", repr(e), flush=True)

    # 8b. synoptic Rossby waves at 500 hPa (wavenumbers 4-8) and their activity flux
    wave_rows = []
    for k, dt in enumerate(days[:WAVE_DAYS + 1]):
        z = fc[dt].get("z500")
        if z is None:
            continue
        zp = waves.band(z)
        fx, fy = waves.plumb_flux(zp, LAT1, LON1)
        marks = waves.extremes(zp, LAT1, LON1, (5, 55, 5, 95))
        try:
            import mapid
            figures.draw_waves(os.path.join(out, "fig", f"wave_{k:02d}.png"), zp, fx, fy, LAT1, LON1, (5, 95, 5, 55), marks,
                               day=mapid.when_txt(dt, 15).split("  ·  ")[0], src=mapid.run_txt("GFS", cycle))
        except Exception as e:
            print("wave figure failed", k, e, flush=True)
        # deepest wave trough next to the Kingdom (a trough axis need not be a closed low)
        jb, ib = (LAT1 >= 16) & (LAT1 <= 30), (LON1 >= 26) & (LON1 <= 48)
        sub = zp[np.ix_(jb, ib)]
        jj, ii = np.unravel_index(int(np.argmin(sub)), sub.shape)
        trough = [("L", float(LAT1[jb][jj]), float(LON1[ib][ii]), float(sub[jj, ii]))] if sub[jj, ii] <= -15 else []
        ridge = [m for m in waves.extremes(zp, LAT1, LON1, (10, 35, 46, 70), size=11, minimum=15) if m[0] == "H"]
        row = {"d": dt.strftime("%Y-%m-%d")}
        if trough:
            t = min(trough, key=lambda m: m[3])
            row["trough"] = {"lat": t[1], "lon": t[2], "v": int(round(t[3])), "area": trough_area(t[1], t[2])}
        if ridge:
            r = max(ridge, key=lambda m: m[3])
            row["ridge"] = {"lat": r[1], "lon": r[2], "v": int(round(r[3]))}
        wave_rows.append(row)

    # 8b2. northern cold troughs, tracked day by day for 15 days
    trough_tracks = []
    try:
        tdays = [(dt.date(), troughs.day_troughs(fc[dt]["z500"], fc[dt].get("t500"), LAT1, LON1))
                 for dt in days[:WAVE_DAYS + 1] if fc[dt].get("z500") is not None]
        trough_tracks = troughs.to_json(troughs.track(tdays))
        print("cold troughs:", [(t["days"][0]["d"], t["arrive"], t["deepest"]) for t in trough_tracks], flush=True)
    except Exception as e:
        print("trough tracking failed:", repr(e), flush=True)

    # 8c. where the winds meet in the afternoon of the report day (11:00 to 17:00 Makkah), 0.25 degree: the zones
    #     where storms start (collide.py), and the kind of the storms from the 500 hPa temperature (pattern.py)
    conv_rows = []
    collide_out = None
    first = t0.replace(hour=21, minute=0)          # 00:00 Makkah time = 21 UTC
    if first < t0:
        first += timedelta(days=1)
    try:
        hrs, hg = [], None
        for uh in collide.UTC_HOURS:
            vt = first + timedelta(hours=3 + uh)    # the Makkah day starts at 21 UTC; 08 UTC is 11 hours later
            fh = int((vt - t0).total_seconds() // 3600)
            try:
                f = gfs_fields(cycle, fh, res="0p25", fields=collide.FIELDS + ([] if hg is not None else collide.HGT))
            except Exception as e:  # noqa: BLE001
                print("collision fields unavailable", fh, repr(e)[:120], flush=True)
                continue
            if hg is None:
                hg = f.pop("hgt")
            la = np.linspace(90, -90, f["u10"].shape[0])
            lo = np.linspace(0, 360, f["u10"].shape[1], endpoint=False)
            sub = {}
            for n_, a_ in f.items():
                sub[n_], cla, clo = collide.cut(a_, la, lo)
            sub["hgt"] = collide.cut(hg, la, lo)[0]
            hrs.append((vt, sub))
        if hrs:
            zs = collide.zones(hrs, cla, clo, sa_geo.regions())
            collide_out = {"day": (first + timedelta(hours=3)).date().isoformat(), "hours": len(hrs), "zones": zs,
                           "lines": [collide.zone_text(z) for z in zs]}
            print("collision zones:", collide_out["lines"], flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("collision zones failed:", repr(e), flush=True)
    # 8c2. the evening storms of the coastal plains (plains.py, Fahad 15 Nov 2026): written into the region's
    #      line of the rain report only when the enhancers are there
    plains_out = None
    try:
        dd = (first + timedelta(hours=3)).date()
        prow = next((r for r in pw_rows if r["d"] == dd.isoformat()), None)
        if prow:
            pct_of = lambda la_, lo_: prow["southwest" if la_ < 20 else "west"]["pct"]
            prs, eds = plains.check_all(lambda c, h, f: gfs_fields(c, h, res="0p25", fields=f), cycle, dd, pct_of,
                                        log=lambda *a: print(*a, flush=True))
            # the mountain edges and the harrat (Fahad 16 Nov 2026) ride in the same block
            plains_out = {"day": dd.isoformat(), "cycle": cycle, "rows": prs, "edges": eds}
            print("plains named:", [r["key"] for r in prs if plains.named(r)[0]], flush=True)
            print("edges named:", [r["key"] for r in eds if plains.edge_named(r)[0]], flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("plains check failed:", repr(e), flush=True)
    # 8c3. wide lift of a deep moist layer (stratiform rain), region by region (strat.py, 19 Nov 2026 test)
    strat_out = None
    try:
        import strat
        strat_out = strat.compute(lambda c, h, f: gfs_fields(c, h, res="0p25", fields=f), cycle,
                                  (first + timedelta(hours=3)).date(), log=lambda *a: print(*a, flush=True))
        print("strat:", {k: v["frac"] for k, v in ((strat_out or {}).get("regions") or {}).items() if v["frac"]}, flush=True)
    except Exception as e:  # noqa: BLE001
        print("strat failed:", repr(e), flush=True)
    pattern_out = None
    try:
        dd = (first + timedelta(hours=3)).date()
        vt = datetime(dd.year, dd.month, dd.day, 12, tzinfo=t0.tzinfo)     # 15:00 Makkah, the storms' hour
        near = min(fc, key=lambda k: abs((k - vt).total_seconds()))
        if abs((near - vt).total_seconds()) <= 6 * 3600 and fc[near].get("t500") is not None:
            pattern_out = {"day": dd.isoformat(), "t": near.strftime("%Y-%m-%dT%H:%MZ"),
                           "boxes": pattern.boxes(fc[near]["t500"], LAT1, LON1, dd)}
            print("pattern:", {k: (v["anom"], v["kind"]) for k, v in pattern_out["boxes"].items()}, flush=True)
    except Exception as e:  # noqa: BLE001
        print("pattern failed:", repr(e), flush=True)

    # (the atmospheric rivers and the Arctic Oscillation are no longer shown on the page)
    ar_data = None

    # the report is written near midnight Makkah time, so it is about the day that starts then
    mk = datetime.now(timezone.utc) + timedelta(hours=3)
    day0 = mk.date() + timedelta(days=1 if mk.hour >= 18 else 0)

    ao = None

    # 10. assessment and report (written from fixed templates)
    month = t0.month
    wet_season = month in (11, 12, 1, 2, 3, 4)
    cold_season = month in (10, 11, 12, 1, 2, 3, 4)
    ao_cold = None
    if ao and ao["fc"] and cold_season:
        low = min(ao["fc"][:11], key=lambda x: x["mean"])
        if low["mean"] <= -1.5:
            ao_cold = low
    now_obs = obs[-1] if obs else None
    # ENSO for the seasonal outlook (season.py): Nino 3.4 anomaly of the last month published by PSL
    enso = None
    try:
        rows_e = {}
        for line in get("https://psl.noaa.gov/data/correlation/nina34.anom.data").decode("latin-1").splitlines():
            p_ = line.split()
            if len(p_) == 13 and p_[0].isdigit() and len(p_[0]) == 4:
                for m_ in range(12):
                    v_ = float(p_[m_ + 1])
                    if abs(v_) < 90:
                        rows_e[(int(p_[0]), m_ + 1)] = v_
        if rows_e:
            k_ = max(rows_e)
            enso = {"m": f"{k_[0]}-{k_[1]:02d}", "v": rows_e[k_]}
        print("enso:", enso, flush=True)
    except Exception as e:  # noqa: BLE001
        print("enso failed:", repr(e), flush=True)
    # IOD (DMI) and QBO (30 hPa wind) for the stage-1 background line of the nearest-wave study (report7.stages; Fahad
    # 9 Dec 2026: background modifiers only, never a trigger). Same PSL monthly table as Nino 3.4; the DMI lags months
    bg = {}
    for key_, url_ in (("iod", "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data"),
                       ("qbo", "https://psl.noaa.gov/data/correlation/qbo.data")):
        try:
            rows_b = {}
            for line in get(url_).decode("latin-1").splitlines():
                p_ = line.split()
                if len(p_) == 13 and p_[0].isdigit() and len(p_[0]) == 4:
                    for m_ in range(12):
                        v_ = float(p_[m_ + 1])
                        if abs(v_) < 90:
                            rows_b[(int(p_[0]), m_ + 1)] = v_
            if rows_b:
                k_ = max(rows_b)
                bg[key_] = {"m": f"{k_[0]}-{k_[1]:02d}", "v": rows_b[k_]}
        except Exception as e:  # noqa: BLE001
            print(key_, "failed:", repr(e), flush=True)
    print("iod/qbo:", bg, flush=True)
    # the JMA MJO index (OLR + u850 + u200, ENSO removed), the one Dr. Khalid reads; used by the seasonal outlook
    # (Fahad, 19 Nov 2026: «اجعل التذبذب كما لدى الدكتور تمامًا»)
    rmm_jma = []
    tb_out = None
    try:
        txt_j = get("https://ds.data.jma.go.jp/tcc/tcc/products/clisys/mjo/figs/olr0-sst1_1991-2021/rmm8.csv").decode("latin-1")
        for line in txt_j.splitlines():
            if line.startswith("#") or not line.strip():
                continue
            p_ = [x.strip() for x in line.split(",")]
            rmm_jma.append({"d": f"{int(p_[0]):04d}-{int(p_[1]):02d}-{int(p_[2]):02d}", "r1": round(float(p_[3]), 2),
                            "r2": round(float(p_[4]), 2), "phase": int(p_[5]), "amp": round(float(p_[7]), 2),
                            "lon": round(float(p_[6]), 1)})
        # the 45-day sub-seasonal index in four sectors (tbreaks.py; Fahad, 2 Dec 2026, after Dr. Khalid's chart)
        try:
            import tbreaks
            tb_out = tbreaks.run([(date.fromisoformat(x["d"]), x["r1"], x["r2"]) for x in rmm_jma],
                                 os.path.join(out, "fig"), log=lambda *a: print(*a, flush=True))
        except Exception as e:  # noqa: BLE001
            print("tbreaks failed:", repr(e), flush=True)
        rmm_jma = rmm_jma[-60:]
        print("rmm jma:", rmm_jma[-1] if rmm_jma else None, flush=True)
    except Exception as e:  # noqa: BLE001
        print("rmm jma failed:", repr(e), flush=True)
    # tropical convection map with the MJO centre line (convmap.py; Fahad, 19 Nov 2026)
    # «الحكم المداري»: our own MJO index from CFS clouds and winds, its forecast and the verdict (tropverdict.py;
    # Fahad, 9 Dec 2026, «الحزمة كاملة»); its fields also draw the envelope line and wind arrows on the convection map
    tv_out, tvf = None, None
    try:
        import tropverdict
        try:
            prev_tv = json.load(open(os.path.join(out, "mjo.json"))).get("tv")
        except Exception:  # noqa: BLE001
            prev_tv = None
        tv_out = tropverdict.run(state, datetime.now(timezone.utc).date(), os.path.join(out, "fig"), prev=prev_tv,
                                 log=lambda *a: print(*a, flush=True))
        p_ = os.path.join(state, "tv_fields.npz")
        if os.path.exists(p_):
            tvf = dict(np.load(p_, allow_pickle=False))
    except Exception as e:  # noqa: BLE001
        print("tropical verdict failed:", repr(e), flush=True)
    olr_out = None
    try:
        import convmap
        olr_out = convmap.run(gfs_fields, cycle, os.path.join(out, "fig"), rmm_jma[-1] if rmm_jma else None,
                              log=lambda *a: print(*a, flush=True), tvf=tvf,
                              fir_lon=((fir_out or {}).get("mjo") or {}).get("lon"))
    except Exception as e:  # noqa: BLE001
        print("olr map failed:", repr(e), flush=True)
    # the low-level warm/cold event (2 m / 800 hPa) with its energy panel and 24 h change (lowwarm.py; Fahad, 19 Nov 2026)
    lw_out = None
    try:
        import lowwarm
        lw_out = lowwarm.run(gfs_fields, cycle, [dt.date() for dt in days], os.path.join(out, "fig"),
                             log=lambda *a: print(*a, flush=True), state=state)
    except Exception as e:  # noqa: BLE001
        print("lowwarm failed:", repr(e), flush=True)
    # the core tool (coretool.py; Fahad 11 Dec 2026 «انشر كل شيء وابني كل شيء بشكل متوافق»): the core's structure and
    # waves, and the tested east-west moistening verdict (76 % east / 26 %), on the core of the tropical verdict
    core_out = None
    try:
        import coretool
        cdir = os.path.join(state, "hist") if state else None
        if cdir:
            os.makedirs(cdir, exist_ok=True)
        lon0 = None
        try:   # one core on the site: the warm/cold event's (wcevent.py, Fahad 16 Dec 2026)
            import wcevent
            _rows = (((lw_out or {}).get("pool") or {}).get("wce") or {}).get("rows")
            lon0 = lambda dd: wcevent.core_on(state, dd, _rows)   # noqa: E731  (the day the core tool shows)
        except Exception as e:  # noqa: BLE001
            print("warm/cold event core for the core tool failed:", repr(e), flush=True)
        core_out = coretool.live(tv_out, datetime.now(timezone.utc).date(), os.path.join(out, "fig"), cache=cdir,
                                 log=lambda *a: print(*a, flush=True), lon0=lon0)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("core tool failed:", repr(e), flush=True)
    if tc_thread.is_alive() or tc_thread.ident:
        tc_thread.join(timeout=1800)
    surge = []
    for row in pw_rows[1:11]:
        for key, (name, *_b) in BOXES.items():
            v = row[key]
            if v["pct"] >= 150 and v["pw"] - v["clim"] >= 5:
                surge.append({"d": row["d"], "region": name, "pct": v["pct"], "pw": v["pw"]})
    status = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "cycle": cycle,
        "rmm_now": now_obs, "rmm_obs": obs, "rmm_fc": fc_rmm, "fit": fit,
        # the official index lags by two days; today's value is the calibrated GFS estimate
        "rmm_today": next((x for x in fc_rmm if x["d"] == t0.strftime("%Y-%m-%d")), None),
        "waves": wave_rows, "conv": conv_rows, "collide": collide_out, "plains": plains_out, "strat": strat_out, "pattern": pattern_out, "ar": ar_data,
        "wet_season": wet_season, "enso": enso, "iod": bg.get("iod"), "qbo": bg.get("qbo"), "rmm_jma": rmm_jma, "tb": tb_out, "fir": fir_out, "tc": tc_box.get("tc"), "olr": olr_out, "tv": tv_out, "core": core_out, "lowwarm": lw_out, "cold_season": cold_season, "surge": surge, "pw": pw_rows, "pw_ec": pw_ec, "pw_model": pw_model, "pw_reg": pw_reg, "ao": ao, "ao_cold": ao_cold,
        "days": [dt.strftime("%Y-%m-%d") for dt in days],
        "legends": {"pw": legend(PWA, "الماء القابل للهطول نسبة إلى المعدل", "٪", -100, 300)},
        "bounds": {"pw": [[6, 25], [39, 65]]},
        "geo": dict(figures.GEO), "figs": {**{k: figures.legend(k) for k in ("pw", "wave", "conv", "mjoz", "mjop", "kel", "ros", "twr",
                                                   "twk") if k in figures.SCALES},
                 **{k: ksa_legend(k) for k in ("krh7", "krh5", "kconv", "kt5", "kw7", "kw5")},
                 **(lowwarm.legends() if lw_out else {}),
                 **({"rsc": __import__("redsea").legend_inland()} if getattr(__import__("redsea"), "DARK_INLAND", False) and not getattr(__import__("redsea"), "NEW_DESIGN", False) else {}),
                 **({"rsf": __import__("redsea").legend_rsf()} if getattr(__import__("redsea"), "DARK_RSF", False) and not getattr(__import__("redsea"), "NEW_DESIGN", False) else {}),
                 **(__import__("jetmap").legends() if jet_out else {})},
        "marks": belt_marks, "tw": tw, "twf": twf, "ksa": ksa_out, "taifc": taifc_out, "taifc_gfs": taifc_gfs, "rsflow": rsflow_out, "jet": jet_out, "river": river_out, "belt_stack": os.path.exists(os.path.join(out, "fig", "belt_00.png")),
    }
    # the runs behind the maps, so a newer map on the page is never replaced by an older one (pubmaps.py, 22 Dec 2026)
    stamps = {"icon_cycle": "", "icon_w_cycle": "", "icon_w_gfs": ""}
    try:
        import ecmwf
        if not maps_only and not ecmwf.available(cycle, 360):
            ec_cycle = ""        # the early pass: the ECMWF run of this hour is not out, its maps are GFS
        if icon_ok:
            run_i = icon.run_for(cycle)[0]
            if (river_out or {}).get("model") == "icon":
                stamps["icon_cycle"] = run_i
            if (taifc_out or {}).get("model") == "icon":
                stamps.update(icon_w_cycle=run_i, icon_w_gfs=cycle)
    except Exception as e:  # noqa: BLE001
        print("map stamps failed:", repr(e)[:160], flush=True)
    status.update(stamps, maps_cycle=cycle, ec_cycle=ec_cycle, icon_updated=status["updated"])
    try:
        cnt = {}
        for f in os.listdir(fig_dir):
            if f.endswith(".png"):
                k_ = re.sub(r"_?\d+\.png$", "", f)
                cnt[k_] = cnt.get(k_, 0) + 1
        status["fig_count"] = cnt
        print("maps drawn tonight:", cnt, flush=True)
    except Exception as e:  # noqa: BLE001
        print("map count failed:", repr(e), flush=True)
    status["troughs"] = trough_tracks
    status["mjof"] = mjof
    if maps_only:
        # the maps refresh stops here: maps.json holds the page keys, the workflow lays them (and the new pictures)
        # onto the latest published mjo.json, so the report of the night stays untouched
        m_ = {k: status[k] for k in MAP_KEYS if k in status}
        m_.update(maps_updated=status["updated"], maps_cycle=cycle, ec_cycle=ec_cycle, icon_updated=status["updated"], **stamps)
        json.dump(m_, open(os.path.join(out, "maps.json"), "w"), ensure_ascii=False, separators=(",", ":"))
        print("maps only: done,", len(m_), "keys", flush=True)
        return
    # the diagnosis of the current spell: the last 3.5 days of analyses and the next 3 days of this run
    try:
        ana = [(t0 - timedelta(hours=12 * k)).strftime("%Y%m%d%H") for k in range(7, -1, -1)]
        rows_ = diag.snapshots(lambda c, h, fields: gfs_fields(c, h, fields=fields), ana, cycle, range(12, 73, 12),
                               log=lambda *a: print(*a, flush=True))
        status["diag"] = {"lines": diag.text(rows_, t0.replace(tzinfo=None), day0), "cycle": cycle}
        print("diagnosis:", len(status["diag"]["lines"]), "lines", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("diagnosis failed:", repr(e), flush=True)
    # the rain-spread potential from the large-scale ingredients, day by day over the Kingdom and its regions
    try:
        if ING.coef():
            regs_ = sa_geo.regions()
            rows = []
            ds_ = sorted(fc)
            for k_, dt in enumerate(ds_):
                g = fc[dt].get("ingr")
                if not g or len(g) < len(ING.FIELDS):
                    continue
                pot = ING.potential(ING.features(g, ING.pw_normal(clim, doy(dt))))
                row = {"d": dt.strftime("%Y-%m-%d"), "ksa": round(pot["ksa"], 3), "raw": round(pot["raw"], 4),
                       "regions": {regs_[k]["name"]: round(v, 3) for k, v in pot["regions"].items()},
                       "regions_raw": {regs_[k]["name"]: round(v, 4) for k, v in pot["regions_raw"].items()}}
                # the GFS rain over the 24 hours from this time, for the same regions
                if k_ + 1 < len(ds_) and fc[ds_[k_ + 1]].get("apcp") is not None:
                    a0 = fc[dt]["apcp"] if fc[dt].get("apcp") is not None else 0.0
                    sp = ING.spread(ING.cut(np.maximum(fc[ds_[k_ + 1]]["apcp"] - a0, 0)))
                    row["gfs"] = round(sp["ksa"], 3)
                    row["gfs_regions"] = {regs_[k]["name"]: round(v, 3) for k, v in sp["regions"].items()}
                rows.append(row)
            status["ingr"] = rows
            print("rain-spread potential:", [(r["d"][5:], r["ksa"]) for r in rows], flush=True)
        # the rain-making reading of each day from the ingredients, never model rain (refwave.py; Fahad 25 Nov 2026)
        try:
            import refwave
            wr = []
            for dt in sorted(fc):
                g = fc[dt].get("ingr")
                if not g or len(g) < len(ING.FIELDS):
                    continue
                I = refwave.index(g, dt.date())
                m_ = refwave.reading(I)
                m_["d"] = dt.strftime("%Y-%m-%d")
                refwave.GRIDS[m_["d"]] = 100 * I
                wr.append(m_)
            status["wave_rain"] = wr
            try:   # the first days read every 3 hours, not one picture at 3 PM (Fahad 28 Nov 2026)
                refwave.apply_hourly(status, cycle, sorted(fc)[0].date())
            except Exception as e:  # noqa: BLE001
                print("hourly rain-making reading failed:", repr(e), flush=True)
            # the same reading at 0.25 degree over Makkah and Madinah regions and their coasts (hijaz.py, 25 Nov 2026)
            try:
                import hijaz
                status["hijaz_read"] = hijaz.fetch(cycle, FC_DAYS, gfs_fields)
                print("hijaz reading:", [(r["d"][5:], sorted(hijaz.wet([r], r["d"], r["d"]))) for r in status["hijaz_read"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("hijaz reading failed:", repr(e), flush=True)
            # the night sea cells of the Red Sea onto the Hijaz coasts, Makkah and Al-Jumum (seacell.py; Fahad 26 Nov 2026)
            try:
                import seacell
                status["seacell"] = seacell.fetch(cycle, 8, gfs_fields)
                print("sea cells:", [(r["d"][5:], r["si"], r["plain"]) for r in status["seacell"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("sea cells failed:", repr(e), flush=True)
            # where the trough's forcing reaches: 500 hPa falls, cold air aloft, ascent, zone by zone over the sea, the
            # coasts and the desert (troughreach.py; Fahad 27 Nov 2026)
            try:
                import troughreach
                status["troughreach"] = troughreach.fetch(cycle, 8, gfs_fields)
                print("trough reach:", [(r["d"][5:], [k for k, v in r["z"].items() if troughreach.reaches(v)])
                                        for r in status["troughreach"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("trough reach failed:", repr(e), flush=True)
            # where the high sits when a trough comes down, and whether it brings moisture (troughhigh.py; Fahad
            # 12 Dec 2026: «تأثير مطره ع الجزيرة بناء على موقع المرتفع وهل يجلب رطوبة ام لا مع مناطق التأثير»)
            try:
                import troughhigh
                status["troughhigh"] = troughhigh.fetch(cycle, status, day0, gfs_fields)
                print("trough high:", [(r["d"][5:], r["k850"], r["k500"]) for r in status["troughhigh"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("trough high failed:", repr(e), flush=True)
            # the same zones every 3 hours of the Makkah day: when the ingredients meet, peak and end, and where the
            # cells go (timing.py; Fahad 28 Nov 2026: «لدينا حركة ساعاتيه مستمره»)
            try:
                import timing
                status["timing"] = timing.fetch(cycle, day0, 6, gfs_fields)
                print("timing:", [(r["d"][5:], len(next(iter(r["z"].values())))) for r in status["timing"]["days"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("timing failed:", repr(e), flush=True)
            # the vertical reading of the column, zone by zone (vertical.py; Fahad 27 Nov 2026, the central charter part 6)
            try:
                import vertical
                status["vertical"] = vertical.fetch(cycle, 8, gfs_fields)
                print("vertical:", [r["d"][5:] for r in status["vertical"]], flush=True)
            except Exception as e:  # noqa: BLE001
                print("vertical reading failed:", repr(e), flush=True)
            # the historical analogs of the wave of 29 Nov-2 Dec 2026, followed nightly until it starts (analogs.py;
            # Fahad 26 Nov 2026: «تابع التحديثات اليومين القادمة واذكرها في التقرير كل يوم حتى بداية الحالة»)
            try:
                import analogs
                if day0 <= analogs.LAST_DAY:
                    try:
                        prev_an = json.load(open(os.path.join(out, "mjo.json"))).get("analogs")
                    except Exception:  # noqa: BLE001
                        prev_an = None
                    status["analogs"] = analogs.fetch(cycle, prev_an)
                    print("analogs:", status["analogs"], flush=True)
            except Exception as e:  # noqa: BLE001
                print("analogs failed:", repr(e), flush=True)
            try:
                prev_ref = json.load(open(os.path.join(out, "mjo.json"))).get("ref_wave")
            except Exception:  # noqa: BLE001
                prev_ref = None
            ref_, new_ = refwave.update(prev_ref, wr[0]["d"], wr[0]) if wr else (refwave.current(prev_ref), False)
            status["ref_wave"] = ref_
            print("reference wave:", ref_ and ref_["d"], "replaced" if new_ else "kept", flush=True)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("wave rain metrics failed:", repr(e), flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("rain-spread potential failed:", repr(e), flush=True)
    # the reports: rain over the Kingdom from our own model (the Makkah day that starts at midnight), and the
    # big picture (now, the next wave, northern cold troughs day by day, cold waves, beyond 15 days)
    om = sa_geo.OpenMeteo()
    try:
        status["coldwaves"] = coldwave.cold_waves(om, state, day0)
        status["tsurf"] = {"day": day0.isoformat(), "kind": "cold", "r": coldwave.LAST_DAILY.get("cold"),
                          "src": coldwave.LAST_SRC.get("cold")}
    except Exception as e:
        print("cold waves unavailable:", repr(e), flush=True)
        status["coldwaves"] = None      # None = not read (the early warning says so), [] = read, no wave
    try:   # today in Al-Jumum, Makkah, Jeddah and Taif (report8 summary; Fahad 16 Dec 2026), ECMWF hour by hour
        import fluent
        status["cities"] = fluent.cities_fetch(om, day0)
    except Exception as e:  # noqa: BLE001
        print("towns not read:", repr(e), flush=True)
    # the early warning of cold and heat waves (Fahad 3 Dec 2026): heat waves May-September, and the upstream
    # reading (GFS 850 hPa, thickness, highs, GEFS mean and spread) that report7.s_thermal builds its section from
    if 5 <= day0.month <= 9:
        try:
            status["heatwaves"] = coldwave.heat_waves(om, state, day0)
        except Exception as e:  # noqa: BLE001
            print("heat waves unavailable:", repr(e), flush=True)
            status["heatwaves"] = None
    try:
        import thermalwave
        status["thermal"] = thermalwave.scan(cycle)
    except Exception as e:  # noqa: BLE001
        print("thermal scan unavailable:", repr(e), flush=True)
        status["thermal"] = None
    if not 5 <= day0.month <= 9:
        try:   # snow chances at the snow places themselves, every 6 h (Fahad 10 Dec 2026; report8.snow)
            import snowscan
            status["snow"] = snowscan.scan(cycle)
        except Exception as e:  # noqa: BLE001
            print("snow scan unavailable:", repr(e), flush=True)
            status["snow"] = None
    rain = None
    try:
        ours = ([os.environ.get("SA_DATA"), os.environ.get("WEST_DATA"), os.environ.get("KM1_DATA")]
                + os.environ.get("REGION_DATA", "").split())
        t_a = datetime(day0.year, day0.month, day0.day, tzinfo=timezone.utc) - timedelta(hours=3)
        # 18 Nov 2026: the first issue (about 00:20 Makkah) was written while the western 3 km run was still running,
        # so its rain lines said "our model shows no rain" on Makkah and Taif; the climate step only flagged the
        # Kingdom 9 km run. Any of our runs of this cycle still running now makes the rain section "pending".
        def _running(d):
            try:
                rr = [x for x in json.load(open(os.path.join(d, "runs.json"))).get("runs", [])
                      if str(x.get("run")) == str(status.get("cycle"))]
                return bool(rr) and rr[0].get("status") != "complete"
            except Exception:
                return False
        if os.environ.get("RAIN_PENDING") or any(_running(d) for d in ours if d):
            rain = {"heading": "الأمطار على المملكة", "table": [], "data": {}, "pending": True,
                    "lines": ["يُكتب تقرير الأمطار حين يكتمل تشغيل نموذجنا الليلي (دورة ١٢ غرينتش) على المملكة، "
                              "قرابة الثانية فجرًا."]}
        else:
            rain = rainreport.rain_report(t_a, t_a + timedelta(hours=24), ours, status, om, issue="midnight")
    except Exception as e:
        print("rain report failed:", repr(e), flush=True)
    big = []
    try:   # yesterday's estimate of the next wave, to follow it day by day
        status["prev_watch"] = json.load(open(os.path.join(out, "mjo.json"))).get("wave_watch") or {}
    except Exception:
        status["prev_watch"] = {}
    try:   # the last run's snapshot, for the chief analyst's run-to-run comparison (report4, 26 Nov 2026)
        status["prev_snap"] = json.load(open(os.path.join(out, "mjo.json"))).get("analyst_snap")
    except Exception:
        status["prev_snap"] = None
    # «النوافذ الأسبوعية»: weeks 2-4 from the GEFS 35-day run x the MJO projection (weekly.py; Fahad, 9 Dec 2026)
    try:
        prev_wk = json.load(open(os.path.join(out, "mjo.json"))).get("weekly")
    except Exception:
        prev_wk = None
    try:
        import weekly
        status["weekly"] = weekly.run(status, prev_wk, datetime.now(timezone.utc).date(), log=lambda *a: print(*a, flush=True))
    except Exception as e:  # noqa: BLE001
        print("weekly failed:", repr(e), flush=True)
        status["weekly"] = prev_wk
    try:   # the verification log (verif.py; the central charter part 14, 27 Nov 2026)
        import verif
        # the slim log in mjo.json (the zone log stays in verif.json only: it is large and the page does not read it)
        status["verif"] = {k: v for k, v in verif.load(out).items() if k not in ("zf", "obsz")}
    except Exception as e:  # noqa: BLE001
        print("verification log not read:", repr(e), flush=True)
    try:
        import report4
        report4.OUT_DIR = out     # the ECMWF humidity file of the site's maps (ksa_vals.bin)
    except Exception as e:  # noqa: BLE001
        print("report4 import failed:", repr(e), flush=True)
    try:
        big = bigreport.report(status, day0)
    except Exception as e:
        print("big-picture report failed:", repr(e), flush=True)
    status["report"] = {"title": f"تقرير {ar_date(day0.strftime('%Y-%m-%d'))}",
                        "issued": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "day": day0.isoformat(),
                        "sections": [x for x in big if x.get("kind") == "sum"] + ([dict(rain, kind="rain")] if rain else [])
                        + [x for x in big if x.get("kind") != "sum"]}
    # Fahad's layout only (17 Nov 2026: "the old layout, I do not want it"): report2.build never returns the old
    # sections; on a failure it publishes the layout with a note saying what failed
    try:   # the spread of past days, to compare today with them (Fahad, 18 Nov 2026)
        import covhist
        covhist.attach(status, out, dict(rain, kind="rain") if rain else None, day0)
    except Exception as e:  # noqa: BLE001
        print("cover history failed:", repr(e), flush=True)
    import report2
    status["report"] = report2.build(status["report"], status)
    try:   # the map of the wave compared with the reference wave (refwave.py)
        import refwave
        print("reference wave map:", refwave.draw_wave(out, status), flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("reference wave map failed:", repr(e), flush=True)
    # the self-check before publishing (reportcheck.py; Fahad 27 Nov 2026: «ولا أريد اي أخطاء أخرى مره ثانية»): a
    # report that fails is not published; the site keeps the last good report and the errors go to the status
    ok = True
    try:
        import reportcheck
        reportcheck.polish(status["report"])
        errs = reportcheck.check(status["report"], status, img=True)
    except Exception as e:  # noqa: BLE001
        errs = [f"self-check crashed: {e!r}"]
    status["report_check"] = {"t": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "errors": errs}
    if errs:
        ok = False
        print("REPORT SELF-CHECK FAILED, not published:", *errs, sep="\n  ", flush=True)
        try:
            prev = json.load(open(os.path.join(out, "mjo.json"))).get("report")
        except Exception:  # noqa: BLE001
            prev = None
        status["report"] = prev
    print("Open-Meteo weight used:", round(om.used), flush=True)
    json.dump(status, open(os.path.join(out, "mjo.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    if True:   # the verification log is written every night, even when the self-check kept yesterday's report
        # (29 Nov 2026: the blocked 30 Nov report left verif.json without tonight's zone log zf/obsz)
        try:   # record tonight's judgement and fetch the observed rain of past days (verif.py)
            import verif
            import report4
            vl = verif.load(out)
            verif.record(vl, day0, cycle, getattr(report4, "LAST_ROWS", []))
            verif.fill_obs(vl, day0)
            try:   # every zone every 3 hours, leads 0-2 (verif.py zone log, Fahad 29 Nov 2026)
                verif.merge_seed(vl)
                verif.record_zones(vl, day0, cycle, status)
                verif.fill_obs_zones(vl, day0)
            except Exception as e:  # noqa: BLE001
                print("zone verification failed:", repr(e), flush=True)
            verif.save(out, vl)
        except Exception as e:  # noqa: BLE001
            print("verification log failed:", repr(e), flush=True)
    if status["report"] and ok:
        rd = os.path.join(out, "reports")
        os.makedirs(rd, exist_ok=True)
        json.dump(status["report"], open(os.path.join(rd, t0.strftime("%Y%m%d") + ".json"), "w"), ensure_ascii=False)
    try:   # five summary charts, one per tab (tabx.py; Fahad 29 Nov 2026: «اهنئك أبدعت ،، أضفها»), after the
        # verification log so yesterday's card has the newest observed day; mjo.json is written again with "tabx"
        import tabx
        status["tabx"] = tabx.run(status, out, cycle, day0, log=print)
        json.dump(status, open(os.path.join(out, "mjo.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("tab charts failed:", repr(e), flush=True)
    try:   # the river pictures with the support strip of tonight's fertility index (drawn here, after tabx)
        import river
        river.draw_rivers(((status.get("tabx") or {}).get("fertility_rows")) or river_fert_prev(out))
    except Exception as e:  # noqa: BLE001
        print("river pictures failed:", repr(e), flush=True)
    print("done; surge days:", len(surge), "fit:", fit, flush=True)


def icon_published(out):
    """the ICON run behind the published river maps ("" when the page does not say)"""
    try:
        return json.load(open(os.path.join(out, "mjo.json"))).get("icon_cycle") or ""
    except Exception:  # noqa: BLE001
        return ""


def river_fert_prev(out):
    """the fertility rows of the published page (for the river pictures' support strip when tonight's are missing)"""
    try:
        return (json.load(open(os.path.join(out, "mjo.json"))).get("tabx") or {}).get("fertility_rows")
    except Exception:  # noqa: BLE001
        return None


AR_DIGITS = str.maketrans("0123456789.", "٠١٢٣٤٥٦٧٨٩٫")
AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def ar(x):
    t = str(x).translate(AR_DIGITS)
    return "\u200e\u2212" + t[1:] if t.startswith("-") else t   # minus sign that stays on the left in Arabic text


def ar_date(s):
    d = date.fromisoformat(s)
    return f"{AR_DAYS[d.weekday()]} {ar(d.day)} {AR_MONTHS[d.month - 1]}"


if __name__ == "__main__":
    main()
