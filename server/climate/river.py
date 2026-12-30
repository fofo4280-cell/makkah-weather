"""The atmospheric river from the Arabian Sea toward the Red Sea and the south-west of the Kingdom, ECMWF only
(Fahad, 22 Nov 2026: «ارسم رسمه أخرى اعتمد ع الأوروبي فقط توضح فيها النهر المتدفق بلون مميز يتحرك بتقدم الأيام
بدون أسهم.. اللون المميز يكفي واجعلها عصرية», then the «النهر الجوي» tab of the oscillation page).

The river is the water-vapour transport from the ground up to 600 hPa (IVT, kg per metre per second): q*|V|/g
integrated over pressure, every layer cut at the ground (surface pressure), from the IFS 0.25 open data of the
evening (12 UTC) run, 12 UTC of each of the 15 days. It is drawn in the fixed regional bands 150/260/370/480/560/670
(ICON ARIP colours, Fahad 23 Nov 2026) on a light map. No arrows.

The daily line says whether the river reaches three gates and when it first does:
  • جنوب البحر الأحمر (the sea from Bab al-Mandab to off Al-Qunfudhah),
  • جازان وعسير وتهامتها (the land of the south-west below 2000 m),
  • ساحل الحجاز حتى جدة ومكة (the sea and the low land between Al-Lith and Rabigh).
A gate is reached when the 90th percentile of its measure reaches GATE_IVT (the southern Red Sea counts only the
transport coming up the sea from the south). Test 22 Nov 2026 on 291 days (Nov 2024-Mar 2025, Oct-Dec 2025,
Oct-18 Nov 2026), 12 UTC analyses (GFS, same integration) against PERSIANN, a rain day = 10 % of the gate's land
with 1 mm:
  • Jeddah/Makkah coast >= 200: 18 % of days, rain 50 % against 10 % (same or next day 60 % vs 19 %), and it held in
    every season (41/7, 86/8, 67/21 %); 7 Nov 397 and 10 Nov 259 caught, the 13-19 Nov rains were not river-fed.
  • Jazan/Asir land >= 100 (21 % vs 7 %) and the southern Red Sea >= 230 (19 % vs 13 %) are weaker and failed in
    autumn 2025: the southerly up the southern Red Sea is the usual winter flow. They say where the river is, not rain.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np

LEVELS = [1000, 925, 850, 700, 600]
EXTENT = (20.0, 100.0, -15.0, 45.0)               # west, east, south, north: the Indian Ocean and East Africa, to read
                                                  # the river with the MJO (Fahad, 23 Nov 2026), north to 45 like Dr.
                                                  # Khalid's river maps (25 Nov 2026)
G = 9.80665
DAYS = 15                                         # day 0 .. 14 at 12 UTC: steps 24 .. 360 of the 12 UTC run
# the fixed regional IVT bands of the river maps Fahad compares (ICON ARIP 1-6), and their colours
CATS = [150, 260, 370, 480, 560, 670]
CAT_COLS = ["#5ea4d8", "#f2c14e", "#f7922e", "#e8635a", "#8a4ccc", "#151a33"]
GATE_IVT = {"rs": 230.0, "sw": 100.0, "hj": 200.0,   # per gate, from the test (see the module text)
            "gs": 200.0, "gm": 200.0, "gn": 200.0}  # the coast gates (16 Dec 2026): the Jeddah-Makkah reach line of the
                                                 # test for all three; only the middle one is close to the tested gate
GATES = {   # name, (south, north, west, east), "sea" / "land" / "low" (sea + land below 600 m), land ceiling in m
    "rs": ("جنوب البحر الأحمر", (12.6, 19.5, 38.0, 43.6), "sea"),
    "sw": ("جازان وعسير", (16.3, 20.3, 41.3, 44.5), "land"),
    "hj": ("ساحل جدة ومكة", (20.0, 23.2, 38.3, 40.4), "low"),
    # 16 Dec 2026 (Fahad: «اعتمد البوابة الجنوبية من جازان إلى الليث، والوسطى من الليث إلى رابغ، والشمالية من رابغ إلى
    # أعلى حدود المملكة الشمالية على البحر الأحمر، بدون رسم على الخريطة»): the Kingdom's Red Sea coast in three gates,
    # the sea on our side of the Red Sea's axis and the land below 600 m; and where the river enters the Arabian Sea
    # from the equator («دخول النهر الجوي إلى بحر العرب»), read on the equator map before the Kingdom's gates
    "gs": ("الساحل الجنوبي من جازان إلى الليث", (16.4, 20.15, 39.5, 43.4), "coast"),
    "gm": ("الساحل الأوسط من الليث إلى رابغ", (20.15, 22.8, 38.2, 41.0), "coast"),
    "gn": ("الساحل الشمالي من رابغ إلى حقل", (22.8, 29.5, 34.4, 39.6), "coast"),
    "as": ("دخول بحر العرب", (5.0, 15.0, 52.0, 72.0), "open"),
}
COAST = ("gs", "gm", "gn")                        # south to north: the order the river climbs the coast
ENTRY = "as"
ENTRY_WORDS = [(480, "very strong"), (370, "strong"), (260, "moderate"), (150, "weak"), (0, "no river")]
ENTRY_AR = [(480, "قوي جدًا"), (370, "قوي"), (260, "متوسط"), (150, "ضعيف"), (0, "بلا نهر")]


def entry_word(v, ar=False):
    for t, w in (ENTRY_AR if ar else ENTRY_WORDS):
        if (v or 0) >= t:
            return w
    return ""


def red_sea_axis(lat):
    """the longitude of the Red Sea's middle line at a latitude (Bab al-Mandab to the Gulf of Aqaba): the coast gates
    keep the sea east of it, the Kingdom's side"""
    return 43.3 - 0.62 * (np.asarray(lat) - 12.6)


PLACES = [("مكة", 21.42, 39.83, "n"), ("جدة", 21.54, 39.17, "w"), ("جازان", 16.89, 42.55, "e"), ("أبها", 18.22, 42.50, "e"),
          ("عدن", 12.79, 45.03, "e"), ("صنعاء", 15.37, 44.19, "e"), ("سقطرى", 12.47, 53.87, "e"), ("مسقط", 23.59, 58.41, "e"),
          ("الرياض", 24.71, 46.68, "e"), ("مقديشو", 2.05, 45.32, "e"), ("مومباي", 19.08, 72.88, "e"), ("المدينة", 24.47, 39.61, "e"),
          ("نيروبي", -1.29, 36.82, "e"), ("دار السلام", -6.80, 39.28, "e"), ("أديس أبابا", 9.03, 38.74, "w"),
          ("كراتشي", 24.86, 67.00, "e"), ("كولومبو", 6.93, 79.86, "e"), ("ماليه", 4.18, 73.51, "e"),
          ("القاهرة", 30.04, 31.24, "e"), ("بغداد", 33.31, 44.36, "e"), ("طهران", 35.69, 51.39, "e"),
          ("كابل", 34.53, 69.17, "e"), ("دلهي", 28.61, 77.21, "e")]
