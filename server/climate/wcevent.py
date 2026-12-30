"""The warm/cold event on the published formula (Fahad, 16 Dec 2026: «أعد بناءه، اختبره، تأكد من دقته وموافقته للحركة،
ثم أعد نشره»), the environment of the MJO core, from 24 h means of the GFS run:

    Index = A (1 + B/20) + sign(B) sqrt(|A B|) 0.1
    A = 800 hPa velocity potential / 10^6 (+ where the low-level wind converges: the warm event)
    B = (T2m - 273.15) + 2490 q2m - 25          (the moist warmth of the air at 2 m, degrees)

The core: every 24 h each envelope (a stretch of the equator, 15 S-15 N mean of the index, 11 degree running mean,
above ENV_MIN) gets one number = its mean index x sqrt(its peak latent heating); the core stays in its envelope until
another envelope's number is SWITCH (2) times its own. The core's place = the rain-weighted centre of its envelope.

Checked before publishing (16 Dec 2026):
- against the published map of 16 Dec 00 UTC (24 h mean, GFS): pattern correlation 0.94 over 40 N-40 S, 0-180 E
  (0.95 over 15 S-15 N), warmest +25 at 98 E 2 S (his about +27 at 100 E), the core at 99 E (his 90 E) with mean index
  +14 over it (his +13.3); the run's core stays 92-104 E to 22 Dec and drifts to 115-123 E by 27-31 Dec (his: 90-100 E
  to about 27 Dec, then east to about 120 E by 1 Jan).
- on the Kingdom's wet weeks (top third of the month; GFS analyses Oct 2021-Apr 2026, 965 days, Nov-Apr): the west
  sectors minus the east sectors (10 S-10 N, 3-day mean), top third against bottom third -> the week starting 3 / 5 / 7
  days later wet 51 / 48 / 44 % against 26 / 30 / 32 % (base 36 %), the same skill as the velocity potential alone it
  replaces (52 / 48 / 44 against 26 / 29 / 32; the two agree 0.998). The core over the Indian Ocean and the Maritime
  Continent (60-140 E) while the MJO is suppressive: 23-26 % wet weeks after 3-7 days, against 31-39 % when the core
  is already east of 140 E; with a supportive MJO and the core east 53-58 %.
- countries: land cells of the 1 degree grid inside the warm event (index 7.5 or more on the day) where the run gives
  heavy rain over the next five days (40 mm in a day or 60 mm in three days; 100 / 120 mm = flood risk).

    run(gfs_fields, cycle, days, fig_dir, state, log) -> {"rows": [...], "countries": [...], "read": str, ...} and the
    pictures fig/wce_KK.png (KK = index of the day in `days`, as the other warm-event maps); NI = {date: index}.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
F6 = [("u8", r":UGRD:800 mb:"), ("v8", r":VGRD:800 mb:"), ("t2", r":TMP:2 m above ground:"),
      ("q2", r":SPFH:2 m above ground:"), ("cape", r":CAPE:surface:")]
FPR = [("pr", r":PRATE:surface:\d+-\d+ hour ave")]
STEP = 6
ENV_MIN = 10.0          # an envelope: the 15 S-15 N mean (11 degree running mean) above this
SWITCH = 2.0            # the core moves to another envelope only when that one's number is twice its own
LV = 2.5e6              # J/kg
WARM_ON = 7.5           # the first warm shade of the map: a place is inside the warm event
HEAVY_1D, HEAVY_3D = 40.0, 60.0
FLOOD_1D, FLOOD_3D = 100.0, 120.0
LEAD = 5                # days read for the countries
SUP, SUPR = -14.77, -27.62   # west minus east sectors, Nov-Apr terciles of the index (GFS 2021-2026)
LEVELS = [-37.5, -32.5, -27.5, -22.5, -17.5, -12.5, -7.5, -2.5, 2.5, 7.5, 12.5, 17.5, 22.5, 27.5, 32.5, 37.5]
COLS = ["#3d1366",                                                                    # below -37.5
        "#4a3aa6", "#3456c6", "#2f7fd2", "#4aa6dc", "#83c6e8", "#b5dcef", "#dff0f7",     # cold bands
        (1, 1, 1, 0),                                                                   # -2.5 .. 2.5: the map shows through
        "#fff6cf", "#fde5a0", "#fdc966", "#f9a63e", "#ee7d2e", "#d9531f", "#b32e22",     # warm bands
        "#7a1018"]                                                                       # above 37.5
LA = np.arange(90, -91, -1.0)
LO = np.arange(360.0)
J15 = np.abs(LA) <= 15
W15 = np.cos(np.radians(LA[J15]))


def index(A, t2, q2):
    B = (t2 - 273.15) + 2490.0 * q2 - 25.0
    return (A * (1 + B / 20.0) + np.sign(B) * np.sqrt(np.abs(A * B)) * 0.1).astype(np.float32)


def profile(a):
    """the 15 S-15 N mean along the equator (cos-weighted), 360 longitudes"""
    return (a[J15] * W15[:, None]).sum(0) / W15.sum()


def _run1(p, n):
    from scipy.ndimage import uniform_filter1d
    return uniform_filter1d(p, n, mode="wrap")


def envelopes(I, pr):
    """[{a, b, mean, heat, N, cen}] of one day: I the day's index, pr its rain (mm/day), both 1 degree global"""
    p = _run1(profile(I), 11)
    rp = _run1(profile(pr), 5)
    on = p > ENV_MIN
    if not on.any():
        return []
    k0 = int(np.argmin(on)) if not on.all() else 0
    segs, cur = [], []
    for t in range(360):
        x = (k0 + t) % 360
        if on[x]:
            cur.append(x)
        elif cur:
            segs.append(cur)
            cur = []
    if cur:
        segs.append(cur)
    out = []
    for sg in segs:
        sg = np.array(sg)
        heat = LV * float(np.nanmax(pr[J15][:, sg])) / 86400.0          # W m-2 at the peak
        w = np.maximum(rp[sg], 1e-9)
        cen = float(np.degrees(np.angle((np.exp(1j * np.radians(sg)) * w).sum())) % 360)
        out.append({"a": int(sg[0]), "b": int(sg[-1]), "mean": round(float(p[sg].mean()), 1), "heat": round(heat),
                    "N": round(float(p[sg].mean()) * np.sqrt(max(heat, 0.0)), 1), "cen": round(cen, 1)})
    return out


