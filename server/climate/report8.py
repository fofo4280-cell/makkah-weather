"""The short nightly report (layout 8; Fahad 9 Dec 2026, 07:50 Makkah: «حسن التقرير نختصر شيء كبير منه. نبى نركز فقط
على الخلاصة ...»). It REPLACES the published layout of the 3 Dec charter (report7) where they differ; report7 still builds
every section and the internal analysis underneath, and stays the fallback.

Four sections:
  ١ الخلاصة          today's case region by region and WHAT its rain relies on: convection, the cold northern trough,
                      or both together. A trough is credited to a region only when its axis really reaches it (an axis
                      point within 4 degrees of longitude, at or south of the region's latitude + 2, at least 30 m below
                      normal at 500 hPa) AND the 500 hPa ascent of the engine over that region is at least medium;
                      «نادر جدًا أن يؤثر الأخدود البارد حتى جيزان ولا حتى عسير». Then what starts today or tomorrow
                      («اليوم أول يوم ...» / «غدًا تبدأ ...»), and at the end the glimpses (one- or two-day local
                      chances, never called a wave) with our confidence, occurrence chance and spread in percent.
  ٢ أماكن الأمطار    regions with their cities and governorates, «مرجحة» and «متوقعة» only («محتملة» dropped).
  ٣ أقرب موجة خصب   a fertile spell of several days; the MJO track read 40 days ahead (FIR beat, Dr. Khalid's method),
                      the three warning stages and the five components (report7's section).
  ٤ الموجات الباردة  (Nov-Apr; heat waves May-Sep): report7's section 8 plus the dry trough signs read as cold pushes:
                      where the push comes from, the polar trough behind it, the cooling by region, northern rain.
"""
import json
import os
import re
from datetime import date, timedelta

import report2 as R2
import report6 as R6
import report7 as R7
from report2 import ar, jl, sec, ar_date

LAYOUT = 8
HEAD = ("خلاصة اليوم", "أين تمطر اليوم", "مكة وما حولها", "الأخاديد القادمة", "نافذة الخصب القادمة", "الموجة الباردة")
HEAD4 = ("الخلاصة", "أماكن الأمطار المرجحة والمتوقعة اليوم", "أقرب موجة خصب قادمة", "الموجات الباردة القادمة على السعودية")
HEAD_HOT = "الموجة الحارة"
D = tuple(ar(k) for k in range(1, 7))
MAX_WORDS = 1000
MARGIN = 100       # a rewrite a few words over is still published: 28 Dec 2026 the 3 km rain table was held back at 1013
TABLE_BASE = 150   # words of the section 2 places table inside MAX_WORDS; a wider rainy day's places are never cut


def word_cap(rep):
    """MAX_WORDS, raised by the places table's words beyond TABLE_BASE: 17 Dec 2026 the 3 km rain-table rewrite
    added rows (1019 > 1000) and was held back by its own rainy places. The line of the coming case (nextcase.py)
    has its own room too: 31 Dec 2026 it alone took the rewrite to 1125"""
    import report5 as R5
    n = case = 0
    try:
        for sct in rep.get("sections") or []:
            case += sum(R5.words(b["p"]) for b in sct.get("blocks") or []
                        if str(b.get("p") or "").startswith(("الحالة القادمة: ", "الحالة القائمة: ")))
            if not str(sct.get("heading", "")).startswith(D[1]):
                continue
            for b in sct.get("blocks") or []:
                if "table" in b:
                    t = b["table"]
                    n += sum(R5.words(str(x)) for x in t["head"]) + sum(R5.words(str(x)) for r in t["rows"] for x in r)
    except Exception:  # noqa: BLE001
        n = case = 0
    return MAX_WORDS + MARGIN + max(0, n - TABLE_BASE) + case

# region centres (lat, lon) for the trough-reach test
REG_LL = {"جازان": (17.0, 42.7), "نجران": (17.8, 45.5), "عسير": (18.6, 42.6), "الباحة": (20.0, 41.5),
          "مكة المكرمة": (21.4, 40.4), "المدينة المنورة": (24.5, 39.6), "الرياض": (24.7, 46.7),
          "الشرقية": (25.5, 49.5), "القصيم": (26.3, 43.9), "حائل": (27.5, 41.7), "تبوك": (28.4, 36.6),
          "الجوف": (29.9, 39.9), "الحدود الشمالية": (30.9, 41.1)}
SOUTH = ("جازان", "نجران", "عسير", "الباحة", "مكة المكرمة")


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _reg_of(name):
    return next((k for k in REG_LL if k in name), None)


def trough_reach(C, region):
    """True when a 500 hPa trough really acts on the region today: its axis reaches it and the ascent is there"""
    ll = REG_LL.get(_reg_of(region) or "")
    if not ll:
        return False
    d0 = C["day0"].isoformat()
    hit = False
    for t in C["st"].get("troughs") or []:
        for x in t["days"]:
            if x["d"] != d0:
                continue
            for la, lo, an in x.get("axis") or []:
                if abs(lo - ll[1]) <= 4 and la <= ll[0] + 2 and an <= -30:
                    hit = True
    if not hit:
        return False
    try:
        import report5 as R5
        zs = [z for z in C.get("e0") or [] if R5.ZONE_REG.get(z["zone"], "") == _reg_of(region)]
        if zs:
            return max(z["comp"]["D"] for z in zs) >= 0.35
    except Exception:  # noqa: BLE001
        pass
    return True


def mech_class(m):
    if "دون إسناد" in m:
        return "نموذجنا وحده، والمكونات لا تفسره"
    t = "أخدود" in m
    c = "حمل" in m or "تضاريس" in m or "تسخين" in m
    if t and c:
        return "الحمل الحراري مع الأخدود البارد معًا"
    if t:
        return "الأخدود البارد القادم من الشمال"
    if "طبقي" in m:
        return "هطول طبقي فوق طبقة رطبة"
    if "بحري" in m:
        return "خلايا بحرية ليلية"
    return "الحمل الحراري" + (" التضاريسي" if "تضاريس" in m else "")


def verified_rows(C):
    """today's rows at «مرجحة» or «متوقعة» only, the trough taken out of every region it does not really reach"""
    out = []
    for r in R7.today_rows(C):
        if not any(w in r[3] for w in ("مرجح", "متوقع")):
            continue
        r = list(r)
        if "أخدود" in r[4] and not trough_reach(C, r[0]):
            r[4] = ("حمل حراري تضاريسي" if "تضاريس" in r[4] else "حمل حراري")
            r.append("unverified")
        out.append(r)
    return out


# ------------------------------------------------------------------ today's places: our model AND the ingredients
# Fahad 11 Dec 2026 («اعتمد على نتائجنا بدقة عالية», then «الاثنان معًا»): a region is named only when our 3 km model
# shows rain there (its share of the region wet with 1 mm or more), and the ingredients reading raises or lowers the
# grade and gives the cause. Why: 27 Nov-8 Dec, 12 days x 13 regions against satellite rain (wet1 >= 2 % of the region),
# the ingredients' «متوسطة» and above verified POD .22 FAR .55 CSI .17, our model's >= 2 % POD .32 FAR .08 CSI .31.
# Before tonight's run of our model is complete (the early and night passes) the GFS 0.25 forecast of the same cycle
# stands in, said so; the rain-table rewrite at ~2 AM replaces it with our model.
NO_TOWN = "حيث يُظهر نموذجنا المطر"      # the place cell of a rainy region without a named town (any number of rows)
GATE, HIGH = 0.005, 0.05          # share of the region wet: named / «متوقعة»
OBS_WET = 0.02                    # observed: 2 % of the region wet with 1 mm or more (report7's areal criterion)
# the grade of each place where our model alone calls the rain: region -> {place: (kind, level, time)}. A region's row
# carries its strongest grade, and that is not every town's: 28 Dec 2026 Al-Jumum (0.8 mm) was given the «أمطار غزيرة» of
# Al-Fawwarah, 23 mm in the same region
GRADES = {}
RAIN_SEC = [None]                 # the rain section of our model (rainreport) when the rewrite passes it in
BINS = ((GATE, HIGH), (HIGH, 2.0))


