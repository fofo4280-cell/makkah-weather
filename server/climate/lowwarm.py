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
          ("cape", r":CAPE:180-0 mb above ground:")]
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


def run(gfs_fields, cycle, days, fig_dir, log=print):
    C = {k: v.astype(np.float32) for k, v in np.load(os.path.join(HERE, "lw_clim.npz")).items()}
    t0 = datetime.strptime(cycle, "%Y%m%d%H").replace(tzinfo=timezone.utc)
    out_days, box, hbox, prev, regs = [], [], [], None, {}
    first = days[0] - timedelta(days=1)
    IF, UV, UPAST = {}, {}, {}          # the index per day, for the weekly change over the warm pool (pool_week)
    try:
        pi, pu, pw = past_index(gfs_fields, days[0], C, log)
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
        f = {n: a[J0:J1] for n, a in f.items()}
        i = index(f, d, C)
        IF[d], UV[d] = i, (f["u8"], f["v8"])
        if k == 0:
            prev = i
            continue
        ep = i * np.sqrt(np.maximum(f["cape"], 0))
        kk = f"{k - 1:02d}"
        draw(i, f["u8"], f["v8"], valid, os.path.join(fig_dir, f"lw_{kk}.png"))
        draw_energy(ep, f["u8"], f["v8"], valid, os.path.join(fig_dir, f"lwe_{kk}.png"))
        if prev is not None:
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
    pool = None
    try:
        pool = pool_week(IF, UV, [_d(x) for x in out_days], fig_dir, log, UP=UPAST)
    except Exception as e:  # noqa: BLE001
        log("lowwarm pool week failed:", repr(e))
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


U_BOX = (50, 100, -10, 10)              # the equatorial Indian Ocean wind at 800 hPa (Dr. Khalid's strip)
U_EAST, U_WEST = -0.74, 0.92            # terciles Nov-Apr, ERA5 850 hPa 1998-2022 (3-day means)
U_TURN = -0.85                          # a week's turn toward easterly: lowest third of the 7-day change
# Test (ERA5 1998-2022, Kingdom wet weeks, base 33 %): easterly third -> wet week 3 days later 43 % against 22 % for the
# westerly third (inside the supportive MJO phases 51 vs 19 %); turning easterly over a week -> 42 / 40 % at 3 / 7 days
# against 23 / 25 %; 14 days and more: no signal.


def io_wind(u):
    return box_mean(u, U_BOX)


def past_index(gfs_fields, day0, C, log=print):
    """the 12 UTC analyses before the first map day: the index and 800 hPa wind for 9 days, the Indian Ocean wind for 30"""
    out, uv, uo = {}, {}, {}
    for b in range(2, 31):
        d = day0 - timedelta(days=b)
        try:
            if b <= 10:
                f = gfs_fields(d.strftime("%Y%m%d") + "12", 0, res="1p00", fields=FIELDS[:7])
                f = {n: a[J0:J1] for n, a in f.items()}
                out[d] = index(f, d, C)
                uv[d] = (f["u8"], f["v8"])
            else:
                f = gfs_fields(d.strftime("%Y%m%d") + "12", 0, res="1p00", fields=FIELDS[5:6])
                uo[d] = io_wind(f["u8"][J0:J1])
        except Exception as e:  # noqa: BLE001
            log("lowwarm past", d, "failed:", repr(e))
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


def pool_week(IF, UV, days, fig_dir, log=print, UP=None):
    UP = UP or {}
    B = {d: box_mean(i) for d, i in IF.items()}
    rows = []
    for k, d in enumerate(days):
        c = week_change(B, d)
        rows.append({"d": d.isoformat(), "ch": c, "cls": pool_class(c)})
        uv = UV.get(d, (None, None))
        jobs = [("lwG", IF.get(d)), ("lwGd", IF[d] - IF[d - timedelta(days=1)] if d in IF and d - timedelta(days=1) in IF else None),
                ("lwg", IF[d] - IF[d - timedelta(days=7)] if d in IF and d - timedelta(days=7) in IF else None)]
        for kind, fld in jobs:
            if fld is None:
                continue
            try:
                draw_global(fld, kind, os.path.join(fig_dir, f"{kind}_{k:02d}.png"), *uv)
            except Exception as e:  # noqa: BLE001
                log("lowwarm global map", kind, d, "failed:", repr(e))
        if d in IF:
            rows[-1]["st"] = stats_global(IF[d])
            if d - timedelta(days=1) in IF:
                dd = IF[d] - IF[d - timedelta(days=1)]
                la = np.linspace(45, -45, dd.shape[0]); ww = np.cos(np.radians(la))[:, None] * np.ones_like(dd)
                rows[-1]["st"]["up"] = round(100 * float((ww * (dd > 0)).sum() / ww.sum()))
        if uv[0] is not None:
            rows[-1]["u"] = io_wind(uv[0])
    U = {d: io_wind(uv[0]) for d, uv in UV.items() if uv[0] is not None}
    U.update({d: x for d, x in UP.items() if d not in U})
    out = {"rows": rows, "box": list(POOL_BOX), "cool": POOL_COOL, "warm": POOL_WARM,
           "u": [[d.isoformat(), round(x, 2)] for d, x in sorted(U.items())], "u_east": U_EAST, "u_west": U_WEST}
    for r in rows:
        r["uch"] = week_change(U, _d(r["d"]))
    for k, r in enumerate(rows):
        cf = pool_conf(k, r["ch"]) if k else None
        r["conf"] = list(cf) if cf else None
    out["read"] = pool_read(rows)
    log("lowwarm pool week:", [(r["d"][5:], r["ch"], r["cls"]) for r in rows[:9]])
    return out