def _inside(lon, e, pad=10):
    return (lon - e["a"]) % 360 <= (e["b"] - e["a"]) % 360 + pad or (e["a"] - lon) % 360 <= pad


def follow(E, core):
    """the 2x rule: the envelope holding yesterday's core keeps it unless another's number is twice its own"""
    if not E:
        return None
    best = max(E, key=lambda e: e["N"])
    if core is None:
        return best
    mine = [e for e in E if _inside(core["cen"], e)]
    mine = max(mine, key=lambda e: e["N"]) if mine else None
    return best if (mine is None or best["N"] >= SWITCH * mine["N"]) else mine


def sectors_we(I):
    """west sectors minus east sectors, 10 S-10 N (the tested signal; same sectors as the wheel)"""
    j = np.abs(LA) <= 10
    w = np.cos(np.radians(LA[j]))
    p = (I[j] * w[:, None]).sum(0) / w.sum()
    s = [float(p[(LO >= a) & (LO <= b)].mean()) for a, b in ((0, 88), (90, 178), (180, 268), (270, 358))]
    return s[2] + s[3] - s[0] - s[1], s


# ------------------------------------------------------------------ countries
AR = {"IDN": "إندونيسيا", "MYS": "ماليزيا", "LKA": "سريلانكا", "IND": "الهند", "BGD": "بنغلاديش", "MMR": "ميانمار",
      "THA": "تايلاند", "KHM": "كمبوديا", "VNM": "فيتنام", "LAO": "لاوس", "PHL": "الفلبين", "PNG": "بابوا غينيا الجديدة",
      "AUS": "أستراليا", "TLS": "تيمور الشرقية", "SLB": "جزر سليمان", "BRN": "بروناي", "SGP": "سنغافورة",
      "KEN": "كينيا", "TZA": "تنزانيا", "MOZ": "موزمبيق", "MDG": "مدغشقر", "SOM": "الصومال", "ETH": "إثيوبيا",
      "UGA": "أوغندا", "COD": "الكونغو الديمقراطية", "COG": "الكونغو", "MWI": "ملاوي", "ZMB": "زامبيا",
      "ZWE": "زيمبابوي", "AGO": "أنغولا", "ZAF": "جنوب أفريقيا", "BDI": "بوروندي", "RWA": "رواندا", "COM": "جزر القمر",
      "MUS": "موريشيوس", "SYC": "سيشل", "MDV": "المالديف", "FJI": "فيجي", "VUT": "فانواتو", "NCL": "كاليدونيا الجديدة",
      "YEM": "اليمن", "OMN": "عُمان", "SAU": "المملكة", "SSD": "جنوب السودان", "SDN": "السودان", "ERI": "إريتريا",
      "DJI": "جيبوتي", "GAB": "الغابون", "CMR": "الكاميرون", "CAF": "أفريقيا الوسطى", "NGA": "نيجيريا", "TWN": "تايوان",
      "CHN": "الصين", "PAK": "باكستان", "IRN": "إيران", "NZL": "نيوزيلندا", "PLW": "بالاو", "FSM": "ميكرونيزيا"}