SEAS = [("بحر العرب", 14.5, 63.0), ("البحر الأحمر", 19.3, 38.6), ("خليج عدن", 11.6, 48.6), ("المحيط الهندي", -8.0, 70.0),
        ("خليج البنغال", 15.0, 88.0), ("الخليج العربي", 27.0, 51.6),
        ("البحر المتوسط", 33.6, 24.5), ("بحر قزوين", 41.6, 50.9)]
# 11 Dec 2026 (Fahad, after Dr. Khalid's ICON river and thunderstorm charts: «ارسم خرائطنا بنفس ألوان الدكتور»): the
# same frame and arrows on his light ground (cream land, pale blue sea), the ARIP bands with the navy top, black arrows
LIGHT_RIV = True
DARK_RIV = True   # 4 Dec 2026 (Fahad «ارني»): dark map like the other maps, framed on the way to Arabia, flow arrows
GLOBE = (0.0, 360.0, -90.0, 90.0)          # the river picture on the warm/cold event map's frame (Fahad 16 Dec 2026:
                                           # «ابي خريطة النهر بنفس سعة خريطة الحدث الدافئ والبارد لكي اقارن حركة النهر
                                           # بموقع الحدث مع زر تقريب للسعودية»); the anomaly view stays on DARK_EXTENT
                                           # (its ERA5 normal covers 24-81 E, 7 S-39 N)
DARK_EXTENT = (25.0, 100.0, -15.0, 38.0)
SA_EXTENT = (25.0, 80.0, -6.0, 38.0)       # the old regional frame, now the «السعودية» view of the card (Fahad 16 Dec
                                           # 2026: «احذف تبويب الانحراف واجعله خاص بالسعودية واضف فيه الخريطة القديمة»)   # 16 Dec 2026 (Fahad «وسعها لتشمل المحيط الهندي لكي أرى حركتها من المصدر حتى
                                           # تصل للسعودية»): the whole Indian Ocean source to Arabia; the page zooms
                                           # onto the Kingdom with a button (st.river.extent gives the frame)
GLOBE_BIG = {"مكة", "الرياض", "مسقط", "مومباي", "مقديشو", "كولومبو"}
DARK_BIG = {"كولومبو", "ماليه", "مكة", "جدة", "جازان", "أبها", "الرياض", "المدينة", "عدن", "صنعاء", "مسقط", "سقطرى", "مقديشو", "كراتشي", "مومباي"}
PAPER = "#ffffff"
LAND = "#f3ecd3"
SEA = "#dcebf7"


# ---------------------------------------------------------------- data
def _cut_box():
    """rows/cols of the 0.25 global grid (lat 90..-90, lon 0..359.75) inside the map, with a margin"""
    W, E, S, N = EXTENT
    lat = np.linspace(90, -90, 721)
    lon = np.arange(1440) * 0.25
    j = np.where((lat >= S - 1) & (lat <= N + 1))[0]
    i = np.where((lon >= W - 1) & (lon <= E + 1))[0]
    return slice(j[0], j[-1] + 1), slice(i[0], i[-1] + 1), lat[j[0]:j[-1] + 1], lon[i[0]:i[-1] + 1]


def ivt(q, u, v, ps):
    """q/u/v: {level: 2-D}; ps in Pa. Trapezoid in pressure from the ground (or 1000 hPa) up to 600 hPa; a layer
    below the ground counts only for its part above the ground. Returns IVT (kg/m/s) and the integrated vapour (mm)."""
    p = np.array(LEVELS, dtype=float) * 100.0
    ps = np.minimum(ps, 101500.0)
    qu = np.zeros_like(ps)
    qv = np.zeros_like(ps)
    iw = np.zeros_like(ps)
    # the part between the ground and 1000 hPa (when the ground is below 1000 hPa) uses the 1000 hPa values
    extra = np.clip(ps - p[0], 0, None)
    qu += q[LEVELS[0]] * u[LEVELS[0]] * extra
    qv += q[LEVELS[0]] * v[LEVELS[0]] * extra
    iw += q[LEVELS[0]] * extra
    for a, b in zip(range(len(p) - 1), range(1, len(p))):
        lo, hi = p[a], p[b]                    # lo > hi (pressure)
        top = hi
        bot = np.clip(np.minimum(ps, lo), hi, lo)   # the layer from bot to top is above the ground
        dp = bot - top
        la, lb = LEVELS[a], LEVELS[b]
        # values at bot by linear interpolation in pressure between the two levels
        w = (bot - hi) / (lo - hi)
        qb = q[lb] + w * (q[la] - q[lb])
        ub = u[lb] + w * (u[la] - u[lb])
        vb = v[lb] + w * (v[la] - v[lb])
        qu += 0.5 * (qb * ub + q[lb] * u[lb]) * dp
        qv += 0.5 * (qb * vb + q[lb] * v[lb]) * dp
        iw += 0.5 * (qb + q[lb]) * dp
    return np.hypot(qu, qv) / G, iw / G, qu / G, qv / G


def fetch_step(cycle, fh, field=None):
    """IVT and the vapour on the map box for one IFS step. field(cycle, fh, par, lev) -> global 721x1440"""
    import ecmwf
    js, is_, lat, lon = _cut_box()
    jobs = [("sp", "")] + [(par, str(lv)) for lv in LEVELS for par in ("q", "u", "v")]
    if field is None:
        # the bytes are fetched in parallel into ecmwf's cache; the GRIB decoding (pygrib) stays on one thread
        field = ecmwf._field

        def pull(pl):
            key = (cycle, fh, pl[0], pl[1])
            if key in ecmwf._raw:
                return
            it = next(x for x in ecmwf._index(cycle, fh) if x["param"] == pl[0] and x.get("levelist", "") == pl[1])
            ecmwf._raw[key] = ecmwf._get(ecmwf._url(cycle, fh) + ".grib2", (it["_offset"], it["_offset"] + it["_length"] - 1))
        ecmwf._index(cycle, fh)
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(pull, jobs))
    arrs = [field(cycle, fh, p, lv)[js, is_].astype(np.float64) for p, lv in jobs]
    got = dict(zip(jobs, arrs))
    q = {lv: got[("q", str(lv))] for lv in LEVELS}
    u = {lv: got[("u", str(lv))] for lv in LEVELS}
    v = {lv: got[("v", str(lv))] for lv in LEVELS}
    mag, iw, qu, qv = ivt(q, u, v, got[("sp", "")])
    return mag.astype(np.float32), qu.astype(np.float32), qv.astype(np.float32), lat, lon


