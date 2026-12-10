"""«الحكم المداري»: one verdict on the tropical (MJO) support for the Kingdom: is it active now, when it ends, when it
returns (Fahad, 9 Dec 2026, «أحتاج منك قرارا دقيقا ومفيدا وعمليا لقراءة التذبذب»; then «الحزمة كاملة»).

Our own MJO index, built the Wheeler-Hendon way from the NOAA CFSv2 operational time series (member 01, 00 UTC, AWS
open data), so it never waits for JMA/BoM and carries its own 35-day forecast:
  - three equatorial fields (10S-10N, 2.5 deg): outgoing longwave radiation (ulwtoa, mean of the first day's four
    6-hour records), zonal wind at 850 and 200 hPa (6-hour record);
  - anomaly = minus a 3-harmonic seasonal cycle, minus the mean of the previous 120 days (removes ENSO and slower
    signals, so a strong El Nino does not pull the centre);
  - each field divided by its spread, joined, projected on two EOFs fitted on 2018-11..2026-12, aligned to BoM RMM
    (correlation 0.91 and 0.92 with BoM RMM1/RMM2) -> r1, r2, phase 1-8, amplitude, as the usual phase chart.
Backtest (CHIRPS Kingdom wet weeks, top third of the month, Nov-Apr 2019-2026, base 33 %): our index phases 7/8/1
with amplitude >= 1 the day before -> 42 % wet weeks; phases 3-6 -> 32 %; phase 2 -> 16 % (so phase 2 is NOT counted
as support); weak (< 1) -> 33 %. BoM RMM on the same weeks: 47 / 30 %. The FIR beat, the OLR-anomaly centre and the
850 hPa westerly centre alone showed no skill for Kingdom wet weeks (31-38 % both sides), so they stay displays.
Forecast: the same projection of each CFS run's daily forecast (anomaly against the 120 days before the run).

run(state, today, fig_dir, log) -> dict for mjo.json["tv"]; also writes fig/tv_hov.png (time-longitude chart) and
state/tv_fields.npz (equatorial u850 anomaly and the MJO cloud-envelope centre per day, for the convection map).
"""
import math
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
B = "https://noaa-cfs-pds.s3.amazonaws.com"
LON = np.arange(144) * 2.5
NEED = 170            # days of history: 120 for the slow mean, 45 shown, a margin
SHOW = 45
FC_SHOW = 15
FC_DAYS = 35
VARS = (("olr", "ulwtoa", "ULWRF"), ("u8", "wnd850", "UGRD"), ("u2", "wnd200", "UGRD"))
SUP = (7, 8, 1)
# the usual longitude of the envelope at the START of each phase 1..8 and back to 1 (Wheeler-Hendon composites)
PH_LON = [-10.0, 50.0, 85.0, 105.0, 125.0, 145.0, 165.0, 195.0, 350.0]
# forecast lead (days) -> how far the verdict trusts it (CFS index forecast vs its own analyses, 2018-2026 test)
# test 2018-2026 (325 runs): bivariate correlation with our own analyses 0.80 at day 7, 0.52 at day 14, 0.31 at day 21;
# a forecast return of support came true within 4 days in 80 % of cases at 1-7 days, 52 % at 8-14, 49 % at 15-21.
# Wet weeks (base 33 %) after a supportive forecast week: 46 % week 1, 42 % week 2 (vs 25 / 24 % unsupportive);
# week 3 no longer separates (42 vs 39 %), so nothing beyond day 21 is said
CONF = ((7, "عالية"), (14, "متوسطة"), (21, "منخفضة"))


def _get(url, rng=None, tries=4):
    for k in range(tries):
        try:
            h = {"User-Agent": "saudi-wrf-climate"}
            if rng:
                h["Range"] = "bytes=%d-%s" % (rng[0], "" if rng[1] is None else rng[1] - 1)
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except Exception:  # noqa: BLE001
            pass
    return None


def _url(d, var):
    return f"{B}/cfs.{d:%Y%m%d}/00/time_grib_01/{var}.01.{d:%Y%m%d}00.daily.grb2"


