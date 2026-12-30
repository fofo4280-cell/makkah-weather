"""The eight-phase wheel from Dr. Khalid's own index (Fahad 11 Dec 2026: «ابني عجلة المراحل الثمانية من المؤشر نفسه").

His wheel is PCA1/PCA2 of his warm/cold event index; his main map matches the 800 hPa velocity potential (pattern
correlation 0.9), so ours = the two leading EOFs of the 15 S-15 N mean 800 hPa velocity potential profile
(64 longitudes), after removing the seasonal cycle (3 harmonics, GFS 12 UTC 2021-2026) and the mean of the previous
120 days; the two components are a 3-day trailing mean (GFS 2021-26: support 54 vs 28 % at 3 days, as unsmoothed). EOFs fitted on ERA5 850 hPa 1998-2022 (variance 40 % + 29 %), turned to the RMM phase layout
(2-3 Indian Ocean, 4-5 Maritime Continent, 6-7 West Pacific, 8-1 Western Hemisphere/Africa).
Tests (Kingdom wet weeks, base 33 %): ERA5 1998-2022 week starting 3 days later: phases 6/7/8 45/54/50 %,
2/3/4 14/15/15 %, weak 34 % (BoM RMM same weeks 6-8 50 %, 2-4 15 %: same skill). GFS 2021-2026: 6-8 56/45/54 %, 3 7 %.
Same phase as BoM on 62-64 % of active days; GFS vs ERA5 on the overlap 80 %.
wheel.npz: eof (2, 64), sd, sgn, off (alignment), lo, coef (7, 64) seasonal cycle, seed profiles to 10 Dec 2026.
The analysed daily profiles are kept in state/hist/wheel_prof.npz (400 days).
"""
import os
from datetime import date, datetime, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = 400
BASE_N = 15     # Fahad 11 Dec 2026 «عجلة التباين مثل الدكتور» / «أحتاج توافق في جميع القراءات»: the wheel is the
                # departure from the previous 15 days, the same base as the four-stage Hovmoller (HOV_N), so the wheel and
                # the Hovmoller agree. EOFs refitted on that departure (ERA5 850 1998-2022, EV 40+28 %, RMM alignment 0.75).
                # Rain L3: support 40 % vs suppress 20 % (120-day base was 45/14); L0 47 vs 18
SUP, SUPR = (7, 8, 1), (2, 3, 4)   # Fahad 11 Dec 2026: 7, 8 and 1 support; 6 weak support


def _w():
    z = np.load(os.path.join(HERE, "wheel.npz"))
    return {k: z[k] for k in z.files}


def profile(c, lo):
    """15 S-15 N mean of a 1 degree global field (rows 90 N .. 90 S) on the wheel's longitudes"""
    la = np.arange(90, -91, -1.0)
    j = (la >= -15) & (la <= 15)
    w = np.cos(np.radians(la[j]))
    p = (c[j] * w[:, None]).sum(0) / w.sum()
    return np.interp(lo, np.r_[np.arange(360.0), 360.0], np.r_[p, p[0]])


def _cache(state, W):
    P = {date.fromisoformat(str(d)): p for d, p in zip(W["seed_d"], W["seed_p"])}
    path = os.path.join(state, "hist", "wheel_prof.npz") if state else None
    if path and os.path.exists(path):
        try:
            z = np.load(path)
            P.update({date.fromisoformat(str(d)): p for d, p in zip(z["d"], z["p"])})
        except Exception:  # noqa: BLE001
            pass
    return P, path


def phase_of(a):
    return int(((np.degrees(a) - 180) % 360) // 45) + 1


def run(CH, today, state=None, log=print, fig_dir=None):
    """CH {date: 800 hPa velocity potential, 1 degree}; days <= today are analyses (cached), later ones forecasts"""
    W = _w()
    lo = W["lo"]
    P, path = _cache(state, W)
    for d, c in CH.items():
        if d <= today:
            P[d] = profile(c, lo).astype(np.float32)
    P = {d: p for d, p in P.items() if (today - d).days <= KEEP}
    if path:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ks = sorted(P)
            np.savez_compressed(path, d=np.array([d.isoformat() for d in ks]), p=np.array([P[d] for d in ks]))
        except Exception as e:  # noqa: BLE001
            log("wheel cache save failed:", repr(e))
    F = {d: profile(c, lo) for d, c in CH.items() if d > today}
    S = {**P, **F}
    d0, d1 = min(S), max(S)
    days = [d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)]
    have = np.array([d in S for d in days])
    if have.sum() < 150:
        return None
    X = np.array([S[d] if d in S else np.full(len(lo), np.nan) for d in days], dtype=float)
    idx = np.arange(len(days))
    for j in range(X.shape[1]):          # short gaps filled linearly
        X[~have, j] = np.interp(idx[~have], idx[have], X[have, j])
    tt = 2 * np.pi * np.array([d.timetuple().tm_yday for d in days]) / 365.25
    H = np.column_stack([np.ones_like(tt)] + [f(k * tt) for k in (1, 2, 3) for f in (np.sin, np.cos)])
    A = X - H @ W["coef"]
    cs = np.cumsum(np.vstack([np.zeros((1, A.shape[1])), A]), 0)
    rows, PC = [], {}
    for i in range(120, len(days)):
        b = A[i] - (cs[i] - cs[i - BASE_N]) / BASE_N
        PC[i] = (b @ W["eof"].T) / W["sd"]
        pc = np.mean([PC[j] for j in (i - 2, i - 1, i) if j in PC], axis=0)   # 3-day trailing mean (same skill, smoother)
        a = float(W["sgn"]) * np.arctan2(pc[1], pc[0]) + float(W["off"])
        amp = float(np.hypot(*pc))
        rows.append({"d": days[i].isoformat(), "r1": round(amp * np.cos(a), 3), "r2": round(amp * np.sin(a), 3),
                     "phase": phase_of(a), "amp": round(amp, 2), "fc": days[i] > today, "gap": not bool(have[i])})
    obs = [r for r in rows if not r["fc"]][-45:]
    fc = [r for r in rows if r["fc"]]
    out = {"obs": obs, "fc": fc}
    out["read"] = read(obs, fc)
    try:
        out["hov"] = hov(A, days, today, lo)
        if fig_dir:
            draw_hov(out["hov"], os.path.join(fig_dir, "hovd.png"))
    except Exception as e:  # noqa: BLE001
        log("wheel hovmoller failed:", repr(e))
    log("wheel:", [(r["d"][5:], r["phase"], r["amp"]) for r in obs[-3:]], "fc", [(r["d"][5:], r["phase"], r["amp"]) for r in fc[::3]])
    return out


WHERE = {1: "غرب الكرة وأفريقيا", 2: "المحيط الهندي", 3: "المحيط الهندي", 4: "القارة البحرية", 5: "القارة البحرية",
         6: "غرب الهادئ", 7: "غرب الهادئ", 8: "غرب الكرة وأفريقيا"}
WET = {1: 41, 2: 23, 3: 15, 4: 23, 5: 36, 6: 45, 7: 48, 8: 45}   # 15-day departure wheel, ERA5 2001-22, L3 (phase 1: its own week)


def cls(r):
    if r["amp"] < 1:
        return "weak"
    return "sup" if r["phase"] in SUP else "supr" if r["phase"] in SUPR else "sup6" if r["phase"] == 6 else "mid"


def of(st):
    """the wheel of the night (st.lowwarm.pool.wheel) or None"""
    return ((((st or {}).get("lowwarm") or {}).get("pool") or {}).get("wheel")) or None


def day_row(wh, d):
    """the wheel row of day d (analysed or forecast), or None out of range"""
    if not wh:
        return None
    s = d.isoformat() if hasattr(d, "isoformat") else d
    for r in (wh.get("obs") or []) + (wh.get("fc") or []):
        if r["d"] == s:
            return r
    return None


CONF = ((7, "عالية"), (12, "متوسطة"), (15, "منخفضة"))    # 204 GFS runs Nov-Mar 2022-26 (COR 0.88 d7, 0.80 d10, 0.64 d15)


def conf(lead):
    for n, w in CONF:
        if lead <= n:
            return w
    return "منخفضة"