def part(c, la, lo):
    """the part of a large country where the rain falls"""
    if c == "IDN":
        if lo >= 130.5:
            return "بابوا الإندونيسية"
        if 118.8 <= lo <= 125.5 and -6 <= la <= 2:
            return "سولاويسي"
        if 108 <= lo <= 119.5 and la >= -4.5:
            return "كاليمانتان"
        if lo < 106.5 and la >= -6.5:
            return "سومطرة"
        if 105 <= lo <= 115.5 and la < -5.5:
            return "جاوة"
        if 125.5 < lo < 130.5:
            return "جزر الملوك"
        return "جزر نوسا تنغارا"
    if c == "AUS":
        return "شمال أستراليا" if la >= -21 else "شرق أستراليا" if lo >= 140 else "غرب أستراليا"
    if c == "IND":
        return "جنوب الهند" if la < 16 else "الهند"
    if c == "MYS":
        return "ماليزيا"
    if c == "PHL":
        return "جنوب الفلبين" if la < 10 else "الفلبين"
    return None


_OWN = {}


def owners():
    """ADM0 code of every land cell of the 1 degree grid between 35 S and 35 N (Natural Earth, as ar.saudi_mask)"""
    if "o" in _OWN:
        return _OWN["o"]
    import cartopy.io.shapereader as shp
    import shapely
    X, Y = np.meshgrid(np.where(LO > 180, LO - 360, LO), LA)
    box = np.abs(Y) <= 35
    own = np.full(X.shape, "", dtype=object)
    for r in shp.Reader(shp.natural_earth("50m", "cultural", "admin_0_countries")).records():
        b = r.geometry.bounds
        if b[1] > 35 or b[3] < -35:
            continue
        m = shapely.contains_xy(r.geometry, X, Y) & box
        own[m] = r.attributes.get("ADM0_A3") or ""
    _OWN["o"] = own
    return own


