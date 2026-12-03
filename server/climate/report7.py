"""The published nightly report under Fahad's daily report charter (3 Dec 2026, «المهمة: تطوير وإعادة هيكلة نموذج
التنبؤ العددي عالي الدقة», saved verbatim in docs/REPORT.md on main). It replaces the seven sections of the 29 Nov
master charter (report6) where they differ; report6's builders are reused, rearranged and trimmed. Seven sections
only, in this order:

  ١ خلاصة اليوم                         cases, favoured areas, timing, type, intensity, spread, what supports and what
                                        limits; one table: region | detailed place | timing | type and intensity |
                                        mechanism | confidence; the day's confidence split timing / place / intensity /
                                        spread. A terrain mechanism is never written on flat land.
  ٢ أقرب موجة خصب قادمة                 dates, peak, class, change; day by day; the five engine components with their
                                        (unchanged) weights and the decisive limiter; the assessment (strength /5 of the
                                        coincident components, kept apart from the Kingdom-scale strength of the big
                                        picture); every wave and trough sign to the end of the range; the scenarios
  ٣ التشخيص السينوبتيكي للصورة الكبرى    24 / 48 / 72 h, the trough on the map vs its dynamic effect vs its coincidence;
                                        the substantive changes: change | effect on the forecast | class
  ٤ العوامل الجوية المؤثرة              أ to ز: MJO, winds, moisture (stored vs active), river + tropics, convection (a
                                        sounding table), Kelvin / Rossby, the low-level warm event; values and effect,
                                        no definitions
  ٥ التوزيع المكاني وقابلية الهطول      the index maps (never mm), core, spread, the reference wave; the method lives in
                                        the fixed methodology appendix (report["method"]), not in the section
  ٦ التحقق من التوقعات السابقة          أ yesterday: observed map + our call by region against it; ب the cumulative log
                                        (samples never mixed) and the independence log
  ٧ ما قد يغير التوقع                   the few variables: current state | alternative | effect | confidence

Model rain is read only after the forecast is fixed (report6.qpf_log) and never changes it. reportcheck.check7 audits
this layout and the charter's final ten-point review before publishing.
"""
import re
from datetime import date, timedelta

import report2 as R2
import report6 as R6
from report2 import ar, jl, sec, ar_date

LAYOUT = 7
HEAD = ("خلاصة اليوم", "أقرب موجة خصب قادمة", "التشخيص السينوبتيكي للصورة الكبرى", "العوامل الجوية المؤثرة",
        "التوزيع المكاني وقابلية الهطول", "التحقق من التوقعات السابقة", "ما قد يغير التوقع")
D = tuple(ar(k) for k in range(1, 8))
MAX_WORDS = 2500        # the old (layout 6) report ran 2 600-3 500 words; the charter asks 30-40 % less
L3 = ("منخفضة", "متوسطة", "عالية")
# regions that are flat land: a terrain mechanism is never written there (3 Dec 2026: the Eastern Province rows were
# labelled «حمل حراري تضاريسي» on a night of large-scale ascent over a moist layer)
FLAT = ("الشرقية", "ساحل الخليج", "الرياض", "القصيم", "الحدود الشمالية", "الجوف")
TODAY_HEAD = ["المنطقة", "الموقع التفصيلي", "التوقيت", "نوع الهطول وشدته", "آلية الهطول", "الثقة"]


def _down(c):
    return L3[max(0, L3.index(c) - 1)] if c in L3 else c


# ------------------------------------------------------------------ 1. today
def _flat_mech(row, ez):
    """the mechanism of a row on flat land: the engine's own lift, or the type of rain, never the terrain"""
    m = row[4]
    if "تضاريسي" not in m:
        return m
    em = (ez or {}).get("mech") or ""
    if em and "تضاريسي" not in em:
        return em
    return "حمل حراري" if "رعد" in row[3] else "هطول طبقي: صعود فوق طبقة رطبة"


def today_rows(C):
    rows = R6.today_table(C)
    out = []
    for r in rows:
        r = list(r)
        r[4] = r[4].replace("هطول طبقي: رفع واسع لطبقة رطبة عند ٧٠٠ هكتوباسكال (رطوبة الأوروبي)",
                            "هطول طبقي: صعود فوق طبقة ٧٠٠ رطبة")
        if r[0] in FLAT or any(f in r[1] for f in ("ساحل الخليج", "الأحساء", "حفر الباطن")):
            r[4] = _flat_mech(r, R6._engine_for(C, r[0], r[1]))
        out.append(r)
    return out