def verdict(wh):
    """now / return of support / end of support from the wheel, the one tropical reference (Fahad 11 Dec 2026)"""
    if not wh or not wh.get("obs"):
        return None
    o, fc = wh["obs"][-1], wh.get("fc") or []
    d0 = date.fromisoformat(o["d"])
    v = {"d": o["d"], "phase": o["phase"], "amp": o["amp"], "now": cls(o), "ret": None, "until": None}
    if v["now"] == "sup":
        end = next((r for r in fc if cls(r) != "sup"), None)
        if end:
            v["until"] = end["d"]
            v["until_conf"] = conf((date.fromisoformat(end["d"]) - d0).days)
    else:
        nxt = next((r for r in fc if cls(r) == "sup"), None)
        if nxt:
            v["ret"] = nxt["d"]
            v["ret_lead"] = (date.fromisoformat(nxt["d"]) - d0).days
            v["ret_conf"] = conf(v["ret_lead"])
            v["ret_phase"] = nxt["phase"]
    if fc:
        v["last"] = {"d": fc[-1]["d"], "phase": fc[-1]["phase"], "amp": fc[-1]["amp"]}
    return v


def unified(st, day0=None):
    """ONE tropical verdict for the report (Fahad 11 Dec 2026, «وحد القراءة ... منظومة قوية دقيقة»): every tested
    signal of the doctor's chain placed on its own lead window, counted for and against, each with its test result;
    nothing untested decides. Windows: (a) the week that starts in 3 days (wheel phase L3 45/14 %, W-E 800 hPa
    convergence level live 53/26 %, Maritime Continent 7-day change live 48/26 %, IO 800 hPa wind 42/23 %, a coming
    cooling forecast with its tested confidence); (b) the week after 7-10 days (four-stage departure 44/24 %);
    (c) beyond, the wheel's return (forecast, then projection). Returns {"p": text, "a": verdict word of (a),
    "b": verdict word of (b)} or None"""
    from report2 import ar
    import lowwarm as LW
    wh = of(st)
    if not wh or not wh.get("obs"):
        return None
    pool = ((st.get("lowwarm") or {}).get("pool") or {})
    rows = pool.get("rows") or []
    o = wh["obs"][-1]
    d0 = day0 or date.fromisoformat(o["d"])
    if not isinstance(d0, date):
        d0 = date.fromisoformat(str(d0))
    pc = lambda x: f"{ar(x)}٪"
    A, B = [], []                       # (+1 / -1, phrase)
    c = cls(o)
    if c in ("sup", "sup6"):
        A.append((1, f"العجلة في الطور {ar(o['phase'])} الداعم ({pc(WET[o['phase']])})"))
    elif c == "supr":
        A.append((-1, f"العجلة في الطور {ar(o['phase'])} الكابح ({pc(WET[o['phase']])})"))
    r0 = rows[0] if rows else {}
    if r0.get("wcls") == "sup":
        A.append((1, "الحدث الدافئ عند ٨٠٠ يتركز في القطاعين الغربيين (٥٣٪)"))
    elif r0.get("wcls") == "supr":
        A.append((-1, "الحدث الدافئ عند ٨٠٠ يتركز في القطاعين الشرقيين (٢٦٪)"))
    if r0.get("cls") == "cool":
        A.append((1, "الحدث البارد يتقدم نحو الحوض الدافئ (٤٨٪)"))
    elif r0.get("cls") == "warm":
        A.append((-1, "الحوض الدافئ يتدفأ (٢٦٪)"))
    else:
        nx = next(((k, r) for k, r in enumerate(rows[1:8], 1)
                   if r.get("cls") == "cool" and LW.pool_conf(k, r["ch"])), None)
        if nx:
            k, r = nx
            w, cp = LW.pool_conf(k, r["ch"])
            A.append((1, f"تقدم الحدث البارد المتوقع نحو الحوض قرابة {_ard(r['d'])} (ثقة {w}، تحقق في {pc(cp)} من "
                         "مرات الاختبار)"))
    u, uch = r0.get("u"), r0.get("uch")
    if u is not None:
        if u <= LW.U_EAST or (uch is not None and uch <= LW.U_TURN):
            A.append((1, "الرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي شرقية (٤٢٪)"))
        elif u >= LW.U_WEST or (uch is not None and uch >= -LW.U_TURN):
            A.append((-1, "الرياح الاستوائية عند ٨٥٠ فوق المحيط الهندي " + ("غربية" if u >= LW.U_WEST else "تتحول غربية")
                          + " (٢٣٪)"))
    hv = wh.get("hov") or {}
    if hv.get("now") == "warm":
        B.append((1, f"تباين الغرب دافئ في مخطط التباين الرباعي ({pc(HOV_TEST['warm'][0])})"))
    elif hv.get("now") == "cold":
        B.append((-1, f"تباين الشرق دافئ في مخطط التباين الرباعي ({pc(HOV_TEST['cold'][0])})"))
    r7 = day_row(wh, d0 + timedelta(days=7))
    if r7 is not None and r7.get("amp", 0) >= 1:
        c7 = cls(r7)
        if c7 in ("sup", "sup6"):
            B.append((1, f"العجلة متوقعة في الطور {ar(r7['phase'])} الداعم"))
        elif c7 == "supr":
            B.append((-1, f"العجلة متوقعة في الطور {ar(r7['phase'])} الكابح"))

    def judge(S):
        p, n = sum(1 for s, _ in S if s > 0), sum(1 for s, _ in S if s < 0)
        if not S:
            return "محايد", "لا إشارة مختبرة واضحة"
        if len(S) == 1:
            return ("داعم", "إشارة واحدة داعمة") if p else ("كابح", "إشارة واحدة كابحة")
        if p and not n:
            return "داعم", "تتفق الإشارات على الدعم"
        if n and not p:
            return "كابح", "تتفق الإشارات على الكبح"
        if p > n:
            return "يميل إلى الدعم", f"يغلب الدعم ({ar(p)} مقابل {ar(n)})"
        if n > p:
            return "يميل إلى الكبح", f"يغلب الكبح ({ar(n)} مقابل {ar(p)})"
        return "متعارض", "الإشارات متعارضة بالتساوي"

    def say(S, sign):
        return "، و".join(t for s, t in S if s == sign)

    def window(S, a, b, lab):
        w, why = judge(S)
        t = f"{lab} ({_ard(d0 + timedelta(days=a))} إلى {_ard(d0 + timedelta(days=b))}): {why}"
        pos, neg = say(S, 1), say(S, -1)
        main, other = (neg, pos) if w in ("كابح", "يميل إلى الكبح") else (pos, neg)
        if main:
            t += ": " + main
        if other:
            t += "؛ ويخالف ذلك " + other
        return w, t + "."

    wa, ta = window(A, 3, 9, "الأسبوع الذي يبدأ بعد ٣ أيام")
    wb, tb = window(B, 7, 13, "والأسبوع الذي يبدأ بعد ٧ أيام")
    t = ("الحكم الموحد للمصدر المداري (بين القوسين نسبة الأسبوع الممطر تاريخيًا مع كل إشارة، والمعتاد ٣٣٪): "
         + ta + " " + tb)
    v = verdict(wh) or {}
    nxt = hv.get("next")
    if v.get("now") != "sup" and v.get("ret"):
        t += (f" وتبلغ العجلة الأطوار الداعمة قرابة {_ard(v['ret'])} بثقة {v['ret_conf']}، فتكون رطوبة المملكة مرجحة "
              f"بعدها بثلاثة أيام.")
    elif nxt and hv.get("now") != "warm":
        t += (f" وأبكر إشارة دعم قادمة: يتوقع النموذج الأمريكي أن يدفأ تباين الغرب قرابة {_ard(nxt)}، فإن تحقق كان "
              "الأسبوع الذي يليه بسبعة إلى عشرة أيام مرشحًا (توقع التباين لم تُقَس دقته).")
    core = (st or {}).get("core") or {}
    if core.get("read"):     # the core tool (coretool.live): where the core goes next, read beside the wheel's path
        t += " " + core["read"]
        w = core.get("ew_word")
        if w == "east":
            t += (" ويتفق هذا مع مسار العجلة نحو الأطوار الداعمة." if v.get("ret") or v.get("now") == "sup"
                  else " لكن العجلة لا تبلغ الأطوار الداعمة خلال مدى توقعها، فالتقدم بطيء.")
        elif w == "held" and v.get("ret"):
            t += " وهذا يخالف مسار العجلة، فموعد عودة الدعم أقل ثقة مما تقوله العجلة وحدها."
    tm = None
    try:
        tm = timing(st, d0)
    except Exception:  # noqa: BLE001  the timing rule never blocks the verdict
        tm = None
    if tm:
        t += " " + tm["p"]
    t += " والإشارة المدارية تجهّز الرطوبة ولا تصنع المطر وحدها دون أخدود أو تصادم."
    return {"p": t, "a": wa, "b": wb, "timing": tm}


