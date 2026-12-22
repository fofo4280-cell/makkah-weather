"""Five summary charts, one per tab of the oscillation page (Fahad, 29 Nov 2026: «اهنئك أبدعت ،، أضفها», after the
previews in the thread «نماذج أولية لأفكار التبويبات الجديدة»; same spirit as the collision timeline chart):

  humcol.png     «الرطوبة»        the humidity column over Makkah, Jeddah and Taif, ground to 500 hPa, every 3 hours
                                 (ECMWF relative humidity, the moisture reference Nov-Apr; levels under the ground left out)
  rivtt.png      «النهر الجوي»     a train-board timetable: when the river (IVT) reaches each western city, its peak and
                                 how long it stays (ECMWF q, u, v at 925/850/700/500 hPa over the ground, every 6 hours)
  convclock.png  «الحمل الحراري»   a 24-hour dial per zone: rings = days, wedges = 3-hour frames, colour = the engine's
                                 frame score (moisture and lift in the same frame, engine.py), first 5 days
  fertility.png  «طور التذبذب»    one fertility index 0..100 per day for 15 days: five big-picture components stacked
                                 (warm event, MJO signal, moisture, trough, Rossby from bigreport.strength, each
                                 0..1 -> 20 points), the engine's hourly
                                 reading (top quarter of zone-days x 20) as a line over the first 5 days, wave windows
  yesterday.png  «التقرير»        yesterday between forecast and reality: the zone calls of the midnight report (lead 0,
                                 verif.json zf) beside the observed satellite rain (obsz, PDIR-Now), hit / missed /
                                 false alarm / correct dry, and the 3-hour timing of each zone

run(st, out, cycle, day0) draws what it can (each chart on its own; a failure is logged and skipped) and returns
{"name": version} for mjo.json["tabx"]; the page shows a card only for a listed chart.
Charts carry English data text and Arabic place names (Fahad 29 Nov 2026); the site's soft name mark via figures.
"""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

import numpy as np

BG, INK, MUTED, GRID = "#0c1118", "#e8ecf1", "#9aa4b1", "#1f2833"
SHORT = {"jeddah_makkah": "جدة ومكة", "taif": "الطائف", "sea_s": "البحر مقابل جدة", "qunf": "القنفذة",
         "asir": "عسير والباحة", "jazan": "جازان", "madinah": "المدينة", "c_madinah": "ساحل ينبع ورابغ",
         "sea_m": "البحر مقابل ينبع", "tabuk": "تبوك", "hail": "حائل", "riyadh": "الرياض", "eastern": "الشرقية",
         "qassim": "القصيم", "jouf": "الجوف", "nb": "الحدود الشمالية", "bisha": "بيشة", "najran": "نجران",
         "khaybar": "خيبر", "c_tabuk": "ساحل تبوك", "sea_n": "شمال البحر الأحمر", "duba": "ضباء", "tayma": "تيماء",
         "hafr": "حفر الباطن", "ahsa": "الأحساء", "gulf": "الخليج", "kharj": "الخرج", "majmaah": "المجمعة",
         "dawasir": "وادي الدواسر", "sharurah": "شرورة", "jumum": "الجموم"}
PTS = {"makkah": (21.42, 39.83), "jeddah": (21.54, 39.17), "taif": (21.27, 40.42), "jazan": (16.89, 42.55),
       "abha": (18.22, 42.50), "baha": (20.01, 41.47), "qunf": (19.13, 41.08), "lith": (20.15, 40.27),
       "rabigh": (22.80, 39.03), "madinah": (24.47, 39.61), "yanbu": (24.09, 38.06), "khulais": (22.15, 39.32),
       # the rest of the Kingdom for the river timetable's other buttons (Fahad, 2 Dec 2026: «النهر عندما يمر احد مدن
       # الوسطى»): same ECMWF fields, only more points read from them
       "riyadh": (24.71, 46.68), "kharj": (24.15, 47.31), "majmaah": (25.90, 45.35), "buraidah": (26.33, 43.97),
       "dawasir": (20.47, 44.78), "hail": (27.52, 41.69), "tabuk": (28.38, 36.57), "sakaka": (29.97, 40.21),
       "arar": (30.98, 41.04), "hafar": (28.43, 45.97), "dammam": (26.43, 50.10), "ahsa": (25.38, 49.59),
       "najran": (17.49, 44.13), "sharurah": (17.47, 47.11),
       # the southwest highlands and their coasts for the humidity column (Fahad, 4 Dec 2026: «ناقص الجنوب الغربي
       # المرتفعات بسواحلها»), plus a second town where a region had one
       "khamis": (18.30, 42.73), "namas": (19.12, 42.13), "muhayil": (18.55, 42.05), "rijal": (18.21, 42.27),
       "birk": (18.21, 41.54), "bisha": (19.99, 42.60), "baljurashi": (19.86, 41.57), "mikhwah": (19.77, 41.44),
       "sabya": (17.15, 42.63), "abuarish": (16.97, 42.83), "fifa": (17.26, 43.10), "ula": (26.61, 37.92),
       "duba": (27.35, 35.69), "unaizah": (26.09, 43.99), "qurayyat": (31.33, 37.34), "rafha": (29.63, 43.50),
       # Makkah region's high edges and valleys beside its cities (Fahad, 4 Dec 2026)
       "hada": (21.36, 40.29), "shafa": (21.07, 40.35), "sail": (21.63, 40.42), "rahat": (22.03, 40.06),
       "kamil": (22.23, 39.94),
       # Wadi Fatimah between Makkah and Jeddah (Fahad, 5 Dec 2026: «لم تضف الجموم لخريطة عمود الرطوبة»)
       "jumum": (21.62, 39.70)}