def icon_field(cycle, fh, par, lev):
    """the same fields from the German ICON (Fahad, 19 Dec 2026: «غير الأنهار الجوية إلى الألماني»): surface pressure,
    specific humidity (from RELHUM and T), u, v; global 721 x 1440"""
    import icon
    return icon.field(cycle, fh, {"sp": "PS", "q": "QV", "u": "U", "v": "V"}[par], lev)


def icon_prefetch(cycle, fh):
    import icon
    icon.prefetch(cycle, [fh], [("PS", "")] + [(p, str(lv)) for lv in LEVELS for p in ("T", "RELHUM", "U", "V")])


def whole_step(cycle, fh, every=2, field=None):
    """IVT and its components over the whole globe (0.5 deg) for the picture, from the fields fetch_step just read
    (ecmwf's cache, or icon's), and the land mask; lat 90..-90, lon 0..359.5"""
    import ecmwf
    field = field or ecmwf._field
    jobs = [("sp", "")] + [(par, str(lv)) for lv in LEVELS for par in ("q", "u", "v")]
    got = {pl: field(cycle, fh, *pl)[::every, ::every].astype(np.float64) for pl in jobs}
    q = {lv: got[("q", str(lv))] for lv in LEVELS}
    u = {lv: got[("u", str(lv))] for lv in LEVELS}
    v = {lv: got[("v", str(lv))] for lv in LEVELS}
    mag, _iw, qu, qv = ivt(q, u, v, got[("sp", "")])
    lat = np.linspace(90, -90, 721)[::every]
    lon = (np.arange(1440) * 0.25)[::every]
    return mag.astype(np.float32), qu.astype(np.float32), qv.astype(np.float32), lat, lon


GLOBE_STEP = 6                    # hours between the frames of the turning globe
GLOBE_TOP = 1020.0                # kg/m/s at the last grey (4 a step)


_GF = {}                          # Makkah hour -> (transport, lat, lon) of the globe's frames, for the moving storms


def globe_frames(cycle, t0, fhs, gms, out_fig, use_icon, log=print):
    """the whole-globe transport every 6 hours from the first map's hour to the last one's, for the page's turning
    globe (globedata.py); the maps' own hours are already read (gms). A step that fails is left out"""
    import globedata
    have = {fhs[k]: g[0] for k, g in gms.items()}
    F = {}
    for fh in sorted(set(range(fhs[0], fhs[-1] + 1, GLOBE_STEP)) | set(have)):
        try:
            if fh in have:
                F[fh] = have[fh]
            elif use_icon:
                icon_prefetch(cycle, fh)
                F[fh] = whole_step(cycle, fh, field=icon_field)[0]
            else:
                fetch_step(cycle, fh)           # its files, read in parallel, stay in ecmwf's cache for the globe
                F[fh] = whole_step(cycle, fh)[0]
        except Exception as e:  # noqa: BLE001
            log("river globe: no frame at", fh, "h", repr(e)[:120], flush=True)
    _GF.update({t0 + timedelta(hours=k + 3): (m, np.linspace(90, -90, m.shape[0]), np.arange(m.shape[1]) * 360.0 / m.shape[1]) for k, m in F.items()})
    if len(F) < 5:
        return None
    g = globedata.save(os.path.join(out_fig, "rvg.webp"), [F[k] for k in sorted(F)],
                       [t0 + timedelta(hours=k) for k in sorted(F)], 0.0, GLOBE_TOP, sigma=0.7, quality=86)
    log("river globe:", len(F), "frames", flush=True)
    return g


# ---------------------------------------------------------------- the gates
def gate_masks(lat, lon, land, hgt):
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    out = {}
    for key, (_name, (s, n, w, e), kind) in GATES.items():
        box = (LA >= s) & (LA <= n) & (LO >= w) & (LO <= e)
        if kind == "sea":
            m = box & ~land
        elif kind == "land":
            m = box & land & (hgt < 2000)
        elif kind == "coast":
            m = box & (~land | (hgt < 600)) & (LO > red_sea_axis(LA))
        elif kind == "open":
            m = box & ~land
        else:
            m = box & (~land | (hgt < 600))
        out[key] = m
    return out


AXIS = (-0.5, 0.866)       # up the Red Sea, from Bab al-Mandab toward the north-north-west


def gate_field(key, mag, qu, qv):
    """what each gate measures: on the southern Red Sea only the transport coming up the sea from the south (the
    northerly flow down the sea carries vapour too, but it is not the river); on land the whole transport"""
    if GATES[key][2] == "sea":
        return np.clip(qu * AXIS[0] + qv * AXIS[1], 0, None)
    return mag


def gate_values(mag, qu, qv, masks):
    return {k: (round(float(np.percentile(gate_field(k, mag, qu, qv)[m], 90)), 0) if m.any() else None)
            for k, m in masks.items()}


# ---------------------------------------------------------------- the standardized anomaly (Fahad, 11 Dec 2026)
# Dr. Khalid reads rivers as standardized anomalies («يركز على الانحرافات المعيارية»). river_clim.npz: the IVT of
# the same integration (1000-600 hPa, cut at the ground) from ERA5 (WeatherBench2 1 deg, 12 UTC, 2000-2022), its mean
# and standard deviation for every day of the year (+-15 days, 23 years) fitted with 3 harmonics per point.
# Test 3266 days Nov-Mar 2000-22 against Hijaz rain (share of the region wet, same or next day; base 13 %): Jeddah-Makkah
# gate p90 >= 200 -> 29 % vs 7 %; gate anomaly >= 1 -> 36 % vs 8 %; >= 200 but normal for the season -> 18 %.
ZCLIM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "river_clim.npz")
ZMIN = 100.0           # kg/m/s: below this for the day and for its normal, no anomaly is drawn or counted
ZFLOOR = 25.0          # kg/m/s: the smallest standard deviation used (dry interiors would turn noise into sigmas)
ZCATS = [-2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0, 3.0]
# on the light paper (Fahad 11 Dec 2026: «ارسم خرائطنا بنفس ألوان الدكتور»): the top bands deepen to navy
ZCOLS_L = ["#8c4a2f", "#b0663f", "#c98a5e", "#e2c3a4", None, "#9cc6e0", "#5c9fcb", "#2f73b0", "#1b4b86", "#0b1a40"]
ZCOLS = ["#8c4a2f", "#b0663f", "#c98a5e", "#7a6a5a", None, "#3f7fb8", "#4fa3e0", "#86d0f5", "#e6f7ff", "#ffffff"]
_zc = {}