# ------------------------------------------------------------------------------ timing rule of the warm event's core
# Fahad 18 Dec 2026 (thread «بناء منهج مُقاس لتوقيت أثر التذبذب»: «نعم اضفها.. لان ما ذكرته مهم جدا جدا»). Measured on
# ERA5 1998-2022 (doctor-formula core, 64x32 chi850) against PERSIANN-CDR Kingdom rain, events 25 days apart; checked on
# GFS analyses 2023-26 (out of sample). A wide-rain day = Kingdom mean in the top 20 % of its month.
#  - crossing 140E alone: no signal (days 7-18 after it: a wide-rain day 58 % vs 66 % usual; 87 events); the core sits
#    120-160E on two days in three, 37 % of crossings never reach 160E within 30 days, median 140->160 = 12 days (8-20).
#  - crossing 140E with the wheel strong (amp >= 1) east of the Indian Ocean (phases 5-8) within 2 days of it: days
#    7-18 74 %, rain x1.3 (n 44); without it 42 %, rain x0.6. GFS 2023-26: 83 % vs 71 % (n 6).
#  - crossing 160E = the trigger: rain from day +2, peak day +8 (x1.35); week starting 3 days later has a wide-rain
#    day 73 % vs 51 % (n 74). GFS 2023-26: 77 % vs 63 % (n 13).
#  - the jump guard of a crossing is 45 degrees a day (was 30) since 22 Dec 2026, so section 5 and the 160E box at the
#    top of the report agree on a one-day jump such as 140E -> 175E (GFS 22 Dec 06Z, 26 -> 27 Dec)
#  - all tropical signals together lose their skill by day ~14: a date further out is a watch, not a forecast.
TM_WATCH, TM_TRIG = 140, 160
TM_SUP = (5, 6, 7, 8)


def _tm_cross(ser, X):
    """eastward crossings of X in the core series [(date, lon)]: the day on X..X+60 after three days on X-80..X,
    no jump over 30 degrees"""
    out = []
    for k in range(3, len(ser)):
        d, c = ser[k]
        if not (X <= c % 360 < X + 60):
            continue
        if any((ser[k - j][0] - ser[k - j - 1][0]).days != 1 for j in range(0, 3)):
            continue
        if not all(X - 80 <= ser[k - j][1] % 360 < X for j in (1, 2, 3)):
            continue
        if abs((c - ser[k - 1][1] + 180) % 360 - 180) > 45:   # 45 (was 30): 22 Dec 2026 run 140E -> 175E in a day
            continue
        out.append(d)
    return out


def pick_cross(cr, d0):
    """the one crossing the whole report speaks of, as the box at the top (alert): the latest that has happened, else
    the FIRST forecast one. A run that takes the core back west and over the line again gave two dates (23 Dec 2026:
    27 Dec in the box, 6 Jan in section 5)"""
    done = [d for d in cr if d <= d0]
    return done[-1] if done else cr[0]


def timing(st, d0):
    """the measured timing rule on the core's analysed days + this run's forecast: {"p": sentence, "kind", "a", "b"}
    or None when the core is unknown"""
    from report2 import ar
    wce = ((((st or {}).get("lowwarm") or {}).get("pool") or {}).get("wce")) or {}
    S = {}
    for d, c in wce.get("hist") or []:
        S[date.fromisoformat(d)] = float(c)
    for r in wce.get("rows") or []:
        if r.get("core") is not None and not r.get("part"):
            S[date.fromisoformat(r["d"])] = float(r["core"])
    if not S:
        return None
    ser = sorted(S.items())
    end = ser[-1][0]
    when = lambda d: ("عبر" if d <= d0 else "يتوقع النموذج الأمريكي أن يعبر")
    tail = " وأي موعد أبعد من أسبوعين ترقّب لا توقع."
    trig = [d for d in _tm_cross(ser, TM_TRIG) if d + timedelta(days=11) >= d0]
    if trig:
        c = pick_cross(trig, d0)
        a, b, pk = c + timedelta(days=2), c + timedelta(days=11), c + timedelta(days=8)
        t = (f"وفي التوقيت: {when(c)} قلب الحدث الدافئ خط ١٦٠ شرقًا {'يوم' if c <= d0 else 'قرابة'} {_ard(c)}، وهذه "
             f"إشارة الإطلاق: تاريخيًا قد تسبق حالات خفيفة بعد يومين، ويبدأ الأثر الواضح بعد أسبوع، وتأتي ذروته من اليوم الثامن، فالنافذة من {_ard(a)} إلى "
             f"{_ard(b)} وذروتها قرابة {_ard(pk)} (يقع يوم ممطر واسع في الأسبوع الذي يبدأ بعد ثلاثة أيام من العبور في ٧٣٪ "
             "من المرات مقابل ٥١٪ معتادًا).")
        sh = (f"{when(c)} قلب الحدث الدافئ خط ١٦٠ شرقًا {'يوم' if c <= d0 else 'قرابة'} {_ard(c)}، وتاريخيًا قد "
              f"تسبق حالات خفيفة بعد يومين، ويبدأ الأثر الواضح بعد أسبوع، وتأتي ذروته من اليوم الثامن؛ فالنافذة من "
              f"{_ard(a)} إلى {_ard(b)}.")
        return {"p": t + tail, "short": sh, "kind": "trigger", "a": a.isoformat(), "b": b.isoformat(), "c": c.isoformat()}
    watch = [d for d in _tm_cross(ser, TM_WATCH) if d + timedelta(days=18) >= d0]
    if watch:
        c = watch[-1]
        wh = of(st)
        ok = []
        for k in range(-2, 3):
            r = day_row(wh, c + timedelta(days=k))
            if r is not None and r.get("amp", 0) >= 1 and r.get("phase") in TM_SUP:
                ok.append(r)
        head = f"وفي التوقيت: {when(c)} قلب الحدث الدافئ خط ١٤٠ شرقًا {'يوم' if c <= d0 else 'قرابة'} {_ard(c)}"
        if ok:
            a, b = c + timedelta(days=7), c + timedelta(days=18)
            g = c + timedelta(days=12)
            t = (head + "، والعجلة توافقه في أطوار غرب الهادئ بسعة فوق الواحد، فهذه إشارة ترقّب: تاريخيًا "
                 f"تكون نافذة الأثر من اليوم السابع إلى الثامن عشر بعد العبور، أي من {_ard(a)} إلى {_ard(b)} (يوم ممطر "
                 "واسع فيها في ٧٤٪ من المرات مقابل ٦٦٪ معتادًا، والمطر ١٫٣ ضعف). ويتأكد الموعد حين يعبر القلب خط ١٦٠ "
                 f"شرقًا، وهذا يحدث عادة بعد ١٢ يومًا من عبور ١٤٠ (بين ٨ و٢٠)، أي قرابة {_ard(g)}، فيبدأ الأثر بعده "
                 "بيومين.")
            sh = (f"{when(c)} قلب الحدث الدافئ خط ١٤٠ شرقًا {'يوم' if c <= d0 else 'قرابة'} {_ard(c)} والعجلة توافقه، "
                  f"وتاريخيًا يبدأ الأثر علينا بعد أسبوع إلى ١٨ يومًا، أي من {_ard(a)} إلى {_ard(b)}، ويتأكد حين يعبر خط ١٦٠ "
                  "(عادة بعد ١٢ يومًا).")
            return {"p": t + tail, "short": sh, "kind": "watch", "a": a.isoformat(), "b": b.isoformat(),
                    "c": c.isoformat(), "g": g.isoformat()}
        t = (head + "، لكن العجلة لا توافقه بطور داعم قوي، وعبور ١٤٠ وحده لا يُعتد به: تاريخيًا لا يزيد المطر بعده "
             "(يوم ممطر واسع في ٤٢٪ من المرات مقابل ٦٦٪ معتادًا)، ففي ثلث المرات لا يبلغ القلب خط ١٦٠ خلال شهر. "
             "فالإشارة تنتظر موافقة العجلة أو عبور القلب خط ١٦٠ شرقًا.")
        sh = (f"{when(c)} قلب الحدث الدافئ خط ١٤٠ شرقًا {'يوم' if c <= d0 else 'قرابة'} {_ard(c)} دون أن توافقه العجلة، "
              "وعبوره وحده لا يزيد مطرنا تاريخيًا؛ فالإشارة تنتظر موافقة العجلة أو عبوره خط ١٦٠ شرقًا.")
        return {"p": t + tail, "short": sh, "kind": "none", "a": None, "b": None, "c": c.isoformat()}
    last = ser[-1][1] % 360
    if last < TM_WATCH:
        t = (f"وفي التوقيت: لا يبلغ قلب الحدث الدافئ خط ١٤٠ شرقًا حتى {_ard(end)} في توقع النموذج الأمريكي، "
             "وأثره علينا يبدأ تاريخيًا بعد عبوره خط ١٦٠ شرقًا بيومين، فلا موعد لأثر مداري قبل ذلك.")
        sh = (f"لا يبلغ قلب الحدث الدافئ خط ١٤٠ شرقًا حتى {_ard(end)}، وأثره علينا يبدأ تاريخيًا بعد عبوره خط ١٦٠ "
              "شرقًا بيومين.")
        return {"p": t, "short": sh, "kind": "far", "a": None, "b": None}
    return None