def calib(st, src="ours"):
    """our own record: how often a region that the model wetted at each grade was observed wet (verif.obs), and how
    often an ingredients-only call (model dry) was. {bin: (n, hits)}; recomputed every night, so it grows with the log"""
    H = (st.get("cover_hist") or {}).get(src) or {}
    V = st.get("verif") or {}
    ob, fc = V.get("obs") or {}, V.get("fc") or {}
    out = {b: [0, 0] for b in BINS}
    out["eng"] = [0, 0]
    for d, o in ob.items():
        if d not in H:
            continue
        for reg, w in (o.get("regions") or {}).items():
            c = (H[d].get("regions") or {}).get(reg, 0) or 0
            wet = (w or 0) >= OBS_WET
            for b in BINS:
                if b[0] <= c < b[1]:
                    out[b][0] += 1
                    out[b][1] += wet
            lv = ((fc.get(d) or {}).get("regions") or {}).get(reg)
            if c < GATE and lv in ("مرجحة", "قوية", "متوقعة"):
                out["eng"][0] += 1
                out["eng"][1] += wet
    return out


def model_day(C):
    """(source, {region: wet share}) for the report day: our model, else the GFS stand-in, else None"""
    H = C["st"].get("cover_hist") or {}
    k = C["day0"].isoformat()
    for src in ("ours", "gfs"):
        x = (H.get(src) or {}).get(k)
        if x and x.get("regions") is not None:
            return src, x["regions"]
    return None, None


def _rate(cb, c):
    b = BINS[1] if c >= HIGH else BINS[0]
    n, h = cb.get(b) or (0, 0)
    if n < 5:
        return "لم تتجمع حالات كافية"
    return f"{ar(round(100 * h / n))}٪ من {ar(n)} حالة"


def _strip_level(t):
    for w in ("متوقعة", "مرجحة", "محتملة", "متوقع", "مرجح", "محتمل"):
        t = t.replace(" " + w, "").replace(w, "")
    return t.strip() or "أمطار"


def joint_rows(C):
    """today's rows from our model and the ingredients together; rows are [region, places, timing, kind+grade,
    mechanism, verified rate]. None when no model day is known (then the ingredients rows stand alone)"""
    GRADES.clear()
    src, M = model_day(C)
    if M is None:
        return None, None
    eng = {r[0]: r for r in R7.today_rows(C)}
    tab = {}
    rs = RAIN_SEC[0] or {}
    for t in rs.get("table") or []:
        tab.setdefault(t["region"], []).append(t)
    cb = calib(C["st"], src)
    out = []
    for reg, c in sorted(M.items(), key=lambda kv: -(kv[1] or 0)):
        if (c or 0) < GATE:
            continue
        e = eng.get(reg)
        e_ok = bool(e) and any(w in e[3] for w in ("مرجح", "متوقع"))
        lvl = "متوقعة" if c >= HIGH else "مرجحة"
        why = ""
        if e_ok and lvl == "مرجحة":
            lvl, why = "متوقعة", "، وترفعها المكونات"
        elif not e and lvl == "متوقعة":
            lvl, why = "مرجحة", "، والمكونات لا تسندها فتنزل درجة"
        T = tab.get(reg) or []
        if e:
            places, timing, kind = e[1], e[2], _strip_level(e[3])
            if "أخدود" in e[4] and not trough_reach(C, reg):
                mech = "حمل حراري تضاريسي" if "تضاريس" in e[4] else "حمل حراري"
            else:
                mech = e[4]
        else:
            pl = [p for t in T for p in (t["heavy"] + t["moderate"] + t["light"])]
            places = jl(list(dict.fromkeys(pl))[:5]) if pl else NO_TOWN
            timing = jl(list(dict.fromkeys(t["window"] for t in T))) if T else "خلال اليوم"
            kind = ("أمطار غزيرة" if any(t["heavy"] for t in T) else "أمطار متوسطة" if any(t["moderate"] for t in T)
                    else "أمطار خفيفة")
            mech = "يُظهره نموذجنا دون إسناد واضح من المكونات"
            g = GRADES[reg] = {}
            for key, word in (("heavy", "أمطار غزيرة"), ("moderate", "أمطار متوسطة"), ("light", "أمطار خفيفة")):
                for t in T:
                    for p in t[key]:
                        g.setdefault(p, (word, lvl, t["window"]))
        share = f"{ar(round(100 * c))}٪" if c >= 0.01 else "أقل من ١٪"
        out.append([reg, places, timing, f"{kind} {lvl}", mech,
                    f"يبلل {share} من المنطقة{why}؛ تحقق مثله {_rate(cb, c)}"])
    return src, out


def town_grade(nm):
    """(kind, level, time) of our model's rain on this very town, None when its region's row is not our model's alone"""
    return next((g[nm] for g in GRADES.values() if nm in g), None)


# ------------------------------------------------------------------ glimpses
def glimpses(C, case=None):
    """one- or two-day local chances: never a wave (Fahad 9 Dec 2026), each with our confidence, its occurrence chance
    and its spread in percent. Operating figures, not calibrated: confidence by lead time; occurrence from the hourly
    engine call inside 6 days, else from the big-picture strength; spread = the wave_rain cover"""
    import engine as E
    d0, out = C["day0"], []
    for x in C.get("wall") or []:
        if not x.get("glimpse") or _d(x["start"]) < d0 or _d(x["end"]) <= d0:    # today itself is section 2's table
            continue
        cv = (x.get("cover") or 0) * 100
        regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
        per = ar_date(_d(x["start"])) + ("" if x["end"] == x["start"] else " و" + ar_date(_d(x["end"]), weekday=False))
        if case and _d(case["a"]) <= _d(x["end"]) and _d(x["start"]) <= _d(case["b"]):
            # a day of the case named in section 4 (nextcase.py) is not «a limited chance»: the same days must not be
            # small in the summary and a case below (Fahad 11 Dec 2026: all readings agree; seen 1-2 Jan 2027)
            out.append(f"لمحة {per}، ضمن الحالة الساحلية في القسم الرابع: تجتمع عناصر المطر في الداخل أيضًا"
                       + (f" على {R7.regions_text(regs)}" if regs else "") + "، بانتشار "
                       + (f"نحو {ar(int(round(cv)))}٪" if cv >= 1 else "أقل من ١٪") + " من مساحة المملكة.")
            continue
        out.append(f"لمحة {per}: فرصة محدودة" + (f" على {R7.regions_text(regs)}" if regs else "")
                   + "، لا ترقى إلى موجة، وانتشارها "
                   + (f"نحو {ar(int(round(cv)))}٪" if cv >= 1 else "أقل من ١٪") + " من مساحة المملكة.")
    # the confidence is our own record, not a set figure (Fahad 11 Dec 2026 «اعتمد على نتائجنا»): a glimpse is a call
    # of the ingredients beyond our model's 33 hours; how often such calls verified when our model showed nothing
    if out:
        n, h = calib(C["st"]).get("eng") or (0, 0)
        if n >= 5:
            out.append(f"وثقة اللمحات منخفضة: في سجلنا لم يثبت المطر حين انفردت به المكونات دون نموذجنا إلا في "
                       f"{ar(round(100 * h / n))}٪ من {ar(n)} {'حالات' if 3 <= n <= 10 else 'حالة'}، وتُثبَّت أو تُلغى حين يدخل يومها مدى نموذجنا.")
    return out[:3]