def clim_at(day, lat, lon):
    """mean and standard deviation of the river for the date, on the map grid (None when the file is missing)"""
    if "c" not in _zc:
        _zc["c"] = np.load(ZCLIM) if os.path.exists(ZCLIM) else None
    c = _zc["c"]
    if c is None:
        return None
    from scipy.ndimage import map_coordinates
    w = 2 * np.pi * (day.timetuple().tm_yday - 1) / 365.25
    basis = np.array([1, np.cos(w), np.sin(w), np.cos(2 * w), np.sin(2 * w), np.cos(3 * w), np.sin(3 * w)])
    mean = np.tensordot(basis, c["mean"], 1)
    sd = np.tensordot(basis, c["sd"], 1)
    clat, clon = c["lat"], c["lon"]          # ascending, 1 deg
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    yi = (LA - clat[0]) / (clat[1] - clat[0])
    xi = (LO - clon[0]) / (clon[1] - clon[0])
    m = map_coordinates(mean, [yi, xi], order=1, mode="nearest")
    s = map_coordinates(sd, [yi, xi], order=1, mode="nearest")
    return m.astype(np.float32), np.maximum(s, ZFLOOR).astype(np.float32)


def anomaly(mag, day, lat, lon):
    """sigmas; NaN (left plain) where both the river and its normal are weak (< ZMIN): a desert going from 20 to 45
    kg/m/s is many sigmas but carries no river, and painted it hid the real plumes (first preview, 11 Dec 2026)"""
    c = clim_at(day, lat, lon)
    if c is None:
        return None
    z = (mag - c[0]) / c[1]
    z[(mag < ZMIN) & (c[0] < ZMIN)] = np.nan
    return z.astype(np.float32)


def lines(rows):
    """the Arabic line of each day + the first arrival of every coast gate. rows: [{"d", "g": {gate: ivt90}}]"""
    import figures as F
    first = {}
    for r in rows:
        for k in COAST:
            v = (r.get("g") or {}).get(k)
            if v is not None and v >= GATE_IVT[k] and k not in first:
                first[k] = r["d"]
    out = []
    for r in rows:
        g = r.get("g") or {}
        hit = [k for k in COAST if g.get(k) is not None and g[k] >= GATE_IVT[k]]
        ent = g.get(ENTRY)
        if not g:
            t = "لا تتوفر بيانات لهذا اليوم"
        elif hit:
            t = "النهر يصل إلى " + F.ar_list([GATES[k][0] for k in hit])
        else:
            near = max(COAST, key=lambda k: (g.get(k) or 0) / GATE_IVT[k])
            share = (g.get(near) or 0) / GATE_IVT[near]
            # how near, so the line agrees with a map where the river still looks far (Fahad 4 Dec 2026)
            t = (f"النهر يقترب من {GATES[near][0]}، ويبلغ {F.ar_num(round(100 * share))}٪ من حد وصوله إليه"
                 if share >= 0.75 else "لا يصل النهر إلى ساحل المملكة على البحر الأحمر")
        if ent is not None:
            t += (f"، ودخوله إلى بحر العرب {entry_word(ent, True)} ({F.ar_num(int(ent))})" if ent >= 150
                  else "، ولا نهر يدخل بحر العرب من خط الاستواء")
        out.append(t)
    return out, first


def first_line(first, d0):
    import figures as F
    if not first:
        return "لا يصل النهر إلى ساحل المملكة على البحر الأحمر في الأيام الخمسة عشر"
    by = {}
    for k in COAST:
        if k in first:
            by.setdefault(first[k], []).append(GATES[k][0])
    parts = []
    for ds in sorted(by):
        dd = datetime.strptime(ds, "%Y-%m-%d").date()
        day = "اليوم" if dd == d0 else f"{F.WEEK_AR[dd.weekday()]} {F.ar_num(dd.day)} {F.MONTH_AR[dd.month - 1]}"
        parts.append(f"{F.ar_list(by[ds])} {day}")
    return "أول وصول للنهر: " + "، و".join(parts)


# ---------------------------------------------------------------- the picture
def _font():
    try:
        import figures as F
        return F._ar_font()
    except Exception:  # noqa: BLE001
        return "sans-serif"


def _blend(rgb, col, a):
    a = a[..., None]
    return rgb * (1 - a) + np.asarray(col, dtype=float)[None, None, :] * a


def draw(path, mag, lat, lon, land, hgt, width_px=1800, track=None, flow=None, anom=None, extent=None):
    if DARK_RIV or anom is not None:
        return draw_dark(path, mag, lat, lon, land, hgt, width_px, track, flow, anom, extent)
    return draw_light(path, mag, lat, lon, land, hgt, width_px, track)


