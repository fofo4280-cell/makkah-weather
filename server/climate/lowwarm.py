"""The low-level warm/cold event (Fahad, 19 Nov 2026, after Dr. Khalid's SCORPION "Warm/Cold Event Index (2m/800hPa)"
with its "CAPE proxy" panel): where the air near the ground and at 800 hPa is warmer and moister than usual for the
date, the environment of deep convection.

    I = z(theta-e at 2 m) + z(theta-e at 800 hPa)      (2 z(2 m) where the ground is above the 800 hPa level)

z = (value - climatology of the date) / standard deviation at that point; climatology and deviations from GFS 12 UTC
analyses 2021-2025 (lw_clim.npz, monthly means interpolated to the day). Energy panel: I x sqrt(CAPE 180-0 hPa).
Dr. Khalid has not published his formula; this is our reading of it, tested before publishing (1 Sep-18 Nov 2026 and
three earlier seasons, PERSIANN rain over Tihama and around Makkah: Makkah-area days with 10 mm or more 44 % when
I >= 1 against 11-20 % otherwise; earlier seasons 24 % against 2 %; the energy panel adds little to I alone).

    run(gfs_fields, cycle, days, fig_dir) -> {"days": [...], "low": [...], "high": [...], ...}; writes
    fig/lw_KK.png (the index), fig/lwe_KK.png (the energy: its own map and page tab since 25 Nov 2026, Fahad) and
    fig/lwd_KK.png (24 h change). In the report (Fahad, 19 Nov 2026): a cold event (-1 or less) over the low ground
    or over the Taif plateau cancels the rain there (382 days tested: no day with 20 mm, 2-5 % with 5 mm); a warm
    event (1 or more) only adds confidence to the other ingredients.
"""
import os
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = [("t2", r":TMP:2 m above ground:"), ("d2", r":DPT:2 m above ground:"), ("ps", r":PRES:surface:"),
          ("t8", r":TMP:800 mb:"), ("r8", r":RH:800 mb:"), ("u8", r":UGRD:800 mb:"), ("v8", r":VGRD:800 mb:"),
          ("cape", r":CAPE:180-0 mb above ground:"), ("u85", r":UGRD:850 mb:")]
U85 = FIELDS[8:9]         # the Indian Ocean wind strip reads 850 hPa (Fahad 14 Dec 2026, as the reference index)
U_PAST = 120              # days of 12 UTC analyses on the strip (Fahad 14 Dec 2026: three to four months)
J0, J1 = 45, 136          # rows of the 1 degree grid for 45 N .. 45 S
MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]


def es(tc):
    return 6.112 * np.exp(17.67 * tc / (tc + 243.5))


def theta_e(t, td, p):
    """Bolton (1980); t, td in K, p in hPa"""
    td = np.minimum(td, t)
    e = es(td - 273.15)
    r = 1000 * 0.622 * e / (p - e)
    tl = 1 / (1 / (td - 56) + np.log(t / td) / 800) + 56
    return t * (1000 / p) ** (0.2854 * (1 - 0.28e-3 * r)) * np.exp((3.376 / tl - 0.00254) * r * (1 + 0.81e-3 * r))


def td_from_rh(t, rh):
    e = np.clip(rh, 1, 100) / 100 * es(t - 273.15)
    lg = np.log(e / 6.112)
    return 243.5 * lg / (17.67 - lg) + 273.15


def smooth(a, k=1):
    out = np.zeros_like(a)
    for dj in range(-k, k + 1):
        for di in range(-k, k + 1):
            out += np.roll(np.roll(a, dj, 0), di, 1)
    return out / (2 * k + 1) ** 2


def clim_for(day, C):
    """monthly means (mid-month) interpolated linearly to the day"""
    m = day.month - 1
    mid = datetime(day.year, day.month, 15).date()
    if day >= mid:
        nb = (m + 1) % 12
        nxt = datetime(day.year + (day.month == 12), nb + 1, 15).date()
        w = (day - mid).days / (nxt - mid).days
        a, b = m, nb
    else:
        pb = (m - 1) % 12
        prv = datetime(day.year - (day.month == 1), pb + 1, 15).date()
        w = (day - prv).days / (mid - prv).days
        a, b = pb, m
    return ((1 - w) * C["th2"][a] + w * C["th2"][b]).astype(np.float32), ((1 - w) * C["th8"][a] + w * C["th8"][b]).astype(np.float32)


def q2m(f):
    """specific humidity at 2 m (kg/kg) from the dew point and the surface pressure"""
    e = es(np.minimum(f["d2"], f["t2"]) - 273.15)
    p = f["ps"] / 100.0
    return (0.622 * e / (p - 0.378 * e)).astype(np.float32)


def index(f, day, C):
    """I and its parts from one GFS file (1 degree, rows 45 N .. 45 S)"""
    p = f["ps"] / 100
    th2 = theta_e(f["t2"], f["d2"], p)
    th8 = theta_e(f["t8"], td_from_rh(f["t8"], f["r8"]), 800.0)
    c2, c8 = clim_for(day, C)
    z2 = (th2 - c2) / C["s2"]
    z8 = (th8 - c8) / C["s8"]
    i = np.where(p >= 830, z2 + z8, 2 * z2)
    return smooth(np.nan_to_num(i)).astype(np.float32)