def day_conf(C, rows):
    """the day's confidence split four ways (charter part 5): timing / place / intensity / spread"""
    import report4 as R4
    try:
        cr, _w = R4.conf_rows(C)
        r = next((x for x in cr if x[0] == "اليوم"), None)
    except Exception:  # noqa: BLE001
        r = None
    if not rows:
        return None
    best = max((L3.index(x[5]) for x in rows if x[5] in L3), default=0)
    if r:
        tm, pl, it, sp = r[1], r[2], r[3], r[4]
    else:
        tm, pl, it, sp = "متوسطة", L3[best], "منخفضة", "متوسطة"
    pl = min(pl, L3[best], key=L3.index)      # never above the best row's confidence
    tm = min(tm, L3[max(best, 1)], key=L3.index)
    return tm, pl, it, sp


def _limits(C):
    """what limits today's activity, from the engine's zones that hold moisture or energy but no lift"""
    import engine as E
    e0 = C.get("e0") or []
    out = []
    cand = [z for z in e0 if z["best"]["I"] >= 0.5 and z["best"]["K"] < 0.8]
    if cand:
        out.append(f"غياب الرفع عن طاقة {jl([z['name'] for z in cand][:3])}")
    called = [z for z in e0 if z["call"]]
    if called:
        avg = {k: sum(z["comp"][k] for z in called) / len(called) for k in ("D", "M", "I", "T", "O")}
        weak = [E.CNAME[k] for k, v in sorted(avg.items(), key=lambda kv: kv[1]) if v < 0.3][:2]
        if weak:
            out.append("ضعف " + jl(weak))
    return out


def s_today(C):
    rows = today_rows(C)
    C["t6"] = rows
    B = [{"note": R6.run_note(C)}]
    tca = (C["st"].get("tc") or {}).get("alert")
    if tca:
        B.append({"p": tca})
    try:
        wf = R6.wave_focus(C)
    except Exception as e:  # noqa: BLE001
        print("report7: wave focus failed:", repr(e), flush=True)
        wf = []
    B += wf
    if not rows:
        B.append({"p": "لا تجتمع الرطوبة الكافية وآلية الرفع وعدم الاستقرار في وقت واحد على أي منطقة اليوم، "
                       "فلا يُتوقع مطر يُذكر على المملكة بحرًا وساحلًا ويابسة."})
        return sec(HEAD[0], "today", B)
    land = [r for r in rows if "خلايا بحرية" not in r[4]]
    sea = [r for r in rows if "خلايا بحرية" in r[4]]
    regs = list(dict.fromkeys(r[0] for r in land))
    heavy = [r for r in land if "غزيرة" in r[3]]
    mech = list(dict.fromkeys(r[4].split(":")[0].split(" يسنده")[0] for r in rows))
    kind = C["kind"][0] if C.get("kind") else ""
    dom = C.get("dom") or ""
    t = [f"حالة {kind} اليوم" + (f"، يسيطر فيها {dom}" if dom else "") + "."]
    if land:
        tim = list(dict.fromkeys(r[2] for r in land))[:2]
        t.append(f"الأوفر حظًا {jl(regs[:4])}" + (f"، وأغلب النشاط {jl(tim)}" if tim else "") + ".")
        t.append(("زخات رعدية تبلغ الغزارة محليًا على " + jl([r[1].split("، ")[0] for r in heavy][:3])
                  if heavy else "الهطول أغلبه خفيف إلى متوسط ولا تظهر بيئة غزارة") + f"، وانتشاره {C['band']}.")
    if sea:
        t.append(f"وليلًا {sea[0][3].replace('زخات رعدية', 'خلايا بحرية رعدية')} على {sea[0][1].split('، وقد')[0]}.")
    sup, lim = R6._supports(C), _limits(C)
    t.append(f"آلياته {jl(mech[:3])}" + (f"، وأقوى ما يدعمه {jl(sup)}" if sup else "")
             + (f"، ويحد منه {jl(lim)}" if lim else "") + ".")
    if not wf:
        B.append({"p": " ".join(t)})
    elif lim:
        B.append({"h": "تفصيل المطر اليوم على المناطق"})
    B.append({"table": {"head": TODAY_HEAD, "rows": rows}})
    dc = day_conf(C, rows)
    if dc:
        B.append({"p": f"الثقة لليوم: التوقيت {dc[0]}، والمكان {dc[1]}، والشدة {dc[2]}، والانتشار {dc[3]}."})
    B.append({"note": "«متوقعة» أعلى من «مرجحة» ثم «محتملة»، بحسب تزامن المكونات وعدد ساعاته، لا نسبًا احتمالية."})
    return sec(HEAD[0], "today", B)