# the humidity column's two-level picker (Fahad, 4 Dec 2026: «قسمها الى مناطق ... المناطق الى مدن»): the Kingdom's
# administrative regions first, then the towns inside each, highlands and coasts together in their own region
HUM_REG = [("مكة المكرمة", [("makkah", "مكة"), ("jeddah", "جدة"), ("jumum", "الجموم"), ("taif", "الطائف"), ("rabigh", "رابغ"),
                            ("khulais", "خليص"), ("lith", "الليث"), ("qunf", "القنفذة"), ("hada", "الهدا"),
                            ("shafa", "الشفا"), ("sail", "السيل"), ("rahat", "رهاط"), ("kamil", "الكامل")]),
           ("المدينة المنورة", [("madinah", "المدينة"), ("yanbu", "ينبع"), ("ula", "العلا")]),
           ("الباحة", [("baha", "الباحة"), ("baljurashi", "بلجرشي"), ("mikhwah", "المخواة")]),
           ("عسير", [("abha", "أبها"), ("khamis", "خميس مشيط"), ("namas", "النماص"), ("bisha", "بيشة"),
                     ("rijal", "رجال ألمع"), ("muhayil", "محايل"), ("birk", "البرك")]),
           ("جازان", [("jazan", "جازان"), ("sabya", "صبيا"), ("abuarish", "أبو عريش"), ("fifa", "فيفاء")]),
           ("نجران", [("najran", "نجران"), ("sharurah", "شرورة")]),
           ("الرياض", [("riyadh", "الرياض"), ("kharj", "الخرج"), ("majmaah", "المجمعة"), ("dawasir", "وادي الدواسر")]),
           ("القصيم", [("buraidah", "بريدة"), ("unaizah", "عنيزة")]),
           ("الشرقية", [("dammam", "الدمام"), ("ahsa", "الأحساء"), ("hafar", "حفر الباطن")]),
           ("حائل", [("hail", "حائل")]),
           ("تبوك", [("tabuk", "تبوك"), ("duba", "ضباء")]),
           ("الجوف", [("sakaka", "سكاكا"), ("qurayyat", "القريات")]),
           ("الحدود الشمالية", [("arar", "عرعر"), ("rafha", "رفحاء")])]
HUM = ["1000", "925", "850", "700", "600", "500"]
IVT_L = ["925", "850", "700", "500"]


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import figures as F
    F._geo_hook()
    plt.rcParams.update({"font.family": F._ar_font(), "axes.unicode_minus": False})
    return plt


def _style(ax):
    ax.set_facecolor(BG)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)


def _hr(t):
    return f"{t.hour % 12 or 12}{'a' if t.hour < 12 else 'p'}"


# ------------------------------------------------------------------ ECMWF point columns
def ec_points(cycle, day0, log=print, hum=True):
    """{"t0": Makkah time of step 0, "hum": steps, "ivt": steps, "v": {"fh|par|lev": {point: value}}} from ECMWF open
    data (the IFS run the nightly maps use: ecmwf.ALIAS of the GFS cycle); steps from Makkah midnight of day0"""
    import pygrib
    import ecmwf as E
    t_c = datetime.strptime(cycle, "%Y%m%d%H")
    f0 = int((datetime(day0.year, day0.month, day0.day) - timedelta(hours=3) - t_c).total_seconds() // 3600)
    have = set(E.steps(cycle))
    hum = [f for f in range(f0, f0 + 72, 3) if f in have] if hum else []   # hum=False: the river timetable alone
    ivt = [f for f in range(f0, f0 + 126, 6) if f in have]
    # the river timetable comes from ICON first (Fahad, 19 Dec 2026: the rivers from the German model alone), so the
    # ECMWF reads skip the river fields when ICON has them; and a slow ECMWF night no longer takes the timetable with
    # it (17-19 Dec 2026: «ECMWF columns failed» dropped both the humidity column and the timetable from the page)
    got, src = {}, "ecmwf"
    try:
        import icon
        if icon.prepare(cycle, log) and all(icon.covers(cycle, f) for f in ivt):
            name = {"q": "QV", "u": "U", "v": "V", "sp": "PS"}
            icon.prefetch(cycle, ivt, [("PS", "")] + [(p_, str(l)) for p_ in ("T", "RELHUM", "U", "V") for l in IVT_L])
            for f in ivt:
                for p_, l in [("sp", "")] + [(p_, l) for p_ in ("q", "u", "v") for l in IVT_L]:
                    a = icon.field(cycle, f, name[p_], str(l) if l != "" else "")
                    got["%d|%s|%s" % (f, p_, l)] = {k: float(a[int(round((90 - y) / 0.25)), int(round((x % 360) / 0.25)) % 1440])
                                                   for k, (y, x) in PTS.items()}
            src = "icon"
            log("tabx: river timetable from ICON", len(got), "fields", flush=True)
    except Exception as e:  # noqa: BLE001
        got, src = {}, "ecmwf"
        log("tabx: ICON timetable failed, ECMWF used", repr(e)[:120], flush=True)
    riv = set() if src == "icon" else {(f, p, l) for f in ivt for p in ("q", "u", "v") for l in IVT_L} | {(f, "sp", "") for f in ivt}
    hjobs = {(f, "r", l) for f in hum for l in HUM} | {(f, "sp", "") for f in hum}
    jobs = sorted(hjobs | riv)
    idx = {}

    def index(f):
        for k in range(6):
            try:
                idx[f] = E._index(cycle, f)
                return
            except Exception:  # noqa: BLE001
                time.sleep(2 + 2 * k)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(index, sorted({j[0] for j in jobs})))

    deadline = time.time() + 12 * 60       # the nightly run must not wait on a slow ECMWF server

    def one(j):
        f, par, lev = j
        if time.time() > deadline:
            return j, None
        try:
            it = next(x for x in idx[f] if x["param"] == par and x.get("levelist", "") == lev)
            g = pygrib.fromstring(E._get(E._url(cycle, f) + ".grib2", (it["_offset"], it["_offset"] + it["_length"] - 1)))
            a = g.values
            la, lo = g.latlons()
            la1, lo1 = la[:, 0], lo[0, :]
            return j, {k: float(a[int(np.argmin(abs(la1 - y))), int(np.argmin(abs(((lo1 - x) + 180) % 360 - 180)))])
                       for k, (y, x) in PTS.items()}
        except Exception as e:  # noqa: BLE001
            return j, None

    v, ts = {}, time.time()
    with ThreadPoolExecutor(6) as ex:
        for j, r in ex.map(one, jobs):
            if r:
                v["%d|%s|%s" % j] = r
    log("tabx: ECMWF columns", len(v), "of", len(jobs), "fields in", int(time.time() - ts), "s", flush=True)
    hum_ok = sum(("%d|%s|%s" % j) in v for j in hjobs) >= 0.9 * len(hjobs)
    riv_ok = src == "icon" or sum(("%d|%s|%s" % j) in v for j in riv) >= 0.9 * len(riv)
    if not hum_ok and not riv_ok:
        raise RuntimeError(f"only {len(v)} of {len(jobs)} ECMWF fields")
    if src == "icon":
        v.update(got)       # ICON's surface pressure for the river steps; the humidity steps keep ECMWF's
    return {"t0": t_c + timedelta(hours=3), "hum": hum, "ivt": ivt, "v": v, "ec": E.ALIAS.get(cycle, (cycle, 0))[0],
            "ivt_src": src, "cycle": cycle, "hum_ok": hum_ok, "riv_ok": riv_ok}