def run(gfs_fields, cycle, days, fig_dir, log=print, state=None):
    C = {k: v.astype(np.float32) for k, v in np.load(os.path.join(HERE, "lw_clim.npz")).items()}
    try:          # the same climatology pole to pole (GFS 2021-2025), for the whole-globe maps only
        CG = {k: v.astype(np.float32) for k, v in np.load(os.path.join(HERE, "lw_clim_g.npz")).items()}
    except Exception:  # noqa: BLE001
        CG = None
    G = {}
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    out_days, box, hbox, prev, regs = [], [], [], None, {}
    first = days[0] - timedelta(days=1)
    IF, UV, UPAST = {}, {}, {}          # the index per day, for the weekly change over the warm pool (pool_week)
    try:
        pi, pu, pw = past_index(gfs_fields, days[0], C, log, CG, G)
        IF.update(pi); UV.update(pu); UPAST.update(pw)
    except Exception as e:  # noqa: BLE001
        log("lowwarm past analyses failed:", repr(e))
    for k, d in enumerate([first] + list(days)):
        valid = datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc)
        fh = int((valid - t0).total_seconds() // 3600)
        cyc = cycle
        if fh < 0:                      # the day before the run: its own 12 UTC analysis
            cyc, fh = valid.strftime("%Y%m%d%H"), 0
        try:
            f = gfs_fields(cyc, fh, res="1p00", fields=FIELDS)
        except Exception as e:  # noqa: BLE001
            log("lowwarm", d, "failed:", repr(e))
            prev = None
            continue
        if CG is not None and f["t2"].shape[0] == 181:
            G[d] = (index(f, d, CG), f["u8"], f["v8"], f.get("cape"), f["t2"], q2m(f))
        f = {n: a[J0:J1] for n, a in f.items()}
        i = index(f, d, C)
        IF[d], UV[d] = i, (f["u8"], f["v8"])
        UPAST[d] = io_wind(f["u85"])
        if k == 0:
            prev = i
            continue
        ep = i * np.sqrt(np.maximum(f["cape"], 0))
        kk = f"{k - 1:02d}"
        if DRAW_HIDDEN:
            draw(i, f["u8"], f["v8"], valid, os.path.join(fig_dir, f"lw_{kk}.png"))
            draw_energy(ep, f["u8"], f["v8"], valid, os.path.join(fig_dir, f"lwe_{kk}.png"))
        if DRAW_HIDDEN and prev is not None:
            draw_change(i - prev, f["u8"], f["v8"], valid, os.path.join(fig_dir, f"lwd_{kk}.png"))
        prev = i
        out_days.append(d.isoformat())
        low, high = boxes(i, f["ps"])
        box.append(low)
        hbox.append(high)
        try:
            for nm, v in region_means(i).items():
                regs.setdefault(nm, []).append(v)
        except Exception as e:  # noqa: BLE001
            log("lowwarm regions failed:", repr(e))
    log("lowwarm maps:", len(out_days), "makkah low ground", box[:3], "taif", hbox[:3])
    wce, NI = None, {}
    try:   # the warm/cold event on the published formula, 24 h means, with its core (Fahad 16 Dec 2026)
        import wcevent
        wce, NI = wcevent.run(gfs_fields, cycle, [_d(x) for x in out_days], fig_dir, state, log)
    except Exception as e:  # noqa: BLE001
        import traceback
        log("warm/cold event (published formula) failed:", repr(e), traceback.format_exc()[-1500:])
    pool = None
    try:
        pool = pool_week(IF, UV, [_d(x) for x in out_days], fig_dir, log, UP=UPAST, G=G, state=state, today=t0.date(),
                         GF=(gfs_fields, cycle), NI=NI)
        if pool is not None and wce:
            pool["wce"] = wce
    except Exception as e:  # noqa: BLE001
        log("lowwarm pool week failed:", repr(e))
    try:   # the Hovmoller on the doctor's own method: the run's 16 days against their own mean (wheel.hov_window)
        wh = (pool or {}).get("wheel")
        if wh:
            import wheel
            hw = wheel.hov_window(wh, gfs_fields, cycle, _d(days[0]), fig_dir, log)
            if hw:
                wh["hov"] = hw
                try:   # the doctor's combined picture, one per day (Fahad 12 Dec 2026), first card of the tab
                    import composite
                    pool["oc"] = composite.run(LAST, hw, wh, fig_dir, log)
                except Exception as e:  # noqa: BLE001
                    log("combined picture failed:", repr(e))
    except Exception as e:  # noqa: BLE001
        log("hov window failed:", repr(e))
    return {"days": out_days, "low": box, "high": hbox, "regions": regs, "energy": True,   # energy: lwe maps exist
            "pool": pool}


def _d(x):
    return datetime.strptime(x, "%Y-%m-%d").date() if isinstance(x, str) else x


# ------------------------------------------------------------------ the warm pool, week by week (Fahad, 11 Dec 2026,
# after Dr. Khalid's 22 Nov call «ستتقدم بيئة الحدث البارد في ٢٩ نوفمبر مؤقتًا ناحية حوض IPWP», which came before the
# 29 Nov - 1 Dec wave). The 7-day change of this index over the Maritime Continent and the western Pacific
# (POOL_BOX: 110-150 E, 10 S-10 N; 3-day mean minus the 3-day mean a week before). Tested before publishing:
#   ERA5 1998-2022 (our index from theta-e at 1000 and 850 hPa), Kingdom CHIRPS weekly share, wet week = top third of
#   its month (base 33 %): cooling third -> wet week starting 3 / 5 / 7 / 10 days later 42 / 43 / 42 / 38 % against
#   26 / 25 / 25 / 26 % for the warming third; 20 of 22 seasons agree at 7 days; it holds inside each MJO class
#   (supportive 47 vs 26 %, suppressive 45 vs 22 %), so it adds to the tropical verdict; 14 days: no signal. The
#   Indian Ocean box itself (60-100 E) and the 24 h change alone carry no signal.
#   This index itself, GFS 12 UTC analyses Oct 2021-Dec 2026 (879 weeks): 48 / 49 / 45 / 39 % against 26 / 24 / 25 / 28 %.
#   The 2026 case: cooling 20-27 Nov, three to nine days before the wave.
# Warning line only: it never moves the wave date or the fertility score.
POOL_BOX = (110, 150, -10, 10)
POOL_COOL, POOL_WARM = -0.26, 0.37     # terciles of the 7-day change, Nov-Apr 2021-2026 (GFS analyses, 3-day means)
POOL_REGION = (10, 180, -30, 42)       # the map: east Africa and Arabia to the date line


U_BOX = (50, 100, -10, 10)              # the equatorial Indian Ocean wind at 850 hPa (Dr. Khalid's strip; 800 until 14 Dec 2026)
U_EAST, U_WEST = -0.74, 0.92            # terciles Nov-Apr, ERA5 850 hPa 1998-2022 (3-day means)
U_TURN = -0.85                          # a week's turn toward easterly: lowest third of the 7-day change
# Test (ERA5 1998-2022, Kingdom wet weeks, base 33 %): easterly third -> wet week 3 days later 43 % against 22 % for the
# westerly third (inside the supportive MJO phases 51 vs 19 %); turning easterly over a week -> 42 / 40 % at 3 / 7 days
# against 23 / 25 %; 14 days and more: no signal.


def io_wind(u):
    return box_mean(u, U_BOX)


def past_index(gfs_fields, day0, C, log=print, CG=None, G=None):
    """the 12 UTC analyses before the first map day: the index and 800 hPa wind for 9 days; the Indian Ocean wind at
    850 hPa for U_PAST days (only that field beyond day 10, several files at once); with CG, the whole-globe index and
    wind go into G[d] for the global maps"""
    out, uv, uo = {}, {}, {}
    for b in range(2, 11):
        d = day0 - timedelta(days=b)
        try:
            f = gfs_fields(d.strftime("%Y%m%d") + "12", 0, res="1p00", fields=FIELDS[:7] + U85)
            if CG is not None and G is not None and f["t2"].shape[0] == 181:
                G[d] = (index(f, d, CG), f["u8"], f["v8"], None, f["t2"], q2m(f))
            f = {n: a[J0:J1] for n, a in f.items()}
            out[d] = index(f, d, C)
            uv[d] = (f["u8"], f["v8"])
            uo[d] = io_wind(f["u85"])
        except Exception as e:  # noqa: BLE001
            log("lowwarm past", d, "failed:", repr(e))

    def one(b):
        d = day0 - timedelta(days=b)
        try:
            return d, io_wind(gfs_fields(d.strftime("%Y%m%d") + "12", 0, res="1p00", fields=U85)["u85"][J0:J1])
        except Exception as e:  # noqa: BLE001
            log("lowwarm past wind", d, "failed:", repr(e))
            return d, None
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        for d, x in ex.map(one, range(11, U_PAST + 1)):
            if x is not None:
                uo[d] = x
    return out, uv, uo


def box_mean(i, box=POOL_BOX):
    w, e, s, n = box
    la = np.linspace(45, -45, J1 - J0)
    j = (la >= s) & (la <= n)
    lo = np.arange(360.0)
    k = (lo >= w) & (lo <= e)
    cw = np.cos(np.radians(la[j]))
    return float((i[j][:, k].mean(1) * cw).sum() / cw.sum())


def week_change(series, d):
    """3-day mean ending on d minus the 3-day mean ending a week before; None when a day is missing"""
    a = [series.get(d - timedelta(days=x)) for x in (0, 1, 2)]
    b = [series.get(d - timedelta(days=x)) for x in (7, 8, 9)]
    if None in a or None in b:
        return None
    return round(sum(a) / 3 - sum(b) / 3, 2)


# How far the GFS forecast of the change can be trusted (Fahad, 11 Dec 2026: «اختبر ثقة التوقع اريد ثقة مرتفعه»):
# 2,268 runs (12 UTC every 2nd day, Nov-Apr 2021-2026, leads 1-10 days) against the analyses. A forecast cooling of
# -1 or more verifies as cooling 98 % (lead 1-4 days), 84 % (5-7), 73 % (8-10); -0.8 or more 93 / 77 / 70 %;
# -0.5 or more 82 % at 1-4 days; any cooling forecast is "not warming" 88-100 %. Weeks starting 3-7 days after a
# forecast cooling were wet 43-46 % against 26-33 % after a forecast warming, at every lead up to 10 days.
def pool_conf(lead, c):
    """(word, verified share) of a forecast cooling c at lead days; None = not said"""
    if c is None or c > POOL_COOL:
        return None
    if lead <= 4 and c <= -1.0:
        return "عالية", 98
    if lead <= 4 and c <= -0.5:
        return "عالية", 82
    if lead <= 7 and c <= -1.0:
        return "عالية", 84
    if lead <= 7 and c <= -0.8:
        return "متوسطة", 77
    if lead <= 10 and c <= -0.8:
        return "متوسطة", 70
    return None


def pool_class(c):
    return None if c is None else "cool" if c <= POOL_COOL else "warm" if c >= POOL_WARM else "flat"


# The warm event moving from MJO east 2 (the warm pool) to MJO west 1 within a week, the way Dr. Khalid read the
# 29 Nov 2026 wave on 22 Nov (Fahad, 11 Dec 2026). 10 S-10 N sector means, 3-day means: east 2 falling and
# (west 1 change - east 2 change) >= 1 -> Kingdom wet week starting 3 / 5 days later 54 / 44 % against 35-37 %
# otherwise (live index 2021-2026, 57-59 cases; ERA5 1998-2022 the same move 37-39 % vs 27-30 % at 3-10 days).
# The opposite move is NOT suppressive (37-38 %), so it is not said. Seen 24-25 Nov 2026, 5 days before the wave.
MOVE_E2 = (90, 178, -10, 10)
MOVE_W1 = (180, 268, -10, 10)
MOVE_MIN = 1.0


# Dr. Khalid's main Warm/Cold Event map, matched (Fahad, 11 Dec 2026): 14 of his GFS frames (12-24 Dec 2026, colours
# read back to numbers) correlate 0.89-0.92 with the 800 hPa VELOCITY POTENTIAL (+ = low-level convergence = his warm
# event, deep convection favoured; - = divergence = cold event); theta-e, as value or anomaly, adds nothing (0.90 ->
# 0.91). Tested on the Kingdom's wet weeks (top third of the month): west sectors (W1+W2) minus east (E1+E2), 10 S-
# 10 N, 3-day mean, top third -> week starting 3 / 5 days later wet 47 / 44 % against 16 / 18 % in the bottom third
# (ERA5 850 hPa 1998-2022), 53 / 49 % against 26 / 29 % (GFS 800 hPa 12 UTC analyses Oct 2021-Dec 2026, base 36 %);
# within MJO classes too (suppressive phases 49 vs 16 %, weak MJO 41 vs 16 %); 18 of 22 seasons. Thresholds = the GFS
# Nov-Apr terciles of W-E (10^6 m2/s). The forecast of this signal is not yet scored, so it is said without a %.
CHI_SUP, CHI_SUPR = -14.77, -27.62     # the published index (16 Dec 2026; chi800 alone was -5.19 / -9.64): Nov-Apr
# terciles of W-E from GFS analyses Oct 2021-Apr 2026 (965 days): top third -> wet 51 / 48 % after 3 / 5 days against
# 26 / 30 % in the bottom third, the same skill as the velocity potential alone (W-E correlation 0.998)
CHI_SECTORS = {"E1": (0, 88), "E2": (90, 178), "W1": (180, 268), "W2": (270, 358)}
_CHI = {}


def chi800(u, v):
    """velocity potential of the 800 hPa wind on the 1 degree globe (rows 90 N .. 90 S), 10^6 m2/s, area mean 0;
    sign: + where the wind converges"""
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl
    a, dl = 6.371e6, np.radians(1.0)
    la = np.radians(np.arange(90, -91, -1.0))
    nlat, nlon = 181, 360
    if "solve" not in _CHI:
        rows, cols, vals = [], [], []
        jj, ii = np.meshgrid(np.arange(nlat), np.arange(nlon), indexing="ij")
        k = (jj * nlon + ii).ravel()
        c = np.maximum(np.cos(la), 1e-3)[jj].ravel()
        wx = 1 / (a * a * c * c * dl * dl)
        diag = -2 * wx
        for di in (-1, 1):
            rows.append(k); cols.append((jj * nlon + (ii + di) % nlon).ravel()); vals.append(wx)
        for dj in (-1, 1):
            ok = ((jj + dj >= 0) & (jj + dj < nlat)).ravel()
            jn = np.clip(jj + dj, 0, nlat - 1).ravel()
            cm = np.cos((la[jj.ravel()] + la[jn]) / 2) / (a * a * c * dl * dl)
            rows.append(k[ok]); cols.append((jn * nlon + ii.ravel())[ok]); vals.append(cm[ok]); diag = diag - np.where(ok, cm, 0)
        rows.append(k); cols.append(k); vals.append(diag)
        A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(nlat * nlon,) * 2)
        _CHI["solve"] = spl.factorized((A + sp.identity(nlat * nlon) * 1e-18).tocsc())
    lat = la[:, None]
    dx = dl * a * np.maximum(np.cos(lat), 1e-3)
    D = (np.roll(u, -1, 1) - np.roll(u, 1, 1)) / (2 * dx) + np.gradient(v * np.cos(lat), axis=0) / (-dl * a) / np.maximum(np.cos(lat), 1e-3)
    w = np.cos(lat) * np.ones_like(D)
    D = D - np.average(D, weights=w)
    x = _CHI["solve"](D.ravel()).reshape(nlat, nlon)
    x = x - np.average(x, weights=w)
    return (x / 1e6).astype(np.float32)