# ------------------------------------------------------------------ 2. the nearest fertile wave
def _waves_table(C):
    """every wave and trough sign to the end of the range: why each is a wave or only a sign (charter part 2)"""
    blk = R6._all_waves_block(C)
    if not blk:
        return []
    wa = C.get("wall") or []
    foc = C.get("nw")
    rows = []
    for x in wa:
        per = ar_date(x["start"]) + ("" if x["end"] == x["start"] else " إلى " + ar_date(x["end"]))
        kind = (f"إشارة أخدود {x['sign']}" if x.get("sign") else "موجة خصب") + (" (محور القسم)" if x is foc else "")
        regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
        cv = x.get("cover") or 0
        pc = R2.cover_pct(cv).removeprefix("نحو ")
        if x.get("sign"):
            why = f"لا تغذية رطوبية كافية؛ {pc} من المملكة"
        else:
            why = f"رطوبة ورفع متزامنان؛ {pc} من المملكة"
        rows.append([kind, per, R2.n1(x.get("top") or 0), jl(regs) or "—", why])
    last = C["days"][-1] if C.get("days") else C["day0"] + timedelta(days=15)
    last = last if isinstance(last, date) else date.fromisoformat(str(last))
    top = max(wa, key=lambda x: (x.get("top") or 0, x.get("cover") or 0))
    lead = {"p": f"حتى {ar_date(last)}، وأقواها على مقياس الصورة الكبرى {'موجة' if not top.get('sign') else 'إشارة'} "
                 f"{ar_date(top['peak'])} ({R2.n1(top.get('top') or 0)} من ٥)."}
    return [blk[0], lead, {"table": {"head": ["الموجة", "الفترة", "القوة (الصورة الكبرى، من ٥)", "المناطق",
                                                "سبب التصنيف"], "rows": rows}}]


def _scenarios(C, full, fav):
    """the three scenarios only when the data justify them; areas never outside what the ingredients reach"""
    wav = R6._full_sec(full, "waves")
    t = R6._table_with(wav, "السيناريو")
    if not t or len(t["table"]["rows"]) < 3:
        return []
    head = t["table"]["head"]
    ia = next((i for i, h in enumerate(head) if h == "المناطق"), None)
    im = next((i for i, h in enumerate(head) if h == "الآلية"), None)
    it = next((i for i, h in enumerate(head) if h == "التوقيت"), None)
    iw = next((i for i, h in enumerate(head) if h.startswith("ما يرجحه")), len(head) - 1)
    fav_t = jl(fav[:3]) if fav else ""
    rows = []
    for r in t["table"]["rows"]:
        name, mech = r[0], r[im] if im is not None else ""
        areas = r[ia] if ia is not None else ""
        if fav_t and not any(f in areas for f in fav[:4]):
            # 3 Dec 2026: the stronger scenario named Jeddah, Makkah and Al-Jumum on a wave the ingredients put on
            # Riyadh and the Eastern Province; a scenario widens or narrows the called areas, never jumps elsewhere
            areas = (f"يتسع المطر حول {fav_t}" if name.startswith("الأقوى") else
                     f"يقتصر على {fav[0]}" if name.startswith("الأضعف") else fav_t)
        what = mech + (f" على {areas}" if areas and not areas.startswith(("يتسع", "يقتصر")) else (f"؛ {areas}" if areas else ""))
        if it is not None and r[it]:
            what += f"، {r[it]}"
        rows.append([name, what, r[iw]])
    return [{"h": "السيناريوهات"}, {"table": {"head": ["السيناريو", "ما يحدث", "المتغير الحاسم"], "rows": rows}}]


def engine_fav(EW):
    """the wave's zones the engine calls «مرجح» or stronger, strongest first (the same source as the day table)"""
    if not EW:
        return []
    best = {}
    for _d, zs in EW["days"]:
        for z in zs:
            if z["call"] in ("مرجح", "متوقع"):
                best[z["name"]] = max(best.get(z["name"], 0), z["S"])
    return [n for n, _s in sorted(best.items(), key=lambda kv: -kv[1])]