def _starts(C):
    """«اليوم أول يوم ...» / «غدًا تبدأ ...» for the fertile wave and the cold (or hot) push"""
    d0, out = C["day0"], []
    w = C.get("cw") or C.get("nw")
    if w is not None:
        lead = (_d(w["start"]) - d0).days
        regs = list(dict.fromkeys((C.get("fav_e") or []) + (w.get("regions") or []) + (w.get("land") or [])))[:5]
        heavy = (C.get("fav_e") or [])[:2]
        if lead in (0, 1):
            out.append(("اليوم أول يوم من موجة الخصب المطرية" if lead == 0 else "غدًا تبدأ موجة الخصب المطرية على المملكة")
                       + f" وتمتد حتى {ar_date(_d(w['end']))}" + (f"، وتؤثر على {R7.regions_text(regs)}" if regs else "")
                       + (f"، ونتوقع أشدها على {jl(heavy)}" if heavy else "") + ".")
        elif C.get("cw") and (_d(w["start"]) < d0 <= _d(w["end"])):
            out.append(f"اليوم ضمن موجة الخصب المطرية الممتدة حتى {ar_date(_d(w['end']))}.")
    try:
        import thermalreport as TR
        th = TR.read(C["st"], d0)
        if th.get("kind") and th.get("a"):
            a = _d(th["a"])
            word = "الموجة الباردة" if th["kind"] == "cold" else "الموجة الحارة"
            if "دون موجة" in (th.get("type") or ""):
                word = "الاندفاع البارد" if th["kind"] == "cold" else "الاندفاع الحار"
            regs = R7.regions_text((th.get("regions") or [])[:4])
            if a == d0:
                out.append(f"اليوم أول يوم من {word}، ويشمل {regs}.")
            elif a == d0 + timedelta(days=1):
                out.append(f"غدًا يبدأ {word}" + (f" ويشمل {regs}" if regs else "")
                           + (f"، وذروته فجر {ar_date(_d(th['peak']))}" if th.get("peak") and th["kind"] == "cold" else "")
                           + "؛ وتفصيله في القسم الرابع.")
    except Exception as e:  # noqa: BLE001
        print("report8: thermal start not read:", repr(e), flush=True)
    return out


# ------------------------------------------------------------------ 1. the summary
def s_summary(C, rows):
    d0 = C["day0"]
    B = [{"note": R6.run_note(C) + " والأوقات بتوقيت مكة (غرينتش + ٣)."},
         {"h": f"الخلاصة الجوية | {ar_date(d0)} {ar(d0.year)}"}]
    land = [r for r in rows if "خلايا بحرية" not in r[4]]
    if not rows:
        B.append({"p": "الوضع الراهن: لا مطر مرجح أو متوقع اليوم على أي منطقة؛ والفرص الضعيفة المحتملة لا تُذكر لندرة "
                       "حدوثها."})
    else:
        by = {}
        for r in rows:
            by.setdefault(r[0], []).append(r)
        lines = []
        for reg, rs in by.items():
            lv = "متوقعة" if any("متوقع" in r[3] for r in rs) else "مرجحة"
            cls = list(dict.fromkeys(mech_class(r[4]) for r in rs))
            heavy = any("غزيرة" in r[3] for r in rs)
            lines.append(f"{reg}: أمطار {lv}" + (" قد تغزر محليًا" if heavy else "") + "، تعتمد على "
                         + " و".join(cls) + (" وحده" if cls == ["الحمل الحراري"] or cls == ["الحمل الحراري التضاريسي"] else "")
                         + ".")
        B.append({"p": "الوضع الراهن:"})
        B.append({"ul": lines})
    tr = R7._trough_today(C)
    south = [r[0] for r in land if _reg_of(r[0]) in SOUTH]
    if tr:
        reach = [k for k in REG_LL if trough_reach(C, k)]
        if south and not any(_reg_of(s) in reach for s in south):
            B.append({"p": f"الأخدود: {tr}، ويقتصر أثره على {R7.regions_text(reach) if reach else 'شمال المملكة'}؛ "
                           f"ولم يثبت وصول محوره وصعوده إلى {jl(list(dict.fromkeys(south)))}، فلا يُنسب إليه مطرها."})
        elif reach:
            B.append({"p": f"الأخدود: {tr}، ويصل أثره الفعلي (محوره والصعود عند ٥٠٠ هكتوباسكال) إلى "
                           f"{R7.regions_text(reach)}."})
    st_ = _starts(C)
    if st_:
        B.append({"p": " ".join(st_)})
    tca = (C["st"].get("tc") or {}).get("alert")
    if tca:
        B.append({"p": tca})
    try:
        wf = R6.wave_focus(C)
    except Exception as e:  # noqa: BLE001
        print("report8: wave focus failed:", repr(e), flush=True)
        wf = []
    B += wf
    try:   # one line of the unified tropical verdict (wheel.unified; its full reading is in section 3)
        import wheel as WH
        u = WH.unified(C["st"], d0)
        if u:
            W = {"داعم": "داعم", "كابح": "كابح", "يميل إلى الدعم": "يميل إلى الدعم", "يميل إلى الكبح": "يميل إلى الكبح",
                 "متعارض": "متعارض الإشارات", "محايد": "محايد"}
            B.append({"p": f"المصدر المداري: الأسبوع الذي يبدأ بعد ثلاثة أيام {W[u['a']]}، والذي يليه {W[u['b']]} "
                           "(التفصيل في قسم أقرب موجة)."})
    except Exception as e:  # noqa: BLE001
        print("report8: tropical summary line failed:", repr(e), flush=True)
    g = glimpses(C)
    if g:
        B.append({"p": "لمحات:"})
        B.append({"ul": g})
    return sec(HEAD[0], "today", B)


# ------------------------------------------------------------------ 2. the rain table
def s_table(C, rows):
    if not rows:
        src = C.get("rows_src")
        t = ("لا يُظهر نموذجنا ٣ كم مطرًا يُذكر على أي منطقة اليوم." if src == "ours" else
             "لا يُظهر النموذج الأمريكي مطرًا يُذكر على أي منطقة اليوم (مؤقت حتى يكتمل نموذجنا)." if src == "gfs"
             else "لا توجد اليوم أماكن بمطر مرجح أو متوقع.")
        return sec(HEAD[1], "rain", [{"p": t}])
    src = C.get("rows_src")
    if src:
        head = ["المنطقة", "المدن والمحافظات", "التوقيت", "نوع المطر وشدته", "السبب", "نموذجنا وسجل تحققه"]
        body = [[r[0], r[1], r[2], r[3], mech_class(r[4]), r[5]] for r in rows]
    else:
        head = ["المنطقة", "المدن والمحافظات", "التوقيت", "نوع المطر وشدته", "السبب"]
        body = [[r[0], r[1], r[2], r[3], mech_class(r[4])] for r in rows]
    B = [{"table": {"head": head, "rows": body}}]
    if src == "gfs":
        B.append({"note": "الجدول مؤقت من النموذج الأمريكي (دقة ٢٥ كم) حتى يكتمل تشغيل نموذجنا ٣ كم الليلة، ثم يُعاد بناؤه منه."})
    elif src == "ours":
        B.append({"note": "لا تُذكر منطقة إلا إذا أظهر نموذجنا ٣ كم المطر فيها. ونسبة التحقق: كم مرة ثبت المطر "
                          "بالأقمار الصناعية حين أظهره نموذجنا بهذا القدر."})
    return sec(HEAD[1], "rain", B)


# ------------------------------------------------------------------ 3. the nearest fertile wave
SECT_W = ("W1", "W2")


def mjo_track(C):
    """the 40-day path of the doctor's wheel (Fahad 11 Dec 2026: one reference): the GFS forecast of the wheel to day 15,
    then its last state carried east at the usual speed (8 degrees a day, as the seasonal outlook). Days in phases 7, 8, 1
    with amplitude >= 1 support the Kingdom. The projection beyond day 15 is said so; tested only as weeks 2-4 classes
    (ERA5 2001-2022: supportive projected weeks wet 43-45 % vs 25-28 %)"""
    import wheel as WH
    import season as SE
    wh = WH.of(C["st"])
    if not wh or not wh.get("obs"):
        return None
    d0 = C["day0"]
    rows = {r["d"]: r for r in (wh.get("obs") or []) + (wh.get("fc") or [])}
    last = (wh.get("fc") or wh["obs"])[-1]
    seg, cur = [], None
    for k in range(0, 41):
        d = d0 + timedelta(days=k)
        r = rows.get(d.isoformat())
        if r is not None:
            sup = WH.cls(r) == "sup"
        else:
            if last["amp"] < 1:
                sup = False
            else:
                sup = SE._proj(last, d) in WH.SUP
        if cur is None or cur[0] != sup:
            cur = [sup, k, k]
            seg.append(cur)
        cur[2] = k
    fc_end = (_d(last["d"]) - d0).days
    parts = []
    for sup, a, b in seg:
        parts.append(f"{'داعم' if sup else 'غير داعم'} من {ar_date(d0 + timedelta(days=a), weekday=False)} إلى "
                     f"{ar_date(d0 + timedelta(days=b), weekday=False)}")
    t = ("مسار العجلة للأيام الأربعين القادمة (توقع النموذج الأمريكي حتى "
         f"{ar_date(_d(last['d']), weekday=False)} ثم إسقاط بالسرعة المعتادة): " + "، ثم ".join(parts) + ". ")
    nxt = next(((a, b) for sup, a, b in seg if sup and a > 0), None)
    if seg[0][0]:
        t += "فالإشارة المدارية الحالية داعمة، وأي موجة فيها تحتاج المكونات الخمسة داخل مدى النماذج."
    elif nxt:
        far = nxt[0] > fc_end
        t += (f"وأقرب عودة للأطوار الداعمة نحو {ar_date(d0 + timedelta(days=nxt[0]), weekday=False)}"
              + (" من الإسقاط بعد مدى التوقع، فهي نافذة مرشحة لا موعد" if far else "")
              + "، وتُقرأ مكوناتها الخمسة حين تدخل مدى النماذج.")
    else:
        t += "ولا تعود العجلة إلى الأطوار الداعمة خلال الأيام الأربعين."
    return t