def chi_sectors(c):
    la = np.arange(90, -91, -1.0)
    j = (la >= -10) & (la <= 10)
    w = np.cos(np.radians(la[j]))
    lo = np.arange(360.0)
    return {k: float((c[j][:, (lo >= a) & (lo <= b)].mean(1) * w).sum() / w.sum()) for k, (a, b) in CHI_SECTORS.items()}


def chi_class(we):
    return None if we is None else "sup" if we >= CHI_SUP else "supr" if we <= CHI_SUPR else "mid"


LAST = {}


def pool_week(IF, UV, days, fig_dir, log=print, UP=None, G=None, state=None, today=None, GF=None, NI=None):
    UP = UP or {}
    G = G or {}
    NI = dict(NI or {})
    B = {d: box_mean(i) for d, i in IF.items()}
    BE = {d: box_mean(i, MOVE_E2) for d, i in IF.items()}
    BW = {d: box_mean(i, MOVE_W1) for d, i in IF.items()}
    CH, SEC = {}, {}
    import wcevent
    for x, g in G.items():
        try:
            CH[x] = chi800(g[1], g[2])
            if x not in NI and len(g) > 5:     # days the run's 24 h means do not cover: the 12 UTC analysis
                NI[x] = wcevent.index(CH[x], g[4], g[5])
            SEC[x] = chi_sectors(NI.get(x, CH[x]))
        except Exception as e:  # noqa: BLE001
            log("lowwarm chi800", x, "failed:", repr(e))
    WE = {x: s_["W1"] + s_["W2"] - s_["E1"] - s_["E2"] for x, s_ in SEC.items()}
    LAST.clear(); LAST.update(CH=CH, G=G, days=list(days), NI=NI)     # kept for the combined picture (composite.py)
    rows = []
    for k, d in enumerate(days):
        c = week_change(B, d)
        rows.append({"d": d.isoformat(), "ch": c, "cls": pool_class(c)})
        ce, cw = week_change(BE, d), week_change(BW, d)
        if ce is not None and cw is not None:
            rows[-1]["mv"] = round(cw - ce, 2)
            rows[-1]["move"] = bool(ce < 0 and cw - ce >= MOVE_MIN)
        w3 = [WE.get(d - timedelta(days=x)) for x in (0, 1, 2)]
        if None not in w3:
            we = sum(w3) / 3
            rows[-1]["we"] = round(we, 2)
            rows[-1]["wcls"] = chi_class(we)
            rows[-1]["sec"] = {k: round(sum(SEC[d - timedelta(days=x)][k] for x in (0, 1, 2)) / 3, 2) for k in CHI_SECTORS}
        uv = UV.get(d, (None, None))
        # the maps: pole to pole when the whole-globe index is there (G), else the 45 N .. 45 S band
        FX = {x: g[0] for x, g in G.items()} if d in G else IF
        guv = G[d][1:3] if d in G else uv
        y1, y7 = d - timedelta(days=1), d - timedelta(days=7)
        if d in NI:          # the published index (wcevent.py, 16 Dec 2026), its changes, sqrt(CAPE) x it
            cp = G[d][3] if d in G else None
            jobs = [("lwG", NI[d]), ("lwGd", NI[d] - NI[y1] if y1 in NI else None),
                    ("lwg", NI[d] - NI[y7] if y7 in NI else None),
                    ("lwc", np.sqrt(np.maximum(cp, 0)) * NI[d] if cp is not None else None)]
        elif d in CH:        # the low-level convergence potential alone (until 16 Dec 2026)
            cz = CH[d] / max(float(CH[d][45:136].std()), 1e-6)
            cp = G[d][3]
            jobs = [("lwG", CH[d]), ("lwGd", CH[d] - CH[y1] if y1 in CH else None),
                    ("lwg", CH[d] - CH[y7] if y7 in CH else None),
                    ("lwc", np.sqrt(np.maximum(cp, 0)) * cz if cp is not None else None)]
        else:
            jobs = [("lwG", FX.get(d)), ("lwGd", FX[d] - FX[y1] if d in FX and y1 in FX else None),
                    ("lwg", FX[d] - FX[y7] if d in FX and y7 in FX else None)]
        for kind, fld in jobs:
            if fld is None:
                continue
            try:
                draw_global(fld, kind, os.path.join(fig_dir, f"{kind}_{k:02d}.png"), *guv, day=d)
            except Exception as e:  # noqa: BLE001
                log("lowwarm global map", kind, d, "failed:", repr(e))
        if d in NI or d in CH:
            rows[-1]["cst"] = _cstats(NI.get(d, CH.get(d)))
        if d in IF:
            rows[-1]["st"] = stats_global(IF[d])
            if d - timedelta(days=1) in IF:
                dd = IF[d] - IF[d - timedelta(days=1)]
                la = np.linspace(45, -45, dd.shape[0]); ww = np.cos(np.radians(la))[:, None] * np.ones_like(dd)
                rows[-1]["st"]["up"] = round(100 * float((ww * (dd > 0)).sum() / ww.sum()))
        if d in UP:
            rows[-1]["u"] = UP[d]
    try:              # the early path (Fahad 19 Dec 2026 «نعم»): the 7-day change pushing east + the event west-heavy
        early_path(rows, NI)
    except Exception as e:  # noqa: BLE001
        log("early path failed:", repr(e))
    U = dict(UP)            # the 850 hPa Indian Ocean wind: U_PAST analyses + the run's days
    out = {"rows": rows, "box": list(POOL_BOX), "cool": POOL_COOL, "warm": POOL_WARM,
           "u": [[d.isoformat(), round(x, 2)] for d, x in sorted(U.items())], "u_east": U_EAST, "u_west": U_WEST, "u_lev": 850}
    for r in rows:
        r["uch"] = week_change(U, _d(r["d"]))
    for k, r in enumerate(rows):
        cf = pool_conf(k, r["ch"]) if k else None
        r["conf"] = list(cf) if cf else None
    out["read"] = pool_read(rows)
    try:              # the eight-phase wheel from the same index (wheel.py; Fahad 11 Dec 2026)
        import wheel
        out["wheel"] = wheel.run(CH, today or days[0], state, log, fig_dir=fig_dir) if CH else None
    except Exception as e:  # noqa: BLE001
        log("wheel failed:", repr(e))
    try:              # the equatorial Pacific wind beside the Indian Ocean one (pacwind.py; Fahad 16 Dec 2026)
        import pacwind
        out["pac"] = pacwind.run(GF[0], GF[1], today or days[0], state, log) if GF else None
    except Exception as e:  # noqa: BLE001
        log("pacific wind failed:", repr(e))
    log("lowwarm pool week:", [(r["d"][5:], r["ch"], r["cls"], r.get("we"), r.get("wcls")) for r in rows[:12]])
    return out