def s_wave(C, full, base):
    import engine as E
    C["fav_e"] = engine_fav(C.get("ew")) if C.get("nw") is not None else []
    w = C.get("nw")
    EW = C.get("ew")
    B = []
    skip = False
    for b in base["blocks"]:
        if b.get("h") == "موجات الخصب وإشاراتها حتى نهاية مدى التوقع":
            skip = True            # replaced by the charter's table below
        if skip:
            continue
        if b.get("note", "").startswith("القوة من ٥ = "):
            continue               # the method goes to the fixed appendix
        if "ul" in b and w and not b["ul"][0].startswith(("مد رطوبي", "أخدود", "تصادم", "التقاء", "عائلة", "موجة",
                                                          "التذبذب", "نهر")):
            continue               # the stage bullets: the day-by-day table says it (3 Dec 2026: they disagreed)
        near = C.get("nw_near")
        if (b.get("p") or "").startswith("التغير عن التشغيل السابق: ") and near is not None and near is not w:
            b = {"p": b["p"].replace("التغير عن التشغيل السابق: ", f"التغير عن التشغيل السابق (أقرب موجة، "
                                                                   f"{ar_date(near['start'])}): ", 1)}
        if "table" in b and b["table"]["head"][:2] == ["عنصر التقييم", "النتيجة"]:
            b = {"table": {"head": b["table"]["head"], "rows": _assess_rows(C, b["table"]["rows"], w)}}
        if b.get("h") == "تقييم الموجة" and EW:      # the decisive limiter closes «مصادر قوتها وضعفها»
            lim = min(("D", "M", "I", "T"), key=lambda k: EW["comp"][k])
            B.append({"p": f"المكون الحاسم الذي يحد من قوتها: {E.CNAME[lim]} ({E.comp_word(EW['comp'][lim])})."})
        B.append(b)
    if w:
        near = C.get("nw_near")
        ref = near if near is not None else w
        sc = _scenarios(C, full, C["fav_e"] if ref is w and C.get("fav_e") else [x for x in ref.get("regions") or []])
        if sc and ref is not w:      # report4's scenarios are those of the nearest wave: said so
            sc[0] = {"h": f"السيناريوهات (أقرب موجة، {ar_date(ref['start'])})"}
        B += sc
    B += _waves_table(C)
    for b in B:
        if b.get("h") == "مصادر قوتها":
            b["h"] = "مصادر قوتها وضعفها"
    return sec(HEAD[1], "wave", B)


def _assess_rows(C, rows, w):
    """the assessment table: the coincident-component strength and the Kingdom-scale strength kept apart (charter
    part 2), and the timing confidence lowered when the wave moved since the last run"""
    out = []
    moved = False
    try:
        import report5 as R5
        ch = R5._change(C) or ""
        moved = bool(re.search(r"تتأخر|تتقدم|تقدمت|تأخرت|صارت", ch))
    except Exception:  # noqa: BLE001
        pass
    for r in rows:
        r = list(r)
        r[1] = r[1].replace("ونحو أقل من", "وأقل من")
        if r[0] == "الأوفر حظًا" and C.get("fav_e"):
            r[1] = jl(C["fav_e"][:4])
        if r[0] == "القوة العامة" and C.get("ew"):
            r[1] = r[1].replace("(المكونات الخمسة الموزونة)", "(تزامن المكونات الخمسة في أنشط مناطقها)")
        if r[0] == "الثقة في التوقيت" and moved and r[1] == "عالية":
            r[1] = "متوسطة (تحركت الموجة منذ التشغيل السابق)"
        out.append(r)
        if r[0] == "القوة العامة" and C.get("ew") and w:
            out.append(["قوتها على مستوى المملكة", f"{R2.n1(w.get('top') or 0)} من ٥ على مقياس الصورة الكبرى، "
                        "مقياس مستقل لا يُقارن بالسابق"])
    return out


# ------------------------------------------------------------------ 3. synoptic
EFFECT = (("نافذة", "يتغير يوم المطر على مناطق الموجة"), ("تتأخر", "يتغير يوم المطر على مناطق الموجة"),
          ("انتشار", "يتغير اتساع المطر"), ("قوة", "تتغير شدة الحكم"), ("الأخدود", "يتغير الدعم الديناميكي للموجة"),
          ("الحدث البارد", "يكبح الحمل الحراري على تلك المنطقة في يومه"), ("الحدث الدافئ", "يقوّي بيئة الحمل على تلك المنطقة"),
          ("رطوب", "تتغير التغذية الرطوبية للموجة"), ("مدارية", "يتغير وصول الرطوبة المدارية إلى الجنوب"))


def s_syn(C, full):
    s = R6.s_syn(C, full)
    B = []
    for b in s["blocks"]:
        if "table" in b and b["table"]["head"][0] == "الوقت":
            hd = b["table"]["head"]
            rows = [[re.sub(r"، [^،]*…$", "…", x) if k == len(hd) - 1 else x for k, x in enumerate(r)]
                    for r in b["table"]["rows"]]
            b = {"table": {"head": hd, "rows": rows}}
        if "table" in b and b["table"]["head"] == ["التغير", "تصنيفه"]:
            rows = [r for r in b["table"]["rows"] if r[1] in ("جوهري", "محدود")]
            if not rows:
                continue
            B.append({"table": {"head": ["التغير", "أثره في التوقع", "تصنيفه"],
                                "rows": [[r[0], next((e for k, e in EFFECT if k in r[0]), "يغير الثقة دون الحكم"), r[1]]
                                         for r in rows]}})
            continue
        if b.get("h") == "أهم التغيرات عن التشغيل السابق":
            b = {"h": "التغيرات عن التشغيل السابق"}
        B.append(b)
    if B and B[-1].get("h") == "التغيرات عن التشغيل السابق":
        B.pop()
    return sec(HEAD[2], "syn", B)