# ------------------------------------------------------------------ the 160E alert at the top of the report
# Fahad 20 Dec 2026 («عطني تنبيه في التقرير اليومي عند وصول القلب إلى 160... تنبيه واضح وصريح»). The alert stands only
# on a REAL crossing: the core's analysed days (the history the runs keep, pool.wce.hist, before the report's day), never
# the forecast. The timing he accepted from the 20 Nov 2026 case (160E crossed 20 Nov; light rain 27 Nov, heavy 28,
# peak 29-30): onset about a week after the crossing, peak 8-10 days; light cases may come from day +2 (measured rule).
# A forecast crossing is only a soft «مراقبة» box, kept apart from the alert.
AL_DAYS = 12      # the alert stays on the report until the peak has passed


def _lonw(x):
    from report2 import ar
    x = x % 360
    return f"{ar(int(round(x)))} شرقًا" if x <= 180 else f"{ar(int(round(360 - x)))} غربًا"


def _span(a, b):
    from report2 import ar
    if a.month == b.month:
        return f"{ar(a.day)} و{_ard(b.isoformat())}"
    return f"{_ard(a.isoformat())} و{_ard(b.isoformat())}"


def _cross160(S):
    """eastward crossings of 160E in a core series [(date, lon)] (the same test as the watchdog's core160.py): a day east
    of 160E (160E-100W) after a day west of it (80-160E), at most two days apart"""
    east = lambda x: TM_TRIG <= x % 360 < 260
    return [d1 for (d0_, x0), (d1, x1) in zip(S, S[1:])
            if (d1 - d0_).days <= 2 and 80 <= x0 % 360 < TM_TRIG and east(x1)]


def alert(st, d0):
    """the core box at the TOP of the report, EVERY night (Fahad 22 Dec 2026: «ضع تنبيه القلب في التقرير كل ليلة مرة، ضعها
    في أعلى التقرير. هذه حالة استثنائية ولازم نتابعها»): {"kind": "alert"|"watch", "title", "p", "ul"} or None only
    when the core is unknown. «alert» (red) = a REAL crossing in the analysed days; «watch» = the nightly follow-up"""
    from report2 import ar
    wce = ((((st or {}).get("lowwarm") or {}).get("pool") or {}).get("wce")) or {}
    cyc = wce.get("cycle") or ""
    lastan = d0 - timedelta(days=1)
    try:
        lastan = min(lastan, datetime.strptime(cyc[:8], "%Y%m%d").date())
    except ValueError:
        pass
    A = {}
    for d, c in wce.get("hist") or []:
        if date.fromisoformat(d) <= lastan:     # the run's own date and before: analysed; later days are forecast
            A[date.fromisoformat(d)] = float(c)
    an = sorted(A.items())
    F = dict(A)
    for r in wce.get("rows") or []:
        dd = date.fromisoformat(r["d"])
        if r.get("core") is not None and not r.get("part") and dd > lastan:
            F[dd] = float(r["core"])
    fs = sorted(F.items())
    if not fs:
        return None
    fut = [(d, x) for d, x in fs if d > lastan]

    def after_line(c):
        """what this run does with the core after the crossing c: stays east, or falls back west"""
        aft = [(d, x) for d, x in fut if d > c]
        if not aft:
            return None
        back = next(((d, x) for d, x in aft if x % 360 < TM_TRIG - 5), None)
        if back:
            return (f"يتوقع النموذج الأمريكي أن يرتد القلب غربًا إلى خط {_lonw(back[1])} قرابة {_ard(back[0].isoformat())}، "
                    "وارتداده يضعف الإشارة حتى يعود شرقًا.")
        return f"ويبقيه النموذج الأمريكي شرق خط ١٦٠ حتى {_ard(aft[-1][0].isoformat())}، وبقاؤه هناك يطيل الدعم."

    real = [c for c in _cross160(an) if (d0 - c).days <= AL_DAYS]
    if real:
        c = real[-1]
        n = (d0 - c).days
        on, l2, p1, p2 = c + timedelta(days=7), c + timedelta(days=2), c + timedelta(days=8), c + timedelta(days=10)
        if n < 7:
            k = 7 - n
            left = "يوم واحد" if k == 1 else "يومين" if k == 2 else f"{ar(k)} أيام"
            stage = f"نحن في اليوم {ar(n)} بعد العبور، وبداية الأثر بعد {left}."
        elif n == 7:
            stage = "اليوم أول أيام الأثر المتوقع."
        elif n <= 10:
            stage = f"نحن في أيام الذروة المتوقعة (اليوم {ar(n)} بعد العبور)."
        else:
            stage = f"نحن في اليوم {ar(n)} بعد العبور، وأيام الذروة المتوقعة تنقضي."
        ul = [f"بداية الأثر علينا: قرابة {_ard(on.isoformat())}، أي بعد أسبوع من العبور، وقد تسبقها حالات خفيفة متفرقة من "
              f"{_ard(l2.isoformat())}.",
              f"الذروة: بين {_span(p1, p2)}، حين يتسع المطر ويقوى.",
              "كيف تبدأ: أول الحالات خفيفة من رطوبة البحر الأحمر مع أخاديد داعمة، وغالبًا في الحجاز والشمال الغربي، ثم يتسع "
              "المطر ويشتد عند الذروة.",
              "ما نراقبه: أن يواصل القلب سيره شرقًا نحو خط ١٨٠ فعبوره يقوي الإشارة، وأن يصلنا أخدود يلتقي برطوبة البحر "
              "الأحمر، وأن يتدفق البحر الأحمر بالرطوبة نحو السواحل.",
              "الشاهد: في نوفمبر عبر القلب خط ١٦٠ يوم ٢٠ نوفمبر، فبدأ مطر خفيف يوم ٢٧ وغزر يوم ٢٨ وبلغ ذروته يومي ٢٩ و٣٠ نوفمبر."]
        last = an[-1]
        ul.insert(0, f"القلب الآن: عند خط {_lonw(last[1])} في آخر يوم محلل ({_ard(last[0].isoformat())}).")
        aft = [(d, x) for d, x in an if d > c]
        x180 = next((d for d, x in aft if 180 <= x % 360 < 260), None)
        if x180:
            ul[4] = "ما نراقبه: أن يصلنا أخدود يلتقي برطوبة البحر الأحمر، وأن يتدفق البحر الأحمر بالرطوبة نحو السواحل."
            ul.insert(4, f"وعبر القلب خط ١٨٠ يوم {_ard(x180.isoformat())}، فقويت الإشارة.")
        elif aft and aft[-1][1] % 360 < 150:
            ul.insert(4, f"تنبه: ارتد القلب غربًا إلى خط {_lonw(aft[-1][1])} بعد العبور، فتضعف الإشارة حتى يعود شرقًا.")
        al = after_line(c)
        if al:
            ul.insert(1, "وفي التوقع: " + al.removeprefix("و"))
        return {"kind": "alert", "title": "تنبيه: عبر قلب الحدث الدافئ خط ١٦٠ شرقًا",
                "p": f"عبر قلب الحدث الدافئ خط ١٦٠ شرقًا يوم {_ard(c.isoformat())} في الأيام المحللة لا في التوقع، وهذه إشارة "
                     f"الإطلاق المؤكدة لأثر مداري على المملكة. {stage}",
                "ul": ul, "c": c.isoformat(), "on": on.isoformat(), "pk": [p1.isoformat(), p2.isoformat()]}
    # every other night: where the core is, and what this run does with it (a forecast crossing is only a hint)
    last = an[-1] if an else fs[0]
    x = last[1] % 360
    title = "متابعة القلب: لم يعبر خط ١٦٠ شرقًا بعد"
    if TM_TRIG <= x < 260:
        head = (f"القلب عند خط {_lonw(x)} في آخر يوم محلل ({_ard(last[0].isoformat())})، شرق خط ١٦٠ منذ أكثر من "
                f"{ar(AL_DAYS)} يومًا، فانقضى أثر عبوره.")
        title = "متابعة القلب: شرق خط ١٦٠ شرقًا"
    else:
        gap = TM_TRIG - x if x < TM_TRIG else None
        head = (f"القلب عند خط {_lonw(x)} في آخر يوم محلل ({_ard(last[0].isoformat())})"
                + (f"، على بعد {ar(int(round(gap)))} درجة غرب خط ١٦٠" if gap is not None else "")
                + "، ولم يعبره بعد في الأيام المحللة.")
    ul = []
    fc = [c for c in _cross160(fs) if c > lastan]
    if fc and not TM_TRIG <= x < 260:
        c = fc[0]
        on, p1, p2 = c + timedelta(days=7), c + timedelta(days=8), c + timedelta(days=10)
        ul.append(f"العبور المتوقع: قرابة {_ard(c.isoformat())} في توقع النموذج الأمريكي، وهو تلميح مبكر لا يُبنى عليه موعد "
                  "حتى يتحقق في الأيام المحللة.")
        al = after_line(c)
        if al:
            ul.append("بعد العبور: " + al.removeprefix("و"))
        ul.append(f"إن تحقق في موعده: بداية الأثر قرابة {_ard(on.isoformat())} والذروة بين {_span(p1, p2)}.")
    elif not TM_TRIG <= x < 260:
        ul.append(f"العبور المتوقع: لا يبلغ القلب خط ١٦٠ حتى {_ard(fs[-1][0].isoformat())} في توقع النموذج الأمريكي.")
    ul.append("ما يحسم: عبور حقيقي في الأيام المحللة، وعندها يصير هذا المربع تنبيهًا أحمر بموعد البداية والذروة.")
    return {"kind": "watch", "title": title, "p": head, "ul": ul, "c": fc[0].isoformat() if fc else None}