AR_MONTHS = MONTHS

# «الطريق المبكر» (Fahad 19 Dec 2026: «أريد أن أرى الطريق مبكرًا… بطريقة علمية رصينة»): the push = the 7-day change of the
# published index (15 S-15 N) over the west Pacific (140-200 E) minus the Indian Ocean (50-110 E), 3-day mean. Tested
# Nov-Mar on Kingdom wet weeks (top third of the month, PERSIANN): ERA5 1998-2022 push top/bottom third -> week starting 10
# days later wet 41 / 25 % (21 of 26 seasons), but on GFS 2021-26 only 42 / 37 %; with the event already west-heavy
# (wcls "sup") as well: week starting 7 days later wet 56 % (ERA5 and GFS 2021-26, base 33-38 %), 10 days later 47-50 %.
# The push alone ("prep") is a hint only; the two together ("warn") are the early warning. Cuts: GFS 2021-26 terciles.
EP_TOP, EP_LOW = 4.87, -4.35


def early_path(rows, NI):
    import wcevent
    P = {d: wcevent.profile(v) for d, v in (NI or {}).items()}

    def push(d):
        a, b = P.get(d), P.get(d - timedelta(days=7))
        if a is None or b is None:
            return None
        x = a - b
        return float(x[140:200].mean() - x[50:110].mean())
    for r in rows:
        d = _d(r["d"])
        v = [push(d - timedelta(days=k)) for k in range(3)]
        if None in v:
            continue
        ep = sum(v) / 3
        r["ep"] = round(ep, 1)
        r["epk"] = ("warn" if r.get("wcls") == "sup" else "prep") if ep >= EP_TOP else "back" if ep <= EP_LOW else None


def _ard(d):
    from report2 import ar
    return f"{ar(d.day)} {AR_MONTHS[d.month - 1]}"


def _chi_read(rows):
    """Dr. Khalid's warm/cold event by sector (800 hPa convergence): today and the model's next change"""
    w0 = rows[0].get("wcls")
    if w0 is None:
        return None
    if w0 == "sup":
        t = ("مؤشر الحدث الدافئ أقوى في القطاعين الغربيين منه في الشرقيين، "
             "وهي إشارة داعمة: تاريخيًا يصير الأسبوع الذي يبدأ بعد ٣ إلى ٥ أيام ممطرًا في نحو ٥٠٪ من المرات مقابل نحو ٢٧٪ في العكس.")
    elif w0 == "supr":
        t = ("مؤشر الحدث الدافئ متركز في القطاعين الشرقيين، المحيط الهندي "
             "والقارة البحرية، وهي إشارة كابحة: تاريخيًا لا يصير الأسبوع الذي يبدأ بعد ٣ إلى ٥ أيام ممطرًا إلا في نحو ٢٧٪ من المرات.")
    else:
        t = "مؤشر الحدث الدافئ متوازن بين القطاعات الشرقية والغربية، فالإشارة محايدة."
    fut = [(k, r) for k, r in enumerate(rows[1:13], 1) if r.get("wcls")]
    if w0 == "sup":
        a = next((r for k, r in fut if r["wcls"] == "supr"), None)
        if a:
            t += f" ويتوقع النموذج الأمريكي أن يتركز في الشرقيين قرابة {_ard(_d(a['d']))} فتصير كابحة"
            b = next((r for k, r in fut if r["d"] > a["d"] and r["wcls"] == "sup"), None)
            t += (f"، ثم يعود إلى الغربيين قرابة {_ard(_d(b['d']))}" if b else "") + " (توقع لم تُقَس دقته بعد)."
    else:
        b = next((r for k, r in fut if r["wcls"] == "sup"), None)
        if b:
            t += (f" ويتوقع النموذج الأمريكي عودته إلى الغربيين قرابة {_ard(_d(b['d']))}، فيكون الدعم المرجح بعده بثلاثة "
                  "إلى خمسة أيام (توقع لم تُقَس دقته بعد).")
    return t


