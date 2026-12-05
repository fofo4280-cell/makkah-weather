"""The independent analytical engine (Fahad's master charter, 29 Nov 2026, «البرومبت الرئيسي – منظومة Fahad AlEissa
للتنبؤ العددي عالي الدقة»: «لا تجعل النموذج يفكر بدلًا منك. لا تجعل خريطة المطر تحدد لك أين ستمطر»).

It forecasts the rain of every zone of the Kingdom, sea and coast included (troughreach.ZONES, 30 zones from Haql to
Jazan and the Gulf), from the ingredients of the atmosphere only. No model rain enters it. It is kept apart in layers:

  data       collect(st, d)            what is read, from which model and time (timing.py 3-hourly GFS zone values,
                                       vertical.py GFS column at 12 UTC, seacell.py night cells, tw Rossby/Kelvin)
  indicators frame_components(...)     the five components of one 3-hour frame of one zone, each 0..1
  diagnosis  zone_day(...)             the day of one zone: its strength, the frame it rests on, its mechanism, what
                                       holds it back, its timing (start / peak / end)
  forecast   verdict(...)              the call: «متوقع» / «مرجح» / «محتمل» / none, intensity, confidence
  strength   wave(...)                 the wave's strength out of 5, its core, its drivers ranked
  (verification: verif.py; display: report6.py; QPF is compared only afterwards: qpf_compare)

THE FIVE COMPONENTS (each 0..1, from the zone's GFS values of that 3-hour frame)
  D dynamic support   0.65 x clip((-w500 - 0.25) / 0.6)   [strongest 500 hPa ascent of the zone, Pa/s]
                    + 0.20 x clip((div200 - 3) / 7)       [200 hPa divergence at 12 UTC, 1e-5/s, vertical.py]
                    + 0.15 x Rossby support               [-ros / (2 ref), 0..1, tw]
  M moisture          0.6 x clip((RH700 - 30) / 45) + 0.4 x clip((PW - PW0) / 15)  [zone mean %, mm]; PW0 = 10 mm on
                      the high plateaus (Taif, Al-Baha-Asir), 12 mm on the 600-1500 m uplands, 15 mm elsewhere (the
                      column above high ground is shorter, so the same air holds less water)
  I instability       clip((CAPE90 - 200) / 1800) x CIN factor (1 above -50 J/kg, 0.6 to -150, 0.3 below)
  T lift triggers     the largest of: the surface collision clip((cv - 3) / 4) [10 m convergence, 1e-5/s];
                      terrain 0.7 x clip((RH700 - 40) / 30) on a terrain zone from noon to 6 PM with CAPE >= 150;
                      the night sea cells level / 3 (sea zones; half on the coast zones) from 9 PM to 3 AM
  O organisation      0.6 x clip(frames with rain ingredients / 5) + 0.4 x clip((shear - 8) / 17)  [shear 0-500 hPa, m/s]

THE STRENGTH OUT OF 5 (one zone, one day)
  frame score  s = (0.25 D + 0.25 M + 0.15 I + 0.20 T) x K,  K = clip(min(M, max(D, T)) / 0.5, 0, 1)
  K is the coincidence: moisture and a lift must meet IN THE SAME FRAME; high CAPE or high PW alone give K = 0 and the
  score stays at zero. The day rests on its 3rd strongest frame (ingredients on ~9 hours), or on its 2nd strongest
  night frame (9 PM-6 AM) when that is higher, as the standing hourly rule (Fahad 28 Nov 2026).
  zone-day strength = 5 x (s + 0.15 O x K), at most 5.
  weights: dynamics 25 %, moisture 25 %, lift triggers 20 %, instability 15 %, organisation 15 %.
THE CALL (operating thresholds of the scale, not calibrated probabilities; no percentage is derived from them)
  >= 2.8 with 3 coincident frames or more -> «متوقع»;  >= 1.8 -> «مرجح»;  >= 1.0 -> «محتمل»;  below: none.
  (scales set on the spread of the zone values of 29 Nov-4 Dec 2026, where the ingredients rule of troughreach.act
  meets in 15 % of the frames; to be tuned on the verification log, verif.py)
  intensity: «غزير محليًا» when I >= 0.5, M >= 0.7 and T or D >= 0.6 in the frame; «متوسط» when I >= 0.25; else «خفيف».
  confidence (timing / place): high with 4 or more coincident frames and a lead of 2 days or less, medium with 2 or
  more frames (or a longer lead), low otherwise.
THE WAVE
  strength = mean of its strongest quarter of zone-days (5 at least); core = its strongest zone-day; spread = the zones called (of 30) plus
  the calibrated share of the Kingdom of the rain-making index (refwave, threshold 40 of 100, tested 10-18 Nov 2026).
  grade: «ضعيفة» below 1.5, «متوسطة» 1.5 to 2.9, «قوية» 3 and above.
"""
from datetime import date, timedelta