def early(st, d0):
    """«الطريق المبكر» (lowwarm.early_path, Fahad 19 Dec 2026): one short sentence from the pool rows, or None"""
    rows = (((st or {}).get("lowwarm") or {}).get("pool") or {}).get("rows") or []
    rr = [r for r in rows if r.get("ep") is not None and date.fromisoformat(r["d"]) >= d0]
    if not rr:
        return None
    w = next((r for r in rr if r.get("epk") == "warn"), None)
    if w:
        d = date.fromisoformat(w["d"])
        a, b = d + timedelta(days=7), d + timedelta(days=13)
        try:   # a core already past 160E in the analysed days confirms it (30 Dec 2026: the box said it had crossed)
            al = alert(st, d0)
        except Exception:  # noqa: BLE001
            al = None
        conf = ("وقد تأكد بعبور القلب خط ١٦٠ شرقًا." if al and al.get("kind") == "alert"
                else "ويتأكد حين يعبر القلب خط ١٦٠ شرقًا.")
        return (f"{'اليوم' if d == d0 else 'قرابة ' + _ard(d)} يجتمع الشرطان: الحدث الدافئ متركز في الغرب ويندفع شرقًا خلال "
                f"الأسبوع، وهذا إنذار مبكر؛ تاريخيًا يكون الأسبوع من {_ard(a)} إلى {_ard(b)} ممطرًا في ٥٦٪ من المرات مقابل "
                "٣٨٪ معتادًا، " + conf)
    p = next((r for r in rr if r.get("epk") == "prep"), None)
    if p:
        d = date.fromisoformat(p["d"])
        return (f"{'اليوم' if d == d0 else 'قرابة ' + _ard(d)} يندفع الدفء شرقًا نحو غرب الهادي، لكن الحدث لم يتركز في الغرب "
                "بعد؛ فهذا تمهيد لا إنذار، لأن الاندفاع وحده لا يرفع فرص مطرنا إلا قليلًا (٤٠٪ مقابل ٣٨٪). الإنذار حين "
                "يجتمع معه تركز الحدث في الغرب.")
    if rr[0].get("epk") == "back":
        return "الدفء يرتد غربًا نحو المحيط الهندي هذا الأسبوع، فلا إنذار مبكر بعودة الدعم."
    return "لا اندفاع واضحًا للدفء شرقًا في أيام التوقع، فلا إنذار مبكر بعودة الدعم."


def _ard(d):
    from report2 import ar
    from lowwarm import AR_MONTHS
    d = d if isinstance(d, date) else date.fromisoformat(d)
    return f"{ar(d.day)} {AR_MONTHS[d.month - 1]}"


def read(obs, fc):
    from report2 import ar
    if not obs:
        return None
    o = obs[-1]
    nm = lambda x: f"{x:.1f}".replace(".", "٫")
    t = f"عجلة المراحل الثماني: الطور {ar(o['phase'])} ({WHERE[o['phase']]}) بسعة {ar(nm(o['amp']))}"
    c = cls(o)
    if c == "weak":
        t += "، والتذبذب ضعيف فلا حكم للطور"
    else:
        t += f"، {'وهو داعم' if c == 'sup' else 'وهو كابح' if c == 'supr' else 'وهو تمهيد ودعم ضعيف' if c == 'sup6' else 'وهو طور انتقالي'}: تاريخيًا يصير الأسبوع الذي يبدأ بعد ٣ أيام ممطرًا في {ar(WET[o['phase']])}٪ من المرات مقابل ٣٣٪ معتادًا"
    nxt = next((r for r in fc if cls(r) == "sup"), None) if c != "sup" else None
    if nxt:
        k = (date.fromisoformat(nxt['d']) - date.fromisoformat(o['d'])).days
        cf = "عالية" if k <= 7 else "متوسطة" if k <= 12 else "منخفضة"
        t += f". ويتوقع النموذج الأمريكي أن تبلغ العجلة الأطوار الداعمة قرابة {_ard(nxt['d'])}، والثقة {cf}"
    elif fc:
        e = fc[-1]
        t += f". وفي آخر التوقع ({_ard(e['d'])}) الطور {ar(e['phase'])} بسعة {ar(nm(e['amp']))}"
    return t + "."


# ------------------------------------------------------------------------------ four-stage Hovmoller of the departure
# Dr. Khalid (11 Dec 2026): the main map is the value, his four-stage Hovmoller is its departure («تباين») and catches the
# reversal before it happens. Ours: each day minus the mean of the previous 15 days (seasonal cycle removed first),
# 15S-15N, his four sectors. N = 15 matched his 11-26 Dec 2026 Hovmoller best (corr 0.74; 120 days 0.11).
# Test ERA5 850 hPa Nov-Apr 1998-2022, Kingdom wet weeks (base 33 %): W (W1+W2) minus E (E1+E2) departure top vs bottom
# third -> week starting 7 days later wet 44 vs 24 %, 10 days 40 vs 26 % (21 of 22 seasons at 7 d); the value itself
# (no departure) gives 39/24 and 35/29 there, so the departure is the earlier warning. The near verdict stays the wheel
# (support phases 45 vs 14 % at 3 days; a 15-day-departure wheel only 40 vs 20 %, Fahad 11 Dec chose to keep it).
# ERA5 terciles -1.03/+0.99 scaled to the GFS 800 hPa spread (sd 1.88 vs 2.30) -> +-0.85.
HOV_N = 15
HOV_ON = 0.85
HOV_TEST = {"warm": (44, 40), "cold": (24, 26)}
HOV_SEC = (("E1", 0, 90), ("E2", 90, 180), ("W1", 180, 270), ("W2", 270, 360))


def hov(A, days, today, lo):
    rows = []
    for i in range(HOV_N, len(days)):
        b = A[i] - A[i - HOV_N:i].mean(0)
        v = [float(b[(lo >= a) & (lo < z)].mean()) for _, a, z in HOV_SEC]
        rows.append({"d": days[i].isoformat(), "s": [round(x, 2) for x in v],
                     "we": round((v[2] + v[3]) / 2 - (v[0] + v[1]) / 2, 2), "fc": days[i] > today})
    rows = [r for r in rows if (date.fromisoformat(r["d"]) - today).days >= -30]
    now = [r for r in rows if not r["fc"]]
    cur = now[-1] if now else None
    cls = lambda r: None if r is None else "warm" if r["we"] >= HOV_ON else "cold" if r["we"] <= -HOV_ON else "mid"
    nxt = None
    if cur and cls(cur) != "warm":
        nxt = next((r for r in rows if r["fc"] and cls(r) == "warm"
                    and (date.fromisoformat(r["d"]) - today).days <= 12), None)
    return {"rows": rows, "on": HOV_ON, "n": HOV_N, "now": cls(cur), "we": cur["we"] if cur else None,
            "next": nxt["d"] if nxt else None, "test": HOV_TEST, "read": hov_read(cur, cls(cur), nxt)}