def draw_humcol(C, path):
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap, BoundaryNorm
    t0, steps, V = C["t0"], C["hum"], C["v"]
    LEV = [int(l) for l in HUM]
    cm = LinearSegmentedColormap.from_list("rh", ["#2a1d14", "#5a3d22", "#3b4a4a", "#2f6f8f", "#3fb8a6", "#9be3c9"])
    bounds = [0, 20, 30, 40, 50, 60, 70, 80, 90, 101]
    norm = BoundaryNorm(bounds, cm.N)
    fig, axs = plt.subplots(3, 1, figsize=(7.6, 7.4), dpi=180, sharex=True)
    fig.patch.set_facecolor(BG)
    x = np.arange(len(steps))
    yy = np.arange(len(LEV))
    for ax, (k, name) in zip(axs, (("makkah", "مكة"), ("jeddah", "جدة"), ("taif", "الطائف"))):
        _style(ax)
        sp = [V[f"{s}|sp|"][k] / 100 for s in steps if f"{s}|sp|" in V]
        psfc = float(np.median(sp)) if sp else 1013.0
        A = np.full((len(LEV), len(steps)), np.nan)
        for j, s in enumerate(steps):
            for i, l in enumerate(LEV):
                r = V.get(f"{s}|r|{l}")
                if r and l <= psfc + 5:
                    A[i, j] = r[k]
        ax.pcolormesh(np.r_[x - .5, x[-1] + .5], np.r_[yy - .5, yy[-1] + .5], A, cmap=cm, norm=norm, shading="flat")
        ax.contour(x, yy, np.nan_to_num(A, nan=0), levels=[85], colors="#ffffff", linewidths=.9)
        ax.set_yticks(yy)
        ax.set_yticklabels([str(l) for l in LEV], fontsize=7)
        ax.set_ylim(-.5, len(LEV) - .5)
        nb = sum(l > psfc + 5 for l in LEV)
        if nb:
            ax.axhspan(-.5, nb - .5, color="#3a2f25", alpha=.9, lw=0)
            ax.text(len(steps) - .6, (nb - 1) / 2, "below ground", ha="right", va="center", color="#9a8a76", fontsize=7)
        ax.text(len(steps) - .5, len(LEV) - .3, name, ha="right", va="bottom", clip_on=False, color="#dfe5ec",
                fontsize=12, fontweight="semibold")
        for j, s in enumerate(steps):
            if (t0 + timedelta(hours=s)).hour == 0:
                ax.axvline(j - .5, color="#56616e", lw=.8)
    axs[-1].set_xticks(x[::2])
    axs[-1].set_xticklabels([(lambda t: f"{t.day} {t:%b}\n12a" if t.hour == 0 else _hr(t))(t0 + timedelta(hours=s))
                             for s in steps[::2]], fontsize=7, color=MUTED)
    ec = C["ec"]
    fig.text(0.97, 0.965, "Humidity column: when the air saturates, ground to 500 hPa", ha="right", color="#c9d1db",
             fontsize=12.5, fontweight="semibold")
    fig.text(0.97, 0.94, f"Relative humidity %, ECMWF {int(ec[6:8])} {datetime.strptime(ec[:8], '%Y%m%d'):%b} "
             f"{ec[8:10]}Z, every 3 hours, Makkah time · white line = 85%", ha="right", color=MUTED, fontsize=7.5)
    cax = fig.add_axes([0.25, 0.035, 0.5, 0.012])
    cb = plt.colorbar(plt.cm.ScalarMappable(cmap=cm, norm=norm), cax=cax, orientation="horizontal",
                      ticks=bounds[:-1] + [100])
    cb.outline.set_visible(False)
    cax.tick_params(colors=MUTED, labelsize=7, length=0)
    fig.text(0.5, 0.055, "Pressure levels hPa (1000 at the bottom)", ha="center", color=MUTED, fontsize=7.5)
    fig.subplots_adjust(left=.13, right=.97, top=.89, bottom=.13, hspace=.28)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    # the numbers for every city the ECMWF points cover, so the page draws the column itself with city buttons
    # (Fahad, 2 Dec 2026), grouped by region (4 Dec): Makkah times, RH % per level from 1000 up (null = below the ground), and surface pressure
    cs = []
    for grp, cl in HUM_REG:
        for k, name in cl:
            sp = [V[f"{s}|sp|"][k] / 100 for s in steps if f"{s}|sp|" in V and k in V[f"{s}|sp|"]]
            psfc = float(np.median(sp)) if sp else 1013.0
            r = [[(int(round(V[f"{s}|r|{l}"][k])) if f"{s}|r|{l}" in V and k in V[f"{s}|r|{l}"] and l <= psfc + 5 else None)
                  for l in LEV] for s in steps]
            if any(x is not None for row in r for x in row):
                cs.append({"k": k, "n": name, "g": grp, "ps": int(round(psfc)), "r": r})
    return {"t": [(t0 + timedelta(hours=s)).strftime("%Y-%m-%dT%H:%M") for s in steps], "ec": ec, "lv": LEV, "c": cs}