# ------------------------------------------------------------------ 4. factors
LETTER = {"طور التذبذب": "أ. التذبذب المداري", "الرياح": "ب. الرياح والتقارب", "الرطوبة": "ج. الرطوبة",
          "النهر الجوي": "د. النهر الجوي", "الحالات المدارية": "د. الحالات المدارية", "الحمل الحراري": "هـ. الحمل الحراري",
"موجات كلفن": "و. موجات كلفن وروسبي", "الحدث الدافئ": "ز. الحدث الدافئ السطحي"}
ORDER = ("أ.", "ب.", "ج.", "د. النهر", "د. الحالات", "هـ. الحمل", "هـ. طاقة", "و.", "ز.")


KEEP_LIMIT = ("موجات كلفن", "الرطوبة", "الرياح")
KEEP_EFFECT = ("الرياح", "الحمل الحراري", "الحدث الدافئ")     # the others' effect column is a definition


def _row_text(r):
    """one indicator row as a sentence: value, expected change, effect; the limit only where it guards against a
    misreading (velocity potential is not lift; stored moisture is not feed); never the definition (charter part 4)"""
    val, chg, eff = r[1], r[2], r[4]
    lim = r[5] if r[0].startswith(KEEP_LIMIT) else ""
    t = val.rstrip(".")
    if chg and chg != "—":
        t += f"؛ {chg.rstrip('.')}"
    t += "."
    if eff and eff != "—" and eff not in t and r[0].startswith(KEEP_EFFECT):
        t += f" على مناطق التنبؤ: {eff.rstrip('.')}."
    if lim and lim != "—":
        t += f" {lim}."
    return t.replace("..", ".")


def sounding_rows(C):
    """the convective profile of today's called zones and the strongest-energy zones (GFS, the 12 UTC frame)"""
    import troughreach as TR
    st, d0 = C["st"], C["day0"].isoformat()
    vs = [v for v in st.get("vertical") or [] if v.get("d") == d0]
    if not vs:
        return []
    v = min(vs, key=lambda v: abs((v.get("h") or 12) - 12))
    e0 = C.get("e0") or []
    pick = [z["zone"] for z in e0 if z["call"]][:4]
    cap = sorted(((max(x.get("mucape") or 0, x.get("sbcape") or 0), k) for k, x in v["z"].items()), reverse=True)
    for c, k in cap:
        if len(pick) >= 6:
            break
        if c >= 500 and k not in pick:
            pick.append(k)
    rows = []
    for k in pick:
        x = v["z"].get(k)
        if not x:
            continue
        c = int(round(max(x.get("mucape") or 0, x.get("sbcape") or 0), -1))
        cin = int(round(x.get("cin") or 0))
        called = any(z["zone"] == k and z["call"] for z in e0)
        rd = ("تنطلق مع رفع" if called and c >= 150 else "مطر بلا طاقة: رفع فوق طبقة رطبة" if called else
              "كبح قوي" if cin <= -100 else "طاقة بلا رفع")
        rows.append([TR.NAME.get(k, k), ar(c), ("‎−" + ar(-cin)) if cin < 0 else ar(cin),
                     f"{ar(int(round(x.get('lcl') or 0, -1)))} م" if x.get("lcl") else "—",
                     f"{ar(int(round(x.get('shear') or 0)))} م/ث" if x.get("shear") is not None else "—", rd])
    return rows


def tc_blocks(tc):
    """the Arabian Sea systems, one row per model (never averaged; a system seen by one model only is said so)"""
    import tropic
    if not tc or not tc.get("models"):
        return []
    from datetime import datetime
    mk = lambda t: datetime.strptime(t[:13], "%Y-%m-%dT%H").date()
    rows = []
    seen = {}
    for m, nm in (("gfs", "الأمريكي"), ("ecmwf", "الأوروبي")):
        x = tc["models"].get(m)
        if not x:
            continue
        cy = str(x.get("cycle") or "")
        lab = nm + (f" (دورة {ar(int(cy[8:10]))})" if len(cy) == 10 else "")
        ss = x.get("systems") or []
        seen[m] = bool(ss)
        if not ss:
            rows.append([lab, "لا منخفض مداري مغلق خلال ١٥ يومًا", "—", "—", "—"])
            continue
        for sy in ss[:2]:
            t0 = sy["track"][0] if sy.get("track") else {}
            pk = sy["peak"]
            near = min(sy["near"].values(), key=lambda v: v["km"]) if sy.get("near") else None
            ksa = tropic.ksa_text(sy).removesuffix(".")
            rows.append([lab, f"{ar_date(mk(sy['start']), False)} قرب {ar(int(round(t0.get('lat', 0))))}° شمالًا "
                              f"و{ar(int(round(t0.get('lon', 0))))}° شرقًا",
                         f"{sy['peak_name']} {ar_date(mk(pk['t']), False)} ({ar(int(pk['p']))} هكتوباسكال، {ar(int(pk['kt']))} عقدة)",
                         f"نحو {ar(near['km'])} كم من {near['name']}" if near else "—",
                         "لا" if ksa.startswith("ولا تجتمع") else ksa.removeprefix("وتصل رطوبتها إلى السعودية مع رفع: ")])
    if not rows:
        return []
    note = tc.get("joint") or ""
    if sum(seen.values()) == 1:
        one = "الأمريكي" if seen.get("gfs") else "الأوروبي"
        note = f"ينفرد {one} بالحالة، فلا تُعد قائمة حتى يراها النموذجان."
    out = [{"p": "د. الحالات المدارية: " + (tc["alert"] if tc.get("alert") else "لا حالة تقترب من المملكة في هذه الدورة.")},
           {"table": {"head": ["النموذج", "التكوّن", "الذروة", "أقرب اقتراب", "وصول الرطوبة مع رفع إلى المملكة"],
                      "rows": rows}}]
    if note:
        out.append({"note": note})
    return out