import troughreach as TR

W_FRAME = {"D": 0.25, "M": 0.25, "I": 0.15, "T": 0.20}
W_ORG = 0.15
CNAME = {"D": "الدعم الديناميكي", "M": "التغذية الرطوبية", "I": "عدم الاستقرار الحراري", "T": "محفزات الرفع",
         "O": "قابلية التنظيم والاستمرارية"}
CWEIGHT = {"D": 25, "M": 25, "T": 20, "I": 15, "O": 15}
SEA = {"sea_n", "sea_m", "sea_s", "gulf"}
COAST = {"c_tabuk", "c_madinah", "jeddah_makkah", "qunf", "jazan", "duba"}
TERRAIN = {"taif", "asir", "jazan", "madinah", "khaybar", "bisha", "najran", "hail", "tabuk", "qunf"}
NIGHT = (21, 0, 3, 6)
PW0 = {"taif": 10, "asir": 10, "bisha": 12, "najran": 12, "hail": 12, "tabuk": 12, "madinah": 12, "khaybar": 12,
       "tayma": 12}
CALL = ((2.8, "متوقع"), (1.8, "مرجح"), (1.0, "محتمل"))
# the seven mechanism classes of the charter (part 3)
M_TERR, M_SEA, M_TROUGH, M_CONV, M_TROP, M_STRAT, M_MIX = ("حمل حراري تضاريسي", "خلايا بحرية", "رفع أخدودي",
                                                           "تقارب سطحي", "نشاط مداري ورطوبي", "هطول طبقي",
                                                           "تفاعل عدة آليات")


def cl(x):
    return 0.0 if x != x else max(0.0, min(1.0, float(x)))


# ------------------------------------------------------------------ data
def _vert(st, d):
    return next((x["z"] for x in st.get("vertical") or [] if x["d"] == d.isoformat()), {})


def _ros(st, d):
    t = st.get("tw")
    if not t or d.isoformat() not in (t.get("days") or []):
        return 0.0
    x = t["ros_ksa"][t["days"].index(d.isoformat())]
    return cl(-x / (2 * (t.get("ros_ref") or 1.0)))


def _sea_levels(st, night):
    """{zone: level 0..3} of the night cells that start at 9 PM of `night` (seacell rows), by latitude"""
    import seacell
    r = next((x for x in st.get("seacell") or [] if x["d"] == night.isoformat()), None)
    if not r or not r.get("times"):
        return {}
    lv = seacell.levels(r)
    out = {}
    lat = {k: (a + b) / 2 for k, _n, a, b, *_ in seacell.STRETCHES}
    for zk, _n, a, b, *_ in TR.ZONES:
        if zk not in SEA | COAST:
            continue
        m = max([v for k, v in lv.items() if k in lat and a - 0.3 <= lat[k] <= b + 0.3] or [0])
        if zk == "gulf":
            m = lv.get("gulf", 0)
        out[zk] = m if zk in SEA else m / 2
    return out


def collect(st, d):
    """the day's inputs: {zone: [frame values]}, the 12 UTC column, the night sea levels before and after, the Rossby
    support; None when the 3-hourly reading does not cover the day"""
    T = st.get("timing") or {}
    day = next((x for x in T.get("days") or [] if x["d"] == d.isoformat()), None)
    if not day:
        return None
    return {"z": day["z"], "vert": _vert(st, d), "sea_prev": _sea_levels(st, d - timedelta(days=1)),
            "sea_next": _sea_levels(st, d), "ros": _ros(st, d), "cycle": T.get("cycle") or st.get("cycle")}