def draw_dark(path, mag, lat, lon, land, hgt, width_px=1400, track=None, flow=None, anom=None, extent=None):
    """the dark river map (4 Dec 2026): the same six IVT bands on the dark ground of the other maps, framed from East
    Africa to India so Arabia stays large, the transport direction as light arrows on the river only, bigger names"""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from scipy.ndimage import gaussian_filter, zoom
    import figures as F
    fam = _font()
    W, E, S, N = extent or DARK_EXTENT
    glob = (E - W) >= 180          # the whole-globe frame of the warm/cold event map (Fahad 16 Dec 2026)
    j = (lat >= S) & (lat <= N)
    i = (lon >= W) & (lon <= E)
    la, lo = lat[j], lon[i]
    sb = lambda a: a[np.ix_(j, i)]
    kx = math.cos(math.radians((S + N) / 2))
    asp = (N - S) / ((E - W) * kx)
    leg_h = 0.10
    L = LIGHT_RIV
    bg = PAPER if L else "#151b22"
    ink = "#1d2530" if L else "#dfe5ea"
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * asp * (1 + leg_h)), dpi=200)
    fig.patch.set_facecolor(bg)
    ax = fig.add_axes([0, leg_h / (1 + leg_h), 1, 1 / (1 + leg_h)])
    ax.set_facecolor(SEA if L else bg)
    up = 2 if glob else 4
    ext = [lo[0], lo[-1], la[-1], la[0]]
    lf = np.clip(gaussian_filter(zoom(sb(land).astype(float), up, order=1), 1.0), 0, 1)
    from matplotlib.colors import to_rgb
    sea, ground = (np.array(to_rgb(SEA)), np.array(to_rgb(LAND))) if L else (np.array([0.12, 0.16, 0.21]), np.array([0.22, 0.22, 0.21]))
    rgb = sea[None, None, :] * (1 - lf[..., None]) + ground[None, None, :] * lf[..., None]
    ax.imshow(rgb, extent=ext, interpolation="bilinear", zorder=0)
    flo, fla = np.linspace(lo[0], lo[-1], lf.shape[1]), np.linspace(la[0], la[-1], lf.shape[0])
    if anom is None:
        m = gaussian_filter(zoom(sb(mag), up, order=1), 1.2)
        cm = ListedColormap(CAT_COLS if L else CAT_COLS[:-1] + ["#f2f2f2"])   # dark ground: the top band white (navy vanishes)
        lv = CATS + [5000]
        ax.contourf(flo, fla, m, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N), zorder=1, antialiased=True, alpha=.92)
    else:   # the standardized anomaly: blue above the normal of the date, brown below, near normal left plain
        za = gaussian_filter(zoom(np.nan_to_num(sb(anom), nan=0.0), up, order=1), 1.2)
        lv = [-50] + ZCATS + [50]
        for a, b, c in zip(lv[:-1], lv[1:], ZCOLS_L if L else ZCOLS):
            if c is not None:
                ax.contourf(flo, fla, za, levels=[a, b], colors=[c], zorder=1, antialiased=True, alpha=.9)
        ax.contour(flo, fla, za, levels=[1.0], colors=["#0b1a40" if L else "#e6f7ff"], linewidths=[.7], zorder=2)
    ax.contour(flo, fla, lf, levels=[0.5], colors=["#5d6670" if L else "#8a96a3"], linewidths=[.55], zorder=3)
    if flow is not None:   # the direction of the transport, on the river only
        qu, qv = flow
        st = 6 if not glob else 5
        U, V, M = sb(qu)[::st, ::st], sb(qv)[::st, ::st], sb(mag)[::st, ::st]
        LO, LA = np.meshgrid(lo[::st], la[::st])
        k = M >= CATS[0] if anom is None else (M >= CATS[0]) | (np.nan_to_num(sb(anom)[::st, ::st]) >= 1.0)
        if k.any():
            nn = np.hypot(U, V) + 1e-6
            ax.quiver(LO[k], LA[k], (U / nn)[k], (V / nn)[k], color="#111111" if L else "#ffffff", alpha=.8,
                      scale=48 if not glob else 110, width=0.0022 if not glob else 0.0009,
                      headwidth=4, headlength=4.5, zorder=4)
    halo = [pe.withStroke(linewidth=2.8, foreground=bg)]
    for nm, y, x in SEAS:
        if W < x < E and S < y < N and (not glob or nm in ("بحر العرب", "المحيط الهندي", "خليج البنغال")):
            ax.text(x, y, F.en(nm), ha="center", va="center", fontsize=8.5, color="#6f88a0" if L else "#7f93a8", family=fam, zorder=5,
                    path_effects=halo, alpha=.9)
    if glob:   # the warm/cold event map's frame: equator, 30 N / 30 S and the four MJO sectors (0/90/180/270 E)
        for y_ in (-30, 0, 30):
            ax.axhline(y_, color="#7d8a96", lw=.5 if y_ else .7, ls=(0, (4, 4)) if y_ else "-", alpha=.6, zorder=2)
        for x_ in (90, 180, 270):
            ax.axvline(x_, color="#7d8a96", lw=.5, ls=(0, (4, 4)), alpha=.6, zorder=2)
    for nm, y, x, side in PLACES:
        if nm not in (GLOBE_BIG if glob else DARK_BIG) or not (W < x < E and S < y < N):
            continue
        ax.plot(x, y, "o", ms=3.2, color="#2b333d" if L else "#ffffff", mec=bg, mew=.6, zorder=6)
        dx, dy, ha = {"e": (.45, .05, "left"), "w": (-.45, -.35, "right"), "n": (.2, .95, "center"), "s": (0, -.55, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=9.5, color="#1d2530" if L else "#f2f5f8", family=fam,
                path_effects=halo, zorder=6)
    if track is not None:
        import riverstorm as RS
        RS.draw_track(ax, *track, fam, F, dark=not L)
    ax.set_xlim(W, E)
    ax.set_ylim(S, N)
    ax.set_aspect(1 / kx)
    ax.axis("off")
    hh = leg_h / (1 + leg_h)
    x0, wbar = 0.10, 0.80
    if anom is not None:
        cols = [c or ("#efe9d8" if L else "#2a3038") for c in (ZCOLS_L if L else ZCOLS)]
        labs = ["below 2", "1.5–2", "1–1.5", "0.5–1", "near normal", "0.5–1", "1–1.5", "1.5–2", "2–3", "3+"]
        n = len(cols)
        for k, (c, t) in enumerate(zip(cols, labs)):
            bx = fig.add_axes([x0 + wbar * k / n, 0.46 * hh, wbar / n, 0.18 * hh])
            bx.set_facecolor(c)
            bx.set_xticks([]); bx.set_yticks([])
            for sp_ in bx.spines.values():
                sp_.set_visible(False)
            fig.text(x0 + wbar * (k + .5) / n, 0.24 * hh, t, ha="center", va="center", fontsize=7, color=ink,
                     family=fam)
        fig.text(0.5, 0.84 * hh, "River anomaly vs ERA5 2000-2022 same date (sigma)  •  brown below  •  blue above",
                 ha="center", va="center", fontsize=8.5, color=ink, family=fam)
        n = 0
    else:
        n = len(CATS)
    cols = CAT_COLS if L else CAT_COLS[:-1] + ["#f2f2f2"]
    for k, (c, v) in enumerate(zip(cols, CATS[:n])):
        bx = fig.add_axes([x0 + wbar * k / n, 0.46 * hh, wbar / n, 0.18 * hh])
        bx.set_facecolor(c)
        bx.set_xticks([]); bx.set_yticks([])
        for sp_ in bx.spines.values():
            sp_.set_visible(False)
        rng = f"{v}–{CATS[k + 1] - 1}" if k + 1 < n else f"{v}+"
        fig.text(x0 + wbar * (k + .5) / n, 0.24 * hh, rng, ha="center", va="center", fontsize=8.5, color=ink,
                 family=fam)
    if anom is None:
        fig.text(0.5, 0.84 * hh, "Water vapour transport, surface to 600 hPa (kg/m/s)  •  arrows: its direction",
                 ha="center", va="center", fontsize=8.5, color=ink, family=fam)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=bg)
    plt.close(fig)
    try:
        from PIL import Image
        Image.open(path).convert("RGB").quantize(colors=128, method=Image.Quantize.MEDIANCUT,
                                                 dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


def draw_light(path, mag, lat, lon, land, hgt, width_px=1400, track=None):
    """a light map with the river in the fixed regional IVT bands (Fahad, 23 Nov 2026: the glow was disturbing, «اجعلها
    بهذه الألوان» = the ICON ARIP chart: light blue 150, yellow 260, orange 370, coral 480, violet 560, navy 670);
    no box over the map (the page writes the day above it), the key in a strip under the map"""
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import patheffects as pe
    from matplotlib.colors import BoundaryNorm, ListedColormap, to_rgb
    from scipy.ndimage import gaussian_filter, zoom
    import figures as F
    fam = _font()
    W, E, S, N = EXTENT
    j = (lat >= S) & (lat <= N)
    i = (lon >= W) & (lon <= E)
    la, lo = lat[j], lon[i]
    sb = lambda a: a[np.ix_(j, i)]
    kx = math.cos(math.radians((S + N) / 2))
    asp = (N - S) / ((E - W) * kx)
    leg_h = 0.11
    fig = plt.figure(figsize=(width_px / 200, width_px / 200 * asp * (1 + leg_h)), dpi=200)
    fig.patch.set_facecolor(PAPER)
    ax = fig.add_axes([0, leg_h / (1 + leg_h), 1, 1 / (1 + leg_h)])
    ax.set_facecolor(SEA)
    up = 4
    ext = [lo[0], lo[-1], la[-1], la[0]]
    lf = np.clip(gaussian_filter(zoom(sb(land).astype(float), up, order=1), 1.0), 0, 1)
    sea, ground = np.array(to_rgb(SEA)), np.array(to_rgb(LAND))
    rgb = sea[None, None, :] * (1 - lf[..., None]) + ground[None, None, :] * lf[..., None]
    ax.imshow(rgb, extent=ext, interpolation="bilinear", zorder=0)
    flo, fla = np.linspace(lo[0], lo[-1], lf.shape[1]), np.linspace(la[0], la[-1], lf.shape[0])
    m = gaussian_filter(zoom(sb(mag), up, order=1), 1.2)
    cm = ListedColormap(CAT_COLS)
    lv = CATS + [5000]
    ax.contourf(flo, fla, m, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N), zorder=1, antialiased=True)
    ax.contour(flo, fla, m, levels=[CATS[0]], colors=["#2f6f9f"], linewidths=[.35], alpha=.6, zorder=2)
    ax.contour(flo, fla, lf, levels=[0.5], colors=["#5d6670"], linewidths=[.55], zorder=3)
    txt = [pe.withStroke(linewidth=1.4, foreground=(1, 1, 1, 0.75))]     # soft names (Fahad, 23 Nov 2026)
    for nm, y, x in SEAS:
        ax.text(x, y, F.en(nm), ha="center", va="center", fontsize=8, color="#7a93ab", family=fam, zorder=5,
                path_effects=txt, fontweight="normal", alpha=0.9)
    for nm, y, x, side in PLACES:
        ax.plot(x, y, "o", ms=2.4, color="#5b6673", mec="#ffffff", mew=.4, zorder=6)
        # Makkah's name above its dot, clear of Taif (Fahad, 3 Dec 2026: «مكة مزاحمه الطائف»)
        dx, dy, ha = {"e": (.55, .05, "left"), "w": (-.55, .05, "right"), "n": (0, .6, "center"), "s": (0, -.6, "center")}[side]
        ax.text(x + dx, y + dy, F.en(nm), ha=ha, va="center", fontsize=7.6,
                color="#4a5562", family=fam, path_effects=txt, zorder=6, fontweight="normal")
    if track is not None:                         # the path of the river core (riverstorm.py), star on this day
        import riverstorm as RS
        RS.draw_track(ax, *track, fam, F)
    ax.set_xlim(W, E)
    ax.set_ylim(S, N)
    ax.set_aspect(1 / kx)
    ax.axis("off")
    # the key: six bands in a strip under the map
    hh = leg_h / (1 + leg_h)
    x0, wbar = 0.10, 0.80
    n = len(CATS)
    for k, (c, v) in enumerate(zip(CAT_COLS, CATS)):
        bx = fig.add_axes([x0 + wbar * k / n, 0.46 * hh, wbar / n, 0.18 * hh])
        bx.set_facecolor(c)
        bx.set_xticks([]); bx.set_yticks([])
        for sp_ in bx.spines.values():
            sp_.set_visible(False)
        rng = f"{v}–{CATS[k + 1] - 1}" if k + 1 < n else f"{v}+"
        fig.text(x0 + wbar * (k + .5) / n, 0.26 * hh, rng, ha="center", va="center", fontsize=8,
                 color="#33414f", family=fam)
    fig.text(0.5, 0.84 * hh, "Integrated water vapour transport, surface to 600 hPa (kg/m/s)", ha="center",
             va="center", fontsize=8.5, color="#33414f", family=fam)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fig.savefig(path, dpi=200, facecolor=PAPER)
    plt.close(fig)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