def s_factors(C):
    rows = R6.indicators(C)
    items = []
    for r in rows:
        lab = next((v for k, v in LETTER.items() if r[0].startswith(k)), None)
        if lab:
            items.append((lab, r))
    items.sort(key=lambda it: next((i for i, o in enumerate(ORDER) if it[0].startswith(o)), 99))
    B = []
    for lab, r in items:
        if lab.startswith("د. الحالات"):
            B += tc_blocks(C["st"].get("tc"))
            continue
        B.append({"p": f"{lab}: {_row_text(r)}"})
        if lab.startswith("هـ. الحمل"):
            sr = sounding_rows(C)
            if sr:
                B.append({"table": {"head": ["المنطقة", "طاقة الحمل (جول/كجم)", "الكبح", "قاعدة السحاب", "القص الرأسي",
                                             "القراءة"], "rows": sr}})
                B.append({"note": "ظهرًا من جي إف إس. مستوى الحمل الحر ومعدل التناقص الحراري لا يُحفظان منفصلين في "
                                  "بيانات الليلة، فيُقرأ التناقص ضمن مؤشر قابلية الهطول."})
    if not B:
        B.append({"p": "تعذّرت قراءة العوامل الليلة."})
    return sec(HEAD[3], "factors", B)


# ------------------------------------------------------------------ 5. spatial distribution
def s_maps(C, s):
    B = [b for b in s["blocks"] if b.get("note") != R6.METHOD]
    if C.get("wmaps") or any(b.get("img") for b in B):
        B.append({"note": "طريقة حساب المؤشر وأوزانه وعتباته في الملحق المنهجي الثابت أسفل التقرير."})
    return sec(HEAD[4], "maps", B)


METHOD_LINES = None


def method():
    """the fixed methodology appendix (charter part 5): published once with the report, never inside a section"""
    import engine as E
    w = E.CWEIGHT
    return [
        "قوة الموجة من ٥ (المحرك المستقل): خمسة مكونات لكل منطقة تحليل من ثلاثين وكل ثلاث ساعات: الدعم الديناميكي "
        f"{ar(w['D'])}٪، والتغذية الرطوبية {ar(w['M'])}٪، ومحفزات الرفع {ar(w['T'])}٪، وعدم الاستقرار الحراري "
        f"{ar(w['I'])}٪، وقابلية التنظيم والاستمرارية {ar(w['O'])}٪.",
        "تُضرب المكونات في معامل التزامن: لا ترتفع القوة إلا إذا اجتمعت الرطوبة وآلية رفع في الساعة نفسها، فلا ترفعها "
        "طاقة الحمل أو الماء القابل للهطول وحدهما. وتُقرأ المنطقة على ثالث أقوى قراءة من ثماني قراءات يومية (أو ثاني "
        "أقوى قراءة ليلية)، والموجة متوسط أنشط ربع مناطقها وأيامها.",
        "الأحكام: «متوقع» من ٢٫٨ مع ثلاث قراءات متزامنة، و«مرجح» من ١٫٨، و«محتمل» من ١٫٠. والتصنيف: ضعيفة دون ١٫٥، "
        "ومتوسطة دون ٣، وقوية فوق ذلك. مقياس تشغيلي لا احتمال، ويُضبط بسجل التحقق.",
        R6.METHOD,
        "قوة الموجة على مستوى المملكة (الصورة الكبرى): من التذبذب المداري والموجات المدارية والرطوبة والأخدود، وهي "
        "مقياس مستقل عن قوة تزامن المكونات المحلية.",
        "مطر النماذج يُقرأ بعد تثبيت التوقع فقط، ويُسجل الفرق في سجل الاستقلالية، ولا يغيّر الحكم.",
        "التحقق: يُحفظ حكم كل ليلة على المناطق الثلاث عشرة ويُقارن بأمطار الأقمار الصناعية (بيرسيان الآني، بالأشعة "
        "تحت الحمراء، وهي تقلل من عواصف الجبال الصغيرة) بعد يومين؛ والحدث حكم «متوسطة» فأكثر ورصد ملم فأكثر على ٢٪ من "
        "مساحة المنطقة. وسجل مناطق التحليل الثلاثين يحفظ حكم المحرك لليوم وما بعده بيوم ويومين بقراءاته الثماني، "
        "ويقابله مطر الأقمار في الساعات الثلاث نفسها؛ والحدث حكم «مرجح» أو «متوقع». ولا تُعرض المقاييس قبل ٣٠ حالة، "
        "ومقياس المهارة الجزئية ينتظر حفظ حقل رصد شبكي.",
    ]