# ------------------------------------------------------------------ the doctor's own Hovmoller (Fahad 12 Dec 2026:
# «أشعر ان هناك فرق بين خريطتنا وخريطة الدكتور»). His «Four-stage Hovmöller» (GFS 00 UTC 11 Dec run, 11-27 Dec) was
# read back to numbers (3-hourly, 4 sectors) and matched against our 800 hPa velocity potential, 15 S-15 N:
#   departure from the previous 15 days, 12 UTC snapshot (the old chart)     r 0.72 (0.41 for the run we drew)
#   the same, 00 UTC                                                         r 0.79
#   each sector minus the MEAN OF THE RUN'S OWN 16 DAYS, daily mean of 4 times  r 0.93
#   (the mean of the past 5 / 15 days added to that base: 0.86 / 0.62; 850 / 700 / 200 hPa or theta-e: no better)
# So his «تباين» is the run's forecast window against its own mean: it shows where the warm event goes inside the
# forecast. Run to run the GFS changes a lot (11 Dec 12 UTC and 12 Dec 00 UTC against his 00 UTC chart: 0.50 / 0.38),
# so a chart from a newer run can differ from his while the method is the same.
# The tested early warning (now / we / HOV_TEST) stays the analysed 15-day departure of today.
HOV_STEP = 6


def hov_window(wh, gfs_fields, cycle, today, fig_dir=None, log=print, lo=None):
    """the run's own Hovmoller: 6-hourly 800 hPa velocity potential f000..f384, daily means minus the window mean;
    wh = the wheel of the night (its hov is the tested 15-day departure; its forecast rows tell the agreement)"""
    H = (wh or {}).get("hov")
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime
    import lowwarm
    lo = _w()["lo"] if lo is None else lo
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    F = [("u8", r":UGRD:800 mb:"), ("v8", r":VGRD:800 mb:")]

    def get(fh):
        try:
            return fh, gfs_fields(cycle, fh, res="1p00", fields=F)
        except Exception as e:  # noqa: BLE001
            log("hov window", fh, "failed:", repr(e))
            return fh, None
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(get, range(0, 385, HOV_STEP)))
    P = {}
    for fh, g in got:
        if g is not None:
            P[t0 + timedelta(hours=fh)] = profile(lowwarm.chi800(g["u8"], g["v8"]), lo)
    if len(P) < 50:
        log("hov window: only", len(P), "times, old chart kept")
        return None
    base = np.mean(list(P.values()), 0)
    days = sorted({t.date() for t in P})
    rows = []
    for d in days:
        v = [p for t, p in P.items() if t.date() == d]
        if len(v) < 2:
            continue
        b = np.mean(v, 0) - base
        s = [float(b[(lo >= a) & (lo < z)].mean()) for _, a, z in HOV_SEC]
        rows.append({"d": d.isoformat(), "s": [round(x, 2) for x in s],
                     "we": round((s[2] + s[3]) / 2 - (s[0] + s[1]) / 2, 2), "fc": d > today})
    W = dict(H or {})
    W.update({"rows": rows, "mode": "window", "cycle": cycle, "today": today.isoformat()})
    W["path"] = hov_path(rows, today)
    try:      # the run's own wheel and the 6-hourly strip for the combined picture (composite.py)
        W.update(run_wheel(P, lo, today))
    except Exception as e:  # noqa: BLE001
        log("hov window wheel failed:", repr(e))
    tested = None
    if (H or {}).get("now"):
        tested = "وبالقياس المختبر (اليوم مقابل الخمسة عشر يومًا الماضية) " + hov_read({"we": H.get("we")}, H["now"], None)
    W["read"] = " ".join(x for x in (path_read(W["path"], (wh or {}).get("fc")), tested) if x)
    if fig_dir:
        draw_hov(W, os.path.join(fig_dir, "hovd.png"))
    log("hov window:", cycle, len(P), "times;", [(p["sec"], p["from"][5:], p["to"][5:]) for p in W["path"]])
    return W


def run_wheel(P, lo, today):
    """the doctor's wheel of the run (Fahad 12 Dec 2026, his combined picture): the run's 6-hourly profiles, a one-day
    running mean (24 h), minus the mean of the whole window (the same base as his Hovmoller), projected on OUR wheel's two
    EOFs and turned with its alignment, each component scaled by its spread in the window as his PCA panels are.
    GFS 00 UTC 11 Dec 2026 against his 27 frames: the same phase in 18 and the neighbouring phase in the other 9,
    amplitude correlation 0.62 (his path 3-2-3-4-5-6-7-8 from 13 to 24 Dec, ours 3-2-3-5-6-7-8). Not tested on rain: a picture of the run's
    progression; the tested reading stays the daily wheel (departure from the previous 15 days)."""
    W = _w()
    T = sorted(P)
    X = np.array([P[t] for t in T], dtype=float)
    n = len(T)
    w = np.array([.5, 1, 1, 1, .5])          # a true 24-hour mean of 6-hourly times (00 UTC not counted twice)
    S = np.array([np.average(X[max(0, k - 2):k + 3], 0, w[max(0, 2 - k):5 - max(0, k + 3 - n)]) for k in range(n)])
    D = S - S.mean(0)
    pc = (D @ W["eof"].T) / W["sd"]
    pc = pc / np.maximum(pc.std(0), 1e-6)
    a = float(W["sgn"]) * np.arctan2(pc[:, 1], pc[:, 0]) + float(W["off"])
    amp = np.hypot(pc[:, 0], pc[:, 1])
    wl = lambda k: round(float(lo[k]), 1)
    rows = [{"t": t.strftime("%Y-%m-%dT%H"), "r1": round(float(m * np.cos(x)), 3), "r2": round(float(m * np.sin(x)), 3),
             "pc1": round(float(p[0]), 3), "pc2": round(float(p[1]), 3), "amp": round(float(m), 2),
             "phase": phase_of(x), "warm": wl(int(np.argmax(d))), "cold": wl(int(np.argmin(d))),
             "fc": t.date() > today} for t, p, x, m, d in zip(T, pc, a, amp, D)]
    six = [[t.strftime("%Y-%m-%dT%H")] + [round(float(d[(lo >= a_) & (lo < z_)].mean()), 2) for _, a_, z_ in HOV_SEC]
           for t, d in zip(T, D)]
    return {"wwin": rows, "six": six, "wwin_read": wwin_read(rows, today)}


def wwin_read(rows, today):
    """the run wheel's path as spells of phase from today on (one day at least, so a flicker is not a step)"""
    from report2 import ar
    out = []
    for r in rows:
        d = date.fromisoformat(r["t"][:10])
        if d < today or r["t"][11:] != "12":
            continue
        ph = r["phase"] if r["amp"] >= 1 else 0
        if out and out[-1][0] == ph:
            out[-1][2] = d
        else:
            out.append([ph, d, d])
    out = [o for o in out if o[2] > o[1]] or out      # a one-day phase is a passage, not a stage of the path
    if not out:
        return None
    parts = []
    for ph, d0, d1 in out[:7]:
        when = _ard(d0) if d0 == d1 else f"{_ard(d0)} إلى {_ard(d1)}"
        parts.append(f"ضعيفة {when}" if not ph else f"الطور {ar(ph)} ({WHERE[ph]}) {when}")
    return "عجلة مدى التوقع (تباين أيام التشغيلة عن متوسطها): " + "، ثم ".join(parts) + "."


HOV_WARM = 0.5     # 10^6 m2/s above the window mean: a sector counts as the warm event's place


def hov_path(rows, today):
    """the warm event's sector day by day (the strongest sector above HOV_WARM, on a centred 3-day mean so a one-day
    flicker is not a move) as spells from today on"""
    M = np.array([r["s"] for r in rows], dtype=float)
    S = np.array([M[max(0, k - 1):k + 2].mean(0) for k in range(len(M))]) if len(M) else M
    out = []
    for r, s in zip(rows, S):
        if date.fromisoformat(r["d"]) < today:
            continue
        k = int(np.argmax(s))
        sec = HOV_SEC[k][0] if s[k] >= HOV_WARM else None
        if out and out[-1]["sec"] == sec:
            out[-1]["to"] = r["d"]
            out[-1]["peak"] = round(max(out[-1]["peak"], float(s[k])), 2)
        else:
            out.append({"sec": sec, "from": r["d"], "to": r["d"], "peak": round(float(s[k]), 2)})
    return [p for p in out if p["sec"]]


SEC_AR = {"E1": "الشرقي الأول (أفريقيا وغرب المحيط الهندي)", "E2": "الشرقي الثاني (شرق المحيط الهندي والقارة البحرية)",
          "W1": "الغربي الأول (وسط الهادئ)", "W2": "الغربي الثاني (الأطلسي)"}