# ---------------------------------------------------------------- nightly
RD_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_LATE = {}      # what the river pictures need, kept by run() so they can be drawn after the fertility index


def _cyc(L, k):
    c = L["cyc"]
    return c[k] if isinstance(c, list) else c


def draw_rivers(fert=None, log=print):
    """riv_KK.png (whole globe) and rsa_KK.png (the Kingdom) in our own design (rivdesign.py, Fahad 16 Dec 2026), with
    the strip of the days the river at the coast meets the warm event and the MJO signal when fert (tabx fertility
    rows) is given. daily.py calls it after tabx; run(defer=False) draws at once without the strip."""
    import rivdesign as RDS
    L = _LATE
    if not L:
        return 0
    n = 0
    for k, m in enumerate(L["mags"]):
        if m is None:
            continue
        try:
            if k in L["gms"] and L["gland"] is not None:
                gm, gu, gv, gla, glo = L["gms"][k]
                RDS.river_map(os.path.join(L["out_fig"], f"riv_{k:02d}.png"), gm, gla, glo, L["gland"], GLOBE, (gu, gv),
                              L["path"], L["days"], k, L["rows"], _cyc(L, k), width_in=16, fert=fert)
            else:
                RDS.river_map(os.path.join(L["out_fig"], f"riv_{k:02d}.png"), m, *L["grid"], L["land"], SA_EXTENT,
                              L["flows"][k], L["path"], L["days"], k, L["rows"], _cyc(L, k), width_in=11, fert=fert)
            # the Kingdom view (rsa_KK.png)
            RDS.river_map(os.path.join(L["out_fig"], f"rsa_{k:02d}.png"), m, *L["grid"], L["land"], SA_EXTENT,
                          L["flows"][k], L["path"], L["days"], k, L["rows"], _cyc(L, k), width_in=11, fert=fert)
            n += 1
        except Exception as e:  # noqa: BLE001
            log("river picture failed", L["days"][k], repr(e)[:160], flush=True)
    log("river pictures:", n, "days", "with" if fert else "without", "the support strip", flush=True)
    return n