AR_MONTHS = MONTHS


def _ard(d):
    from report2 import ar
    return f"{ar(d.day)} {AR_MONTHS[d.month - 1]}"


def pool_read(rows):
    """the line under the map, in the report and on the tropical verdict card (Arabic)"""
    from report2 import ar
    if not rows or rows[0]["cls"] is None:
        return None
    r0, d0 = rows[0], _d(rows[0]["d"])
    c = rows[0]["cls"]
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
            t += (" والرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي شرقية" + (" وتزداد شرقيةً خلال الأسبوع" if uch is not None and uch <= U_TURN else "")
                  + "، وهذا يدعم أيضًا: تاريخيًا ٤٢٪ للأسبوع الممطر بعد ٣ إلى ٧ أيام مقابل ٢٣٪ حين تكون غربية.")
        elif uv >= U_WEST or (uch is not None and uch >= -U_TURN):
            t += (" والرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي " + ("غربية" if uv >= U_WEST else "تتحول نحو الغربية خلال الأسبوع")
                  + "، وهذا لا يدعم المطر عندنا في الأيام القليلة القادمة.")
        elif False:
            t += " والرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي غربية، وهي لا تدعم المطر عندنا في الأيام القليلة القادمة."
        else:
            t += " والرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي قريبة من المعتاد."
    if c != "cool":
        # a coming cooling is said only when its tested confidence is high or medium (never a low-confidence call)
        nx = next(((k, r) for k, r in enumerate(rows[1:11], 1) if r["cls"] == "cool" and pool_conf(k, r["ch"])), None)
        if nx:
            k, r = nx
            w, pc = pool_conf(k, r["ch"])
            t += (f" ويتوقع النموذج الأمريكي أن يتقدم الحدث البارد نحو الحوض قرابة {_ard(_d(r['d']))}، وثقة هذا التوقع "
                  f"{w}: تحقق مثله في {ar(pc)}٪ من المرات في اختبار ٢٠٢١-٢٠٢٦، فيكون الدعم المرجح بعده بثلاثة إلى سبعة أيام.")
    return t


GLOBAL_VMAX = {"lwG": 10.0, "lwGd": 5.0, "lwg": 7.0}
GLOBAL_SIGMA = 3.0                     # display smoothing in degrees (his maps are smooth planetary patterns)
SECTORS_G = ((45, "MJO east 1"), (135, "MJO east 2"), (225, "MJO west 1"), (315, "MJO west 2"))