# ------------------------------------------------------------------ 6. verification
def yesterday_rows(st, day0):
    """our call by region for yesterday against the observed satellite rain (obsday's wettest points); obsday.patch
    calls it again after midnight when the day's last satellite files are out"""
    d = (day0 - timedelta(days=1)).isoformat()
    fc = ((st.get("verif") or {}).get("fc") or {}).get(d) or {}
    ob = st.get("obsday") or {}
    if not fc.get("regions") or not ob:
        return None, None
    top = {}
    for x in ob.get("top") or []:
        top.setdefault(x["region"], []).append(x)
    rows = []
    for reg, call in fc["regions"].items():
        pts = top.pop(reg, [])
        if pts:
            p = max(pts, key=lambda x: x["mm"])
            obs = f"{R2.n1(p['mm'])} ملم في {p['name']}"
            verdict = ("أصاب المكان وأخطأ الشدة" if call == "ضعيفة" and p["mm"] >= 20 else "إصابة")
        else:
            obs = "لا مطر بين أغزر المواقع"
            verdict = ("إنذار لم يتحقق بعد، ويُحسم حين تكتمل نسب المناطق" if call in ("متوسطة", "مرجحة", "قوية")
                       else "لا يُحسم بعد")
        rows.append([reg, call, obs, verdict])
    for reg, pts in top.items():
        p = max(pts, key=lambda x: x["mm"])
        rows.append([reg, "بلا حكم", f"{R2.n1(p['mm'])} ملم في {p['name']}", "مطر فات التوقع"])
    order = {"أصاب المكان وأخطأ الشدة": 0, "مطر فات التوقع": 1, "إصابة": 2}
    rows.sort(key=lambda r: order.get(r[3], 3))
    return rows, ob


def s_verif(C, s):
    blocks = s["blocks"]
    obs_i = [i for i, b in enumerate(blocks) if b.get("h", "").startswith("المطر المرصود") or b.get("img")
             or (b.get("note") or "").startswith("المطر الذي نزل") or (b.get("p") or "").startswith("لم تنشر ملفات المطر")]
    B = [{"h": "أ. توقع الأمس"}]
    B += [blocks[i] for i in obs_i if not blocks[i].get("h")]
    yr, _ob = yesterday_rows(C["st"], C["day0"])
    if yr:
        B.append({"table": {"head": ["المنطقة", "حكمنا", "المرصود", "النتيجة"], "rows": yr}})
        B.append({"note": "توقيت الهطول الفعلي بالساعة يقابله سجل المناطق أدناه؛ ولا يُحفظ لتوقع الأمس توقيت بالساعة "
                          "لكل منطقة كبيرة بعد."})
    elif not obs_i:
        B.append({"p": "لم تكتمل ملفات المطر المرصود لأمس بعد، فيُضاف التحقق في التحديث القادم."})
    else:
        B.append({"note": "حكم الأمس على المناطق يقابل الرصد حين تكتمل ملفات الأقمار الصناعية."})
    B.append({"h": "ب. الأداء التراكمي"})
    rest = []
    for i, b in enumerate(blocks):
        if i in obs_i or b.get("h", "").startswith("المطر المرصود"):
            continue
        p_ = b.get("p") or ""
        if p_.startswith("يُحفظ حكم كل ليلة"):
            m = re.search(r"منذ ([^،]+)،", p_)
            tail = p_.split("من مساحة المنطقة. ", 1)[1] if "من مساحة المنطقة. " in p_ else ""
            b = {"p": "سجل المناطق الثلاث عشرة" + (f" منذ {m.group(1)}" if m else "") + ": حكم «متوسطة» فأكثر "
                      "مقابل ملم فأكثر على ٢٪ من المنطقة." + (f" {tail}" if tail else "")}
        elif p_.startswith("وسجل المناطق بالساعات"):
            m = re.search(r"ومن أيام العينة ([٠-٩]+) يومًا", p_)
            b = {"p": "سجل مناطق التحليل الثلاثين كل ثلاث ساعات: حكم «مرجح» فأكثر مقابل ملم على ٢٪ من المنطقة"
                      + (f"، ومن أيامه {m.group(1)} يومًا أعيد بناؤها من تشغيلات محفوظة" if m else "") + "."}
        elif (b.get("note") or "").startswith("الفترة: "):
            b = {"note": b["note"].split(" مقياس المهارة")[0]}
        rest.append(b)
    indep = [b for b in rest if (b.get("p") or "").startswith("سجل الاستقلالية")]
    rest = [b for b in rest if b not in indep]
    B += rest
    if indep:
        B.append({"h": "سجل الاستقلالية عن النماذج"})
        B.append({"p": indep[0]["p"].removeprefix("سجل الاستقلالية: ")})
    return sec(HEAD[5], "verif", B)