def pool_read(rows):
    """the line under the map, in the report and on the tropical verdict card (Arabic)"""
    from report2 import ar
    if not rows or rows[0]["cls"] is None:
        return None
    r0, d0 = rows[0], _d(rows[0]["d"])
    c = rows[0]["cls"]
    lead = _chi_read(rows)
    if c == "cool":
        t = ("الحدث البارد يتقدم نحو الحوض الدافئ (القارة البحرية وغرب الهادئ) خلال الأسبوع الماضي، وهي إشارة داعمة: "
             "تاريخيًا يصير الأسبوع الذي يبدأ بعد ٣ إلى ٧ أيام أكثر مطرًا من المعتاد في نحو ٤٥٪ من المرات مقابل ٢٥٪ "
             "حين يتدفأ الحوض.")
    elif c == "warm":
        t = ("الحوض الدافئ (القارة البحرية وغرب الهادئ) يتدفأ خلال الأسبوع الماضي، أي حدث دافئ يتقدم، فلا دعم من هذا "
             "الجانب للأيام السبعة القادمة: تاريخيًا يكون الأسبوع أكثر مطرًا من المعتاد في نحو ٢٥٪ فقط من المرات.")
    else:
        t = "لا تغير واضح في الحوض الدافئ (القارة البحرية وغرب الهادئ) خلال الأسبوع الماضي، فالإشارة من هذا الجانب محايدة."
    u3 = [x for x in [r.get("u") for r in rows[:1]] if x is not None]
    uch = rows[0].get("uch")
    if u3:
        uv = u3[0]
        if uv <= U_EAST or (uch is not None and uch <= U_TURN):
            t += (" والرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي شرقية" + (" وتزداد شرقيةً خلال الأسبوع" if uch is not None and uch <= U_TURN else "")
                  + "، وهذا يدعم أيضًا: تاريخيًا ٤٢٪ للأسبوع الممطر بعد ٣ إلى ٧ أيام مقابل ٢٣٪ حين تكون غربية.")
        elif uv >= U_WEST or (uch is not None and uch >= -U_TURN):
            t += (" والرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي " + ("غربية" if uv >= U_WEST else "تتحول نحو الغربية خلال الأسبوع")
                  + "، وهذا لا يدعم المطر عندنا في الأيام القليلة القادمة.")
        elif False:
            t += " والرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي غربية، وهي لا تدعم المطر عندنا في الأيام القليلة القادمة."
        else:
            t += " والرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي قريبة من المعتاد."
    if r0.get("move"):
        t += (" والحدث الدافئ ينتقل خلال الأسبوع من القطاع الشرقي الثاني إلى الغربي الأول، "
              "وهي إشارة داعمة: تاريخيًا يصير الأسبوع الذي يبدأ بعد ٣ إلى ٥ أيام ممطرًا في ٤٤ إلى ٥٤٪ من المرات "
              "مقابل نحو ٣٦٪ في غيرها.")
    if lead:
        t = lead + " ومن جهة الحوض نفسه: " + t
    if c != "cool":
        # a coming cooling is said only when its tested confidence is high or medium (never a low-confidence call)
        nx = next(((k, r) for k, r in enumerate(rows[1:11], 1) if r["cls"] == "cool" and pool_conf(k, r["ch"])), None)
        if nx:
            k, r = nx
            w, pc = pool_conf(k, r["ch"])
            t += (f" ويتوقع النموذج الأمريكي أن يتقدم الحدث البارد نحو الحوض قرابة {_ard(_d(r['d']))}، وثقة هذا التوقع "
                  f"{w}: تحقق مثله في {ar(pc)}٪ من المرات في اختبار ٢٠٢١-٢٠٢٦، فيكون الدعم المرجح بعده بثلاثة إلى سبعة أيام.")
    return t


GLOBAL_VMAX = {"lwG": 30.0, "lwGd": 8.0, "lwg": 15.0, "lwc": 1500.0}     # the published index (16 Dec 2026)
GLOBAL_SIGMA = 3.0                     # display smoothing in degrees (his maps are smooth planetary patterns)
SECTORS_G = ((45, "MJO east 1"), (135, "MJO east 2"), (225, "MJO west 1"), (315, "MJO west 2"))


GLOBAL_TITLE = {"lwG": "Warm/Cold Event Index (2 m / 800 hPa)",
                "lwGd": "Change of Warm/Cold Event (2 m / 800 hPa) - 24-hour change",
                "lwg": "Change of Warm/Cold Event (2 m / 800 hPa) - 7-day change",
                "lwc": "Convective Available Potential Energy Proxy (sqrt CAPE x Warm/Cold Event)"}
GLOBAL_KEY = {"lwG": ("Shallow / Suppressed Convection  (Cold Event)", "Deep Convection Favored  (Warm Event)"),
              "lwGd": ("Change of Shallow / Suppressed Convection  (Cold Event)", "Change of Deep Convection Favored  (Warm Event)"),
              "lwg": ("Cold Event advancing over the week", "Warm Event advancing over the week"),
              "lwc": ("CAPE under a Cold Event", "CAPE under a Warm Event")}
GLOBAL_BOX = {"lwG": "WARM / COLD EVENT", "lwGd": "24-H CHANGE", "lwg": "7-DAY CHANGE", "lwc": "CAPE PROXY"}
GLOBAL_UNITS = {"lwG": "Units: dimensionless", "lwGd": "Units: dimensionless", "lwg": "Units: dimensionless", "lwc": "Units: m/s x index"}


def _lonE(lo):
    lo = lo % 360
    return "0°" if lo == 0 else "180°" if lo == 180 else f"{lo:g}°E" if lo < 180 else f"{360 - lo:g}°W"