def s_wave(C, base):
    B = list(base.get("blocks") or [])
    lead = []
    # the warm pool week by week (lowwarm.pool_read; Fahad, 11 Dec 2026, after Dr. Khalid's IPWP reading): a warning
    # line for the next 3-10 days, tested; it never moves the wave date
    try:   # ONE tropical verdict (wheel.unified; Fahad 11 Dec 2026 «وحد القراءة»): the tested signals of the doctor's
        # chain on their lead windows, then the wheel's 40-day path. The separate wheel / departure / warm-pool lines are
        # inside it (they stay on the page cards), so the section does not repeat them
        import wheel as WH
        u = WH.unified(C["st"], C["day0"])
        if u:
            lead.append({"p": u["p"]})
        else:
            pr = ((C["st"].get("lowwarm") or {}).get("pool") or {}).get("read")
            if pr:
                lead.append({"p": "الحوض الدافئ: " + pr})
        try:
            t = mjo_track(C)      # its 40-day path
            if t:
                lead.append({"p": t})
        except Exception as e:  # noqa: BLE001
            print("report8: mjo track failed:", repr(e), flush=True)
    except Exception as e:  # noqa: BLE001
        print("report8: tropical verdict failed:", repr(e), flush=True)
    # «غدًا تبدأ ...» is said once, in the summary (_starts)
    return sec(HEAD[2], "wave", lead + B)


# ------------------------------------------------------------------ 4. the cold waves
def dry_troughs(C):
    """trough signs with no moisture, read as cold pushes (Fahad 9 Dec 2026: «لا تجتمع معها الرطوبة ... المحتمل أنها موجة
    قطبية باردة ... وإذا كان في مطر فهو مرتبط بتأثير الموجة الباردة على المناطق الشمالية»)"""
    import troughs as TRG
    st, d0 = C["st"], C["day0"]
    th = st.get("thermal") or {}
    days, box = th.get("days") or [], th.get("box") or {}
    names = {"north": "الشمال", "centre": "الوسط", "east": "الشرق", "west": "الغرب", "south": "الجنوب"}
    out = []
    for x in C.get("wall") or []:
        if not x.get("sign") or x.get("glimpse"):
            continue
        ds = _d(x["start"])
        if (ds - d0).days < 2:
            continue      # the push of the next days is section 8's own table
        trk = next((t for t in st.get("troughs") or [] if any(abs((_d(y["d"]) - ds).days) <= 1 for y in t["days"])), None)
        t = f"إشارة الأخدود {ar_date(ds)} بلا تغذية رطوبية: تُقرأ اندفاعًا باردًا محتملًا لا موجة خصب"
        if trk:
            f0 = trk["days"][0]
            k = min(trk["days"], key=lambda y: y["depth"])
            polar = f0["lat"] >= 45     # a trough born in the polar/sub-polar belt
            t += (f"؛ مصدره {'أخدود قطبي ينحدر' if polar else 'أخدود يتقدم'} من {TRG.place(f0['lat'], f0['lon'])} "
                  f"(مركزه عند {ar(int(f0['lat']))}° شمالًا) "
                  f"ويتعمق إلى {R2.n1(abs(k['depth']))} ديكامتر دون المعدل، وبرودته عند ٥٠٠ هكتوباسكال "
                  f"{R2.n1(abs(k.get('cold') or 0))}° دون المعدل، ويمتد محوره حتى {ar(int(k['tip'][0]))}° شمالًا")
        drops = []
        for reg, rows_ in (((st.get("tsurf") or {}).get("r")) or {}).items():
            byd = {r_[0]: r_ for r_ in rows_ if r_[1] is not None}
            before = byd.get((ds - timedelta(days=1)).isoformat())
            after = [byd[k] for k in ((ds + timedelta(days=j)).isoformat() for j in range(0, 3)) if k in byd]
            if before and after:
                lo = min(after, key=lambda r_: r_[1])
                if before[1] - lo[1] >= 3:
                    drops.append((before[1] - lo[1], _rname(reg), before[1], lo))
        if drops:
            drops.sort(key=lambda x: -x[0])
            t += "؛ وتهبط الصغرى عند السطح " + "، و".join(
                f"على {nm} من {R2.n1(a)} إلى {R2.n1(lo[1])}°م (أبردها {lo[3]} {R2.n1(lo[4])}°م)" for _dr, nm, a, lo in drops[:3])
        elif (st.get("tsurf") or {}).get("r"):
            t += "؛ ولا تهبط الصغرى عند السطح ٣ درجات على أي منطقة حتى الآن"
        pw = next((r for r in st.get("pw") or [] if r["d"] == ds.isoformat()), None)
        npw = ((pw or {}).get("north") or {}).get("pct")
        t += ("؛ وأي مطر معها مرتبط بمرورها على الشمال، والرطوبة هناك " + (f"{ar(npw)}٪ من المعتاد" if npw else "غير مقروءة")
              + ("، فلا يُتوقع مطر يُذكر" if npw and npw < 110 else "، فزخات خفيفة ممكنة على الشمال وحده" if npw else "") + ".")
        out.append(t)
    return out[:2]


# snow chances with every cold-season reading (Fahad 10 Dec 2026: «تكلم عن فرص هطول الثلج، هل في فرص لهطول الثلج في أي
# موجة باردة أو لا»). Ingredients, not model snowfall: cold enough aloft (GFS 850 hPa mean over the north box 28-32N
# 37-46E at 3 PM; nights are colder) + thin 1000-500 hPa layer + moisture (precipitable water over the north) + lift (a
# trough sign that day or a cold upper low, z500 <= 5520 m). Usual operational thresholds: high ground (Tabuk
# mountains: Al-Lawz, Alqan; the Turaif plateau) T850 <= 0 C and thickness <= 546 dam; lower northern towns (Turaif,
# Al-Qurayyat, Arar, Sakaka, Hail) T850 <= -3 C and thickness <= 540 dam. Moist = >= 90 % of normal (snow air is
# dry by nature: CFS analyses of cold northern spells in Feb 2020 / Jan 2022 show PW only ~4.5-5 mm). Not yet
# backtested against a snow archive.
SNOW_HI = "مرتفعات تبوك (جبل اللوز وعلقان) وهضبة طريف"
SNOW_LO = "طريف والقريات وعرعر وسكاكا وحائل"


def _when(ts):
    """a 6-hourly UTC frame as Makkah part of day: «فجر ١٧ ديسمبر»"""
    from datetime import datetime
    t = datetime.strptime(ts, "%Y-%m-%dT%H") + timedelta(hours=3)
    part = "فجر" if t.hour < 6 else "صباح" if t.hour < 12 else "عصر" if t.hour < 18 else "ليلة"
    return f"{part} {ar_date(t.date(), weekday=False)}"