# ------------------------------------------------------------------ indicators
def frame_components(zk, v, col, sea_lv, ros):
    D = 0.65 * cl((-v["w"] - 0.25) / 0.6) + 0.20 * cl(((col.get("div200") or 0) - 3) / 7) + 0.15 * ros
    M = 0.6 * cl((v["rh"] - 30) / 45) + 0.4 * cl((v["pw"] - PW0.get(zk, 15)) / 15)
    cin = col.get("cin")
    cf = 1.0 if cin is None or cin > -50 else 0.6 if cin > -150 else 0.3
    I = cl((v["cape"] - 200) / 1800) * cf
    t_cv = cl((v.get("cv", 0) - 3) / 4)
    t_ter = (0.7 * cl((v["rh"] - 40) / 30) if zk in TERRAIN and v["h"] in (12, 15, 18) and v["cape"] >= 150 else 0.0)
    t_sea = cl(sea_lv / 3) if v["h"] in (21, 0, 3) else 0.0
    T = max(t_cv, t_ter, t_sea)
    src = "cv" if T == t_cv and T > 0 else "terrain" if T == t_ter and T > 0 else "sea" if T > 0 else ""
    K = cl(min(M, max(D, T)) / 0.5)
    s = (W_FRAME["D"] * D + W_FRAME["M"] * M + W_FRAME["I"] * I + W_FRAME["T"] * T) * K
    return {"h": v["h"], "D": D, "M": M, "I": I, "T": T, "K": K, "s": s, "src": src, "w": v["w"], "rh": v["rh"],
            "cape": v["cape"], "pw": v["pw"], "cv": v.get("cv", 0)}


# ------------------------------------------------------------------ diagnosis
def _rest(frames):
    """the frame the day rests on: the 3rd strongest, or the 2nd strongest night frame when higher"""
    s = sorted(frames, key=lambda f: -f["s"])
    if not s:
        return None
    base = s[min(2, len(s) - 1)]
    nt = sorted([f for f in frames if f["h"] in NIGHT], key=lambda f: -f["s"])
    if len(nt) >= 2 and nt[1]["s"] > base["s"]:
        base = nt[1]
    return base


def mechanism(zk, f, ros):
    """(main mechanism, supporting ones) of the frame f: the lifts at 0.5 or more and within 70 % of the strongest"""
    cand = {}
    if f["src"] == "sea":
        cand[M_SEA] = f["T"]
    elif f["src"] == "terrain" or (f["src"] == "cv" and zk in TERRAIN and f["h"] in (12, 15, 18)):
        cand[M_TERR] = f["T"]      # an afternoon collision on high ground is the terrain's own circulation
    elif f["src"] == "cv":
        cand[M_CONV] = f["T"]
    cand[M_STRAT if f["I"] < 0.1 and f["M"] >= 0.6 else M_TROUGH] = f["D"]
    top = max(cand.values())
    lifts = [k for k, x in sorted(cand.items(), key=lambda kv: -kv[1]) if x >= 0.5 and x >= 0.7 * top]
    if not lifts:
        lifts = [M_TROP if f["M"] >= 0.7 and ros >= 0.3 else max(cand, key=cand.get)]
    sup = [k for k, x in cand.items() if k not in lifts and x >= 0.3]
    if ros >= 0.4 and M_TROP not in lifts:
        sup.append("دعم مداري من عائلة روسبي")
    if len(lifts) >= 2:
        return M_MIX, lifts + sup
    return lifts[0], sup


def holds_back(f):
    """what keeps the zone dry or weak in its best frame, in words (charter part 2, question 9)"""
    out = []
    if f["M"] < 0.35:
        out.append("جفاف الطبقة الوسطى")
    if max(f["D"], f["T"]) < 0.3:
        out.append("غياب آلية رفع")
    if f["I"] < 0.1 and f["D"] < 0.4:
        out.append("ضعف عدم الاستقرار")
    return out