def draw_global(field, kind, path, u=None, v=None, day=None):
    """the whole globe 90 N .. 90 S, 0 .. 360 with the date line in the middle, drawn the way Dr. Khalid draws his
    Warm/Cold Event maps (Fahad, 11 Dec 2026: «ارسم الصورة بهذا الشكل والعرض والنظرة والألوان»): cream paper, navy-white-
    dark red shading, white 800 hPa streamlines over a grid of white dots, thin black coasts, the four MJO sectors along
    the top, the figures of the day in a box at the bottom left, the colour bar under the map. English on the picture."""
    try:
        import mapid
        if mapid.ON:          # our identity (Fahad 17 Dec 2026: «جميع خرائط الموقع انقلها للهوية الجديدة»)
            ny_ = field.shape[0]
            la_ = np.linspace(90, -90, ny_) if ny_ == 181 else np.linspace(45, -45, ny_)
            lo_ = np.arange(field.shape[1]) * 360.0 / field.shape[1]
            w_, e_, s_, n_ = POOL_BOX
            pool = None
            if kind == "lwG":
                pool = float(np.nanmean(field[np.ix_((la_ >= s_) & (la_ <= n_), (lo_ >= w_) & (lo_ <= e_))]))
            dtxt = f"{mapid.D.WK[day.weekday()]} {day.day} {mapid.D.MON[day.month - 1]} {day.year}" if day else None
            return mapid.globe(path, field, kind, u, v, day=dtxt, src="GFS", vmax=GLOBAL_VMAX[kind], pool=pool)
    except ImportError:
        pass
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    from matplotlib.colors import Normalize
    from matplotlib.axes import Axes
    from scipy.ndimage import zoom, gaussian_filter
    pc, pc180 = ccrs.PlateCarree(), ccrs.PlateCarree(central_longitude=180)
    ny = field.shape[0]
    la = np.linspace(90, -90, ny) if ny == 181 else np.linspace(45, -45, ny)
    W, H = 12.0, 7.0
    fig = plt.figure(figsize=(W, H), dpi=200, facecolor=PAPER)
    fp, fb = _fonts()
    x0, x1, y0, y1 = .085, .99, .175, .9          # map box in figure fractions (2:1 for the whole globe)
    ax = fig.add_axes([x0, y0, x1 - x0, y1 - y0], projection=pc180)
    ax.set_extent([-180, 179.99, -90, 90], crs=pc180)
    ax.set_facecolor(PAPER)
    for sp in ax.spines.values():
        sp.set_edgecolor("#bdb7aa"); sp.set_linewidth(.8)
    vmax = GLOBAL_VMAX[kind]
    f = gaussian_filter(np.nan_to_num(field), GLOBAL_SIGMA * .7, mode=("nearest", "wrap"))
    # map x = lon - 180 in the date-line-centred projection, so column 0 (0 E) sits at x = -180: no column shift
    fine = zoom(f, 3, order=3)
    im = ax.imshow(np.clip(fine, -vmax, vmax), extent=[-180.5, 179.5, la[-1] - .5, la[0] + .5], origin="upper",
                   cmap=_cmap(), norm=Normalize(-vmax, vmax), interpolation="bilinear", transform=pc180, zorder=1)
    if u is not None and u.shape[0] == ny:
        uu = u[::-1]
        vv = v[::-1]
        spd = np.hypot(uu, vv)
        lw = np.clip(.3 + 1.6 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .3, 1.9)
        Axes.streamplot(ax, np.arange(-180.0, 180.0), la[::-1], uu, vv, density=(5.5, 2.6), color=(1, 1, 1, .85),
                        linewidth=lw, arrowsize=.4, arrowstyle="-|>", minlength=.1, zorder=2)
    gx, gy = np.meshgrid(np.arange(-177.0, 180, 6), np.arange(la[-1] + 3, la[0], 6))
    Axes.scatter(ax, gx.ravel(), gy.ravel(), s=1.6, c="white", alpha=.95, linewidths=0, zorder=3)
    ax.coastlines("50m", lw=.5, color="#111", zorder=5)
    lat_lines = (60, 30, -30, -60) if ny == 181 else (30, -30)
    for l_ in lat_lines:
        ax.plot([0, 359.9], [l_, l_], color=GRID, lw=.5, transform=pc, zorder=4)
    ax.plot([0, 359.9], [0, 0], color="#555", lw=.7, transform=pc, zorder=4)
    for lo in (90, 180, 270):
        ax.plot([lo, lo], [la[-1], la[0]], color="#9a958a", lw=.6, ls=(0, (4, 3)), transform=pc, zorder=4)
    for lo in (60, 120, 240, 300):
        ax.plot([lo, lo], [la[-1], la[0]], color=GRID, lw=.4, alpha=.6, transform=pc, zorder=4)
    span = la[0] - la[-1]
    for l_ in range(int(la[0]), int(la[-1]) - 1, -30):
        ax.text(-.008, (l_ - la[-1]) / span, "EQ" if l_ == 0 else f"{abs(l_)}°{'N' if l_ > 0 else 'S'}",
                transform=ax.transAxes, ha="right", va="center", fontproperties=fb, fontsize=9, color=MUTED)
    for lo in range(0, 361, 60):
        ax.text(lo / 360, -.018, _lonE(lo), transform=ax.transAxes, ha="center", va="top", fontproperties=fb,
                fontsize=9, color=MUTED)
    for lo, name, c in ((45, "MJO-EAST 1", COLD_INK), (135, "MJO-EAST 2", COLD_INK), (225, "MJO-WEST 1", WARM_INK),
                        (315, "MJO-WEST 2", WARM_INK)):
        ax.text(lo / 360, .985, name, transform=ax.transAxes, ha="center", va="top",
                fontproperties=fb, fontsize=8, color=c, zorder=9,
                bbox={"boxstyle": "square,pad=0.25", "fc": (1, 1, 1, .8), "ec": c, "lw": .7})
    w_, e_, sb, nb = POOL_BOX
    ax.plot([w_, e_, e_, w_, w_], [sb, sb, nb, nb, sb], color="#1d1d1d", lw=.8, ls=(0, (4, 2)), transform=pc, zorder=8)
    ax.text(w_ + 1, nb + 1.5, "Warm pool", color="#1d1d1d", fontsize=7, transform=pc, zorder=9, fontproperties=fb)
    # title strip
    fig.text(.5, .975, GLOBAL_TITLE[kind], fontproperties=fb, fontsize=15, color=INK, ha="center", va="top")
    if day is not None:
        fig.text(.99, .925, f"GFS  •  {day:%Y-%m-%d}", fontproperties=fp, fontsize=9.5, color=MUTED,
                 ha="right", va="bottom", style="italic")
    # figures of the day (bottom left box inside the map)
    bb = (la <= 45) & (la >= -45)                 # his box counts 45 N .. 45 S
    st = _gstats(field[bb], la[bb])
    lvl = kind in ("lwG", "lwc")
    word = "strengthening" if not lvl else "warm event"
    hi = "largest rise" if not lvl else "warm peak"
    lo_ = "largest fall" if not lvl else "cold peak"
    txt = (f"{GLOBAL_BOX[kind]}  •  {word} over {st[0]}% of ±45°  •  band mean {'change ' if not lvl else ''}{st[1]:+.2f}\n"
           f"{hi} {st[2][0]:+.1f} at {_lonE(st[2][1])} {abs(st[2][2]):g}°{'N' if st[2][2] >= 0 else 'S'}  •  "
           f"{lo_} {st[3][0]:+.1f} at {_lonE(st[3][1])} {abs(st[3][2]):g}°{'N' if st[3][2] >= 0 else 'S'}")
    ax.text(.008, .03, txt, transform=ax.transAxes, fontproperties=fb, fontsize=7.6, color=INK, ha="left",
            va="bottom", zorder=10, linespacing=1.35,
            bbox={"boxstyle": "square,pad=0.45", "fc": (1, 1, 1, .92), "ec": WARM_INK, "lw": .7})
    # colour bar
    cax = fig.add_axes([.2, .08, .66, .022])
    cb = plt.colorbar(im, cax=cax, orientation="horizontal")
    t = _ticks(vmax); cb.set_ticks(t); cb.set_ticklabels([f"{x:g}".replace("-", "−") for x in t])
    cb.outline.set_edgecolor("#888"); cb.outline.set_linewidth(.6)
    for tl in cax.get_xticklabels():
        tl.set_fontproperties(fb); tl.set_color(MUTED); tl.set_fontsize(8.5)
    cold, warm = GLOBAL_KEY[kind]
    fig.text(.2, .012, cold, fontproperties=fb, fontsize=8, color=COLD_INK, ha="left", va="bottom")
    fig.text(.86, .012, warm, fontproperties=fb, fontsize=8, color=WARM_INK, ha="right", va="bottom")
    fig.text(.53, .012, GLOBAL_UNITS.get(kind, "Units: dimensionless"), fontproperties=fb, fontsize=8, color=MUTED, ha="center", va="bottom")
    _save(fig, path)
    plt.close(fig)


def _cstats(c):
    """the figures of his box over 45 N .. 45 S: warm-event coverage, band mean, warm and cold peaks (lon E, lat)"""
    la = np.arange(45, -46, -1.0)
    b = c[45:136]
    w = np.cos(np.radians(la))[:, None] * np.ones_like(b)
    jx, ix = np.unravel_index(np.argmax(b), b.shape)
    jn, i_n = np.unravel_index(np.argmin(b), b.shape)
    return {"cov": round(100 * float((w * (b > 0)).sum() / w.sum())), "mean": round(float((w * b).sum() / w.sum()), 2),
            "max": [round(float(b[jx, ix]), 1), int(ix), float(la[jx])], "min": [round(float(b[jn, i_n]), 1), int(i_n), float(la[jn])]}


def _gstats(a, la):
    """(share above zero %, area mean, (max, lon, lat), (min, lon, lat)) over the drawn band"""
    w = np.cos(np.radians(la))[:, None] * np.ones_like(a)
    frac = round(100 * float((w * (a > 0)).sum() / w.sum()))
    mean = float((w * a).sum() / w.sum())
    jx, ix = np.unravel_index(np.argmax(a), a.shape)
    jn, i_n = np.unravel_index(np.argmin(a), a.shape)
    return frac, mean, (float(a[jx, ix]), int(ix), float(la[jx])), (float(a[jn, i_n]), int(i_n), float(la[jn]))


def stats_global(i):
    """the figures Dr. Khalid writes in the corner of his maps, over 45 N .. 45 S: the share of the band in a warm event
    (index above zero), the band mean, the warmest and the coldest point with their places"""
    la = np.linspace(45, -45, i.shape[0])
    w = np.cos(np.radians(la))[:, None] * np.ones_like(i)
    jx, ix = np.unravel_index(np.argmax(i), i.shape)
    jn, i_n = np.unravel_index(np.argmin(i), i.shape)
    return {"cov": round(100 * float((w * (i > 0)).sum() / w.sum())), "mean": round(float((w * i).sum() / w.sum()), 2),
            "max": [round(float(i[jx, ix]), 1), int(ix), round(float(la[jx]))],
            "min": [round(float(i[jn, i_n]), 1), int(i_n), round(float(la[jn]))],
            "pool": round(box_mean(i), 2)}


_RMASK = {}


def region_means(i):
    """the index over each region of the Kingdom: mean of the 1 degree cells inside it (Kingdom test, 383 days)"""
    if not _RMASK:
        import sa_geo as G
        regs = G.regions()
        la = np.arange(45, -46, -1.0)
        J = [j for j in range(91) if 15 <= la[j] <= 33]
        LA, LO = np.meshgrid(la[J], np.arange(34.0, 57.0), indexing="ij")
        r = np.array(G.region_of_points(regs, LA.ravel(), LO.ravel())).reshape(LA.shape)
        for q, rg in enumerate(regs):
            if (r == q).any():
                _RMASK[rg["name"]] = (J, r == q)
    return {nm: round(float(i[J][:, 34:57][m].mean()), 2) for nm, (J, m) in _RMASK.items()}