def snow_sites(C):
    """the per-place reading (snowscan.py, GFS 0.5 deg every 6 h to day 10); None when it was not read"""
    sn = C["st"].get("snow")
    if not sn or "sites" not in sn:
        return None
    from datetime import datetime
    d0 = C["day0"]
    ev = {}
    for name, fr in sn["sites"].items():
        fr = [x for x in fr if datetime.strptime(x[0], "%Y-%m-%dT%H").date() >= d0]
        if not fr:
            continue
        kind = "snow" if any(x[1] == "snow" for x in fr) else "mixed"
        a, b = fr[0][0], fr[-1][0]
        key = (kind, a[:10], b[:10])
        e = ev.setdefault(key, {"names": [], "fr": []})
        e["names"].append(name)
        e["fr"] += fr
    if not ev:
        return ("لا فرص لتساقط الثلج في الأيام العشرة القادمة على مرتفعات تبوك ولا مدن الشمال وحائل: لا يجتمع في أي "
                "موقع منها هطول ورطوبة مع حرارة دون الصفر عند ارتفاعه.")
    out = []
    for (kind, a, b), e in sorted(ev.items(), key=lambda kv: kv[0][1]):
        fr = e["fr"]
        lead = (_d(a) - d0).days
        conf = "متوسطة" if lead <= 3 else "منخفضة" if lead <= 7 else "ضعيفة"
        ts = [x[2] for x in fr]
        pr = max(x[3] for x in fr)
        fz = [x[4] for x in fr if x[4] is not None]
        t0, t1 = min(fr)[0], max(fr)[0]
        when = _when(t0) + ("" if t0 == t1 else f" إلى {_when(t1)}")
        tr = R2.n1(min(ts)) + "°" + ("" if abs(max(ts) - min(ts)) < 0.5 else f" إلى {R2.n1(max(ts))}°")
        what = "فرصة ثلج على" if kind == "snow" else "فرصة ثلج رطب أو برَد ناعم مع المطر على"
        t = (f"{what} {jl(e['names'])} {when}، والحرارة هناك {tr}. الثقة {conf}" + (" لبعد الموعد" if lead > 3 else "")
             + ".")
        out.append(t)
    return " ".join(out[:3])


def snow(C):
    try:
        t = snow_sites(C)
        if t:
            return t
    except Exception as e:  # noqa: BLE001
        print("report8: snow sites failed:", repr(e), flush=True)
    st, d0 = C["st"], C["day0"]
    th = st.get("thermal") or {}
    days = th.get("days") or []
    t8 = (th.get("box") or {}).get("north") or []
    thk = th.get("thick") or []
    z5 = th.get("z5") or []
    if not days or not t8:
        return None
    pw = {r["d"]: ((r.get("north") or {}).get("pct")) for r in st.get("pw") or []}
    sign = set()
    for x in C.get("wall") or []:
        if x.get("sign") or x.get("start"):
            a, b = _d(x["start"]), _d(x.get("end") or x["start"])
            for k in range((b - a).days + 3):
                sign.add((a + timedelta(days=k - 1)).isoformat())
    g = (th.get("gefs") or {}) if (th.get("gefs") or {}).get("box") == "north" else {}
    rows = []
    for k, d in enumerate(days):
        if k >= len(t8) or k >= len(thk):
            break
        lead = (_d(d) - d0).days
        if lead < 0:
            continue
        cold = 2 if (t8[k] <= -3 and thk[k] <= 540) else 1 if (t8[k] <= 0 and thk[k] <= 546) else 0
        moist = pw.get(d)
        lift = d in sign or (k < len(z5) and z5[k] <= 5520)
        rows.append((d, lead, cold, t8[k], thk[k], moist, lift, (g.get("mean") or [None] * 99)[k] if g else None))
    if not rows:
        return None
    hit = [r for r in rows if r[2] and r[5] is not None and r[5] >= 90 and r[6]]
    if hit:
        r = min(hit, key=lambda x: (-x[2], x[1]))
        where = SNOW_LO + " ومرتفعات تبوك (جبل اللوز وعلقان)" if r[2] == 2 else SNOW_HI
        conf = "متوسطة" if r[1] <= 3 else "منخفضة" if r[1] <= 7 else "ضعيفة"
        if r[7] is not None and r[7] > 1:
            conf = "ضعيفة"      # the GEFS mean does not support the cold
        ds = sorted({x[0] for x in hit if x[2] == r[2]})
        when = ar_date(_d(ds[0]), weekday=False) + (f" إلى {ar_date(_d(ds[-1]), weekday=False)}" if len(ds) > 1 else "")
        t = (f"فرصة لتساقط الثلج على {where} {when}: حرارة ٨٥٠ فوق الشمال {R2.n1(r[3])}° وسُمك الطبقة {R2.n1(r[4])} "
             f"ديكامتر، والرطوبة {ar(int(r[5]))}٪ من المعتاد مع رفع من أخدود. الثقة {conf}"
             + (" لبعد الموعد" if r[1] > 3 else "") + (" ولا يؤيد متوسط التجميع البرودة" if r[7] is not None and r[7] > 1 else "")
             + "؛ والثلج يحتاج أن تبقى هذه الشروط معًا ليلًا، فإن جاءت الرطوبة بعد انحسار البرد كان الهطول مطرًا باردًا.")
        return t
    near = min(rows, key=lambda x: x[3])
    why = []
    if not near[2]:
        why.append(f"أبرد يوم فوق الشمال {ar_date(_d(near[0]), weekday=False)} وحرارة ٨٥٠ فيه {R2.n1(near[3])}° وسُمك "
                   f"الطبقة {R2.n1(near[4])} ديكامتر، والثلج على المرتفعات يحتاج صفرًا فأدنى وسُمكًا دون ٥٤٦")
    else:
        cold = [r for r in rows if r[2]]
        dry = [r for r in cold if r[5] is None or r[5] < 90]
        c = cold[0]
        why.append(f"البرد كافٍ للثلج على المرتفعات {ar_date(_d(c[0]), weekday=False)} (حرارة ٨٥٠ {R2.n1(c[3])}°)، "
                   + ("لكن الجو جاف" + (f" (الرطوبة {ar(int(c[5]))}٪ من المعتاد)" if c[5] is not None else "")
                      if dry else "لكن لا أخدود يرفع الهواء")
                   + "، فهو برد جاف وصقيع لا ثلج")
    return f"لا فرص لتساقط الثلج في الأيام الستة عشر القادمة: {why[0]}."


def _rname(n):
    return n.removeprefix("منطقة ").strip()


def surface(C):
    """the coldest night ahead for each region at the surface (2 m minimum of its towns, GFS via Open-Meteo, against
    the ERA5 2001-2020 normals): Fahad 9 Dec 2026 «الموجات الباردة تهمني الدرجات على السطح لا ٨٥٠ والمسبب لها»"""
    T = C["st"].get("tsurf") or {}
    R = T.get("r") or {}
    d0 = C["day0"].isoformat()
    rows, last = [], None
    for reg, rs in R.items():
        rs = [r for r in rs if r[0] >= d0 and r[4] is not None]
        if not rs:
            continue
        last = max(last or rs[-1][0], rs[-1][0])
        lo = min(rs, key=lambda r: r[4])
        an = min((r for r in rs if r[2] is not None), key=lambda r: r[2], default=None)
        rows.append((an[2] if an else 0, [_rname(reg), f"{R2.n1(lo[4]) if lo[4] >= 0 else '‎−' + R2.n1(-lo[4])}°م في {lo[3]}",
                                         ar_date(_d(lo[0]), weekday=False),
                                         (f"{'‎−' if an[2] < 0 else '+'}{R2.n1(abs(an[2]))} ({ar_date(_d(an[0]), weekday=False)})"
                                          if an else "—")]))
    if not rows:
        return [{"p": "الصغرى عند السطح لم تُقرأ الليلة."}]
    rows.sort(key=lambda x: x[0])
    cold_ = [r for a, r in rows if a <= -2]
    B = [{"h": "الصغرى المتوقعة عند السطح"},
         {"table": {"head": ["المنطقة", "أدنى صغرى ومدينتها", "ليلتها", "أكبر انحراف عن المعدل (ليلته)"],
                    "rows": [r for _a, r in rows]}}]
    B.append({"p": (f"أشد البرودة نسبةً إلى المعدل على {jl([r[0] for r in cold_[:3]])}" if cold_ else
                    "الصغرى قريبة من معدلها على كل المناطق، ولا تبلغ أي منطقة حد الموجة (٣ درجات دون المعدل ليلتين)")
                   + (f" حتى {ar_date(_d(last), weekday=False)}." if last else ".")})
    return B