RIV_CITY = [("madinah", "المدينة"), ("yanbu", "ينبع"), ("rabigh", "رابغ"), ("khulais", "خليص"), ("jeddah", "جدة"),
            ("makkah", "مكة"), ("taif", "الطائف"), ("lith", "الليث"), ("qunf", "القنفذة"), ("baha", "الباحة"),
            ("abha", "أبها"), ("jazan", "جازان")]
RIV_MORE = [("الوسط", [("buraidah", "بريدة"), ("majmaah", "المجمعة"), ("riyadh", "الرياض"), ("kharj", "الخرج"),
                       ("dawasir", "وادي الدواسر")]),
            ("الشمال", [("arar", "عرعر"), ("sakaka", "سكاكا"), ("tabuk", "تبوك"), ("hafar", "حفر الباطن"), ("hail", "حائل")]),
            ("الشرق والجنوب", [("dammam", "الدمام"), ("ahsa", "الأحساء"), ("najran", "نجران"), ("sharurah", "شرورة")])]
RIV_LV = [(150, "#2f6f8f", "weak"), (250, "#3fb8a6", "river"), (400, "#e0b14a", "strong"), (600, "#e0675a", "intense")]


def ivt_series(C):
    V = C["v"]

    def one(s, k):
        try:
            ps = V[f"{s}|sp|"][k] / 100
            lv = [l for l in IVT_L if int(l) <= ps]
            if len(lv) < 2:
                return np.nan
            q = [V[f"{s}|q|{l}"][k] for l in lv]
            qu = [qq * V[f"{s}|u|{l}"][k] for qq, l in zip(q, lv)]
            qv = [qq * V[f"{s}|v|{l}"][k] for qq, l in zip(q, lv)]
            p = np.array([ps] + [int(l) for l in lv]) * 100      # from the ground upward (lowest level held to it)
            fu = np.trapezoid(np.array([qu[0]] + qu), -p) / 9.81
            fv = np.trapezoid(np.array([qv[0]] + qv), -p) / 9.81
            return float(np.hypot(fu, fv))
        except KeyError:
            return np.nan
    return {k: np.array([one(s, k) for s in C["ivt"]]) for k, _ in RIV_CITY + [c for _, g in RIV_MORE for c in g]}


def draw_rivtt(C, path):
    plt = _plt()
    from matplotlib.patches import FancyBboxPatch, Patch
    V = ivt_series(C)
    T = [C["t0"] + timedelta(hours=s) for s in C["ivt"]]
    n = len(T)

    def colr(v):
        c = None
        for t, col, _ in RIV_LV:
            if v >= t:
                c = col
        return c
    fig, ax = plt.subplots(figsize=(7.8, 6.2), dpi=180)
    fig.patch.set_facecolor(BG)
    _style(ax)
    for y, (k, name) in enumerate(RIV_CITY):
        ax.axhline(y, color="#1f2833", lw=8, solid_capstyle="round", zorder=1)
        v = V[k]
        j = 0
        while j < n:
            if np.isfinite(v[j]) and v[j] >= RIV_LV[0][0]:
                a = j
                while j + 1 < n and np.isfinite(v[j + 1]) and v[j + 1] >= RIV_LV[0][0]:
                    j += 1
                b = j
                for m in range(a, b + 1):
                    ax.add_patch(FancyBboxPatch((m - .46, y - .28), .92, .56, boxstyle="round,pad=0,rounding_size=.18",
                                                fc=colr(v[m]), ec="none", zorder=3))
                pk = a + int(np.nanargmax(v[a:b + 1]))
                ta = T[a]
                ax.text(a - .55, y - .38, "already over" if a == 0 else f"{ta.day} {ta:%b} {_hr(ta)}", ha="left",
                        va="bottom", color="#c9d1db", fontsize=6.3, zorder=4)
                ax.text(b + .55, y, f"{(b - a + 1) * 6} h" if a else f"+{(b - a + 1) * 6} h", ha="left", va="center",
                        color=MUTED, fontsize=6.5, zorder=4)
                ax.text(pk, y, f"{v[pk]:.0f}", ha="center", va="center", color=BG, fontsize=6.3, fontweight="semibold",
                        zorder=5)
            j += 1
        ax.text(n + .9, y, name, ha="left", va="center", color="#dfe5ec", fontsize=10, fontweight="semibold")
    for j, t in enumerate(T):
        if t.hour == 0:
            ax.axvline(j - .5, color="#2a3440", lw=.8, zorder=0)
    ax.set_xlim(-1, n + 3.2)
    ax.set_ylim(len(RIV_CITY) - .4, -.9)
    ax.set_yticks([])
    mid = [j for j, t in enumerate(T) if t.hour == 12]
    ax.set_xticks(mid)
    ax.set_xticklabels([f"{T[j].day} {T[j]:%b}" for j in mid], fontsize=8, color=MUTED)
    ax.xaxis.tick_top()
    ax.legend(handles=[Patch(color=c, label=f"{l} ≥{t}") for t, c, l in RIV_LV], loc="lower center",
              bbox_to_anchor=(.45, -.1), ncol=4, frameon=False, fontsize=7.5, labelcolor="#c9d1db", handlelength=1.1)
    ec = C["ec"]
    fig.text(0.97, 0.965, "Atmospheric river timetable: arrival and stay over each city", ha="right", color="#c9d1db",
             fontsize=12.5, fontweight="semibold")
    if C.get("ivt_src") == "icon":       # the timetable from the German model (19 Dec 2026)
        import icon
        rtxt = icon.run_txt(C.get("cycle") or ec).replace(" run ", " ").replace(" UTC", "Z")
    else:
        rtxt = f"ECMWF {int(ec[6:8])} {datetime.strptime(ec[:8], '%Y%m%d'):%b} {ec[8:10]}Z"
    fig.text(0.97, 0.938, f"IVT kg/m/s, {rtxt}, "
             "every 6 hours, Makkah time · south at the bottom · label = arrival, number = peak, right = hours over "
             "the city", ha="right", color=MUTED, fontsize=7.2)
    fig.subplots_adjust(left=.03, right=.98, top=.86, bottom=.08)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    # the numbers too, so the page draws the timetable itself (Fahad, 2 Dec 2026): Makkah times, IVT kg/m/s per city
    return {"t": [t.strftime("%Y-%m-%dT%H:%M") for t in T], "ec": ec, "src": C.get("ivt_src", "ecmwf"),
            "lv": [t for t, _, _ in RIV_LV],
            "c": [{"k": k, "n": name, "g": grp, "v": [None if not np.isfinite(x) else int(round(float(x))) for x in V[k]]}
                  for grp, cs in [("الغرب", RIV_CITY)] + RIV_MORE for k, name in cs]}


