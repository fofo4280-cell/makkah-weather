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
from datetime import date, timedelta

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
            A.append((1, "الرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي شرقية (٤٢٪)"))
        elif u >= LW.U_WEST or (uch is not None and uch >= -LW.U_TURN):
            A.append((-1, "الرياح الاستوائية عند ٨٠٠ فوق المحيط الهندي " + ("غربية" if u >= LW.U_WEST else "تتحول غربية")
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
    t += " والإشارة المدارية تجهّز الرطوبة ولا تصنع المطر وحدها دون أخدود أو تصادم."
    return {"p": t, "a": wa, "b": wb}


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


def draw_hov(H, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy.ndimage import zoom
    rows = H["rows"]
    if len(rows) < 10:
        return
    M = np.array([r["s"] for r in rows])
    k0 = max([k for k, r in enumerate(rows) if not r["fc"]] or [0])
    fig, ax = plt.subplots(figsize=(6.4, 7.6), dpi=170)
    fig.patch.set_facecolor("#faf8f3")
    Z = zoom(M, (4, 8), order=3)
    y = np.linspace(0, len(rows) - 1, Z.shape[0])
    x = np.linspace(-0.5, 3.5, Z.shape[1])
    v = max(float(np.nanpercentile(np.abs(M), 98)), 1.0)
    cf = ax.contourf(x, y, Z, levels=np.linspace(-v, v, 21), cmap="RdBu_r", extend="both")
    ax.set_xticks(range(4))
    ax.set_xticklabels(["MJO-EAST 1\nAfrica / W Indian", "MJO-EAST 2\nE Indian / Maritime", "MJO-WEST 1\nCentral Pacific",
                        "MJO-WEST 2\nAtlantic"], fontsize=7.5)
    mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    yt = list(range(0, len(rows), 3))
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{int(rows[k]['d'][8:])} {mon[int(rows[k]['d'][5:7]) - 1]}" for k in yt], fontsize=8)
    ax.axhline(k0, color="#111", lw=1.2, ls="--")
    ax.text(3.45, k0 + 0.35, "today · GFS forecast above", ha="right", fontsize=7.5, color="#111")
    ax.set_title(f"Four-stage Hovmöller: departure from the previous {H['n']} days\n"
                 "800 hPa convergence potential 15S-15N   + warm event   − cold event", fontsize=9.5)
    c = fig.colorbar(cf, ax=ax, shrink=0.82)
    c.set_label(r"$10^6\ m^2\ s^{-1}$", fontsize=8)
    c.ax.tick_params(labelsize=7)
    fig.tight_layout()
    pos, yl = ax.get_position(), ax.get_ylim()
    # where the days sit in the picture, so the page moves a day marker with the wheel's day slider (Fahad 11 Dec 2026:
    # «مخطط هوفمولر ايضا لا يتحرك مع الأيام»)
    H["ax"] = {"x0": round(float(pos.x0), 4), "x1": round(float(pos.x1), 4), "y0": round(float(pos.y0), 4),
               "y1": round(float(pos.y1), 4),
               "lo": round(float(yl[0]), 3), "hi": round(float(yl[1]), 3)}
    fig.savefig(path, facecolor="#faf8f3")
    plt.close(fig)