def path_read(path, fc=None):
    if not path:
        return "مخطط التباين: لا يبرز حدث دافئ في أيام التوقع."
    fc = {r["d"]: r for r in fc or []}
    parts = []
    for p in path[:5]:
        when = _ard(p["from"]) if p["from"] == p["to"] else f"من {_ard(p['from'])} إلى {_ard(p['to'])}"
        t = f"{when} في القطاع {SEC_AR[p['sec']]}"
        if p["sec"] in ("W1", "W2"):     # one story with the wheel (Fahad 11 Dec 2026: «أحتاج توافق في جميع القراءات»)
            d0, d1 = date.fromisoformat(p["from"]), date.fromisoformat(p["to"])
            ws = [fc[x] for x in (str(d0 + timedelta(days=k)) for k in range((d1 - d0).days + 1)) if x in fc]
            if ws and all(r["amp"] < 1 for r in ws):
                t += " (والعجلة ضعيفة في هذه الأيام، فهو انتقال نسبي لا يرقى إلى دعم)"
            elif any(r["amp"] >= 1 and r["phase"] in SUP for r in ws):
                t += " (وتوافقه العجلة بطور داعم)"
            elif any(r["amp"] >= 1 and r["phase"] in SUPR for r in ws):
                t += " (بينما العجلة في طور كابح، فالإشارتان مختلفتان)"
        parts.append(t)
    return ("مخطط التباين (أيام التوقع مقارنة بمتوسطها): الحدث الدافئ " + "، ثم ".join(parts)
            + "؛ وهذا مسار توقع النموذج الأمريكي، وقد يتبدل من تشغيلة لأخرى.")


def hov_read(cur, c, nxt):
    if cur is None:
        return None
    from report2 import ar
    if c == "warm":
        t = (f"تباين الغرب دافئ اليوم: إنذار مبكر، فالأسبوع الذي يبدأ بعد ٧ أيام ممطر تاريخيًا في {ar(HOV_TEST['warm'][0])}٪ "
             f"من المرات وبعد ١٠ أيام في {ar(HOV_TEST['warm'][1])}٪ مقابل ٣٣٪ معتادًا")
    elif c == "cold":
        t = (f"تباين الشرق دافئ اليوم: الأسبوع الذي يبدأ بعد ٧ إلى ١٠ أيام أقل مطرًا تاريخيًا "
             f"({ar(HOV_TEST['cold'][0])}٪ إلى {ar(HOV_TEST['cold'][1])}٪ مقابل ٣٣٪)")
    else:
        t = "التباين بين الغرب والشرق متوازن اليوم: لا إنذار مبكر من مخطط التباين"
    if nxt:
        t += f"، ويتوقع النموذج الأمريكي أن يدفأ تباين الغرب قرابة {_ard(nxt['d'])} (توقع التباين لم تُقَس دقته)"
    return t + "."


# one drawing for both Hovmollers of the tab (Fahad 16 Dec 2026: «اجعلهما متطابقين وتكون الألوان بطريقة أسهل وعملية في
# التوقع المستقبلي»): the run's 6-hourly departure (24 h running mean), the same FIXED seven classes in every run (the
# same colour = the same strength from one night to the next), the day grid, the Indian Ocean half split from the
# Pacific-Atlantic half (the doctor's reading: the warm event leaving the Indian Ocean opens the way to our rain).
# Bounds in 10^6 m2/s from the GFS run window (|departure| median 0.66, 90th percentile 1.53, 15 Dec 18 UTC run).
HOV_BOUNDS = (-1.5, -0.8, -0.3, 0.3, 0.8, 1.5)
HOV_COLS = ("#13495a", "#2f8f8f", "#a9d8d3", "#f6f4ef", "#f8c9a0", "#e05a47", "#8f1d3a")   # our identity, 17 Dec 2026
HOV_COLS_OLD = ("#2b5c9b", "#6f9fd0", "#c6dbef", "#f4f2ed", "#f7cdb2", "#e2805f", "#b3302a")
HOV_NAMES = ("strong cold", "cold", "weak cold", "neutral", "weak warm", "warm", "strong warm")
HOV_SECN = ("MJO-EAST 1", "MJO-EAST 2", "MJO-WEST 1", "MJO-WEST 2")
HOV_SECR = ("Africa / W Indian", "E Indian / Maritime", "Central Pacific", "Atlantic")
HOV_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def hov_six(H):
    """the 6-hourly rows [time, E1, E2, W1, W2] of the chart; the daily rows at 12 UTC when the run gave none"""
    six = H.get("six")
    if six and len(six) >= 10:
        return six
    return [[r["d"] + "T12"] + list(r["s"]) for r in H.get("rows") or []]


def hov_panel(fig, ax, six, d0, mark, cycle, fs=1.0, cbar=None, boxes=True):
    """draw the Hovmoller on ax; y = days from d0 12 UTC (so day k of the daily rows sits at y = k, the page's
    day marker reads that); mark = the datetime marked (the day shown); returns the colour bar"""
    from matplotlib.colors import BoundaryNorm, ListedColormap
    from scipy.ndimage import zoom
    T = [datetime.strptime(r[0], "%Y-%m-%dT%H") for r in six]
    M = np.array([r[1:] for r in six], dtype=float)
    b0 = datetime(d0.year, d0.month, d0.day, 12)
    yy = np.array([(t - b0).total_seconds() / 86400 for t in T])
    Z = zoom(M, (3, 10), order=3) if len(T) >= 4 else M
    y = np.linspace(yy[0], yy[-1], Z.shape[0])
    x = np.linspace(-.5, 3.5, Z.shape[1])
    lv = [-99] + list(HOV_BOUNDS) + [99]
    cm = ListedColormap(HOV_COLS)
    cf = ax.contourf(x, y, Z, levels=lv, cmap=cm, norm=BoundaryNorm(lv, cm.N))
    ax.contour(x, y, Z, levels=[HOV_BOUNDS[2], HOV_BOUNDS[3]], colors="#9a948a", linewidths=.35, alpha=.6)
    ax.set_xlim(-.5, 3.5)
    ax.set_ylim(yy[0], yy[-1])
    for k in range(int(np.ceil(yy[0] + .5)), int(yy[-1] + .5) + 1):      # a faint line at every 00 UTC
        ax.axhline(k - .5, color="#ffffff", lw=.5, alpha=.7, zorder=2)
    ax.axvline(1.5, color="#3a3a3a", lw=1.1, ls=(0, (4, 3)), zorder=3)
    ax.text(.5, 1.006, "Indian Ocean side", transform=ax.get_xaxis_transform(), ha="center", va="bottom",
            fontsize=7.2 * fs, color="#6a6458", fontweight="bold")
    ax.text(2.5, 1.006, "Pacific / Atlantic side", transform=ax.get_xaxis_transform(), ha="center", va="bottom",
            fontsize=7.2 * fs, color="#6a6458", fontweight="bold")
    ax.set_xticks(range(4))
    ax.set_xticklabels([f"{a}\n{b}" for a, b in zip(HOV_SECN, HOV_SECR)], fontsize=6.6 * fs, fontweight="bold")
    days = [b0.date() + timedelta(days=k) for k in range(int(np.ceil(yy[0])), int(np.floor(yy[-1])) + 1)]
    yt = [(d - b0.date()).days for d in days][::3]
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{(b0.date() + timedelta(days=k)).day} {HOV_MON[(b0.date() + timedelta(days=k)).month - 1]}"
                        for k in yt], fontsize=7.6 * fs)
    ax.tick_params(length=2)
    ym = (mark - b0).total_seconds() / 86400
    ax.axhline(ym, color="#111111", lw=1.5, zorder=4)
    ax.plot([3.5], [ym], marker="<", color="#111111", ms=7 * fs, clip_on=False, zorder=5)
    sv = M[int(np.argmin(np.abs(yy - ym)))]
    span = yy[-1] - yy[0]
    if boxes:
      ax.text(-.42, yy[-1] - span * .012, f"GFS {cycle[8:10]} UTC {cycle[:4]}-{cycle[4:6]}-{cycle[6:8]}  •  "
            f"{mark:%Y-%m-%d %H} UTC", fontsize=7 * fs, color="#333", va="top", zorder=6,
            bbox=dict(boxstyle="round,pad=0.25", fc="#f3efe6", ec="#d9d2c3", lw=.6))
      ax.text(-.42, yy[0] + span * .015, f"warm event: {HOV_SECN[int(np.argmax(sv))]}  •  "
            f"cold event: {HOV_SECN[int(np.argmin(sv))]}", fontsize=7 * fs, color="#111", va="bottom", zorder=6,
            fontweight="bold", bbox=dict(boxstyle="round,pad=0.3", fc="#fbf9f4", ec="#111111", lw=.8))
    from matplotlib.cm import ScalarMappable
    sm = ScalarMappable(norm=BoundaryNorm(range(8), cm.N), cmap=cm)      # seven equal boxes, one name each
    cb = fig.colorbar(sm, ax=ax, **(cbar or {"fraction": .05, "pad": .02}))
    cb.set_ticks([k + .5 for k in range(7)])
    cb.set_ticklabels(list(HOV_NAMES))
    cb.ax.tick_params(labelsize=6.8 * fs, length=0)
    cb.outline.set_edgecolor("#999")
    return cb