def boxes(i, ps):
    """the boxes of the test: Makkah's low ground and Tihama (cells 19-22 N, 39-41 E below about 700 m), and the Taif
    plateau with the Al-Hada and Ash-Shafa edges (cells 20-22 N, 40-42 E above it)"""
    jj, ii = slice(45 - 22, 45 - 19 + 1), slice(39, 42)
    m = ps[jj, ii] >= 93000
    low = round(float(np.mean(i[jj, ii][m])), 2) if m.any() else None
    jj, ii = slice(45 - 22, 45 - 20 + 1), slice(40, 43)
    m = ps[jj, ii] < 93000
    high = round(float(np.mean(i[jj, ii][m])), 2) if m.any() else None
    return low, high


# ------------------------------------------------------------------ drawing
# The look (Fahad, 22 Nov 2026, after the global "Warm/Cold Event index (2m/800hPa)" maps Dr. Khalid shares): cream
# paper, a smooth blue-white-red shading (dark navy cold .. dark red warm), white 800 hPa streamlines with a grid of
# white dots, thin black coasts, a light grid, the four MJO sectors along the top, the title strip above the map, the
# figures of the day in a box under it and the colour bar centred at the bottom. Style only: the numbers are unchanged.
PAPER, INK, MUTED, GRID = "#faf8f3", "#1d1d1d", "#6b6b6b", "#c9c4b8"
COLD_INK, WARM_INK = "#3b6aa8", "#c0392b"
PALETTE = ["#13305e", "#2a568f", "#5a88c0", "#9dbbdc", "#d3e0ec", "#f6f2e9",
           "#f4dcb0", "#eeb06c", "#e07f3d", "#c4512a", "#982519", "#5e0c10"]
SECTORS = [(45, "MJO east sector 1", COLD_INK), (135, "MJO east sector 2", COLD_INK),
           (225, "MJO west sector 1", WARM_INK), (315, "MJO west sector 2", WARM_INK)]
UP = 4                      # display only: the 1 degree field is drawn smooth at a quarter degree


def _fonts():
    from matplotlib import font_manager as fm
    return (fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-SemiBold.ttf")),
            fm.FontProperties(fname=os.path.join(HERE, "fonts", "IBMPlexSansArabic-Bold.ttf")))


def _when(valid):
    """English on the pictures (Fahad, 29 Nov 2026)"""
    mk = valid + timedelta(hours=3)
    return f"{mk:%a %b} {mk.day}, {mk.year}, 15:00 Makkah time"


def _n(x):
    return str(x).replace("-", "−")


def _sn(x, nd=1):
    """a signed number with a true minus"""
    return _n(f"{x:.{nd}f}")


def _lon_ar(lo):
    lo = lo % 360
    if lo == 0 or lo == 180:
        return f"{int(lo)}°"
    return f"{int(lo if lo < 180 else 360 - lo)}°" + ("E" if lo < 180 else "W")


def _lat_ar(la):
    if la == 0:
        return "Equator"
    return f"{int(abs(la))}°" + ("N" if la > 0 else "S")


def _cmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list("lwscorp", PALETTE, N=512)


def _hires(a):
    """smooth display copy of a (rows 45 N .. 45 S, columns 0 .. 359 E): cubic, wrapped in longitude"""
    from scipy.ndimage import zoom
    p = np.concatenate([a[:, -3:], a, a[:, :3]], axis=1)
    z = zoom(np.nan_to_num(p), UP, order=3)
    return z[:, 3 * UP:3 * UP + a.shape[1] * UP]


def _map(fig, rect, fp, fb):
    """a cartopy map 0 .. 360 (centred on 180) by 45 N .. 45 S on cream paper, with grid, labels and sector boxes"""
    import cartopy.crs as ccrs
    ax = fig.add_axes(rect, projection=ccrs.PlateCarree(central_longitude=180))
    ax.set_extent([0.01, 359.99, -45, 45], ccrs.PlateCarree())
    ax.set_facecolor(PAPER)
    for s in ax.spines.values():
        s.set_edgecolor("#bdb7aa"); s.set_linewidth(.8)
    P = ccrs.PlateCarree()
    for la in (-30, 30):
        ax.plot([0, 360], [la, la], color=GRID, lw=.6, transform=P, zorder=4)
    ax.plot([0, 360], [0, 0], color="#555", lw=.8, transform=P, zorder=4)
    for lo in (90, 180, 270):
        ax.plot([lo, lo], [-45, 45], color="#9a958a", lw=.6, ls=(0, (4, 3)), transform=P, zorder=4)
    for lo in (60, 120, 240, 300):
        ax.plot([lo, lo], [-45, 45], color=GRID, lw=.4, alpha=.6, transform=P, zorder=4)
    for la in (45, 30, 0, -30, -45):
        ax.text(-.006, (la + 45) / 90, _lat_ar(la), transform=ax.transAxes, ha="right", va="center",
                fontproperties=fb, fontsize=9.5, color=MUTED)
    for lo in range(0, 361, 60):
        ax.text(lo / 360, -.025, _lon_ar(lo), transform=ax.transAxes, ha="center", va="top",
                fontproperties=fb, fontsize=9.5, color=MUTED)
        ax.plot([lo / 360] * 2, [0, -.012], color="#9a958a", lw=.8, transform=ax.transAxes, clip_on=False)
    for lo, name, c in SECTORS:
        ax.text(lo / 360, .975, name, transform=ax.transAxes, ha="center", va="top", fontproperties=fb,
                fontsize=8.5, color=c, zorder=9,
                bbox={"boxstyle": "square,pad=0.25", "fc": (1, 1, 1, .78), "ec": c, "lw": .7})
    return ax


def _shade(ax, a, vmax):
    import cartopy.crs as ccrs
    from matplotlib.colors import Normalize
    im = ax.imshow(np.clip(_hires(a), -vmax, vmax), extent=(-180, 180, -45 - .5, 45 + .5), origin="upper",
                   transform=ccrs.PlateCarree(central_longitude=180), cmap=_cmap(),
                   norm=Normalize(-vmax, vmax), interpolation="bilinear", zorder=0)
    return im


def _flow(ax, u, v):
    """white 800 hPa streamlines (thicker where faster) and a grid of white dots, in the map's own coordinates"""
    from matplotlib.axes import Axes
    lat = np.linspace(45, -45, u.shape[0])
    xs = np.arange(u.shape[1], dtype=float) - 180.0
    uu, vv = u[::-1], v[::-1]
    spd = np.hypot(uu, vv)
    lw = np.clip(.45 + 1.9 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .45, 2.3)
    Axes.streamplot(ax, xs, lat[::-1], uu, vv, density=(6.5, 1.9), color=(1, 1, 1, .9), linewidth=lw,
                    arrowsize=.45, arrowstyle="-", minlength=.12, zorder=2)
    gx, gy = np.meshgrid(np.arange(-178.0, 180, 4), np.arange(-43.0, 45, 4))
    Axes.scatter(ax, gx.ravel(), gy.ravel(), s=3.2, c="white", alpha=.95, linewidths=0, zorder=2)


def _coasts(ax):
    ax.coastlines("50m", lw=.55, color="#111", zorder=5)


def _title(fig, y, line1, line2, fp, fb):
    fig.text(.985, y, line1, fontproperties=fb, fontsize=16.5, color=INK, ha="right", va="top")
    fig.text(.015, y - .004, line2, fontproperties=fp, fontsize=11, color=MUTED, ha="left", va="top")


def _stats(fig, x, y, lines, edge, fp):
    fig.text(x, y, "\n".join(lines), fontproperties=fp, fontsize=10, color=INK, ha="left", va="top", linespacing=1.5,
             bbox={"boxstyle": "square,pad=0.45", "fc": "white", "ec": edge, "lw": .8})