def run(cycle, out_fig, log=print, gfs_fields=None, defer=False, use_icon=None):
    """the nightly river; an ECMWF alias set here for an incomplete IFS run is dropped again when it ends, so the
    other steps of the run read ECMWF as before. use_icon None (the hand redraw, river-redraw.yml): ICON when its
    run is there, as daily.py decides it"""
    import ecmwf
    if use_icon is None:
        try:
            import icon
            use_icon = icon.prepare(cycle, log)
        except Exception as e:  # noqa: BLE001
            log("river: ICON reader failed", repr(e)[:120], flush=True)
            use_icon = False
    had = cycle in ecmwf.ALIAS
    try:
        return _run(cycle, out_fig, log, gfs_fields, defer, use_icon)
    finally:
        if not had:
            ecmwf.ALIAS.pop(cycle, None)


def _run(cycle, out_fig, log=print, gfs_fields=None, defer=False, use_icon=False):
    """called by daily.py with the 12 UTC cycle; returns the mjo.json "river" block (None if ECMWF is missing).
    Two passes: the transport of every day first (gates, core track), then the pictures: the river with the core
    path, and the thunderstorm outlook along it (riverstorm.py, rst_KK.png, when stormec_coef.json is present)."""
    import ecmwf
    import riverstorm as RS
    if use_icon:
        # ICON alone, to the end of its run (Fahad, 19 Dec 2026: «الألماني حدوده ٨ أيام، توقف عندها ... لا تضيف لها
        # شيء من الأوروبي»): the river is followed in the last week, once the big picture has confirmed the case
        pass
    elif not ecmwf.available(cycle, 360):
        # the early pass (~17:45 UTC) starts before the IFS 12 UTC run is complete: read the newest complete IFS run
        # through the GFS cycle's step frame (ecmwf.ALIAS) instead of dropping the river and its storm maps from the
        # page until the night pass (12 Dec 2026: Fahad «الأنهار الجوية وين اختفت هي والعواصف الرعدية»)
        t0_ = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
        ec = cycle not in ecmwf.ALIAS and ecmwf.latest_full(t0_)
        if ec and ec != cycle:
            ecmwf.ALIAS[cycle] = (ec, int((t0_ - datetime.strptime(ec, "%Y%m%d%H").replace(
                tzinfo=timezone.utc)).total_seconds() // 3600))
            log("river: ECMWF", cycle, "not complete, reading", ec, flush=True)
        if not ecmwf.available(cycle, 360):
            log("river: ECMWF run not complete, skipped", flush=True)
            return None
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    d0 = (t0 + timedelta(days=1)).date() if t0.hour >= 12 else t0.date()
    rows, masks, land, hgt, mags, grid, flows, zs = [], None, None, None, [], None, [], []
    gms, gland = {}, [None]          # the whole-globe picture of each day (k -> (mag, qu, qv, lat, lon)), its land
    days = [d0 + timedelta(days=k) for k in range(DAYS)]
    fhs = [int((datetime(d.year, d.month, d.day, 12) - t0).total_seconds() // 3600) for d in days]
    if use_icon:
        import icon
        keep = [k for k, fh in enumerate(fhs) if icon.covers(cycle, fh)]
        # the last ICON step reaches past the last noon (the 12 UTC run ends at 00 UTC, dawn in Makkah, of day 8):
        # that day too, read at the run's last step (Fahad, 21 Dec 2026: «الدكتور تغطي يوم 29 ... عندنا تتوقف عند
        # بداية يوم 28»), so the river and the storm frames reach the end of the run like the doctor's charts
        try:
            run_, off_ = icon.run_for(cycle)
            end_ = icon.steps(run_)[-1] - off_
            k_ = (keep[-1] + 1) if keep else 0
            if k_ < len(fhs) and fhs[k_] - 12 <= end_ < fhs[k_]:
                keep.append(k_)
                fhs[k_] = end_
        except Exception:  # noqa: BLE001
            pass
        days, fhs = [days[k] for k in keep], [fhs[k] for k in keep]
        if not days:
            log("river: ICON run not there, skipped", flush=True)
            return None
    srcs = []
    if use_icon:
        import icon
    for d, fh in zip(days, fhs):
        r, m, za = {"d": d.isoformat()}, None, None
        if (t0 + timedelta(hours=fh)).hour != 12:     # the last ICON day, read at the run's end (00 UTC)
            r["utc"] = (t0 + timedelta(hours=fh)).hour
        fld = None
        if use_icon and icon.covers(cycle, fh):
            # ICON to 7.5 days, then ECMWF (Fahad 19 Dec 2026); ECMWF too when ICON fails for the day
            try:
                icon_prefetch(cycle, fh)
                m, qu, qv, lat, lon = fetch_step(cycle, fh, field=icon_field)
                fld = icon_field
            except Exception as e:  # noqa: BLE001
                log("river: ICON failed for the day", d, repr(e)[:120], flush=True)
        srcs.append("icon" if fld is not None else "ecmwf")
        try:
            if fld is None and use_icon:
                raise RuntimeError("no ICON fields")
            if fld is None:
                try:
                    m, qu, qv, lat, lon = fetch_step(cycle, fh)
                except Exception as e:  # noqa: BLE001  (the open-data bucket answers 503 SlowDown at times: one more go)
                    log("river: retry", d, repr(e)[:100], flush=True)
                    import time
                    time.sleep(45)
                    m, qu, qv, lat, lon = fetch_step(cycle, fh)
            r["src"] = srcs[-1]
            grid = (lat, lon)
            if masks is None:
                land, hgt = static_from(cycle, lat, lon, gfs_fields)
                masks = gate_masks(lat, lon, land, hgt)
            r["g"] = gate_values(m, qu, qv, masks)
            za = anomaly(m, d, lat, lon)
            if za is not None:
                r["gz"] = {k: (round(float(np.nanmean(za[mk])), 1) if np.isfinite(za[mk]).any() else None) for k, mk in masks.items()}
            r["peak"] = round(float(np.nanmax(np.where(~land, m, np.nan))), 0)
            try:
                gw = whole_step(cycle, fh, field=fld)
                if gland[0] is None and use_icon:
                    import icon as _I
                    gland[0] = _I.field(cycle, -_I.run_for(cycle)[1], "FR_LAND")[::2, ::2] > 0.5
                elif gland[0] is None:
                    import ecmwf as _E
                    gland[0] = _E._field(cycle, 0, "lsm", "")[::2, ::2] > 0.5
                gms[len(rows)] = gw
            except Exception as e:  # noqa: BLE001
                log("river: whole globe not read", d, repr(e)[:120], flush=True)
            log("river", d, r["g"], r["peak"], flush=True)
        except Exception as e:  # noqa: BLE001
            log("river failed", d, repr(e)[:160], flush=True)
            m = None
        rows.append(r)
        mags.append(m)
        flows.append(None if m is None else (qu, qv))
        zs.append(None if m is None else za)
    ND = len(days)
    cores = RS.track(mags, *grid) if grid is not None else [None] * ND
    # the dated line on the maps: the branch over the Red Sea and Arabia (Fahad, 29 Nov 2026)
    path = RS.track(mags, *grid, box=RS.ARABIA_BOX, cmin=RS.ARABIA_MIN) if grid is not None else [None] * ND
    for r, c in zip(rows, cores):
        r["core"] = None if c is None else [round(c[0], 2), round(c[1], 2), round(c[2])]
    # thunderstorm chance per UTC day (00-24 UTC = steps fh-12 .. fh+12), where the run reaches the day's end
    C, probs = RS.coef(), [None] * ND
    if C is not None and grid is not None:
        js, is_, _, _ = _cut_box()
        for k, (d, fh) in enumerate(zip(days, fhs)):
            try:
                raw = (RS.icon_fetch_day if use_icon else RS.fetch_day)(cycle, fh - 12, js, is_)
                if raw is not None:
                    probs[k] = RS.limit(RS.probability(raw, hgt, land, d.timetuple().tm_yday, C), *grid)
            except Exception as e:  # noqa: BLE001
                log("river storms failed", d, repr(e)[:160], flush=True)
    for r, p, c in zip(rows, probs, cores):
        pk, mn = RS.around(p, c, *grid) if grid is not None else (None, None)
        r["storm"] = None if pk is None else [round(pk), round(mn, 1)]
    peak = [None if r.get("storm") is None else r["storm"][0] for r in rows]
    mean = [None if r.get("storm") is None else r["storm"][1] for r in rows]
    # the Hijaz panel of the day maps: one value a day (the 12 UTC fields of the day), the river at the Hijaz gate
    from datetime import datetime as _dt
    gate = [(d, (r.get("g") or {}).get("gm")) for d, r in zip(days, rows)]
    dser = {"t": [], "v": []}
    for d, p in zip(days, probs):
        if p is not None:
            dser["t"].append(_dt(d.year, d.month, d.day, 15))
            dser["v"].append(RS.sector_max(p, *grid))
    for r, p in zip(rows, probs):
        r["hijaz"] = RS.sector_max(p, *grid) if p is not None and grid is not None else None
    cyc_txt = f"ECMWF run {int(cycle[6:8])} {RD_MON[int(cycle[4:6]) - 1]} {cycle[8:10]} UTC"
    if cycle in ecmwf.ALIAS and not use_icon:
        ec_, _off = ecmwf.ALIAS[cycle]
        cyc_txt = f"ECMWF run {int(ec_[6:8])} {RD_MON[int(ec_[4:6]) - 1]} {ec_[8:10]} UTC"
    if "icon" in srcs:     # the run named on each day's picture
        import icon
        cyc_txt = [icon.run_txt(cycle) if s_ == "icon" else cyc_txt for s_ in srcs]
    RS.CYC = next(iter(cyc_txt), "") if isinstance(cyc_txt, list) else cyc_txt
    _LATE.clear()
    _LATE.update(out_fig=out_fig, mags=mags, flows=flows, grid=grid, land=land, hgt=hgt, gms=gms, gland=gland[0],
                 path=path, days=days, rows=rows, cyc=cyc_txt)
    if not defer:
        draw_rivers(None, log)
    for k, m in enumerate(mags):
        if m is None or probs[k] is None:
            continue
        try:
            RS.draw(os.path.join(out_fig, f"rst_{k:02d}.png"), probs[k], *grid, land, dser,
                    _dt(days[k].year, days[k].month, days[k].day, 15), mag=m, gate=gate, daily=True)
        except Exception as e:  # noqa: BLE001
            log("river picture failed", days[k], repr(e)[:160], flush=True)
    hrs = None
    if C is not None and grid is not None:
        try:   # the storm map every 3 hours too (Fahad, 28 Nov 2026), like the winds and the humidity
            hrs = RS.hourly(cycle, out_fig, days, grid, land, hgt, mags, C, js, is_, gate=gate, log=log, use_icon=use_icon)
        except Exception as e:  # noqa: BLE001
            log("river storms hourly failed:", repr(e)[:160], flush=True)
    texts, first = lines(rows)
    for r, t in zip(rows, texts):
        r["text"] = t
    storm_days = sum(p is not None for p in probs)
    globe = None
    _GF.clear()
    try:
        globe = globe_frames(cycle, t0, fhs, gms, out_fig, use_icon, log)
    except Exception as e:  # noqa: BLE001
        log("river globe failed:", repr(e)[:160], flush=True)
    move = None
    if hrs and RS._H.get("move"):
        try:   # the moving storms (Fahad, 30 Dec 2026): the chance of every hour and the main storm's path, for the page
            import stormmove
            mv = RS._H.pop("move")
            move = stormmove.save(os.path.join(out_fig, "rstm.webp"), [t for t, _ in mv], [p for _, p in mv], *grid,
                                  [(t, *_GF[t]) for t in sorted(_GF)])
            log("moving storms:", len(mv), "hours", flush=True)
        except Exception as e:  # noqa: BLE001
            log("moving storms failed:", repr(e)[:160], flush=True)
    return {"days": [r["d"] for r in rows], "rows": rows, "first": first, "first_text": first_line(first, d0),
            "extent": list(GLOBE if gms and gland[0] is not None else DARK_EXTENT if DARK_RIV else EXTENT),
            "extent_z": list(DARK_EXTENT), "sa": True, "extent_sa": list(SA_EXTENT), "gate": GATE_IVT, "model": "icon" if use_icon else "ecmwf", "storm_days": storm_days,
            "storm_box": list(RS.STORM_BOX), "storm_hrs": hrs, "globe": globe, "move": move, "anom": any(z is not None for z in zs)}


def static_from(cycle, lat, lon, gfs_fields=None):
    """land mask and ground height on the map grid: from the GFS 0.25 surface file of the same cycle (the same points,
    as redsea.py does), or from the IFS step 0 (lsm, z) when GFS is not given or fails"""
    js, is_, _, _ = _cut_box()
    if gfs_fields is not None:
        try:
            f = gfs_fields(cycle, 24, res="0p25", fields=[("land", r":LAND:surface:"), ("hgt", r":HGT:surface:")])
            return np.asarray(f["land"])[js, is_] > 0.5, np.clip(np.asarray(f["hgt"], dtype=float)[js, is_], 0, None)
        except Exception as e:  # noqa: BLE001
            print("river: GFS terrain failed, IFS instead", repr(e)[:120], flush=True)
    import ecmwf
    land = ecmwf._field(cycle, 0, "lsm", "")[js, is_] > 0.5
    hgt = np.clip(ecmwf._field(cycle, 0, "z", "")[js, is_] / G, 0, None)
    return land, hgt