def _eq(blob):
    """one GRIB message -> its 10S-10N cos-weighted mean on 144 longitudes (2.5 deg bins)"""
    import pygrib
    g = pygrib.fromstring(blob)
    v = np.asarray(g.values, dtype=np.float64)
    nj, ni = v.shape
    la = np.linspace(g["latitudeOfFirstGridPointInDegrees"], g["latitudeOfLastGridPointInDegrees"], nj)
    sel = np.abs(la) <= 15.5
    v, la = v[sel], la[sel]
    k = np.floor(((np.arange(ni) * 360.0 / ni + 1.25) % 360) / 2.5).astype(int)
    vv = np.array([v[:, k == j].mean(1) for j in range(144)]).T
    w = np.cos(np.radians(la)) * (np.abs(la) <= 10)
    return (vv * w[:, None]).sum(0) / w.sum()


def _records(d, var, name, hours):
    ix = _get(_url(d, var) + ".idx")
    if ix is None:
        return {}
    L = [x.split(":") for x in ix.decode().strip().split("\n")]
    off = [int(x[1]) for x in L] + [None]
    want = {}
    for i, x in enumerate(L):
        if x[3] == name and x[5].endswith("hour fcst"):
            hh = int(x[5].split()[0])
            if hh in hours:
                want[hh] = (off[i], off[i + 1])
    out = {}
    for hh, rng in want.items():
        for _ in range(3):
            g = _get(_url(d, var), rng)
            if g and g[-4:] == b"7777":
                try:
                    out[hh] = _eq(g)
                except Exception:  # noqa: BLE001
                    pass
                break
    return out


def _obs_day(d):
    """the first day of the run started on d: OLR (mean of 4 records), u850, u200 (6-hour record)"""
    o = _records(d, "ulwtoa", "ULWRF", {6, 12, 18, 24})
    u8 = _records(d, "wnd850", "UGRD", {6})
    u2 = _records(d, "wnd200", "UGRD", {6})
    if len(o) < 3 or 6 not in u8 or 6 not in u2:
        return None
    return {"olr": np.mean(list(o.values()), 0), "u8": u8[6], "u2": u2[6]}


def history(state, today, log=print):
    d_ = os.path.join(state, "hist")
    os.makedirs(d_, exist_ok=True)
    want = [today - timedelta(days=k) for k in range(NEED, -1, -1)]

    def one(d):
        p = os.path.join(d_, f"cfs_{d:%Y%m%d}.npz")
        if os.path.exists(p):
            try:
                z = np.load(p)
                return d, {k: z[k] for k in ("olr", "u8", "u2")}
            except Exception:  # noqa: BLE001
                os.remove(p)
        r = _obs_day(d)
        if r is not None:
            np.savez_compressed(p, **{k: v.astype(np.float32) for k, v in r.items()})
        return d, r

    with ThreadPoolExecutor(12) as ex:
        res = dict(ex.map(one, want))
    for f in os.listdir(d_):
        if f.startswith("cfs_") and f[4:12] < (today - timedelta(days=NEED + 5)).strftime("%Y%m%d"):
            os.remove(os.path.join(d_, f))
    got = {d: r for d, r in res.items() if r is not None}
    log("tropical verdict: CFS analyses", len(got), "of", len(want), "days, last", max(got) if got else None)
    return got


def forecast(state, init, log=print):
    p = os.path.join(state, "hist", f"cfsfc_{init:%Y%m%d}.npz")
    if os.path.exists(p):
        z = np.load(p)
        return {k: z[k] for k in ("olr", "u8", "u2")}
    o = _records(init, "ulwtoa", "ULWRF", set(range(6, 24 * FC_DAYS + 1, 6)))
    u8 = _records(init, "wnd850", "UGRD", set(range(24, 24 * FC_DAYS + 1, 24)))
    u2 = _records(init, "wnd200", "UGRD", set(range(24, 24 * FC_DAYS + 1, 24)))
    out = {k: np.full((FC_DAYS, 144), np.nan) for k in ("olr", "u8", "u2")}
    for k in range(FC_DAYS):
        hs = [h for h in (24 * k + 6, 24 * k + 12, 24 * k + 18, 24 * k + 24) if h in o]
        if len(hs) >= 3:
            out["olr"][k] = np.mean([o[h] for h in hs], 0)
        if 24 * k + 24 in u8:
            out["u8"][k] = u8[24 * k + 24]
        if 24 * k + 24 in u2:
            out["u2"][k] = u2[24 * k + 24]
    n = int(np.isfinite(out["olr"][:, 0] + out["u8"][:, 0] + out["u2"][:, 0]).sum())
    log("tropical verdict: CFS forecast", init, n, "days")
    if n < 20:
        return None
    keep = {f"cfsfc_{init - timedelta(days=k):%Y%m%d}.npz" for k in range(3)}
    for f in os.listdir(os.path.join(state, "hist")):
        if f.startswith("cfsfc_") and f not in keep:
            os.remove(os.path.join(state, "hist", f))
    np.savez_compressed(p, **{k: v.astype(np.float32) for k, v in out.items()})
    return out