# ------------------------------------------------------------------ 7. what could change the forecast
def s_change(C, full):
    import report4 as R4
    rows = R6.factors(C, full)
    tc_alert = (C["st"].get("tc") or {}).get("alert")
    cf = None
    try:
        cr, _w = R4.conf_rows(C)
        cf = next((r for r in cr if r[0] == "الموجة القادمة"), None)
    except Exception:  # noqa: BLE001
        pass
    alt_conf = {"عالية": "منخفضة", "متوسطة": "متوسطة", "منخفضة": "متوسطة"}.get(cf[2] if cf else "متوسطة", "متوسطة")
    out = []
    for r in rows:
        if r[0].startswith("حالة مدارية") and not tc_alert:
            continue
        out.append([r[0], r[1], r[3], r[4], "منخفضة" if r[0].startswith("حالة مدارية") else alt_conf])
    B = []
    if out:
        B.append({"table": {"head": ["المتغير", "الوضع الحالي", "البديل", "الأثر", "الثقة في البديل"], "rows": out}})
    if not tc_alert and (C["st"].get("tc") or {}).get("models"):
        B.append({"note": "الحالة المدارية في بحر العرب لا تغير التوقع في هذا المدى، وتفصيلها في القسم الرابع."})
    if not B:
        B.append({"p": "لا متغير قريب يغير الحكم الليلة."})
    return sec(HEAD[6], "change", B)


# ------------------------------------------------------------------ build
def build(rep, st, out_dir=None):
    """report6 builds the analysis and the engine reading (its build runs the internal report4 analysis, the
    running-wave rules and the model-rain log); this module rearranges that reading into the charter's sections"""
    import report4 as R4
    import report5 as R5
    r6 = R6.build(rep, st, out_dir)        # sets R4.LAST_C with e0, cw, nw, wall, ew ...
    C = R4.LAST_C
    out_dir = out_dir or R4.OUT_DIR
    full = {}
    try:
        import json
        import os
        p = os.path.join(out_dir, "reports", "analysis_" + C["day0"].strftime("%Y%m%d") + ".json")
        full = json.load(open(p)) if out_dir and os.path.exists(p) else {}
    except Exception as e:  # noqa: BLE001
        print("report7: internal analysis not read back:", repr(e), flush=True)
    if not full.get("sections"):
        full = R4.build(rep, st)
        C = R4.LAST_C
    # report6 left these in C; reading them again keeps one source of truth
    C.setdefault("e0", [])
    S6 = {x.get("kind"): x for x in r6.get("sections") or []}
    plan = (s_today, lambda c: s_wave(c, full, S6["wave"]), lambda c: s_syn(c, full), s_factors,
            lambda c: s_maps(c, S6["maps"]), lambda c: s_verif(c, S6["verif"]),
            lambda c: R6_on_running(c, lambda cc: s_change(cc, full)))
    out = []
    for k, f in enumerate(plan):
        try:
            out.append(f(C))
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("report7: section failed:", HEAD[k], repr(e), flush=True)
            out.append(sec(HEAD[k], "error", [{"p": "تعذّر بناء هذا القسم الليلة، وسيُعاد بناؤه في التحديث القادم."}]))
    for k, x in enumerate(out):
        x["heading"] = f"{D[k]}. {x['heading']}"
    new = dict(r6)
    new.update({"layout": LAYOUT, "sections": out, "method": method(), "charter": "docs/REPORT.md"})
    new["words"] = R5.report_words(new)
    return new


def R6_on_running(C, f):
    """the maps and the decisive variables follow the running wave when there is one (report6 rule, 29 Nov 2026)"""
    if not C.get("cw"):
        return f(C)
    keep, kj = C.get("nw"), C.pop("jm", None)
    C["nw"] = C["cw"]
    try:
        return f(C)
    finally:
        C["nw"] = keep
        if kj is not None:
            C["jm"] = kj
