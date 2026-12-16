"""Early warning of cold and heat waves over Saudi Arabia (Fahad, 3 Dec 2026 10:40 Makkah, «قسم الرصد الاستباقي
للموجات الباردة والحارة على السعودية», verbatim in docs/REPORT.md). The upstream reading that the report's section
«الرصد الاستباقي للموجات الباردة والحارة القادمة على السعودية» (report7.s_thermal) is built from.

scan(cycle) reads, once a day to the end of the range (ECMWF IFS since 16 Dec 2026, Fahad «خذها من الأوروبي لا
الأمريكي»; GFS only for frames IFS does not reach; 1 degree, every 24 h from the cycle's 12 UTC frame):
  box[name][k]     the mean 850 hPa temperature (C) over five Kingdom boxes (north, centre, east, west, south)
  thick[k]         the 1000-500 hPa thickness over the north box (dam)
  wind[k]          the mean 850 hPa wind over the north box (u, v m/s)
  pool[k]          the southernmost latitude of 850 hPa air at or under -5 C between 30 and 60 E (cold season),
                   or the northernmost latitude of 850 hPa air at or over 30 C between 30 and 60 E (hot season)
  core[k]          the coldest (hottest) 850 hPa air of the source sector: (T, lat, lon)
  sib[k]           the strongest sea-level high over 35-65 N, 50-120 E: (hPa, lat, lon)
  ridge[k]         the mean sea-level pressure over Iraq and the north of the Kingdom (hPa)
  z5[k]            the lowest (highest) 500 hPa height over the Levant and the Kingdom's north (m)
and the GEFS ensemble mean and spread of the north box (cold) or centre box (heat) 850 hPa temperature (gefs).

Thresholds are operational rules of thumb, stated as such in the report's appendix, never physical limits:
850 hPa 0 C over the north box = continental polar air reaching the Kingdom; a 48 h fall of 6 C or more = a cold
surge; 1000-500 thickness 540 dam = deep cold air; 850 hPa 30 C and 500 hPa 5 900 m = a heat dome. The surface
intensity comes from coldwave.py (GFS minima / maxima against the ERA5 2001-2020 normals of two or three towns per
region), never from these upstream fields.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np

GEFS = "https://noaa-gefs-pds.s3.amazonaws.com"
DAYS = 16
BOX = {"north": (28.0, 32.0, 37.0, 46.0), "centre": (23.0, 28.0, 43.0, 48.0), "east": (24.0, 28.0, 48.0, 50.5),
       "west": (20.0, 25.0, 38.5, 42.0), "south": (17.0, 20.5, 41.0, 45.0)}
BOX_NAME = {"north": "شمال المملكة", "centre": "وسط المملكة", "east": "شرق المملكة", "west": "غرب المملكة",
            "south": "جنوب المملكة"}
FIELDS = [("t850", r":TMP:850 mb:"), ("u850", r":UGRD:850 mb:"), ("v850", r":VGRD:850 mb:"),
          ("z500", r":HGT:500 mb:"), ("z1000", r":HGT:1000 mb:"), ("mslp", r":PRMSL:mean sea level:")]


def heat_season(d):
    return 5 <= d.month <= 9


def _sub(a, la, lo, b):
    s, n, w, e = b
    j = (la >= s) & (la <= n)
    i = (lo >= w) & (lo <= e)
    return a[np.ix_(j, i)]


EC_PAR = {"t850": ("t", "850"), "u850": ("u", "850"), "v850": ("v", "850"), "z500": ("gh", "500"),
          "z1000": ("gh", "1000"), "mslp": ("msl", "")}
SRC = {}       # the model of each frame of the last scan: fh -> "ec" | "gfs"


def _one(cycle, fh, ec=None):
    """the frame from ECMWF (Fahad 16 Dec 2026: cold waves from the European model, not the American), on the GFS
    1 degree grid (every 4th point of the IFS 0.25 grid); GFS when ECMWF cannot answer (beyond its 360 h, or a
    failed read). ec = (IFS cycle, hours from it to the GFS cycle)"""
    if ec:
        try:
            import ecmwf
            f = {k: ecmwf._at(ec[0], fh + ec[1], par, lev)[::4, ::4] for k, (par, lev) in EC_PAR.items()}
            SRC[fh] = "ec"
            return f
        except Exception as e:  # noqa: BLE001
            print("thermal: ECMWF frame not read, GFS used:", fh, repr(e)[:120], flush=True)
    import daily
    f = daily.gfs_fields(cycle, fh, fields=FIELDS)
    SRC[fh] = "gfs"
    return f


def ec_cycle(cycle):
    """(the newest complete IFS 00/12 run at or before the GFS cycle, hours between them) or None"""
    try:
        import ecmwf
        c0 = datetime.strptime(cycle, "%Y%m%d%H")
        ec = ecmwf.latest_full(c0)
        if ec:
            return ec, int((c0 - datetime.strptime(ec, "%Y%m%d%H")).total_seconds() // 3600)
    except Exception as e:  # noqa: BLE001
        print("thermal: no ECMWF run found:", repr(e)[:120], flush=True)
    return None


def _gefs(cycle, fh, kind):
    """one GEFS ensemble mean ('avg') or spread ('spr') 850 hPa temperature field, 0.5 degree, lat 90..-90"""
    import os
    import threading
    import daily
    import pygrib
    d, hh = cycle[:8], cycle[8:10]
    base = f"{GEFS}/gefs.{d}/{hh}/atmos/pgrb2ap5/ge{kind}.t{hh}z.pgrb2a.0p50.f{fh:03d}"
    idx = daily.get(base + ".idx").decode().splitlines()
    starts = [int(x.split(":")[1]) for x in idx]
    k = next(i for i, x in enumerate(idx) if re.search(r":TMP:850 mb:", x))
    end = starts[k + 1] - 1 if k + 1 < len(starts) else ""
    blob = daily.get(base, {"Range": f"bytes={starts[k]}-{end}"})
    tmp = f"/tmp/gefs_{os.getpid()}_{threading.get_ident()}.grb"
    open(tmp, "wb").write(blob)
    with pygrib.open(tmp) as g:
        m = g.message(1)
        a = np.ma.filled(np.ma.asarray(m.values, dtype=np.float32), np.nan)
        la = m.latlons()[0][:, 0]
    if la[0] < la[-1]:
        a = a[::-1]
    return a


def scan(cycle, log=print):
    """the upstream reading of the cycle (see the module text); None when GFS cannot be read"""
    import daily
    c0 = datetime.strptime(cycle, "%Y%m%d%H")
    lead0 = (12 - c0.hour) % 24            # the first 12 UTC frame (3 PM Makkah)
    fhs = [lead0 + 24 * k for k in range(DAYS) if lead0 + 24 * k <= 384]
    la, lo = daily.LAT1, daily.LON1
    ec = ec_cycle(cycle)
    SRC.clear()
    with ThreadPoolExecutor(4 if ec else 6) as ex:
        res = list(ex.map(lambda fh: _try(_one, cycle, fh, ec), fhs))
    hot = heat_season((c0 + timedelta(hours=fhs[0])).date())
    out = {"cycle": cycle, "season": "heat" if hot else "cold", "days": [], "box": {k: [] for k in BOX},
           "ec": ec[0] if ec else None, "src": [],
           "thick": [], "wind": [], "pool": [], "core": [], "sib": [], "ridge": [], "z5": []}
    for fh, f in zip(fhs, res):
        if f is None:
            continue
        t = f["t850"] - 273.15
        out["days"].append((c0 + timedelta(hours=fh) + timedelta(hours=3)).date().isoformat())
        out["src"].append(SRC.get(fh, "gfs"))
        for k, b in BOX.items():
            out["box"][k].append(round(float(np.nanmean(_sub(t, la, lo, b))), 1))
        th = (f["z500"] - f["z1000"]) / 10.0
        out["thick"].append(round(float(np.nanmean(_sub(th, la, lo, BOX["north"]))), 1))
        out["wind"].append([round(float(np.nanmean(_sub(f[c], la, lo, BOX["north"]))), 1) for c in ("u850", "v850")])
        sec = (25.0, 65.0, 20.0, 100.0) if not hot else (10.0, 40.0, 0.0, 70.0)
        js = (la >= sec[0]) & (la <= sec[1])
        is_ = (lo >= sec[2]) & (lo <= sec[3])
        ts = t[np.ix_(js, is_)]
        q = np.nanargmax(ts) if hot else np.nanargmin(ts)
        jj, ii = np.unravel_index(q, ts.shape)
        out["core"].append([round(float(ts[jj, ii]), 1), float(la[js][jj]), float(lo[is_][ii])])
        band = (lo >= 30) & (lo <= 60)
        col = t[:, band]
        if hot:
            rows = [float(la[j]) for j in range(len(la)) if 10 <= la[j] <= 50 and np.nanmax(col[j]) >= 30]
            out["pool"].append(max(rows) if rows else None)
        else:
            rows = [float(la[j]) for j in range(len(la)) if 20 <= la[j] <= 70 and np.nanmin(col[j]) <= -5]
            out["pool"].append(min(rows) if rows else None)
        p = f["mslp"] / 100.0
        sp = _sub(p, la, lo, (35.0, 65.0, 50.0, 120.0))
        q = np.nanargmax(sp)
        jj, ii = np.unravel_index(q, sp.shape)
        ja = la[(la >= 35) & (la <= 65)]
        ia = lo[(lo >= 50) & (lo <= 120)]
        out["sib"].append([round(float(sp[jj, ii]), 1), float(ja[jj]), float(ia[ii])])
        out["ridge"].append(round(float(np.nanmean(_sub(p, la, lo, (29.0, 35.0, 40.0, 48.0)))), 1))
        z = _sub(f["z500"], la, lo, (28.0, 37.0, 33.0, 46.0))
        out["z5"].append(round(float(np.nanmax(z) if hot else np.nanmin(z))))
    if not out["days"]:
        return None
    # the GEFS ensemble on the same frames: mean and spread of the box that matters in the season
    bk = "centre" if hot else "north"
    g = {"cycle": cycle, "box": bk, "mean": [], "spread": []}
    la5 = np.linspace(90, -90, 361)
    lo5 = np.arange(0, 360, 0.5)
    with ThreadPoolExecutor(6) as ex:
        ms = list(ex.map(lambda fh: _try(_gefs, cycle, fh, "avg"), fhs))
        ss = list(ex.map(lambda fh: _try(_gefs, cycle, fh, "spr"), fhs))
    for m, s in zip(ms, ss):
        g["mean"].append(None if m is None else round(float(np.nanmean(_sub(m, la5, lo5, BOX[bk]))) - 273.15, 1))
        g["spread"].append(None if s is None else round(float(np.nanmean(_sub(s, la5, lo5, BOX[bk]))), 1))
    out["gefs"] = g if any(x is not None for x in g["mean"]) else None
    log(f"thermal: {len(out['days'])} days read ({out['src'].count('ec')} ECMWF {out['ec']}, "
        f"{out['src'].count('gfs')} GFS), GEFS {'yes' if out['gefs'] else 'no'}")
    return out


def _try(f, *a):
    try:
        return f(*a)
    except Exception as e:  # noqa: BLE001
        print("thermal: frame failed:", a[1:], repr(e)[:120], flush=True)
        return None


# ------------------------------------------------------------------ reading (no network: the report builds from it)
COLD_SRC = (lambda la, lo: "شرق أوروبا وروسيا الأوروبية" if lo < 40 and la >= 45 else
            "البلقان والأناضول والبحر الأسود" if lo < 40 else
            "روسيا جنوب الأورال" if lo < 60 and la >= 50 else
            "بحر قزوين والقوقاز" if lo < 60 else
            "سيبيريا الغربية وكازاخستان" if la >= 48 else "آسيا الوسطى وإيران")
HEAT_SRC = (lambda la, lo: "الصحراء الكبرى وشمال إفريقيا" if lo < 33 else
            "العراق وإيران" if la >= 30 and lo >= 40 else
            "جنوب آسيا" if lo >= 60 else "شبه الجزيرة العربية نفسها")


def _dir(u, v):
    """the 850 hPa flow over the north box as a «from» direction"""
    if (u * u + v * v) ** 0.5 < 2:
        return "رياح ضعيفة متغيرة"   # noqa: the caller never prefixes «رياح» to this one
    deg = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
    names = ("شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية")
    return names[int((deg + 22.5) // 45) % 8]


def dynamic(tw):
    """the upstream signal of the season: [(day index, what)] where the reading crosses its rule of thumb"""
    n = tw["box"]["north"] if tw["season"] == "cold" else tw["box"]["centre"]
    out = []
    for k in range(len(n)):
        if tw["season"] == "cold":
            # a fall of 6 degrees at 850 hPa within 3 days over the north, the centre or the east (4 Dec 2026: the 9-10 Dec
            # push fell 7.1 over the north in 3 days and 8.7 over the centre, yet the 2-day north-only rule missed it)
            drop = max((tw["box"][b][j] - tw["box"][b][k] for b in ("north", "centre", "east") if b in tw["box"]
                        for j in range(max(0, k - 3), k)), default=0)
            if n[k] <= 0 or drop >= 6 or tw["thick"][k] <= 540:
                out.append(k)
        else:
            if n[k] >= 30 or tw["z5"][k] >= 5900:
                out.append(k)
    return out


def ens_support(tw, a, b):
    """does the GEFS mean show the same change in the same window (+-1 day) with a small enough spread"""
    g = tw.get("gefs")
    if not g:
        return None
    m, s = g["mean"], g["spread"]
    idx = [k for k in range(max(0, a - 1), min(len(m), b + 2)) if m[k] is not None]
    if not idx or m[0] is None:
        return None
    if tw["season"] == "cold":
        k = min(idx, key=lambda k: m[k])
        ok = (m[0] - m[k] >= 4 or m[k] <= 0) and (s[k] or 9) <= 3
    else:
        k = max(idx, key=lambda k: m[k])
        ok = (m[k] - m[0] >= 3 or m[k] >= 30) and (s[k] or 9) <= 3
    return {"ok": ok, "k": k, "mean": m[k], "spread": s[k]}


def nature(tw, k, troughs=None):
    """what drives the wave on day k (cold: closed low > Siberian high extension > trough > polar outbreak;
    heat: heat dome > subtropical ridge > thermal low > desert air mass)"""
    if tw["season"] == "cold":
        u, v = tw["wind"][k]
        d = _dir(u, v)
        if tw["z5"][k] <= 5500:
            return "أخدود علوي عميق مصحوب بكتلة باردة"
        if tw["sib"][k][0] >= 1035 and tw["ridge"][k] >= 1022 and "شرق" in d:
            return "امتداد المرتفع السيبيري نحو العراق وشمال المملكة"
        if troughs:
            return "تسرب بارد خلف أخدود علوي"
        if tw["core"][k][1] >= 55 and (tw["pool"][k] or 90) <= 36:
            return "اندفاع قطبي"
        return "تقدم كتلة باردة مع رياح " + d
    if tw["z5"][k] >= 5900:
        return "قبة حرارية تحت مرتفع علوي"
    if tw["ridge"][k] <= 1000:
        return "امتداد المنخفض الحراري"
    return "تعاظم المرتفع شبه المداري وكتلة صحراوية حارة"


UPWIND_COLD = {"شمالية غربية": "شرق أوروبا والأناضول عبر بلاد الشام", "غربية": "شرق المتوسط وبلاد الشام",
               "شمالية": "روسيا والقوقاز عبر العراق", "شمالية شرقية": "آسيا الوسطى وإيران مع امتداد المرتفع السيبيري",
               "شرقية": "إيران والخليج العربي مع امتداد المرتفع السيبيري"}
UPWIND_HEAT = {"جنوبية غربية": "الصحراء الكبرى وشمال إفريقيا عبر البحر الأحمر", "غربية": "الصحراء الكبرى وشمال إفريقيا",
               "جنوبية": "الربع الخالي", "جنوبية شرقية": "الربع الخالي", "شرقية": "العراق وإيران والخليج العربي",
               "شمالية شرقية": "العراق وإيران", "شمالية": "العراق وبادية الشام"}


def source(tw, k, k0=None):
    """where the air of day k comes from: the upwind region of the mean 850 hPa flow over the north (heat: centre)
    box on the day and the day before (the coldest / hottest pool of the sector is the reservoir, not the path);
    returns (name, flow text, reservoir (T, lat, lon))"""
    ks = range(max(0, k - 1 if k0 is None else min(k0, k)), k + 1)
    u = sum(tw["wind"][j][0] for j in ks) / len(ks)
    v = sum(tw["wind"][j][1] for j in ks) / len(ks)
    d = _dir(u, v)
    cold = tw["season"] == "cold"
    name = (UPWIND_COLD if cold else UPWIND_HEAT).get(d) or ("كتلة محلية تبردت فوق المملكة" if cold else
                                                         "كتلة محلية تسخن تحت مرتفع علوي")
    flow = d if d.startswith("رياح") else f"رياح {d}"
    return name, f"{flow} عند ٨٥٠ هكتوباسكال فوق شمال المملكة", tuple(tw["core"][max(0, k - 2)])