def _G(d):
    w = 2 * np.pi * d.timetuple().tm_yday / 365.25
    return np.array([1.0] + [f(k * w) for k in (1, 2, 3) for f in (np.cos, np.sin)])


def phase_of(r1, r2):
    return int(((math.degrees(math.atan2(r2, r1)) - 180) % 360) // 45) + 1


def cls_of(p):
    """sup: phases 7, 8, 1 with amplitude >= 1 (the only tested support); p2: phase 2 (no support in the test);
    supr: phases 3-6; weak: amplitude < 1 (no lean)"""
    if p["amp"] < 1:
        return "weak"
    return "sup" if p["phase"] in SUP else "p2" if p["phase"] == 2 else "supr"


def compute(hist, fc, init, E):
    """the index for the analysed days and the forecast days; the anomaly fields for the chart"""
    days = sorted(hist)
    full = [days[0] + timedelta(days=k) for k in range((days[-1] - days[0]).days + 1)]
    A = {}
    for k, ck in (("olr", "clim_o"), ("u8", "clim_u8"), ("u2", "clim_u2")):
        X = np.full((len(full), 144), np.nan)
        for i, d in enumerate(full):
            if d in hist:
                X[i] = hist[d][k] - _G(d) @ E[ck]
        ok = np.isfinite(X[:, 0])
        t = np.arange(len(full))
        for j in range(144):
            X[~ok, j] = np.interp(t[~ok], t[ok], X[ok, j])
        A[k] = X
    sd, Ev, s = E["sd"], E["E"], E["s"]
    out_o, out_f, ano = [], [], {"olr": [], "u8": []}

    def pc(o, u8, u2):
        x = np.concatenate([o / sd[0], u8 / sd[1], u2 / sd[2]])
        r = (x @ Ev) / s
        return float(r[0]), float(r[1])

    def envelope(r1, r2):
        """the approximate longitude of the MJO cloud envelope from the phase angle, interpolated between the usual
        phase centres (phase 1 Africa about 20E ... phase 7 about 165E, phase 8 the western hemisphere)"""
        a = ((math.degrees(math.atan2(r2, r1)) - 180) % 360) / 45.0        # 0..8, phase 1 starts at 0
        k = int(a) % 8
        f = a - int(a)
        c0, c1 = PH_LON[k], PH_LON[k + 1]
        return float((c0 + (c1 - c0) * f) % 360)

    base = {}
    for i in range(120, len(full)):
        m = {k: A[k][i - 120:i].mean(0) for k in A}
        base[full[i]] = m
        if full[i] < full[-1] - timedelta(days=SHOW + 10):
            continue
        a = {k: A[k][i] - m[k] for k in A}
        r1, r2 = pc(a["olr"], a["u8"], a["u2"])
        out_o.append({"d": full[i].isoformat(), "r1": round(r1, 2), "r2": round(r2, 2), "phase": phase_of(r1, r2),
                      "amp": round(math.hypot(r1, r2), 2), "env": envelope(r1, r2)})
        ano["olr"].append(a["olr"]); ano["u8"].append(a["u8"])
    if fc is not None and init in base:
        m = base[init]
        for k in range(1, FC_DAYS):
            d = init + timedelta(days=k)
            if d <= full[-1]:
                continue
            row = {v: fc[v][k] - _G(d) @ E[ck] - m[v] for v, ck in (("olr", "clim_o"), ("u8", "clim_u8"), ("u2", "clim_u2"))}
            if not all(np.isfinite(row[v]).all() for v in row):
                continue
            r1, r2 = pc(row["olr"], row["u8"], row["u2"])
            out_f.append({"d": d.isoformat(), "lead": k, "r1": round(r1, 2), "r2": round(r2, 2), "phase": phase_of(r1, r2),
                          "amp": round(math.hypot(r1, r2), 2), "env": envelope(r1, r2)})
            if len([x for x in out_f]) <= FC_SHOW:
                ano["olr"].append(row["olr"]); ano["u8"].append(row["u8"])
    return out_o, out_f, ano


# the convective core itself, read from the clouds (Fahad 9 Dec 2026 «أضفه سطر تنبيه», after Dr. Khalid's SCORPION
# core posts: 6 Dec 2026 core at 84E moving west 1 m/s; ours that day 87.5E moving west 3 m/s):
# OLR anomaly (minus the seasonal cycle and the previous 120 days), 5-day mean, 10S-10N, zonal wavenumbers 0-4, its
# minimum between 30E and 140W followed day to day (it stays within 20 deg unless it fades and a clearly stronger
# one appears); speed = 7-day slope of its longitude in m/s.
# Test (500 CFS runs Oct-Apr 2018-2026): when the core stalled or moved west, a forecast return of support came true
# more than 4 days late in 44 % of cases vs 31 % when it moved east (hit within 4 days 48 vs 58 %); the CFS forecast
# does not keep the observed stall (first-week speed correlation 0.08). Shifting the date by it gained only 53 -> 56 %
# and held in 5 of 8 seasons, so it is a WARNING line only; the return date is never moved by it.
CORE_TEST = {"late_back": 44, "late_east": 31, "hit_back": 48, "hit_east": 58, "runs": 500, "seasons": "2018-2026"}


def core_track(hist, E):
    days = sorted(hist)
    full = [days[0] + timedelta(days=k) for k in range((days[-1] - days[0]).days + 1)]
    X = np.full((len(full), 144), np.nan)
    for i, d in enumerate(full):
        if d in hist:
            X[i] = hist[d]["olr"] - _G(d) @ E["clim_o"]
    ok = np.isfinite(X[:, 0])
    if ok.sum() < 130:
        return None
    t = np.arange(len(full))
    for j in range(144):
        X[~ok, j] = np.interp(t[~ok], t[ok], X[ok, j])
    cs = np.cumsum(np.vstack([np.zeros(144), X]), 0)
    band = (LON >= 30) & (LON <= 220)
    lon, dep, prev = [], [], None
    for i in range(124, len(full)):
        a = np.mean([X[k] - (cs[k] - cs[k - 120]) / 120 for k in range(i - 4, i + 1)], 0)
        F = np.fft.rfft(a)
        F[5:] = 0
        r = np.fft.irfft(F, n=144)
        jg = int(np.argmin(np.where(band, r, 1e9)))
        j = jg
        if prev is not None:
            dl = (LON - prev + 180) % 360 - 180
            jn = int(np.argmin(np.where(band & (np.abs(dl) <= 20), r, 1e9)))
            j = jn if (r[jn] < -4 or r[jg] > r[jn] - 6) else jg
        prev = LON[j]
        lon.append(float(LON[j])); dep.append(float(r[j]))
    if len(lon) < 7:
        return None
    # a jump of more than 30 deg in a day = a new core formed elsewhere: speed only from the days after it
    seg = lon[-7:]
    for k in range(len(lon) - 1, len(lon) - 7, -1):
        if abs((lon[k] - lon[k - 1] + 180) % 360 - 180) > 30:
            seg = lon[k:]
            break
    if len(seg) < 4:
        spd, dr = None, "new"
    else:
        y = np.unwrap(np.radians(seg))
        spd = round(float(np.degrees(np.polyfit(np.arange(len(seg)), y, 1)[0]) * 111320 / 86400), 1)
        dr = "east" if spd >= 2 else "west" if spd <= -2 else "stall"
    return {"d": full[-1].isoformat(), "lon": round(lon[-1], 1), "spd": spd, "depth": round(dep[-1], 1),
            "dir": dr, "days": len(seg),
            "track": [round(x, 1) for x in lon[-SHOW:]], "test": CORE_TEST}


def _conf(lead):
    for n, w in CONF:
        if lead <= n:
            return w
    return None


def now_state(st, today, ours=None):
    """the state NOW: the official index (JMA RMM, st["rmm_now"]) when it is at most 3 days old, else ours. Out of
    sample the official index read the present better (sup/supr 41/25 and 51/35 vs ours 36/22 and 45/42); ours keeps
    the forecast (Fahad 9 Dec 2026 «طبّقهما»)"""
    r = st.get("rmm_now") or {}
    try:
        age = (today - date.fromisoformat(r["d"])).days
    except Exception:  # noqa: BLE001
        age = None
    if age is not None and 0 <= age <= 3 and r.get("amp") is not None:
        return {"src": "jma", "d": r["d"], "phase": r["phase"], "amp": r["amp"], "cls": cls_of(r)}
    o = ours or ((st.get("tv") or {}).get("verdict") or {})
    if o.get("now"):
        return {"src": "ours", "d": o.get("d"), "phase": o.get("phase"), "amp": o.get("amp"), "cls": o["now"]}
    return None


def verdict(obs, fc, prev):
    """now / until / next / return, each with its date and confidence; a return is 'confirmed' only when the
    previous run saw it too (within 4 days)"""
    now = obs[-1]
    c0 = cls_of(now)
    seq = [(x["d"], cls_of(x), x["lead"]) for x in fc]

    def first(pred, start=0):
        for i in range(start, len(seq) - 2):
            if all(pred(seq[i + j][1]) for j in range(3)):
                return i
        return None

    v = {"now": c0, "d": now["d"], "phase": now["phase"], "amp": now["amp"]}
    if c0 == "sup":
        i = first(lambda c: c != "sup")
        if i is not None:
            v.update(until=seq[i][0], until_lead=seq[i][2], until_conf=_conf(seq[i][2]), next=seq[i][1])
        else:
            v.update(until=None, until_conf=_conf(seq[-1][2]) if seq else None)
    else:
        i = first(lambda c: c == "sup")
        if i is not None and _conf(seq[i][2]):
            # a return 8 days or more ahead came true only 40 % of the time out of sample (EOF 2018-22, inits 2022-26;
            # Fahad 9 Dec 2026 chose «طبّقهما»): low confidence beyond the first week
            v.update(ret=seq[i][0], ret_lead=seq[i][2], ret_conf="عالية" if seq[i][2] <= 7 else "منخفضة")
            j = first(lambda c: c != "sup", i + 3)
            if j is not None:
                v.update(ret_end=seq[j][0])
        else:
            v.update(ret=None, ret_horizon=seq[-1][0] if seq else None)
        # the next change of the unsupportive state (e.g. phase 2 -> 3), for the text
        k = first(lambda c, c0=c0: c != c0)
        if k is not None:
            v.update(change=seq[k][0], change_to=seq[k][1], change_conf=_conf(seq[k][2]))
    pr = (prev or {}).get("verdict") or {}
    if v.get("ret") and pr.get("ret"):
        v["ret_agree"] = abs((date.fromisoformat(v["ret"]) - date.fromisoformat(pr["ret"])).days) <= 4
    elif v.get("ret"):
        v["ret_agree"] = False
    if c0 == "sup" and v.get("until") and pr.get("until"):
        v["until_agree"] = abs((date.fromisoformat(v["until"]) - date.fromisoformat(pr["until"])).days) <= 4
    return v


def draw(obs, fc, ano, path):
    """time-longitude chart: equatorial OLR anomaly (blue = more convection), u850 anomaly contours (solid westerly,
    dashed easterly), the MJO envelope track (amber), 45 analysed days then up to 15 forecast days"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    from matplotlib.colors import LinearSegmentedColormap, BoundaryNorm
    from figures import _ar
    fp = fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-SemiBold.ttf"))
    fb = fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-Bold.ttf"))
    O = np.array(ano["olr"]); U = np.array(ano["u8"])
    # 5-day running mean along time (as the usual pentad charts) and 3 bins along longitude: the daily noise hides the
    # slow eastward march otherwise
    def smooth(X):
        Y = np.array([X[max(0, i - 2): i + 3].mean(0) for i in range(len(X))])
        return (np.roll(Y, 1, 1) + Y + np.roll(Y, -1, 1)) / 3
    O, U = smooth(O), smooth(U)
    rows = [x["d"] for x in obs] + [x["d"] for x in fc][: len(O) - len(obs)]
    n_o = len(obs)
    # longitudes from 20E round to 20E, so Africa -> Indian Ocean -> Pacific -> Americas reads left to right
    sh = 8
    L = np.concatenate([LON[sh:], LON[:sh] + 360])
    O = np.roll(O, -sh, 1); U = np.roll(U, -sh, 1)
    y = np.arange(len(rows))
    fig = plt.figure(figsize=(9, 11.5), dpi=130, facecolor="#171717")
    ax = fig.add_axes([0.1, 0.12, 0.86, 0.72], facecolor="#171717")
    lev = [-60, -40, -25, -15, -8, 8, 15, 25, 40, 60]
    cmap = LinearSegmentedColormap.from_list("o", ["#1d4fd6", "#3f7fe8", "#78aef2", "#b5d3f7", "#2a2a2a", "#2a2a2a",
                                                   "#d9b98c", "#c58f4c", "#a8662a", "#7d4518"])
    ax.contourf(L, y, np.clip(O, -59, 59), levels=lev, cmap=cmap, norm=BoundaryNorm(lev, cmap.N), extend="both")
    for lv, ls in ((2.5, "-"), (5, "-"), (-2.5, "--"), (-5, "--")):
        ax.contour(L, y, U, levels=[lv], colors=["#e8e8e8"], linewidths=1.3 if abs(lv) > 3 else .7, linestyles=ls, alpha=.85)
    # the envelope track: only where the index is 1 or more (a weak index has no centre worth drawing)
    ex, ey = [], []
    for i, x in enumerate(obs + fc[: len(rows) - n_o]):
        lon = (x["env"] - LON[sh]) % 360 + LON[sh]
        if x["amp"] >= 1:
            ex.append(lon); ey.append(i)
        else:
            if len(ex) > 1:
                ax.plot(ex, ey, color="#ffc24a", lw=2.2, alpha=.95)
            ex, ey = [], []
    if len(ex) > 1:
        ax.plot(ex, ey, color="#ffc24a", lw=2.2, alpha=.95)
    if len(rows) > n_o:
        ax.axhspan(n_o - .5, len(rows) - .5, color="#ffffff", alpha=.05, lw=0)
        ax.axhline(n_o - .5, color="#fff", lw=1.4)
        ax.text(L[-1] - 2, n_o - .2, "CFS forecast below", fontproperties=fp, fontsize=10.5, color="#eee", ha="right", va="bottom")
    for x_, t_ in ((120, "120E: return watch"), (180, "180: support starts")):
        ax.axvline(x_, color="#ffc24a" if x_ == 180 else "#9ab", lw=1, ls=":")
        ax.text(x_ + 2, -.9, t_, fontproperties=fp, fontsize=9, color="#ccc", va="bottom", rotation=0,
                bbox=dict(boxstyle="round,pad=0.15", fc="#171717", ec="none"))
    # where the envelope supports Kingdom rain (phases 7, 8 and 1: west Pacific through the Americas to Africa)
    ax.axvspan(165, 380, ymin=1.0, ymax=1.012, color="#3f7fe8", clip_on=False)
    ax.set_xlim(L[0], L[-1]); ax.set_ylim(len(rows) - .5, -.5)
    xt = [30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360]
    ax.set_xticks(xt)
    ax.set_xticklabels([f"{v}E" if v < 180 else "180" if v == 180 else f"{360 - v}W" if v < 360 else "0" for v in xt],
                       fontproperties=fp, fontsize=9.5, color="#ccc")
    yt = list(range(0, len(rows), 5))
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{date.fromisoformat(rows[i]):%b} {date.fromisoformat(rows[i]).day}" for i in yt], fontproperties=fp, fontsize=9.5, color="#ccc")
    ax.tick_params(colors="#555", length=3)
    for s in ax.spines.values():
        s.set_color("#444")
    for a, b, t in ((20, 60, "أفريقيا"), (60, 100, "المحيط الهندي"), (100, 150, "القارة البحرية"), (150, 210, "غرب الهادئ"),
                    (210, 290, "شرق الهادئ"), (290, 380, "الأمريكتان والأطلسي")):
        ax.text((a + b) / 2, len(rows) + 1.4, _ar(t), fontproperties=fb, fontsize=10, color="#ddd", ha="center", va="top")
    fig.text(.5, .955, "MJO along the equator: clouds, 850 hPa winds and the envelope", fontproperties=fb, fontsize=15, color="#fff", ha="center")
    fig.text(.5, .927, "Shading: cloud-top longwave anomaly, blue = more deep convection. Lines: 850 hPa wind anomaly,",
             fontproperties=fp, fontsize=9.6, color="#bbb", ha="center")
    fig.text(.5, .909, "solid westerly, dashed easterly. Amber: MJO envelope from our index (amplitude 1 or more).",
             fontproperties=fp, fontsize=9.6, color="#bbb", ha="center")
    fig.text(.5, .891, "Blue strip on top: where the envelope supports Saudi rain (phases 7, 8, 1).",
             fontproperties=fp, fontsize=9.6, color="#bbb", ha="center")
    cax = fig.add_axes([.3, .045, .4, .014])
    import matplotlib.cm as cm_
    cb = fig.colorbar(cm_.ScalarMappable(norm=BoundaryNorm(lev, cmap.N), cmap=cmap), cax=cax, orientation="horizontal", extend="both")
    cb.set_ticks(lev); cb.set_ticklabels([str(v) for v in lev])
    cb.outline.set_edgecolor("#555")
    for t in cb.ax.get_xticklabels():
        t.set_fontproperties(fp); t.set_color("#ccc"); t.set_fontsize(9)
    fig.text(.5, .015, "W/m², minus the seasonal cycle and the mean of the previous 120 days; NOAA CFSv2 analyses and forecast",
             fontproperties=fp, fontsize=9, color="#999", ha="center")
    fig.savefig(path, facecolor="#171717")
    plt.close(fig)


def run(state, today, fig_dir, prev=None, log=print):
    E = dict(np.load(os.path.join(HERE, "tv_eof.npz")))
    hist = history(state, today, log)
    if len(hist) < 130:
        log("tropical verdict: too few CFS days", len(hist))
        return prev
    init, fc = None, None
    for k in range(0, 3):
        d = today - timedelta(days=k)
        if d in hist:
            fc = forecast(state, d, log)
            if fc is not None:
                init = d
                break
    if not (prev or {}).get("runs") and init:
        # first night: read the two runs before, so the run-to-run check starts at once (as weekly.py does)
        runs = []
        for k in (2, 1):
            d0 = init - timedelta(days=k)
            f0 = forecast(state, d0, log)
            if f0 is None:
                continue
            o0, fl0, _ = compute({d: r for d, r in hist.items() if d <= d0}, f0, d0, E)
            v0 = verdict(o0, fl0, {"verdict": runs[-1]["verdict"]} if runs else None)
            runs.append({"init": d0.isoformat(), "until": v0.get("until"), "ret": v0.get("ret"), "verdict": v0})
        if runs:
            prev = {"verdict": runs[-1]["verdict"], "runs": [{k: x[k] for k in ("init", "until", "ret")} for x in runs[::-1]]}
    obs, fcl, ano = compute(hist, fc, init, E)
    v = verdict(obs, fcl, prev)
    try:
        v["core"] = core_track(hist, E)
    except Exception as e:  # noqa: BLE001
        log("tropical verdict: core track failed", repr(e))
    try:
        draw(obs, fcl, ano, os.path.join(fig_dir, "tv_hov.png"))
    except Exception as e:  # noqa: BLE001
        log("tropical verdict: chart failed", repr(e))
    # for the convection map: the u850 anomaly and the envelope of each day (analysed days and forecast)
    try:
        rows = obs + fcl[:FC_SHOW]
        np.savez_compressed(os.path.join(state, "tv_fields.npz"), days=np.array([x["d"] for x in rows]),
                            u8=np.array(ano["u8"], dtype=np.float32), env=np.array([x["env"] for x in rows], dtype=np.float32),
                            amp=np.array([x["amp"] for x in rows], dtype=np.float32), phase=np.array([x["phase"] for x in rows]))
    except Exception as e:  # noqa: BLE001
        log("tropical verdict: fields not kept", repr(e))
    hist_runs = [{"init": init.isoformat() if init else None, "until": v.get("until"), "ret": v.get("ret")}]
    hist_runs += [h for h in ((prev or {}).get("runs") or []) if h.get("init") != hist_runs[0]["init"]][:4]
    out = {"init": init.isoformat() if init else None, "obs": obs, "fc": fcl, "verdict": v, "runs": hist_runs,
           "test": {"sup": 42, "supr": 32, "p2": 16, "weak": 33, "base": 33, "bom": [0.91, 0.92], "seasons": "2019-2026",
                    "fc_wk": [[46, 25], [42, 24]], "ret_hit": [80, 52, 49]}}
    log("tropical verdict:", v)
    return out


def day_cls(tv, d):
    """the index state on day d (analysed or forecast), for the fertility index; None when out of range"""
    if not tv:
        return None
    s = d.isoformat() if hasattr(d, "isoformat") else d
    for x in (tv.get("obs") or []) + (tv.get("fc") or []):
        if x["d"] == s:
            return x
    return None