def countries(R, I, d0, lead=LEAD):
    """[{c, name, parts, mm1, mm3, flood, first}] for the next `lead` days (R, I = lists of daily rain and index)"""
    own = owners()
    n = min(lead, len(R), len(I))
    if n < 3:
        return []
    R, I = np.array(R[:n]), np.array(I[:n])
    R3 = np.array([R[k:k + 3].sum(0) for k in range(n - 2)])
    W = I >= WARM_ON
    hit1 = (R >= HEAVY_1D) & W
    hit3 = (R3 >= HEAVY_3D) & W[:n - 2]
    out = {}
    for c in set(own[own != ""]):
        if c not in AR or c == "SAU":
            continue
        m = own == c
        cells = (hit1.any(0) | hit3.any(0)) & m
        if not cells.any():
            continue
        jj, ii = np.where(cells)
        mm1 = float(np.where(W, R, 0)[:, cells].max())
        mm3 = float(np.where(W[:n - 2], R3, 0)[:, cells].max())
        first = next(k for k in range(n) if ((hit1[k] | (hit3[min(k, n - 3)] if k < n - 2 else False)) & m).any())
        parts = []
        for j, i in sorted(zip(jj, ii), key=lambda x: -R[:, x[0], x[1]].max()):
            p = part(c, LA[j], LO[i])
            if p and p not in parts:
                parts.append(p)
        out[c] = {"c": c, "name": AR[c], "parts": parts[:3], "mm1": round(mm1), "mm3": round(mm3), "cells": int(cells.sum()),
                  "flood": bool(mm1 >= FLOOD_1D or mm3 >= FLOOD_3D),
                  "first": (d0 + timedelta(days=first)).isoformat()}
    return sorted(out.values(), key=lambda x: (-x["flood"], -x["mm3"]))[:7]


def _nm(x):
    """the name of a country entry, or its parts"""
    if x["c"] in ("AUS", "IND", "PHL") and x["parts"]:
        return " و".join(x["parts"][:2]) if len(x["parts"]) <= 2 else x["parts"][0]
    if x["c"] == "IDN" and x["parts"]:
        p = x["parts"][:3]
        return x["name"] + " (" + ("، ".join(p[:-1]) + " و" + p[-1] if len(p) > 1 else p[0]) + ")"
    return x["name"]