HOV_NUMERIC = True    # Fahad 19 Dec 2026: the day-by-day table with its numbers «جميلة جدا وواضحة، أحسن من خريطتنا»


def hov_numbers(fig, ax, rows, k0, P):
    """the Hovmoller as a table: one row a day (top = first day), four sector cells coloured by the named classes and
    carrying their value; y = row index k (the page's day marker reads H["ax"] with lo/hi inverted)"""
    from matplotlib.colors import BoundaryNorm, ListedColormap
    S = np.array([r["s"] for r in rows], dtype=float)
    n = len(rows)
    cm = ListedColormap(HOV_COLS)
    lv = [-99] + list(HOV_BOUNDS) + [99]
    ax.imshow(S, aspect="auto", cmap=cm, norm=BoundaryNorm(lv, cm.N), extent=(-.5, 3.5, n - .5, -.5),
              interpolation="nearest")
    for i in range(n):
        for j in range(4):
            v = S[i, j]
            ax.text(j, i, f"{v:+.1f}".replace("-", "−"), ha="center", va="center", fontsize=10.5,
                    color="white" if abs(v) > 1.5 else P["ink"], fontweight="bold" if i == k0 else None)
    for i in range(1, n):
        ax.axhline(i - .5, color=P["paper"], lw=1.2)
    for j in range(1, 4):
        ax.axvline(j - .5, color=P["paper"], lw=1.2)
    ax.axvline(1.5, color=P["ink"], lw=1.3, ls=(0, (4, 3)))
    ax.add_patch(plt_rect(-.5, k0 - .5, 4, 1, P["ink"]))
    ax.set_xlim(-.5, 3.5)
    ax.set_ylim(n - .5, -.5)
    ax.set_xticks(range(4))
    ax.set_xticklabels([f"{a}\n{b}" for a, b in zip(HOV_SECN, HOV_SECR)], fontsize=9, fontweight="bold")
    ax.xaxis.tick_top()
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{date.fromisoformat(r['d']).day} {HOV_MON[date.fromisoformat(r['d']).month - 1]}"
                        + ("  (fc)" if r.get("fc") and k < k0 else "") for k, r in enumerate(rows)], fontsize=9.5)
    ax.tick_params(length=0)
    for k, r in enumerate(rows):
        if k == k0:
            ax.get_yticklabels()[k].set_fontweight("bold")
    # the key: seven named classes
    from matplotlib.patches import Patch
    hs = [Patch(fc=c, ec="none", label=nm) for c, nm in zip(HOV_COLS, HOV_NAMES)]
    ax.legend(handles=hs, loc="upper left", bbox_to_anchor=(1.02, 1), frameon=False, fontsize=8.5, title="class",
              title_fontsize=8.5)


def plt_rect(x, y, w, h, c):
    from matplotlib.patches import Rectangle
    return Rectangle((x, y), w, h, fill=False, ec=c, lw=2.2, zorder=5)


def draw_hov(H, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = H["rows"]
    if len(rows) < 10:
        return
    k0 = max([k for k, r in enumerate(rows) if not r["fc"]] or [0])
    win = H.get("mode") == "window"
    if win:
        td = H.get("today") or rows[k0]["d"]
        k0 = next((k for k, r in enumerate(rows) if r["d"] == td), k0)
    d0 = date.fromisoformat(rows[0]["d"])
    dk = date.fromisoformat(rows[k0]["d"])
    try:
        import mapid
        if mapid.ON:          # our identity (Fahad 17 Dec 2026: «جميع خرائط الموقع انقلها للهوية الجديدة»)
            with plt.rc_context({"font.family": mapid.FAM}):
                return _draw_hov_id(H, path, rows, k0, win, d0, dk, mapid)
    except ImportError:
        pass
    fig, ax = plt.subplots(figsize=(7.4, 6.2), dpi=170)
    fig.patch.set_facecolor("#faf8f3")
    hov_panel(fig, ax, hov_six(H), d0, datetime(dk.year, dk.month, dk.day, 12), H.get("cycle", ""), fs=1.1,
              cbar={"shrink": .9, "pad": .02})
    if win:
        ax.set_title("Four-stage Hovmöller: departure from the forecast window's own mean\n"
                     "800 hPa convergence potential 15S-15N, every 6 h (24 h mean)", fontsize=9.5, pad=16)
    else:
        ax.set_title(f"Four-stage Hovmöller: departure from the previous {H['n']} days\n"
                     "800 hPa convergence potential 15S-15N", fontsize=9.5, pad=16)
    fig.tight_layout()
    pos, yl = ax.get_position(), ax.get_ylim()
    # where the days sit in the picture, so the page moves a day marker with the wheel's day slider (Fahad 11 Dec 2026:
    # «مخطط هوفمولر ايضا لا يتحرك مع الأيام»); y = k for day k of the rows (12 UTC)
    H["ax"] = {"x0": round(float(pos.x0), 4), "x1": round(float(pos.x1), 4), "y0": round(float(pos.y0), 4),
               "y1": round(float(pos.y1), 4),
               "lo": round(float(yl[0]), 3), "hi": round(float(yl[1]), 3)}
    fig.savefig(path, facecolor="#faf8f3")
    plt.close(fig)


def _draw_hov_id(H, path, rows, k0, win, d0, dk, M):
    """the Hovmoller in our identity: the dark header with the day's numbers, the chart on paper"""
    import matplotlib.pyplot as plt
    P = M.P
    six = hov_six(H)
    T = [datetime.strptime(r[0], "%Y-%m-%dT%H") for r in six]
    A = np.array([r[1:] for r in six], dtype=float)
    mk = datetime(dk.year, dk.month, dk.day, 12)
    sv = A[int(np.argmin([abs((t - mk).total_seconds()) for t in T]))]
    ws, cs = int(np.argmax(sv)), int(np.argmin(sv))
    # where the warm event sits at the end of the run
    se = A[-1]
    we = int(np.argmax(se))
    sh = lambda i: HOV_SECN[i].replace("MJO-", "").title()
    cards = [("Warm event", sh(ws), HOV_SECR[ws], P["coral"]),
             ("Cold event", sh(cs), HOV_SECR[cs], P["teal"]),
             ("At the run's end", sh(we), f"warm event, {T[-1].day} {HOV_MON[T[-1].month - 1]}", P["coral"])]
    W_, Hh = 11.0, 9.4
    hdr = 1.3
    fig = plt.figure(figsize=(W_, Hh), dpi=130, facecolor=P["paper"])
    cyc = H.get("cycle", "")
    sub = (f"{M.D.WK[dk.weekday()]} {dk.day} {M.D.MON[dk.month - 1]} {dk.year}   ·   {M.run_txt('GFS', cyc)}   ·   "
           + ("departure from the run's own mean" if win else f"departure from the previous {H['n']} days"))
    M.D.header(fig, 18, "FOUR-STAGE HOVMOLLER", sub, cards, hdr / Hh)
    ax = fig.add_axes([.12, .1, .66, 1 - hdr / Hh - .145])
    ax.set_facecolor(P["paper"])
    if HOV_NUMERIC:
        hov_numbers(fig, ax, rows, k0, P)
    else:
        hov_panel(fig, ax, six, d0, mk, cyc, fs=1.25, cbar={"fraction": .06, "pad": .025}, boxes=False)
    for s_ in ax.spines.values():
        s_.set_edgecolor(P["line"])
    fig.text(.12, .035, ("800 hPa convergence potential 15°S-15°N, daily mean, 10^6 m²/s  ·  " if HOV_NUMERIC else
                         "800 hPa convergence potential 15°S-15°N, every 6 h (24 h mean)  ·  ")
             + "coral: warm event (air meets and rises)  ·  teal: cold event", fontsize=8, color=P["muted"])
    pos, yl = ax.get_position(), ax.get_ylim()
    H["ax"] = {"x0": round(float(pos.x0), 4), "x1": round(float(pos.x1), 4), "y0": round(float(pos.y0), 4),
               "y1": round(float(pos.y1), 4),
               "lo": round(float(yl[0]), 3), "hi": round(float(yl[1]), 3)}
    fig.savefig(path, facecolor=P["paper"])
    plt.close(fig)