def s_cold(C, base):
    hot = (C["st"].get("thermal") or {}).get("season") == "hot"
    B = []
    for b in base.get("blocks") or []:
        if (b.get("p") or "").startswith("عند ذروة"):
            continue           # the 850 hPa reading stays internal; the surface table says it
        if "table" in b and b["table"]["head"][:1] == ["العنصر"]:
            b = {"table": {"head": b["table"]["head"],
                           "rows": [r for r in b["table"]["rows"] if r[0] != "أبرز التأثيرات المتوقعة"]}}
        B.append(b)
        if not hot and (b.get("p") or "").startswith("المسبب"):
            B += surface(C)
    if not hot and not any(x.get("h") == "الصغرى المتوقعة عند السطح" for x in B):
        B[1:1] = surface(C)
    if not hot:
        try:
            sn = snow(C)
            if sn:
                B.append({"h": "فرص الثلج"})
                B.append({"p": sn})
        except Exception as e:  # noqa: BLE001
            print("report8: snow failed:", repr(e), flush=True)
        try:
            dt = dry_troughs(C)
            if dt:
                B.append({"h": "قراءة إشارات الأخدود الجافة"})
                B += [{"p": t} for t in dt]
        except Exception as e:  # noqa: BLE001
            print("report8: dry troughs failed:", repr(e), flush=True)
    return sec(HEAD_HOT if hot else HEAD[3], "thermal", B)


# ------------------------------------------------------------------ the plain report (Fahad 12 Dec 2026)
# «حسن جميع الكتابات ... واجعلها بلغة واضحة مباشرة وبسيطة ومتى نافذة الخصب القادمة، لا نريد تفاصيل أخرى، في التقرير
# اجعل الخلاصة فقط عن حالة اليوم كل يوم جديد، موجات البرد القادمة اكتب سبب الموجة ومناطق تأثيرها بشكل عام ثم خريطة
# ... مجمعة بعدد الأيام في صورة واحدة، فقط تقرير عملي ومباشر ودقيق»
def _cold_today(C):
    """tonight's coldest dawn among the towns read (tsurf), and the regions 3 degrees or more below normal"""
    R = ((C["st"].get("tsurf") or {}).get("r")) or {}
    d0 = C["day0"].isoformat()
    rows = []
    for reg, rs in R.items():
        r = next((x for x in rs if x[0] == d0 and x[4] is not None), None)
        if r:
            rows.append((_rname(reg), r[4], r[3], r[2]))
    if not rows:
        return None
    lo = min(rows, key=lambda x: x[1])
    cold = [x[0] for x in rows if x[3] is not None and x[3] <= -3]
    deg = lambda v: (R2.n1(v) if v >= 0 else "‎−" + R2.n1(-v)) + "°"
    t = f"أبرد فجر اليوم في {lo[2]} نحو {deg(lo[1])}"
    t += (f"، وبرودة أشد من المعتاد بثلاث درجات فأكثر على {jl(cold)}." if cold else "، والحرارة قريبة من معتادها.")
    return t


def _nights(n):
    return "ليلة واحدة" if n == 1 else "ليلتان" if n == 2 else f"{ar(n)} ليالٍ" if n <= 10 else f"{ar(n)} ليلة"


PLAIN_WHY = {"الحمل الحراري": "سببها الحمل الحراري (سحب ركامية من تسخين النهار)",
             "الحمل الحراري التضاريسي": "سببها سحب ركامية تتولد فوق المرتفعات",
             "الأخدود البارد القادم من الشمال": "سببها الأخدود البارد القادم من الشمال",
             "الحمل الحراري مع الأخدود البارد معًا": "سببها الحمل الحراري والأخدود البارد معًا",
             "هطول طبقي فوق طبقة رطبة": "تأتي خفيفة من سحب طبقية فوق طبقة رطبة",
             "خلايا بحرية ليلية": "سببها خلايا تتولد فوق البحر ليلًا",
             "نموذجنا وحده، والمكونات لا تفسره": "تظهر في نموذجنا وحده"}


def _note_short(C):
    """the run cycle and the data time only"""
    t = R6.run_note(C)
    m = re.match(r"(دورة التشغيل: [^،]+)", t)
    u = re.search(r"(آخر تحديث[^.]+\.)", t)
    return (m.group(1) + "." if m else t) + (" " + u.group(1) if u else "") + " والأوقات بتوقيت مكة."


def s_today(C, rows):
    """١ the summary: today's state only, renewed every day"""
    d0 = C["day0"]
    B = [{"note": _note_short(C)},
         {"h": f"الخلاصة الجوية | {ar_date(d0)} {ar(d0.year)}"}]
    if not rows:
        B.append({"p": "يوم مستقر بلا أمطار تُذكر على المملكة."})
    else:
        by = {}
        for r in rows:
            by.setdefault(r[0], []).append(r)
        lines = []
        for reg, rs in by.items():
            lv = "متوقعة" if any("متوقع" in r[3] for r in rs) else "مرجحة"
            heavy = any("غزيرة" in r[3] for r in rs)
            cls = list(dict.fromkeys(mech_class(r[4]) for r in rs))
            when = rs[0][2]
            why = "، و".join(PLAIN_WHY.get(c, "سببها " + c) for c in cls)
            lines.append(f"{reg}: أمطار {lv} {when}" + ("، وقد تغزر" if heavy else "") + f"، {why}.")
        B.append({"p": "أمطار اليوم:"})
        B.append({"ul": lines})
    tr = R7._trough_today(C)
    if tr:
        reach = [k for k in REG_LL if trough_reach(C, k)]
        if reach:
            B.append({"p": f"{tr}، ويؤثر اليوم على {R7.regions_text(reach)}."})
    d_ = []
    w = C.get("cw")
    if w is not None and _d(w["start"]) <= d0 <= _d(w["end"]):
        d_.append(("اليوم أول يوم من موجة الخصب" if _d(w["start"]) == d0 else "اليوم ضمن موجة الخصب")
                  + f"، وتستمر حتى {ar_date(_d(w['end']))}.")
    try:
        import thermalreport as TR
        th = TR.read(C["st"], d0)
        if th.get("kind") == "cold" and th.get("a") and _d(th["a"]) <= d0 <= _d(th.get("end") or th["a"]):
            d_.append(("اليوم أول يوم من " if _d(th["a"]) == d0 else "اليوم ضمن ")
                      + ("الموجة الباردة" if th.get("wave") else "الاندفاع البارد") + "؛ وتفصيله في القسم الرابع.")
    except Exception as e:  # noqa: BLE001
        print("report8: thermal today not read:", repr(e), flush=True)
    if d_:
        B.append({"p": " ".join(d_)})
    ct = _cold_today(C)
    if ct:
        B.append({"p": "البرودة: " + ct})
    try:   # today in Al-Jumum, Makkah, Jeddah and Taif (Fahad 16 Dec 2026: «خصص سطر في التقرير للطقس اليوم في الجموم،
        # مكة وجدة والطائف»): ECMWF hour by hour, rain from our own table first
        import fluent as FL
        tw = FL.cities(C["st"], d0, rows)
        if tw:
            B.append({"p": "اليوم في مكة وما حولها:"})
            B.append({"ul": tw})
    except Exception as e:  # noqa: BLE001
        print("report8: towns line failed:", repr(e), flush=True)
    return sec(HEAD[0], "today", B)


def s_window(C):
    """٣ the nearest fertile window: one answer (nextwin.read), why in three plain lines, the one-day chances"""
    import nextwin as NW
    nw = NW.read(C["st"], C["day0"], C)
    C["st"]["nextwin"] = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in nw.items()}
    trop = None
    try:   # the tropical source in one flowing paragraph (Fahad 16 Dec 2026: «اكتب بهذه اللغة الرشيقة في التقرير»)
        import fluent as FL
        import thermalreport as TR
        trop = FL.tropical(C["st"], C["day0"], C["st"]["nextwin"], C, TR.read(C["st"], C["day0"]))
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("report8: tropical paragraph failed:", repr(e), flush=True)
    if trop:
        C["st"]["nextwin"]["story"] = trop
        B = [{"p": trop}]
    else:
        B = [{"p": nw["line"]}]
        if nw.get("why"):
            B.append({"p": "لماذا:"})
            B.append({"ul": nw["why"]})
    try:
        import troughhigh as TH
        th = [x for x in C["st"].get("troughhigh") or [] if _d(x["d"]) >= C["day0"]]
        if th:
            B.append({"p": "الأخاديد القادمة وموقع المرتفع:"})
            B.append({"ul": TH.text(th, lambda d: ar_date(d))})
    except Exception as e:  # noqa: BLE001
        print("report8: trough high not read:", repr(e), flush=True)
    g = []
    d0 = C["day0"]
    for x in C.get("wall") or []:
        if x.get("glimpse") and _d(x["start"]) > d0:
            regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
            g.append(ar_date(_d(x["start"])) + (f" على {R7.regions_text(regs)}" if regs else ""))
    if g:
        B.append({"p": "فرص يوم واحد لا ترقى إلى موجة: " + "؛ و".join(g[:3]) + "."})
    B.append({"note": "النافذة تُبنى على أقرب ما يثبت: موجة كاملة (أخدود ورطوبة) في مدى النماذج، ثم طور التذبذب المداري "
                      "المختبر، ثم الأسابيع القادمة من مجموعة النموذج الأمريكي. والجواب نفسه في أعلى تبويب المصدر المداري."})
    return sec(HEAD[2], "wave", B)