# ------------------------------------------------------------------ from the engine and the big picture
CLOCK_GROUPS = [("الغرب", ["jeddah_makkah", "jumum", "taif", "sea_s", "qunf", "c_madinah", "sea_m", "madinah", "asir", "jazan"]),
                ("الوسط", ["qassim", "majmaah", "riyadh", "kharj", "dawasir", "bisha"]),
                ("الشمال", ["sea_n", "c_tabuk", "duba", "tabuk", "tayma", "khaybar", "hail", "jouf", "nb"]),
                ("الشرق والجنوب", ["hafr", "eastern", "gulf", "ahsa", "najran", "sharurah"])]


def extra_read(st, d, day0):
    """the display-only points of timing.EXTRA (Al-Jumum) read by the engine as a zone of their own, for the clock
    alone; [] when the night's reading has none (before 5 Dec 2026)"""
    import engine
    inp = engine.collect(st, d)
    day = next((x for x in (st.get("timing") or {}).get("days") or [] if x["d"] == d.isoformat()), None)
    if not inp or not day or not day.get("x"):
        return []
    inp = dict(inp, z=dict(day["x"]))
    return [z for z in (engine.zone_day(st, k, d, day0, inp) for k in day["x"]) if z]


def draw_clock(st, day0, path):
    import engine
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap
    days = [day0 + timedelta(k) for k in range(5)]
    rd = {d: {z["zone"]: z for z in engine.day_read(st, d, day0) + extra_read(st, d, day0)} for d in days}
    days = [d for d in days if rd[d]]
    if not days:
        raise ValueError("no 3-hourly reading")
    best = {}
    for d in days:
        for k, z in rd[d].items():
            best[k] = max(best.get(k, 0), z["S"])
    must = ["jeddah_makkah", "taif", "sea_s", "qunf"]
    rest = sorted([k for k in best if k not in must], key=lambda k: -best[k])[:8]
    zones = must + rest
    cm = LinearSegmentedColormap.from_list("e", ["#151c26", "#243a52", "#2f6f8f", "#e0b14a", "#e0675a"], N=256)
    fig = plt.figure(figsize=(7.2, 10.4), dpi=170)
    fig.patch.set_facecolor(BG)
    for n, zk in enumerate(zones):
        r, c = divmod(n, 3)
        ax = fig.add_axes([0.70 - c * 0.32, 0.705 - r * 0.205, 0.26, 0.155], projection="polar")
        ax.set_facecolor(BG)
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(-1)
        for i, d in enumerate(days):
            z = rd[d].get(zk)
            fr = {h: s for h, s, _K in (z["frames"] if z else [])}
            for h in (0, 3, 6, 9, 12, 15, 18, 21):
                ax.bar(2 * np.pi * h / 24 + np.pi / 8, 1, width=2 * np.pi / 8 * .96, bottom=1.2 + i,
                       color=cm(min(fr.get(h, 0) / 0.6, 1)), edgecolor=BG, lw=.6)
        ax.set_ylim(0, 1.3 + len(days))
        ax.set_yticks([])
        ax.set_xticks([2 * np.pi * h / 24 for h in (0, 6, 12, 18)])
        ax.set_xticklabels(["12a", "6a", "", "6p"], fontsize=6.5, color=MUTED)
        ax.tick_params(pad=-1)
        ax.grid(False)
        ax.spines["polar"].set_visible(False)
        ax.set_title(SHORT.get(zk, zk), color="#dfe5ec", fontsize=10.5, pad=6, fontweight="semibold")
        ax.text(0, 0, f"{best.get(zk, 0):.1f}", ha="center", va="center", color=INK, fontsize=8.5, fontweight="semibold")
    fig.text(0.97, 0.972, "Convection clock: when the ingredients ignite", ha="right", color="#c9d1db", fontsize=13,
             fontweight="semibold")
    fig.text(0.97, 0.952, f"Rings: inner {days[0].day} {days[0]:%b} → outer {days[-1].day} {days[-1]:%b} · wedges: 3-hour "
             "frames, Makkah time (12a = midnight) · centre: strongest day /5", ha="right", color=MUTED, fontsize=8)
    cax = fig.add_axes([0.25, 0.03, 0.5, 0.01])
    cb = plt.colorbar(plt.cm.ScalarMappable(cmap=cm, norm=plt.Normalize(0, 0.6)), cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cb.set_ticks([0, .15, .3, .45, .6])
    cb.set_ticklabels(["none", "weak", "meeting", "strong", "very strong"])
    cax.tick_params(colors=MUTED, labelsize=7.5, length=0)
    cyc = (st.get("timing") or {}).get("cycle", "")
    fig.text(0.5, 0.052, f"Frame score: moisture and lift meeting in the same 3 hours (engine, GFS {cyc[6:8]}/{cyc[4:6]} "
             f"{cyc[8:10]}Z)", ha="center", color=MUTED, fontsize=8)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    # the numbers for every zone, so the page draws the clock as a board with region buttons (Fahad, 2 Dec 2026):
    # per zone and day the 8 frame scores (Makkah 0, 3 .. 21 h), null where the reading has no frame
    allz = {}
    for d in days:
        for k in rd[d]:
            allz.setdefault(k, None)
    zs = []
    for grp, ks in CLOCK_GROUPS:
        for k in ks:
            if k not in allz:
                continue
            f = []
            for d in days:
                z = rd[d].get(k)
                fr = {h: s for h, s, _K in (z["frames"] if z else [])}
                f.append([None if h not in fr else round(float(fr[h]), 3) for h in (0, 3, 6, 9, 12, 15, 18, 21)])
            zs.append({"k": k, "n": SHORT.get(k, k), "g": grp, "b": round(float(best.get(k, 0)), 2), "f": f})
    return {"d": [d.isoformat() for d in days], "cyc": cyc, "z": zs}


# five components (Fahad, 16 Dec 2026: «الحدث الدافئ، إشارة MJO، الرطوبة، أخدود، روسبي»), stacked in his order.
# The MJO signal is ONE reading: the wheel/verdict phase strength and the isolated MJO component over the Kingdom
# (already gated by the wheel class) merged by their maximum, so it is zero outside the supportive phases and the
# tropical points are never counted twice.
FERT_DRV = [("warm", "Low-level warm event", "#d86a6a"), ("mjo", "MJO signal", "#e0b14a"),
            ("pw", "Moisture (PW)", "#3fb8a6"), ("trough", "Trough", "#6f9fd8"), ("ros", "Rossby", "#b48ad8")]


def mjo_signal(s):
    """the one MJO signal 0..1 of a bigreport.strength row"""
    return max(min(s.get("mjo", 0), 1), min(s.get("mjof", 0), 1))


def fertility(st, day0):
    """[{"d", "drv": {driver: 0..20}, "total": 0..100, "eng": 0..100 or None}] for 15 days"""
    import bigreport as R
    import engine
    out = []
    for k in range(15):
        d = day0 + timedelta(k)
        s = R.strength(st, d)
        drv, tot = {}, 0.0
        s = dict(s, mjo=mjo_signal(s))
        for key, *_ in FERT_DRV:
            v = min(min(s.get(key, 0), 1) * 20, 100 - tot)
            drv[key], tot = round(v, 1), tot + v
        e = None
        if k < 5:
            zd = engine.day_read(st, d, day0)
            if zd:
                top = sorted(zd, key=lambda z: -z["S"])[:max(5, len(zd) // 4)]
                e = round(20 * sum(z["S"] for z in top) / len(top), 1)
        out.append({"d": d.isoformat(), "drv": drv, "total": round(tot), "eng": e})
    return out


def draw_fertility(st, day0, path, rows=None):
    plt = _plt()
    rows = rows or fertility(st, day0)
    days = [date.fromisoformat(r["d"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7.6, 5.0), dpi=180)
    fig.patch.set_facecolor(BG)
    _style(ax)
    ax.grid(axis="y", color=GRID, lw=.6)
    x = np.arange(len(days))
    for w in (st.get("wave_watch") or {}).get("waves", []):
        a, b = date.fromisoformat(w["start"]), date.fromisoformat(w["end"])
        if b < days[0] or a > days[-1]:
            continue
        i, j = max(0, (a - days[0]).days), min(len(days) - 1, (b - days[0]).days)
        ax.axvspan(i - .45, j + .45, color="#ffffff", alpha=.05, lw=0)
        ax.text((i + j) / 2, 101, f"Wave {a.day}–{b.day} {a:%b}" if a != b else f"Wave {a.day} {a:%b}", ha="center",
                va="bottom", color="#c9d1db", fontsize=8)
    tot = np.zeros(len(days))
    for k, lab, col in FERT_DRV:
        v = np.array([r["drv"].get(k, 0) for r in rows])
        ax.bar(x, v, .64, bottom=tot, color=col, alpha=.88, lw=0, label=lab)
        tot += v
    for i, t in enumerate(tot):
        ax.text(i, t + 1.5, f"{t:.0f}", ha="center", va="bottom", color=INK, fontsize=8, fontweight="semibold")
    ex = [i for i, r in enumerate(rows) if r["eng"] is not None]
    if ex:
        ax.plot(ex, [rows[i]["eng"] for i in ex], color="#ffffff", lw=1.6, marker="o", ms=4.5, zorder=5,
                label="Ingredients meeting (3-hourly engine)")
        ax.axvspan(ex[-1] + .5, len(days) - .5, color="#000000", alpha=.18, lw=0)
        ax.text(ex[-1] + .6, 93, f"beyond {len(ex)} days: big picture only", color=MUTED, fontsize=7.5, va="top")
    ax.set_ylim(0, 108)
    ax.set_xlim(-.6, len(days) - .4)
    ax.set_yticks([0, 20, 40, 60, 80, 100])
    ax.set_xticks(x)
    ax.set_xticklabels([f"{d.day}\n{d:%b}" for d in days], fontsize=7.5, color=MUTED)
    for y0, y1, t in ((0, 25, "barren"), (25, 50, "weak"), (50, 75, "fertile"), (75, 100, "very fertile")):
        ax.text(len(days) - .35, (y0 + y1) / 2, t, ha="left", va="center", color="#5d6773", fontsize=7, rotation=90)
    ax.legend(loc="upper right", bbox_to_anchor=(1, 1.2), ncol=4, frameon=False, fontsize=7.5, labelcolor="#c9d1db",
              handlelength=1.1, columnspacing=.9)
    ax.set_title("Fertility index, next 15 days (0–100)", loc="right", color="#c9d1db", fontsize=12,
                 fontweight="semibold", pad=48)
    fig.subplots_adjust(left=.06, right=.96, top=.78, bottom=.1)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


# ------------------------------------------------------------------ yesterday between forecast and reality
CALLC = {1: "#2f6f8f", 2: "#e0b14a", 3: "#e0675a"}
VC = {"hit": "#3fb8a6", "miss": "#e0675a", "false": "#e0b14a"}
OBS_T = 30          # share x1000: 3 % of the zone with 1 mm or more = "it rained"
CARD_CITIES = [("مكة", 21.42, 39.83), ("المدينة", 24.47, 39.61), ("تبوك", 28.38, 36.57), ("سكاكا", 29.97, 40.2),
               ("حائل", 27.52, 41.69), ("الرياض", 24.71, 46.68), ("الدمام", 26.43, 50.1), ("أبها", 18.22, 42.5),
               ("جازان", 16.89, 42.55)]


def card_day(vl, day0):
    """the latest day before day0 with the observed zones and a lead-0 (or the shortest) zone forecast"""
    for d in sorted((vl.get("obsz") or {}), reverse=True):
        if d < day0.isoformat() and (vl.get("zf") or {}).get(d):
            fz = vl["zf"][d]
            lead = min(fz, key=int)
            return d, lead, fz[lead], vl["obsz"][d]["z"]
    return None


def card_verdicts(FC, OB):
    import troughreach as TR
    out = {}
    for k, *_ in TR.ZONES:
        f = (FC["z"].get(k) or [0])[0] >= 1
        o = (OB.get(k) or [0, 0, 0])[2] >= OBS_T
        out[k] = "hit" if f and o else "miss" if o else "false" if f else "none"
    return out


def draw_yesterday(vl, day0, path):
    got = card_day(vl, day0)
    if not got:
        raise ValueError("no verified day yet")
    day, lead, FC, OB = got
    plt = _plt()
    import cartopy.crs as ccrs
    import cartopy.feature as cf
    from matplotlib.patches import Rectangle, Patch
    import troughreach as TR
    VD = card_verdicts(FC, OB)
    fig = plt.figure(figsize=(8.0, 7.6), dpi=170)
    fig.patch.set_facecolor(BG)

    def base(rect, head):
        ax = fig.add_axes(rect, projection=ccrs.PlateCarree())
        ax.set_extent([34.3, 56.0, 15.8, 32.6], ccrs.PlateCarree())
        ax.set_facecolor("#0f1722")
        ax.add_feature(cf.LAND.with_scale("50m"), facecolor="#1a212b", edgecolor="none")
        ax.add_feature(cf.COASTLINE.with_scale("50m"), edgecolor="#56616e", lw=.5)
        ax.add_feature(cf.BORDERS.with_scale("50m"), edgecolor="#3a4450", lw=.4)
        ax.spines["geo"].set_visible(False)
        ax.set_title(head, color="#dfe5ec", fontsize=10.5, fontweight="semibold", pad=4)
        for nm, la, lo in CARD_CITIES:
            ax.plot(lo, la, "o", ms=2.2, color="#c9d1db", zorder=6)
            ax.text(lo + .25, la + .15, nm, color="#c9d1db", fontsize=6.5, zorder=6)
        return ax
    a1 = base([0.505, 0.425, 0.475, 0.49], "Our call (midnight report)")
    a2 = base([0.02, 0.425, 0.475, 0.49], "Observed (satellite, PDIR-Now)")
    for k, _n, la0, la1, lo0, lo1 in TR.ZONES:
        box = dict(xy=(lo0, la0), width=lo1 - lo0, height=la1 - la0)
        c = (FC["z"].get(k) or [0])[0]
        if c in CALLC:
            a1.add_patch(Rectangle(fc=CALLC[c], alpha=.55, ec=CALLC[c], lw=.8, zorder=4, **box))
        else:
            a1.add_patch(Rectangle(fc="none", ec="#2a3440", lw=.5, zorder=4, **box))
        o = OB.get(k)
        if o and o[2] >= OBS_T:
            a2.add_patch(Rectangle(fc="#3f8fd8", alpha=min(.25 + o[2] / 1000, .85), ec="#6fb0ee", lw=.8, zorder=4, **box))
            a2.text((lo0 + lo1) / 2, (la0 + la1) / 2, f"{round(o[2] / 10)}%", ha="center", va="center", fontsize=6.5,
                    color="#ffffff", zorder=7, fontweight="semibold")
        else:
            a2.add_patch(Rectangle(fc="none", ec="#2a3440", lw=.5, zorder=4, **box))
        v = VD[k]
        if v in VC:
            a1.add_patch(Rectangle(fc="none", ec=VC[v], lw=1.6, zorder=5, ls="-" if v == "hit" else (0, (3, 2)), **box))
    cnt = {v: sum(x == v for x in VD.values()) for v in ("hit", "miss", "false", "none")}
    dd = date.fromisoformat(day)
    cyc = FC.get("cycle", "")
    fig.text(0.98, 0.965, f"Yesterday: forecast vs reality · {dd.day} {dd:%b}", ha="right", color="#c9d1db", fontsize=13,
             fontweight="semibold")
    fig.text(0.98, 0.938, "30 zones, sea + coast + land · rained = 3% of the zone ≥ 1 mm · forecast from the "
             f"{int(cyc[6:8])} {datetime.strptime(cyc[:8], '%Y%m%d'):%b} {cyc[8:10]}Z run" if cyc else "",
             ha="right", color=MUTED, fontsize=8)
    fig.legend(handles=[Patch(color=CALLC[1], alpha=.6, label="Possible"), Patch(color=CALLC[2], alpha=.6, label="Likely"),
                        Patch(color=CALLC[3], alpha=.6, label="Expected"),
                        Patch(fc="none", ec=VC["miss"], ls="--", label="Missed"),
                        Patch(fc="none", ec=VC["false"], ls="--", label="False alarm"),
                        Patch(fc="none", ec=VC["hit"], label="Hit")],
               loc="center", bbox_to_anchor=(0.5, 0.405), frameon=False, fontsize=7.5, labelcolor="#c9d1db",
               handlelength=1.2, ncol=6)
    for i, (key, lab, col) in enumerate((("hit", "Hit", VC["hit"]), ("miss", "Missed", VC["miss"]),
                                         ("false", "False alarm", VC["false"]), ("none", "Correct dry", MUTED))):
        x = 0.86 - i * 0.24
        fig.text(x, 0.33, str(cnt[key]), ha="center", color=col, fontsize=22, fontweight="semibold")
        fig.text(x, 0.308, lab, ha="center", color=MUTED, fontsize=8.5)
    rows = [k for k, v in VD.items() if v != "none"]
    rows = sorted(rows, key=lambda k: -max((OB.get(k) or [0, 0, 0])[2], 100 * (FC["z"].get(k) or [0, 0])[1]))[:8]
    ax = fig.add_axes([0.20, 0.05, 0.66, 0.23])
    _style(ax)
    for r, k in enumerate(rows):
        fs = (FC["z"].get(k) or [0, 0, 0, [0] * 8])[3]
        ob = (OB.get(k) or [[0] * 8])[0]
        y = len(rows) - 1 - r
        for j in range(8):
            ax.add_patch(Rectangle((j, y + .5), .96, .42, ec="none",
                                   fc=plt.cm.YlOrBr(min(fs[j] / 50, 1) * .7 + .2) if fs[j] >= 15 else "#151c26"))
            ax.add_patch(Rectangle((j, y + .06), .96, .42, ec="none",
                                   fc=plt.cm.Blues(min(ob[j] / 300, 1) * .6 + .4) if ob[j] >= 10 else "#151c26"))
        ax.text(8.15, y + .5, SHORT.get(k, k), va="center", ha="left", color="#dfe5ec", fontsize=8)
        ax.text(-.15, y + .71, "fc", va="center", ha="right", color="#c9a25a", fontsize=6.5)
        ax.text(-.15, y + .27, "obs", va="center", ha="right", color="#6fb0ee", fontsize=6.5)
    if not rows:
        ax.text(4, .5, "No rain forecast and none observed", ha="center", va="center", color=MUTED, fontsize=9)
    ax.set_xlim(-.6, 8)
    ax.set_ylim(0, max(len(rows), 1) + .1)
    ax.set_yticks([])
    ax.set_xticks([j + .48 for j in range(8)])
    ax.set_xticklabels(["12a", "3a", "6a", "9a", "12p", "3p", "6p", "9p"], fontsize=7.5)
    ax.set_title("Timing, Makkah hours: forecast frame (orange) vs observed rain (blue)", loc="center", color=MUTED,
                 fontsize=8.5, pad=4)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return {"day": day, "lead": int(lead), "count": cnt}


# ------------------------------------------------------------------ all of them
def run(st, out, cycle, day0, log=print, ec=True):
    fig = os.path.join(out, "fig")
    os.makedirs(fig, exist_ok=True)
    ver = datetime.utcnow().strftime("%Y%m%d%H%M")
    res = {}

    def step(name, fn):
        try:
            r = fn(os.path.join(fig, name + ".png"))
            res[name] = ver
            if isinstance(r, dict):
                res[name + "_info"] = r
            log("tabx:", name, "drawn", flush=True)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            log("tabx:", name, "failed", repr(e)[:200], flush=True)
    step("convclock", lambda p: draw_clock(st, day0, p))
    rows = None
    try:
        rows = fertility(st, day0)
    except Exception as e:  # noqa: BLE001
        log("tabx: fertility rows failed", repr(e)[:200], flush=True)
    step("fertility", lambda p: draw_fertility(st, day0, p, rows))
    if rows:
        res["fertility_rows"] = rows
    try:
        import verif
        vl = verif.load(out)
        verif.merge_seed(vl)              # the zone log is written only when the report passes its self-check
        try:
            verif.fill_obs_zones(vl, day0, n=2)
        except Exception as e:  # noqa: BLE001
            log("tabx: observed zones not fetched", repr(e)[:200], flush=True)
        step("yesterday", lambda p: draw_yesterday(vl, day0, p))
    except Exception as e:  # noqa: BLE001
        log("tabx: verification log not read", repr(e)[:200], flush=True)
    if ec:
        try:
            C = ec_points(cycle, day0, log=log)
            if C["hum_ok"]:
                step("humcol", lambda p: draw_humcol(C, p))
            if C["riv_ok"]:
                step("rivtt", lambda p: draw_rivtt(C, p))
        except Exception as e:  # noqa: BLE001
            log("tabx: ECMWF columns failed", repr(e)[:200], flush=True)
    return res