def zone_day(st, zk, d, day0, inp=None):
    inp = inp or collect(st, d)
    if not inp or zk not in inp["z"]:
        return None
    col = (inp["vert"] or {}).get(zk) or {}
    frames = []
    for v in inp["z"][zk]:
        lv = (inp["sea_next"] if v["h"] >= 21 else inp["sea_prev"] if v["h"] <= 3 else {}).get(zk, 0)
        frames.append(frame_components(zk, v, col, lv, inp["ros"]))
    if not frames:
        return None
    base = _rest(frames)
    best = max(frames, key=lambda f: f["s"])
    co = [f for f in frames if f["K"] >= 0.8 and f["s"] >= 0.15]
    O = 0.6 * cl(len(co) / 5) + 0.4 * cl(((col.get("shear") or 0) - 8) / 17)
    S = min(5.0, 5 * (base["s"] + W_ORG * O * base["K"]))
    mech, sup = mechanism(zk, best, inp["ros"])
    lead = (d - day0).days
    call = next((w for t, w in CALL if S >= t and (w != "متوقع" or len(co) >= 3)), None)
    heavy = best["I"] >= 0.5 and best["M"] >= 0.7 and max(best["T"], best["D"]) >= 0.6
    inten = "غزير محليًا" if heavy else "متوسط" if best["I"] >= 0.25 else "خفيف"
    conf = ("عالية" if len(co) >= 4 and lead <= 2 else "متوسطة" if len(co) >= 2 else "منخفضة")
    hs = sorted(f["h"] for f in co)
    return {"zone": zk, "name": TR.NAME.get(zk, zk), "d": d.isoformat(), "S": round(S, 2), "call": call, "inten": inten,
            "conf": conf, "mech": mech, "sup": sup, "O": round(O, 2),
            "comp": {k: round(base[k], 2) for k in ("D", "M", "I", "T", "K")} | {"O": round(O, 2)},
            "best": {k: best[k] for k in ("h", "D", "M", "I", "T", "K", "src", "w", "rh", "cape", "pw", "cv")},
            "frames": [(f["h"], round(f["s"], 3), round(f["K"], 2)) for f in frames],
            "hours": hs, "start": hs[0] if hs else None, "peak": best["h"], "end": hs[-1] if hs else None,
            "held": holds_back(best)}


def day_read(st, d, day0):
    """every zone of day d, strongest first, or [] when the day is beyond the 3-hourly reading"""
    inp = collect(st, d)
    if not inp:
        return []
    out = [z for z in (zone_day(st, zk, d, day0, inp) for zk, *_ in TR.ZONES) if z]
    return sorted(out, key=lambda z: -z["S"])


# ------------------------------------------------------------------ the wave
def grade(S):
    return "ضعيفة" if S < 1.5 else "متوسطة" if S < 3.0 else "قوية"


def comp_word(x):
    return "قوي" if x >= 0.6 else "متوسط" if x >= 0.35 else "ضعيف" if x >= 0.15 else "غائب"


def wave(st, a, b, day0):
    """the wave from a to b -> dict, or None when none of its days is covered by the 3-hourly reading"""
    zd, days = [], []
    d = a
    while d <= b:
        r = day_read(st, d, day0)
        if r:
            days.append((d, r))
            zd += r
        d += timedelta(days=1)
    if not zd:
        return None
    top = sorted(zd, key=lambda z: -z["S"])[:max(5, len(zd) // 4)]
    S = sum(z["S"] for z in top) / len(top)
    comp = {k: sum(z["comp"][k] for z in top) / len(top) for k in ("D", "M", "I", "T", "O")}
    contrib = sorted(((k, CWEIGHT[k] * comp[k]) for k in comp), key=lambda kv: -kv[1])
    called = {z["zone"] for z in zd if z["call"]}
    return {"S": round(S, 2), "grade": grade(S), "core": top[0], "comp": comp, "main": contrib[0][0],
            "support": [k for k, _ in contrib[1:] if comp[k] >= 0.35], "weak": [k for k in comp if comp[k] < 0.15],
            "called": sorted(called), "n_zones": len(TR.ZONES), "days": days,
            "covered": [d.isoformat() for d, _ in days]}


def qpf_compare(ours, fields, la, lo, thr=1.0):
    """after the independent forecast only (charter part 6): the zones we call against the zones where each model's
    rain reaches thr mm; -> {"both", "ours_only", "model_only"} per model. Nothing here changes the call."""
    import numpy as np
    out = {}
    for m, g in fields.items():
        wet = set()
        for zk, _n, a, b, c, dd in TR.ZONES:
            ix = np.ix_((la >= a) & (la <= b), (lo >= c) & (lo <= dd))
            if ix[0].size and ix[1].size and float(np.nanmax(g[ix])) >= thr:
                wet.add(zk)
        o = set(ours)
        out[m] = {"both": sorted(o & wet), "ours_only": sorted(o - wet), "model_only": sorted(wet - o)}
    return out