def _cbar(fig, im, rect, ticks, cold, warm, fp, fb):
    import matplotlib.pyplot as plt
    cax = fig.add_axes(rect)
    cb = plt.colorbar(im, cax=cax, orientation="horizontal")
    cb.set_ticks(ticks)
    cb.set_ticklabels([_n(f"{t:g}") for t in ticks])
    cb.outline.set_edgecolor("#888"); cb.outline.set_linewidth(.6)
    cax.tick_params(length=3, color="#888")
    for t in cax.get_xticklabels():
        t.set_fontproperties(fb); t.set_color(MUTED); t.set_fontsize(9.5)
    x0, x1 = rect[0], rect[0] + rect[2]
    yl = rect[1] - .36 / fig.get_figheight()
    fig.text(x0, yl, cold, fontproperties=fb, fontsize=9.5, color=COLD_INK, ha="left", va="top")
    fig.text(x1, yl, warm, fontproperties=fb, fontsize=9.5, color=WARM_INK, ha="right", va="top")
    fig.text((x0 + x1) / 2, yl, "no unit", fontproperties=fb, fontsize=9.5, color=MUTED, ha="center", va="top")


def _save(fig, path):
    """save, then pack to 256 colours (dithered): a third of the size, no visible change (the page loads one per day)"""
    fig.savefig(path, facecolor=PAPER)
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG).save(path, optimize=True)
    except Exception:  # noqa: BLE001
        pass


def _ticks(vmax):
    step = next(s for s in (.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 250, 500, 1000) if vmax / s <= 3.2)
    k = int(vmax // step)
    return [step * j for j in range(-k, k + 1)]


def _extremes(a):
    """(fraction of the area above zero, area-weighted mean, (max, lon, lat), (min, lon, lat)) over 45 N .. 45 S"""
    lat = np.linspace(45, -45, a.shape[0])
    w = np.cos(np.radians(lat))[:, None] * np.ones_like(a)
    ok = np.isfinite(a)
    frac = float((w * (a > 0))[ok].sum() / w[ok].sum())
    mean = float((w * a)[ok].sum() / w[ok].sum())
    jx, ix = np.unravel_index(np.nanargmax(a), a.shape)
    jn, i_n = np.unravel_index(np.nanargmin(a), a.shape)
    return frac, mean, (float(a[jx, ix]), ix, lat[jx]), (float(a[jn, i_n]), i_n, lat[jn])


def _where(lo, la):
    return f"at {_lon_ar(int(lo))} {_lat_ar(int(round(la)))}"


DOMAIN = "45°N–45°S"


def _single(field, vmax, ticks, u, v, valid, path, title, stats, cold, warm, cbar_x=.45):
    """one map with its title strip above, streamlines, a stats box and the colour bar under it"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fp, fb = _fonts()
    W, H = 15, 5.9
    fig = plt.figure(figsize=(W, H), dpi=130, facecolor=PAPER)
    y = lambda inch: inch / H
    mw, mh = .9, .9 * W / 4
    _title(fig, y(H - .2), title, _when(valid) + " • GFS", fp, fb)
    b = H - .75 - mh
    ax = _map(fig, [.07, y(b), mw, y(mh)], fp, fb)
    im = _shade(ax, field, vmax)
    _flow(ax, u, v)
    _coasts(ax)
    _stats(fig, .07, y(b - .5), stats, WARM_INK, fp)
    _cbar(fig, im, [cbar_x, y(b - .62), .48, y(.13)], ticks, cold, warm, fp, fb)
    _save(fig, path)
    plt.close(fig)


# ------------------------------------------------------------------ the dark regional style (Fahad, 3 Dec 2026, after the
# phone view: the picture was wider than the card, its title and bottom line cut, the dots and streamlines too dense):
# the region around the Arabian Peninsula only, the page's dark background, the scale of mapstyle.py (see-through
# middle), no title, figures or colour bar inside the picture (the page writes the verdict line and the key), no dots,
# and the 800 hPa streamlines as their own see-through picture fig/lwf_KK.png that the page lays over the map when the
# reader asks for them.
LW_REGION = (10, 80, -5, 42)
# the page has not shown these pictures since December (cards data-sec="off"); not drawn since 30 Dec 2026, about
# 42 MB a night. True draws them again: the numbers behind them are still computed and read
DRAW_HIDDEN = False
LW_VMAX = {"lw": 6.0, "lwd": 3.0, "lwe": 150.0}
LW_LAT = np.linspace(45, -45, J1 - J0)
LW_LON = np.arange(0, 360, 1.0)


def _dark(field, kind, path):
    import mapstyle
    fig, ax = mapstyle.frame(LW_REGION)
    mapstyle.shade(ax, field, LW_LAT, LW_LON, LW_VMAX[kind], mapstyle.DIV_NARROW)
    mapstyle.overlay(ax)
    mapstyle.save(fig, path)


def draw_flow(u, v, path):
    """the 800 hPa streamlines alone on a see-through picture of the same frame (the page's «خطوط الرياح» button)"""
    import mapstyle
    import cartopy.crs as ccrs
    fig, ax = mapstyle.frame(LW_REGION, base=False)
    w, e, s, n = LW_REGION
    j = (LW_LAT >= s - 3) & (LW_LAT <= n + 3)
    i = (LW_LON >= w - 3) & (LW_LON <= e + 3)
    la, lo = LW_LAT[j][::-1], LW_LON[i]
    uu, vv = u[np.ix_(j, i)][::-1], v[np.ix_(j, i)][::-1]
    spd = np.hypot(uu, vv)
    lw = np.clip(.5 + 1.4 * spd / max(float(np.nanpercentile(spd, 98)), 1e-6), .5, 1.9)
    ax.streamplot(lo, la, uu, vv, density=(1.3, 1.05), color=(0.1, 0.1, 0.1, .6) if mapstyle.LIGHT else (1, 1, 1, .66), linewidth=lw, arrowsize=.9,
                  minlength=.18, transform=ccrs.PlateCarree(), zorder=3)
    ax.set_extent([w, e, s, n], crs=ccrs.PlateCarree())
    mapstyle.save(fig, path, transparent=True)


def draw(i, u, v, valid, path):
    """the index alone (fig/lw_KK.png) and its streamlines (fig/lwf_KK.png)"""
    _dark(i, "lw", path)
    try:
        draw_flow(u, v, os.path.join(os.path.dirname(path), os.path.basename(path).replace("lw_", "lwf_", 1)))
    except Exception as e:  # noqa: BLE001
        print("lowwarm flow picture failed:", repr(e), flush=True)


def draw_energy(ep, u, v, valid, path):
    """the convective energy of the event: the index times the square root of CAPE (fig/lwe_KK.png; Fahad, 25 Nov 2026:
    the index and the energy each in its own tab and map)"""
    _dark(ep, "lwe", path)


def draw_change(di, u, v, valid, path):
    _dark(di, "lwd", path)


def legends():
    """the page's colour keys of the three maps (English, Fahad 29 Nov 2026)"""
    import mapstyle
    st = [{"p": p, "c": c} for p, c in mapstyle.stops(mapstyle.DIV_NARROW)]
    return {"lw": {"label": "Low-level warm / cold event index (2 m and 800 hPa)", "unit": "", "vmin": -6, "vmax": 6,
                   "ticks": [-6, -3, 0, 3, 6], "stops": st, "lo": "Cold: convection suppressed", "hi": "Warm: deep convection primed"},
            "lwd": {"label": "24-hour change of the index", "unit": "", "vmin": -3, "vmax": 3, "ticks": [-3, -2, -1, 0, 1, 2, 3],
                    "stops": st, "lo": "Toward cold", "hi": "Toward warm"},
            "lwG": {"label": "Warm / cold event index, 45°N–45°S", "unit": "", "vmin": -10, "vmax": 10,
                    "ticks": [-10, -5, 0, 5, 10], "stops": st, "lo": "Cold: convection suppressed", "hi": "Warm: deep convection primed"},
            "lwGd": {"label": "24-hour change of the index, 45°N–45°S", "unit": "", "vmin": -5, "vmax": 5,
                     "ticks": [-5, -2.5, 0, 2.5, 5], "stops": st, "lo": "Toward cold", "hi": "Toward warm"},
            "lwg": {"label": "7-day change of the index, 45°N–45°S", "unit": "", "vmin": -7, "vmax": 7,
                    "ticks": [-7, -3.5, 0, 3.5, 7], "stops": st, "lo": "Cold event advancing", "hi": "Warm event advancing"},
            "lwe": {"label": "Convective energy: index × √CAPE", "unit": "", "vmin": -150, "vmax": 150,
                    "ticks": [-150, -75, 0, 75, 150], "stops": st, "lo": "Suppressed", "hi": "Warm with high energy"}}