def draw_global(field, kind, path, u=None, v=None):
    """45 N .. 45 S around the whole globe, like Dr. Khalid's maps, in two stacked halves so that it is large and clear
    on a phone card (Fahad, 11 Dec 2026: «تظهر في البطاقة وواضحة كبيرة»): top 0-180 E (Africa, the Indian Ocean, the
    Maritime Continent and the warm pool: MJO east 1 and 2), bottom 180-360 (the Pacific and the Americas: MJO west 1
    and 2). Site dark style: the field, coasts, the sectors, the warm-pool box, faint 800 hPa streamlines. English on
    the picture (Fahad, 29 Nov 2026)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    import mapstyle
    from matplotlib.colors import Normalize
    from scipy.ndimage import zoom, gaussian_filter
    pc = ccrs.PlateCarree()
    W, gap = 1400 / 200, .035
    ph = W * 90 / 180                                              # each half 2:1
    fig = plt.figure(figsize=(W, 2 * ph * (1 + gap)), dpi=200)
    fig.patch.set_facecolor(mapstyle.BG)
    vmax = GLOBAL_VMAX[kind]
    f = gaussian_filter(np.nan_to_num(field), GLOBAL_SIGMA, mode=("nearest", "wrap"))
    fine = zoom(f, 3, order=3)
    fp, fb = mapstyle.fonts()
    H = 2 * ph * (1 + gap)
    for k, (l0, l1) in enumerate(((0, 180), (180, 360))):
        prj = ccrs.PlateCarree(central_longitude=(l0 + l1) / 2)
        y0 = (1 - k) * (ph * (1 + 2 * gap)) / H if k == 0 else 0
        ax = fig.add_axes([0, y0, 1, ph / H], projection=prj)
        ax.set_extent([l0 + .01, l1 - .01, -45, 45], crs=pc)
        ax.set_facecolor(mapstyle.SEA)
        ax.add_feature(cfeature.LAND.with_scale("110m"), facecolor=mapstyle.LAND, edgecolor="none", zorder=0)
        ax.spines["geo"].set_visible(False)
        # the field's columns are 0..359 E: draw the half with a margin, in plain longitudes
        c0, c1 = max(0, l0 - 2), min(360, l1 + 2)
        part = fine[:, c0 * 3:c1 * 3]
        ax.imshow(np.clip(part, -vmax, vmax), extent=[c0 - .5, c1 - .5, -45.5, 45.5], origin="upper",
                  cmap=mapstyle.cmap(mapstyle.DIV_NARROW), norm=Normalize(-vmax, vmax), interpolation="bilinear",
                  transform=pc, zorder=1)
        if u is not None:
            la = np.linspace(45, -45, u.shape[0])[::-1]
            cols = np.arange(c0, c1) % 360
            ax.streamplot(np.arange(c0, c1, dtype=float), la, u[:, cols][::-1], v[:, cols][::-1], density=(2.4, 1.2),
                          color=(1, 1, 1, .26), linewidth=.5, arrowsize=.55, minlength=.15, transform=pc, zorder=3)
        ax.add_feature(cfeature.BORDERS.with_scale("110m"), linewidth=.35, edgecolor=mapstyle.BORDER, alpha=.6, zorder=5)
        ax.coastlines(resolution="110m", linewidth=.65, color=mapstyle.COAST, alpha=.85, zorder=5)
        mid = (l0 + l1) / 2
        ax.plot([mid, mid], [-45, 45], color=(1, 1, 1, .3), lw=.7, ls=(0, (4, 3)), transform=pc, zorder=6)
        ax.plot([l0, l1], [0, 0], color=(1, 1, 1, .22), lw=.5, transform=pc, zorder=6)
        for lo, name in SECTORS_G:
            if l0 <= lo < l1:
                ax.text(lo, 43, name, color=(1, 1, 1, .85), fontsize=9, ha="center", va="top", transform=pc, zorder=9,
                        fontproperties=fb, bbox={"boxstyle": "round,pad=0.25", "fc": (0, 0, 0, .4), "ec": "none"})
        for lo in range(l0 + 30, l1, 30):
            lab = f"{lo}°E" if lo < 180 else ("180°" if lo == 180 else f"{360 - lo}°W")
            ax.text(lo + 1, -44, lab, color=mapstyle.MUTED, fontsize=7.5, ha="left", va="bottom", transform=pc,
                    zorder=9, fontproperties=fp)
        for la_ in (30, -30):
            ax.text(l0 + 1, la_, f"{abs(la_)}°{'N' if la_ > 0 else 'S'}", color=mapstyle.MUTED, fontsize=7.5,
                    ha="left", va="center", transform=pc, zorder=9, fontproperties=fp)
        if k == 0:
            w, e, sb, nb = POOL_BOX
            ax.plot([w, e, e, w, w], [sb, sb, nb, nb, sb], color=(1, 1, 1, .9), lw=1.1, ls=(0, (5, 3)), transform=pc,
                    zorder=8)
            ax.text(w + 1, nb + 1, "Warm-pool box", color=(1, 1, 1, .92), fontsize=8.5, transform=pc, zorder=9,
                    fontproperties=fb)
    mapstyle.save(fig, path)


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
    step = next(s for s in (.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100) if vmax / s <= 3.2)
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
    ax.streamplot(lo, la, uu, vv, density=(1.3, 1.05), color=(1, 1, 1, .66), linewidth=lw, arrowsize=.9,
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