def s_coldplain(C, base, out_dir):
    """٤ the coming cold wave: what it is and when, its cause, the regions in general terms, ONE map of the nights
    3 degrees or more below normal (coldmap.py), the snow chance. Heat season: report7's section unchanged"""
    import thermalreport as TR
    st, d0 = C["st"], C["day0"]
    if (st.get("thermal") or {}).get("season") == "hot":
        return s_cold(C, base)
    r = TR.read(st, d0)
    B = []
    if not r.get("kind") or not r.get("a"):
        B.append({"p": "لا موجة باردة ولا اندفاع بارد في الأيام الستة عشر القادمة."})
    else:
        # one flowing paragraph (Fahad 16 Dec 2026: «اكتب بهذه اللغة الرشيقة ... في الموجات الباردة خذها من الأوروبي لا
        # الأمريكي مع درجات الحرارة السطحية»): when, why, where and how cold at the surface, all from ECMWF
        a, end = _d(r["a"]), _d(r.get("end") or r["a"])
        wave = bool(r.get("wave"))
        word = "موجة باردة" if wave else "دفعة باردة"
        t = f"تصل {word} من {ar_date(a)} إلى {ar_date(end, weekday=False)}"
        if r.get("peak"):
            pk = _d(r["peak"])
            t += f"، وأبرد ما فيها فجر {ar_date(pk)}"
        s_ = r.get("src")
        if s_:
            name, _flow, _core, nat = s_
            nat = nat.replace(" مصحوب بكتلة باردة", "")
            t += f"؛ يدفعها {nat} بهواء بارد من {name}"
            try:
                sib = (st.get("thermal") or {}).get("sib") or []
                k = r.get("kx")
                if k is not None and sib and sib[k][0] >= 1040:
                    t += "، ويقويها المرتفع السيبيري"
            except Exception:  # noqa: BLE001
                pass
        B.append({"p": t + "."})
        # the coldest surface dawn of the case (ECMWF 2 m minima of the towns, tsurf)
        R = ((st.get("tsurf") or {}).get("r")) or {}
        lo = None
        for reg, rs in R.items():
            for x in rs:
                if x[4] is not None and a.isoformat() <= x[0] <= end.isoformat() and (lo is None or x[4] < lo[1]):
                    lo = (reg, x[4], x[3], x[0])
        cm = None
        try:
            import coldmap as CM
            cm = CM.build(st, r, out_dir)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("report8: cold map failed:", repr(e), flush=True)
        deg = lambda v: (R2.n1(v) if v >= 0 else "‎−" + R2.n1(-v)) + "°"
        if cm:
            import coldmap as CM
            most, part = CM.words(cm["regions"])
            towns = [x for x in cm["towns"] if x[1] >= 1][:4]
            if most or part:
                t = "وتنخفض الحرارة فجرًا ثلاث درجات فأكثر عن معتادها على " + (f"أغلب {jl(most)}" if most else "") \
                    + ("، و" if most and part else "") + (f"أجزاء من {jl(part)}" if part else "")
                if towns:
                    t += "؛ وأكثر المدن تأثرًا " + "، و".join(f"{nm} ({_nights(n)})" for nm, n, _x in towns)
            else:
                t = "ولا تنخفض الحرارة ثلاث درجات عن معتادها على أي منطقة بمساحة تُذكر، فهو برد عابر محدود"
            if lo:
                t += f". وأدنى صغرى متوقعة {deg(lo[1])} في {lo[2]} فجر {ar_date(_d(lo[3]))}"
            B.append({"p": t + "."})
            if cm.get("img"):
                B.append({"img": cm["img"], "v": str(st.get("cycle") or "") + "c",
                          "alt": "خريطة الليالي الباردة"})
                src = cm.get("src") or {}
                ng = src.get("n_gfs") or 0
                B.append({"note": "الخريطة: عدد الليالي التي تنخفض فيها الحرارة فجرًا ثلاث درجات فأكثر عن معتادها، "
                                  "مجموعة لأيام الحالة كلها، من النموذج الأوروبي بدقة ربع درجة"
                                  + (f" (وأكمل النموذج الأمريكي {_nights(ng).replace('ليلة', 'يومًا').replace('ليلتان', 'يومين').replace('ليالٍ', 'أيام')} لم يبلغها الأوروبي)"
                                     if ng and src.get("n_ec") else "" if not ng else
                                     "؛ وتعذر الأوروبي الليلة فرُسمت من النموذج الأمريكي")
                                  + "، والمعتاد من إعادة التحليل الأوروبي ١٩٩٠ إلى ٢٠١٩."})
        else:
            regs = R7.regions_text((r.get("regions") or [])[:4])
            t = f"وتتأثر بها {regs}" if regs else ""
            if lo:
                t += ("، و" if t else "") + f"أدنى صغرى متوقعة {deg(lo[1])} في {lo[2]} فجر {ar_date(_d(lo[3]))}"
            if t:
                B.append({"p": t + "."})
        B.append({"p": f"الثقة {TR.CONF[r['conf']]}" + ("." if wave else "، ولا تبلغ البرودة حد الموجة حتى الآن.")})
        ts = (st.get("tsurf") or {}).get("src") or {}
        if ts.get("ec"):
            B.append({"note": "درجات السطح من النموذج الأوروبي" + (f"، وأكمل الأمريكي ما بعد {ar_date(_d(ts['last_ec']), weekday=False)}"
                                                                 if ts.get("gfs") and ts.get("last_ec") else "") + "."})
        elif ts:
            B.append({"note": "تعذر النموذج الأوروبي الليلة، فدرجات السطح من النموذج الأمريكي."})
    try:
        sn = snow(C)
        if sn:
            B.append({"p": "الثلج: " + sn})
    except Exception as e:  # noqa: BLE001
        print("report8: snow failed:", repr(e), flush=True)
    return sec(HEAD[3], "thermal", B)