def _jl(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else "، ".join(xs[:-1]) + " و" + xs[-1]


def countries_read(C):
    """one fluent sentence (Arabic) on the countries under the warm event with heavy rain or floods, or None"""
    from report2 import ar
    if not C:
        return None
    fl = [x for x in C if x["flood"]]
    hv = [x for x in C if not x["flood"]]
    t = "ويغطي الحدث الدافئ بلادًا يتوقع لها النموذج الأمريكي أمطارًا غزيرة في الأيام الخمسة القادمة"
    if fl:
        mx = max(x["mm3"] for x in fl)
        t += (f": {_jl(_nm(x) for x in fl)}، وفيها خطر سيول وفيضانات إذ يبلغ المطر قرابة {ar(int(round(mx, -1)))} ملم "
              "في ثلاثة أيام")
        if hv:
            t += f"؛ ثم {_jl(_nm(x) for x in hv)} بأمطار غزيرة دون ذلك"
    else:
        t += f": {_jl(_nm(x) for x in hv)}"
    return t + "."


def core_read(rows, d0):
    """the core sentence: where it sits, how strong, and where the run takes it"""
    from report2 import ar
    r0 = next((r for r in rows if r.get("core") is not None and r["d"] >= d0.isoformat()), None)
    if not r0:
        return None
    if r0.get("mean") is None:   # a part first day carried from an older history entry has no mean (19 Dec 2026)
        m = next((r.get("mean") for r in rows if r["d"] >= r0["d"] and r.get("mean") is not None), None)
        r0 = {**r0, "mean": m}
    lon = r0["core"]
    fut = [r for r in rows if r["d"] > r0["d"] and r.get("core") is not None]

    def lw(x):
        x = x % 360
        return f"{ar(int(round(x)))} شرقًا" if x <= 180 else f"{ar(int(round(360 - x)))} غربًا"
    mv = [(r["core"] - lon + 180) % 360 - 180 for r in fut]
    t = f"وقلب الحدث الدافئ عند خط {lw(lon)}{_phase_words(lon)}" + (
        f"، ومتوسط المؤشر فوقه {ar(int(round(r0['mean'])))}" if r0.get("mean") is not None else "")
    first = next((k for k, x in enumerate(mv) if abs(x) >= 12), None)
    if first is None:
        t += "، ويبقى قريبًا من مكانه طوال أيام التوقع"
    else:
        r1 = fut[first]
        if first >= 2:
            t += f"، ويبقى قريبًا من مكانه حتى {_ard(r1['d'], -1)}"
        end = fut[-1]
        way = "شرقًا" if mv[-1] > 0 else "غربًا"
        t += f"، ثم يتحرك {way} إلى قرابة {lw(end['core'])} بحلول {_ard(end['d'])}"
    return t + " (توقع النموذج الأمريكي، وقد يتبدل من تشغيلة لأخرى)."


PH_LON = ((40, 70, "في الطور الثاني"), (70, 92, "في الطور الثالث"), (92, 108, "بين الطورين الثالث والرابع"),
          (108, 125, "في الطور الرابع"), (125, 140, "بين الطورين الرابع والخامس"), (140, 160, "في الطور السادس"),
          (160, 200, "في الطور السابع"))


def _phase_words(lon):
    """the MJO phase the core's longitude sits in (the usual RMM layout), as words after the longitude"""
    x = lon % 360
    w = next((t for a, b, t in PH_LON if a <= x < b), None)
    return f" ({w})" if w else ""


def _ard(s, shift=0):
    from report2 import ar
    MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    d = datetime.strptime(s, "%Y-%m-%d").date() + timedelta(days=shift)
    return f"{ar(d.day)} {MONTHS[d.month - 1]}"


# ------------------------------------------------------------------ the run
def fetch(gfs_fields, cycle, log=print, last=384):
    from concurrent.futures import ThreadPoolExecutor

    def get(fh):
        err = None
        for _ in range(3):
            try:
                f = gfs_fields(cycle, fh, res="1p00", fields=F6)
                if fh:
                    f.update(gfs_fields(cycle, fh, res="1p00", fields=FPR))
                return fh, f
            except Exception as e:  # noqa: BLE001
                err = e
        log("warm/cold event", cycle, fh, "failed:", repr(err))
        return fh, None
    with ThreadPoolExecutor(6) as ex:
        return {fh: f for fh, f in ex.map(get, range(0, last + 1, STEP)) if f is not None}


def daily(F, cycle):
    """{date: (I, A, rain mm/day, cape, u8, v8)} from the 6-hourly frames, true 24 h means (00 .. 24 UTC, ends half)"""
    import lowwarm
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    T = {t0 + timedelta(hours=fh): f for fh, f in F.items()}
    out = {}
    for d in sorted({t.date() for t in T}):
        a = datetime(d.year, d.month, d.day)
        ts = [a + timedelta(hours=h) for h in range(0, 25, STEP)]
        have = [t for t in ts if t in T]
        if len(have) < 4:          # at least 18 hours of the day
            continue
        w = np.array([.5 if t in (ts[0], ts[-1]) else 1.0 for t in have])

        def m(k):
            return np.average(np.stack([T[t][k] for t in have]), 0, w)
        u, v = m("u8"), m("v8")
        A = lowwarm.chi800(u, v)
        I = index(A, m("t2"), m("q2"))
        rs = [T[t]["pr"] for t in have if t > a and "pr" in T[t]]
        pr = (np.mean(rs, 0) * 86400.0) if rs else np.zeros_like(I)
        out[d] = (I, A, pr.astype(np.float32), m("cape"), u, v, len(have) == len(ts))
    return out


def core_on(state, d, rows=None):
    """the core's longitude on day d: this run's row, else the history the runs keep; None when unknown"""
    for r in rows or []:
        if r["d"] == d.isoformat() and r.get("core") is not None:
            return float(r["core"])
    hp = _hist(state)
    if hp and os.path.exists(hp):
        x = json.load(open(hp)).get(d.isoformat())
        if x:
            return float(x["cen"])
    for r in rows or []:          # no history yet: the run's first day, when it is the next day
        if r.get("core") is not None and 0 <= (datetime.strptime(r["d"], "%Y-%m-%d").date() - d).days <= 1:
            return float(r["core"])
    return None


def _hist(state):
    return os.path.join(state, "hist", "wce_core.json") if state else None


def run(gfs_fields, cycle, days, fig_dir, state=None, log=print):
    F = fetch(gfs_fields, cycle, log)
    if len(F) < 40:
        log("warm/cold event: only", len(F), "frames")
        return None, {}
    Dd = daily(F, cycle)
    del F
    ds = sorted(Dd)
    # yesterday's core from the last run (the 2x rule needs the envelope the core was in)
    hp, H = _hist(state), {}
    if hp and os.path.exists(hp):
        try:
            H = json.load(open(hp))
        except Exception:  # noqa: BLE001
            H = {}
    core = None
    prev = (ds[0] - timedelta(days=1)).isoformat()
    if prev in H:   # the history keeps the mean and number too, so a part first day (06/18 UTC runs) can name them
        core = {"cen": H[prev]["cen"], "mean": H[prev].get("mean"), "N": H[prev].get("N")}
    rows, PR, NI = [], {}, {}
    for d in ds:
        I, A, pr, cape, u, v, full = Dd[d]
        E = envelopes(I, pr)
        if full:      # a part day (the run starts after 00 UTC) is drawn but does not move the core
            core = follow(E, core)
        we, sec = sectors_we(I)
        p = profile(I)
        r = {"d": d.isoformat(), "env": [[e["a"], e["b"], e["mean"], e["N"]] for e in E],
             "core": core["cen"] if core else None, "mean": core.get("mean") if core else None,
             "N": core.get("N") if core else None, "we": round(we, 1), "sec": [round(x, 1) for x in sec],
             "prof": [round(float(x), 1) for x in p[::2]]}
        if not full:
            r["part"] = True
        rows.append(r)
        NI[d] = I
        PR[d] = pr
    # a part day before any full day: the core of the first full day
    nxt = next((r for r in rows if not r.get("part") and r["core"] is not None), None)
    for r in rows:
        if r.get("part") and r["core"] is None and nxt:
            r.update(core=nxt["core"], mean=nxt["mean"], N=nxt["N"])
        elif not r.get("part"):
            break
    d0 = datetime.strptime(cycle[:8], "%Y%m%d").date()
    today = datetime.now(timezone.utc).date()
    dd = [d for d in ds if d >= max(d0, today)] or ds
    C = []
    try:
        C = countries([PR[d] for d in dd], [NI[d] for d in dd], dd[0])
    except Exception as e:  # noqa: BLE001
        log("warm/cold event countries failed:", repr(e))
    if hp:
        try:
            for r in rows[:2]:                 # the first (nearly analysed) days carry the core to the next run
                if r["core"] is not None and not r.get("part"):
                    H[r["d"]] = {"cen": r["core"], "mean": r["mean"], "N": r["N"]}
            H = {k: H[k] for k in sorted(H)[-60:]}
            os.makedirs(os.path.dirname(hp), exist_ok=True)
            json.dump(H, open(hp, "w"))
        except Exception as e:  # noqa: BLE001
            log("warm/cold event core history failed:", repr(e))
    # the analysed core of the last 30 days, for the timing rule (wheel.timing: a crossing of 140E/160E is read
    # against the days before it, which this run's rows do not hold)
    hist = [[k, round(float(v["cen"]), 1)] for k, v in sorted(H.items())[-30:] if v and v.get("cen") is not None]
    out = {"rows": rows, "countries": C, "cycle": cycle, "env_min": ENV_MIN, "switch": SWITCH, "hist": hist,
           "core_read": None, "countries_read": None}
    for k, fn in (("core_read", lambda: core_read(rows, dd[0])), ("countries_read", lambda: countries_read(C))):
        try:      # a sentence must never lose the whole event (19 Dec 2026: the core and timing lines vanished)
            out[k] = fn()
        except Exception as e:  # noqa: BLE001
            log("warm/cold event", k, "failed:", repr(e))
    if fig_dir:
        for k, d in enumerate(days):
            if d in Dd:
                try:
                    draw(os.path.join(fig_dir, f"wce_{k:02d}.png"), Dd[d], d, rows, cycle)
                except Exception as e:  # noqa: BLE001
                    log("warm/cold event picture", d, "failed:", repr(e))
    log("warm/cold event:", cycle, len(rows), "days; core", [(r["d"][5:], r["core"], r["mean"]) for r in rows[:16]],
        "countries", [(c["c"], c["mm3"], c["flood"]) for c in C])
    return out, NI


# ------------------------------------------------------------------ the picture
def draw(path, D, day, rows, cycle):
    """(a) the event around the core (0-180 E, 40 S-40 N) and (b) the index along the equator for the run's days"""
    try:
        import mapid
        if mapid.ON:          # our identity (Fahad 17 Dec 2026)
            return mapid.wce(path, D, day, rows, cycle)
    except ImportError:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from scipy.ndimage import gaussian_filter
    import lowwarm as L
    fp, fb = L._fonts()
    I, A, pr, cape, u, v = D[:6]
    cm = ListedColormap(COLS[1:-1])
    cm.set_under(COLS[0]); cm.set_over(COLS[-1])
    nm = BoundaryNorm(LEVELS, cm.N)
    fig = plt.figure(figsize=(19, 10.7), dpi=100, facecolor=L.PAPER)
    r0 = next((r for r in rows if r["d"] == day.isoformat()), {})
    lonc = r0.get("core")
    fig.text(.035, .97, "Warm/Cold Event: the environment of the MJO core", fontproperties=fb, fontsize=27, color=L.INK,
             va="top")
    sub = f"{day:%d %b %Y}  (24 h mean)   ·   GFS {cycle[:8]} {cycle[8:]} UTC"
    if lonc is not None:
        sub += f"   ·   core at {_lonE(lonc)}   ·   mean index over the core {r0['mean']:+.1f}".replace("-", "−")
    fig.text(.035, .918, sub, fontproperties=fp, fontsize=16, color=L.MUTED, va="top")
    P = ccrs.PlateCarree()
    ax = fig.add_axes([.05, .37, .62, .48], projection=P)
    ax.set_extent([0, 180, -40, 40], P)
    ax.set_facecolor("#d9d9d6")
    ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#b9b9b6", edgecolor="none", zorder=0)
    j = np.abs(LA) <= 41
    sm = gaussian_filter(I, 1.0, mode=("nearest", "wrap"))
    lon_e = np.arange(0, 181)
    ax.contourf(lon_e, LA[j], sm[j][:, :181], LEVELS, cmap=cm, norm=nm, extend="both", transform=P, zorder=1)
    ax.coastlines("50m", lw=.5, color="#222", zorder=3)
    cp = gaussian_filter(np.sqrt(np.maximum(cape, 0)) * I, 1.0, mode=("nearest", "wrap"))
    try:
        ax.contour(lon_e, LA[j], cp[j][:, :181], [500, 1000, 1500], colors="#1f7a2e", linewidths=1.6, transform=P, zorder=4)
    except Exception:  # noqa: BLE001
        pass
    s = 5
    jj = np.where(j)[0][::s]
    ii = np.arange(0, 181, s)
    ax.quiver(ii, LA[jj], u[jj][:, ii], v[jj][:, ii], transform=P, zorder=5, color="#111", scale=380, width=.0018,
              headwidth=4, headlength=4.5)
    for la_ in (15, -15):
        ax.plot([0, 180], [la_, la_], color="#666", lw=.8, ls=(0, (5, 4)), transform=P, zorder=4)
    ax.plot([0, 180], [0, 0], color="#666", lw=.6, transform=P, zorder=4)
    if lonc is not None and lonc <= 180:
        ax.scatter([lonc], [0], s=420, c="white", edgecolors="#111", linewidths=2.6, transform=P, zorder=7)
    ax.set_xticks(range(0, 181, 30), crs=P)
    ax.set_yticks(range(-40, 41, 10), crs=P)
    ax.set_xticklabels([_lonE(x) if x not in (0, 180) else f"{x}°" for x in range(0, 181, 30)], fontproperties=fp, fontsize=13)
    ax.set_yticklabels([("EQ" if y == 0 else f"{abs(y)}°{'N' if y > 0 else 'S'}") for y in range(-40, 41, 10)],
                       fontproperties=fp, fontsize=13)
    ax.set_title("(a)  the event around the core", loc="left", pad=10, fontproperties=fb, fontsize=17, color=L.INK)
    cax = fig.add_axes([.683, .40, .011, .42])
    sm_ = plt.cm.ScalarMappable(norm=nm, cmap=cm)
    cb = fig.colorbar(sm_, cax=cax, extend="both", ticks=[-37.5, -27.5, -17.5, -7.5, 7.5, 17.5, 27.5, 37.5])
    cb.ax.set_yticklabels([_n(f"{x:g}") for x in (-37.5, -27.5, -17.5, -7.5, 7.5, 17.5, 27.5, 37.5)], fontproperties=fp,
                          fontsize=12)
    cb.set_label("Warm/Cold Event Index (2 m / 800 hPa)\nwarm event positive, cold event negative", fontproperties=fp,
                 fontsize=13)
    # (b) the index along the equator, the run's days, with the core
    bx = fig.add_axes([.785, .19, .19, .66])
    pr_ = np.array([r["prof"] for r in rows], float)          # every 2 degrees, 0 .. 358
    lon2 = np.arange(0, 360, 2.0)
    sh = int(np.argmin(np.abs(lon2 - 20)))
    pr_ = np.roll(pr_, -sh, axis=1)
    lx = lon2[sh:].tolist() + (lon2[:sh] + 360).tolist()
    tt = np.arange(len(rows))
    bx.contourf(lx, tt, pr_, LEVELS, cmap=cm, norm=nm, extend="both")
    cl = [((r["core"] - 20) % 360 + 20) if r.get("core") is not None else np.nan for r in rows]
    bx.plot(cl, tt, color="#111", lw=2.2)
    k = next((n for n, r in enumerate(rows) if r["d"] == day.isoformat()), None)
    if k is not None:
        bx.axhline(k, color="#c0392b", lw=1.6, ls=(0, (5, 3)))
    bx.invert_yaxis()
    bx.set_xlim(20, 380)
    bx.set_xticks([60, 180, 300])
    bx.set_xticklabels(["60°E", "180°", "60°W"], fontproperties=fp, fontsize=12)
    lab = list(range(0, len(rows), 2))
    bx.set_yticks(lab)
    bx.set_yticklabels([datetime.strptime(rows[n]["d"], "%Y-%m-%d").strftime("%d %b") for n in lab], fontproperties=fp,
                       fontsize=12)
    bx.set_title("(b)  index along the equator", loc="left", fontproperties=fb, fontsize=17, color=L.INK)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color="#1f7a2e", lw=2), Line2D([], [], color="#111", marker=r"$\rightarrow$", lw=0, ms=18),
         Line2D([], [], marker="o", lw=0, mfc="white", mec="#111", ms=13, mew=2)]
    fig.legend(h, ["CAPE coupled to the event: √CAPE × index, every 500", "800 hPa flow",
                   "Centre of the core"], loc="lower left", bbox_to_anchor=(.045, .25), ncol=3, frameon=False,
               prop=fp, fontsize=13)
    fig.text(.05, .21, "Index = A (1 + B/20) + sign(B) √|A B| × 0.1,   A = velocity potential at 800 hPa / 10⁶,   "
             "B = (T2m − 273.15) + 2490 q2m − 25,   24 h means.\nEvery 24 hours each envelope has one number: the day's "
             "mean index over it × √(its peak latent heating); the core stays in its envelope\nuntil another one's number"
             " is 2 times its own.   (b): the index, mean 15°S–15°N; black line: the core; dashed red line: this day.",
             fontproperties=fp, fontsize=12.5, color="#444", va="top", linespacing=1.6)
    fig.savefig(path, facecolor=L.PAPER)
    plt.close(fig)


def _n(s):
    return str(s).replace("-", "−")


def _lonE(x):
    x = x % 360
    return f"{int(round(x))}°E" if x <= 180 else f"{int(round(360 - x))}°W"