# ------------------------------------------------------------------ the six-section report (Fahad 17 Dec 2026)
def cold_parts(C, out_dir):
    """the pieces of section ٦ (layout6.s_cold): dates + cause, start by region, frost, the map, confidence + reason"""
    import thermalreport as TR
    st, d0 = C["st"], C["day0"]
    r = TR.read(st, d0)
    out = {"th": r}
    if not r.get("kind") or not r.get("a"):
        out["none"] = "لا موجة باردة ولا اندفاع بارد في الأيام الستة عشر القادمة."
    else:
        a = _d(r["a"])
        wave = bool(r.get("wave"))
        end = _d(r["b"]) if wave and r.get("b") else _d(r.get("end") or r["a"])
        t = f"من {ar_date(a)} إلى {ar_date(end, weekday=False)}"
        if r.get("peak"):
            t += f"، وذروتها فجر {ar_date(_d(r['peak']))}"
        t = ("" if wave else "اندفاع بارد عابر لا يرقى إلى موجة، ") + t + "."
        s_ = r.get("src")
        if s_:
            name, _flow, _core, nat = s_
            nat = nat.replace(" مصحوب بكتلة باردة", "")
            t += f" سببها {nat} يجلب هواءً باردًا من {name}"
            try:
                sib = (st.get("thermal") or {}).get("sib") or []
                k = r.get("kx")
                if k is not None and sib and sib[k][0] >= 1040:
                    t += "، ويقويه المرتفع السيبيري"
            except Exception:  # noqa: BLE001
                pass
            t += "."
        out["text"] = t
        w = r.get("w") or {}
        if w:
            out["reach"] = dict(w.get("reach") or {})
            out["frost"] = list(dict.fromkeys(w.get("frost") or []))
            out["near"] = list(dict.fromkeys(w.get("near") or []))[:7]
        R = ((st.get("tsurf") or {}).get("r")) or {}
        lo = None
        for reg, rs in R.items():
            for x in rs:
                if x[4] is not None and a.isoformat() <= x[0] <= end.isoformat() and (lo is None or x[4] < lo[1]):
                    lo = (reg, x[4], x[3], x[0])
        if lo:
            deg = (R2.n1(lo[1]) if lo[1] >= 0 else "‎−" + R2.n1(-lo[1])) + "°"
            out["lo"] = f"أدنى صغرى {deg} في {lo[2]} فجر {ar_date(_d(lo[3]))}"
        try:
            import coldmap as CM
            cm = CM.build(st, r, out_dir)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("report8: cold map failed:", repr(e), flush=True)
            cm = None
        if cm:
            import coldmap as CM
            out["most"], out["part"] = CM.words(cm["regions"])
            if cm.get("img"):
                out["img"], out["v"] = cm["img"], str(st.get("cycle") or "") + "c"
                src = cm.get("src") or {}
                out["src_note"] = ("، من النموذج الأمريكي (تعذر الأوروبي الليلة)" if src.get("n_gfs") and not src.get("n_ec")
                                   else "، من النموذج الأوروبي")
        out["conf"] = TR.CONF[r["conf"]]
        e = r.get("ens")
        why = ("يدعمها متوسط مجموعة النموذج الأمريكي" if e and e.get("ok") else
               "ولا يدعمها متوسط مجموعة النموذج الأمريكي بعد" if e is not None else "ولم تُقرأ مجموعة النموذج الأمريكي الليلة")
        out["why"] = why
    try:
        out["snow"] = snow(C)
    except Exception as e:  # noqa: BLE001
        print("report8: snow failed:", repr(e), flush=True)
    return out


def layout6_ctx(C, rows, S, out_dir):
    """the context of layout6 from tonight's readings"""
    import layout6 as L6
    import nextwin as NW
    st, d0 = C["st"], C["day0"]
    rows = L6.tidy_rows(rows)
    X = {"st": st, "d0": d0, "rows": rows, "src": C.get("rows_src"), "note": _note_short(C)}
    X["trough"] = R7._trough_today(C)
    X["reach"] = [k for k in REG_LL if trough_reach(C, k)] if X["trough"] else []
    try:
        import troughhigh as TH
        r0 = next((x for x in st.get("troughhigh") or [] if x["d"] == d0.isoformat()), None)
        X["high"] = TH.WNAMES.get(r0.get("k500")) if r0 else None
    except Exception:  # noqa: BLE001
        X["high"] = None
    w = C.get("cw")
    X["cw"] = w if w is not None and _d(w["start"]) <= d0 <= _d(w["end"]) else None
    try:   # the coming case (nextcase.py); the ECMWF river lives on the published page (maps.yml, job ecriver)
        import nextcase
        X["case"] = nextcase.read(nextcase.with_ec(st, out_dir), d0)
    except Exception as e:  # noqa: BLE001
        print("report8: the coming case not read:", repr(e), flush=True)
        X["case"] = None
    try:
        X["glimpses"] = glimpses(C, X["case"])
    except Exception as e:  # noqa: BLE001
        print("report8: glimpses failed:", repr(e), flush=True)
    nw = NW.read(st, d0, C, X["case"])
    nw = NW.with_case(nw, X["case"])
    st["nextwin"] = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in nw.items()}
    X["nw"] = st["nextwin"]
    cold = cold_parts(C, out_dir)
    X["cold"], X["th"] = cold, cold.get("th") or {}
    X["frost"] = cold.get("frost")
    try:
        import fluent as FL
        X["trop"] = FL.tropical(st, d0, st["nextwin"], C, X["th"])
        if X["trop"]:
            st["nextwin"]["story"] = X["trop"]
    except Exception as e:  # noqa: BLE001
        print("report8: tropical paragraph failed:", repr(e), flush=True)
    g = []
    for x in C.get("wall") or []:
        if x.get("glimpse") and _d(x["start"]) > d0:
            regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
            g.append(ar_date(_d(x["start"])) + (f" على {R7.regions_text(regs)}" if regs else ""))
    X["wglimpses"] = g
    X["coldtoday"] = _cold_today(C)
    try:
        import fluent as FL
        X["towns"] = FL.cities(st, d0, rows)
    except Exception as e:  # noqa: BLE001
        print("report8: towns failed:", repr(e), flush=True)
    return X


# ------------------------------------------------------------------ the whole report
def build(rep, st, out_dir=None):
    import report4 as R4
    import report5 as R5
    r7 = R7.build(rep, st, out_dir)          # every section of the 3 Dec charter, the analysis underneath
    C = R4.LAST_C
    out_dir = out_dir or R4.OUT_DIR
    S = {x.get("kind"): x for x in r7.get("sections") or []}
    RAIN_SEC[0] = next((x for x in rep.get("sections") or [] if x.get("kind") == "rain" and x.get("data")), None)
    try:
        src, jr = joint_rows(C)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        src, jr = None, None
    C["rows_src"] = src
    rows = jr if jr is not None else verified_rows(C)
    # the six-section report (Fahad 17 Dec 2026: «عدل التقرير من الان وانشره»; layout6.py), from the same readings
    import layout6 as L6
    X = layout6_ctx(C, rows, S, out_dir)
    out = L6.build(X)
    if (C["st"].get("thermal") or {}).get("season") == "hot":     # heat season: report7's section as before
        try:
            out[5] = s_cold(C, S.get("thermal") or {})
            out[5]["heading"] = f"{ar(6)}. {L6.HEAD_HOT}"
        except Exception as e:  # noqa: BLE001
            print("report8: heat section failed:", repr(e), flush=True)
    for x in out:
        R7.no_river(x)
    new = dict(r7)
    meth = list(r7.get("method") or [])
    meth.append("أماكن المطر اليوم: لا تُذكر منطقة إلا إذا أظهر نموذجنا ٣ كم المطر على ٠٫٥٪ من مساحتها فأكثر (وعلى ٥٪ فأكثر "
                "تصير «متوقعة»)، وترفع المكونات الدرجة أو تخفضها وتشرح السبب. ونسبة التحقق في الجدول من سجلنا نفسه: كم مرة ثبت "
                "المطر بالأقمار الصناعية على ٢٪ من المنطقة فأكثر حين أظهره نموذجنا بهذا القدر، وتُحدَّث كل ليلة. وقبل اكتمال "
                "نموذجنا يقوم مقامه النموذج الأمريكي مؤقتًا، ويُقال ذلك.")
    meth.append("لا يُنسب مطر منطقة إلى الأخدود إلا إذا بلغها محوره فعلًا (نقطة منه في حدود ٤ درجات طولًا عند عرضها أو "
                "جنوبه بدرجتين، و٣٠ مترًا فأكثر دون المعدل عند ٥٠٠ هكتوباسكال) وكان الصعود عند ٥٠٠ فوقها متوسطًا "
                "فأكثر؛ وجود أخدود فوق الشمال لا يكفي لنسبة مطر الجنوب الغربي ومكة إليه.")
    new.update({"layout": LAYOUT, "sections": out, "method": meth, "form": 6,
                "charter": "Fahad 17 Dec 2026 (report8.py + layout6.py, six sections)"})
    new["words"] = R5.report_words(new)
    # the 160E core box above the sections, EVERY night (Fahad 20 Dec 2026 «تنبيه واضح وصريح»; 22 Dec «كل ليلة مرة»):
    # outside the six sections, so the auditor's section order and the phone widget stay as they are
    new.pop("alert", None)
    try:
        import wheel as WH
        al = WH.alert(C["st"], C["day0"])
        if al:
            new["alert"] = al
    except Exception as e:  # noqa: BLE001
        print("report8: 160E alert failed:", repr(e), flush=True)
    return new
