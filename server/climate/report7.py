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

The expanded charter (Fahad 3 Dec 2026 09:05, top of docs/REPORT.md) adds: section 3 closes with «الحكم الفيزيائي
النهائي للحالة» (verdict: driver, moisture source and path, lift, limiter, why here not there); section 5 by region
group with the count, the computed grid area (wave_rain «ingr», index >= 40) and the intensity kept apart; section 6
judges yesterday on each region's area (obsday regions wet1 >= 2 %), never its wettest point, with the error type, a
lesson and the counts verified / not verifiable; section 7 says strengthen / weaken / move; provenance (model, run,
valid time), omega (Pa/s, negative = ascent), SBCAPE vs MUCAPE, CIN sign; «نهر جوي» never without its criteria
(«تدفق رطوبي»); «لا تتوفر بيانات كافية للحسم» where the data stop. check7 + _review13 audit it.

Model rain is read only after the forecast is fixed (report6.qpf_log) and never changes it. reportcheck.check7 audits
this layout and the charter's final ten-point review before publishing.
"""
import re
from datetime import date, timedelta

import report2 as R2
import report6 as R6
from report2 import ar, jl, sec, ar_date
from sa_geo import AR_MONTHS

LAYOUT = 7
HEAD = ("خلاصة اليوم", "أقرب موجة خصب قادمة", "التشخيص السينوبتيكي للصورة الكبرى", "العوامل الجوية المؤثرة",
        "التوزيع المكاني وقابلية الهطول", "التحقق من التوقعات السابقة", "ما قد يغير التوقع",
        "الرصد الاستباقي للموجات الباردة والحارة القادمة على السعودية")   # 8: Fahad 3 Dec 2026 10:40
D = tuple(ar(k) for k in range(1, 9))
MAX_WORDS = 3400        # the old (layout 6) report ran 2 600-3 500 words; 07:43 asked 30-40 % less, 09:05 added the
                        # physical verdict, the region distribution and the areal verification: no padding, a hard cap
_SIDE = {"شمال": "شمالها", "جنوب": "جنوبها", "شرق": "شرقها", "غرب": "غربها", "وسط": "وسطها"}


def regions_text(names):
    """«شمال المملكة وشرقها ووسطها» instead of repeating «المملكة» after every side (4 Dec 2026 language review)"""
    names = list(names)
    sides = [n.removesuffix(" المملكة") for n in names]
    if len(names) > 1 and all(n.endswith(" المملكة") and s in _SIDE for n, s in zip(names, sides)):
        return names[0] + "".join(f" و{_SIDE[s]}" for s in sides[1:])
    return jl(names)


SEC8_WORDS = 700        # section 8 (cold / heat waves) came after the cap and has its own: 4 Dec 2026 the server
                        # report with the storm environment ran 33 words over and the night's report was blocked


WX_MARGIN = 300         # weather-dependent parts (the storm environment from the server, a wider rain table on a wet day)
                        # vary night to night: 4 Dec 2026 the 5 Dec report was blocked for 14 words over (3 935 / 3 921),
                        # the 4 Dec one for 33. A few words over must never cost the night's report; the target stays.


def word_cap(r):
    """MAX_WORDS for sections 1-7 (the 3 Dec charter) plus section 8, which counts up to its own cap"""
    import report5 as R5
    s8 = [s for s in r.get("sections") or [] if str(s.get("heading", "")).startswith(D[7])]
    return MAX_WORDS + WX_MARGIN + (min(R5.report_words({"sections": s8}), SEC8_WORDS) if s8 else 0)


L3 = ("منخفضة", "متوسطة", "عالية")
# regions that are flat land: a terrain mechanism is never written there (3 Dec 2026: the Eastern Province rows were
# labelled «حمل حراري تضاريسي» on a night of large-scale ascent over a moist layer)
FLAT = ("الشرقية", "ساحل الخليج", "الرياض", "القصيم", "الحدود الشمالية", "الجوف")
TODAY_HEAD = ["المنطقة", "الموقع التفصيلي", "التوقيت", "نوع الهطول وشدته", "آلية الهطول", "الثقة"]


def _down(c):
    return L3[max(0, L3.index(c) - 1)] if c in L3 else c


def cyc(st, key="cycle"):
    """«دورة ١٢ غرينتش الأربعاء ٢ ديسمبر» of a stored run (the charter's data provenance, 3 Dec 2026 09:05)"""
    cy = str(st.get(key) or "")
    try:
        return f"دورة {ar(int(cy[8:10]))} غرينتش {ar_date(date(int(cy[:4]), int(cy[4:6]), int(cy[6:8])))}"
    except Exception:  # noqa: BLE001
        return "دورة غير معروفة"


def ingr_day(st, d):
    """the index reading of a day on the GFS grid (wave_rain, kind «ingr»): cover = the share of the Kingdom's area
    where the rain-ability index reaches 40 of 100 (the appendix's criterion), core = the mean of its top tenth"""
    ds = d.isoformat() if hasattr(d, "isoformat") else str(d)
    return next((r for r in st.get("wave_rain") or [] if r.get("kind") == "ingr" and r.get("d") == ds), None)


def area_of(st, d):
    """the computed area of a day as words, or None when the grid reading is missing (never from a count of
    regions or towns: charter 09:05, part 3.7)"""
    r = ingr_day(st, d)
    if r is None:
        return None
    return f"{R2.cover_pct(r.get('cover') or 0)} من مساحة المملكة"


NO_DATA = "لا تتوفر بيانات كافية للحسم"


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
                            "هطول طبقي فوق طبقة رطبة")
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
        out.append(f"غياب رفع يطلق عدم الاستقرار فوق {jl([z['name'] for z in cand][:3])}")
    called = [z for z in e0 if z["call"]]
    if called:
        avg = {k: sum(z["comp"][k] for z in called) / len(called) for k in ("D", "M", "I", "T", "O")}
        weak = [E.CNAME[k] for k, v in sorted(avg.items(), key=lambda kv: kv[1]) if v < 0.3][:2]
        if weak:
            out.append("ضعف " + jl(weak))
    return out


# ------------------------------------------------------------------ the weather summary (Fahad 4 Dec 2026, 02:04: he wrote
# the summary of that night's report himself, «وتعلم منها كيفية كتابة الخلاصة»): four labelled parts in plain prose —
# الوضع الراهن (the day's character, and whether a wide or organised case exists), العوامل الجوية (the leading factor,
# then the secondary ones, then why the outcome stays short and what it would need), الحالات القادمة (one line per wave:
# dates, strength in words and of 5, confidence with its reason, how much it deserves following), التقييم النهائي.
# No codes, no area percentages, no stacked clauses; numbers only where they carry the meaning.
def _strength_word(v):
    return ("ضعيفة جدًا" if v < 1 else "ضعيفة" if v < 2 else "متوسطة القوة" if v < 3 else "قوية" if v < 4
            else "قوية جدًا")


def _trough_today(C):
    d0 = C["day0"].isoformat()
    w = next((x for x in C["st"].get("waves") or [] if x.get("d") == d0), None)
    t = (w or {}).get("trough")
    if not t:
        return None
    depth = "ضحل" if t["v"] > -40 else "متوسط العمق" if t["v"] > -80 else "عميق"
    return f"أخدود علوي {depth} يمتد من {t.get('area') or 'الشمال الغربي'}"


def _pw_today(C):
    """the region whose precipitable water stands highest over its normal today (ECMWF, pw_reg)"""
    P = C["st"].get("pw_reg") or {}
    d0 = C["day0"].isoformat()
    row = next((r for r in P.get("rows") or [] if r.get("d") == d0), None)
    if not row:
        return None
    names = {k: n for k, n, _ in P.get("names") or []}
    best = max(((names.get(k, k), v["pct"]) for k, v in row.items() if isinstance(v, dict) and v.get("pct")),
               key=lambda x: x[1], default=None)
    return best if best and best[1] >= 115 else None


def summary(C, rows):
    d0 = C["day0"]
    B = [{"h": f"الخلاصة الجوية | {ar_date(d0)} {ar(d0.year)}"}]
    land = [r for r in rows if "خلايا بحرية" not in r[4]]
    rk = lambda r: next((v for k, v in (("متوقعة", 3), ("مرجحة", 2), ("محتملة", 1)) if k in r[3]), 0)
    regs = list(dict.fromkeys(r[0] for r in sorted(land, key=lambda r: -rk(r))))
    heavy = list(dict.fromkeys(r[1].split("، ")[0] for r in land if "غزيرة" in r[3]))
    mech = list(dict.fromkeys(r[4].split(":")[0].split(" يسنده")[0] for r in rows))
    wt = R6.wave_today(C)
    # 1. the situation now
    if not rows:
        now = "لا تجتمع اليوم الرطوبة والرفع وعدم الاستقرار على أي منطقة، فالأجواء مستقرة دون مطر يُذكر"
    else:
        typ = "الحملي الحراري" if any("حمل" in m for m in mech) else ("الطبقي" if any("طبقي" in m for m in mech)
                                                                   else mech[0])
        now = f"يغلب على السحب اليوم الطابع {typ}، وأبرز فرصها على {jl(regs[:4])}" if regs else \
            f"يقتصر النشاط اليوم على خلايا فوق البحر، طابعها {typ}"
        if heavy:
            now += f"، وقد تبلغ الزخات الغزارة محليًا على {jl(heavy[:2])}"
    now += (("، واليوم موجة مطرية قصيرة تقتصر عليه" if wt["start"] == wt["end"] else
             "، واليوم ضمن موجة مطرية تمتد من " + ar_date(wt["start"]) + " إلى " + ar_date(wt["end"])) if wt
            else "، ولا توجد مؤشرات على موجة مطرية واسعة أو حالة جوية منظمة")
    B.append({"p": "الوضع الراهن: " + now + "."})
    # 2. the factors, ranked
    tr, pw = _trough_today(C), _pw_today(C)
    sup = R6._supports(C)
    lead = tr or (sup[0] if sup else None)
    sec_ = []
    if pw:
        sec_.append(f"ارتفاع الرطوبة عن معدلها المعتاد، ولا سيما {pw[0]} ({ar(pw[1])}٪)")
    sec_ += [x for x in sup if x != lead and "رطوب" not in x][:1]
    if lead:
        f = f"العامل الأبرز الداعم لفرص الهطول {lead}"
        if sec_:
            f += "، مع إسهام ثانوي " + ("ل" + sec_[0][1:] if sec_[0].startswith("ال") else "ل" + sec_[0]) + (f"، إلى جانب {sec_[1]}" if len(sec_) > 1 else "")
        f += "."
    else:
        f = "لا يبرز اليوم عامل داعم واضح للهطول."
    if not wt:
        need = []
        if not tr:
            need.append("دعمًا ديناميكيًا من أخدود علوي")
        if not pw or pw[1] < 150:
            need.append("دعمًا رطوبيًا أكبر (١٥٠٪ فأكثر من المعدل)")
        if tr:
            need.append("تزامن الأخدود مع عامل ديناميكي داعم آخر")
        lim = _limits(C)
        f += (" ومع ذلك تبقى المحصلة دون المستوى الذي يسمح بترجيح حالة مطرية واسعة"
              + (f"، إذ يحد منها {lim[0]}" if lim else "")
              + (f"، ويتطلب اتساعها {' أو '.join(need[:2])}" if need else "") + ".")
    B.append({"p": "العوامل الجوية: " + f})
    # 3. the coming cases
    wa = [x for x in C.get("wall") or [] if not x.get("sign") and x["end"] >= d0 and not (wt and x["start"] <= d0)]
    top = max(wa, key=lambda x: x.get("top") or 0) if wa else None
    items = []
    for x in sorted(wa, key=lambda x: x["start"])[:3]:
        v = x.get("top") or 0
        per = ar_date(x["start"]) + ("" if x["end"] == x["start"] else " إلى " + ar_date(x["end"]))
        lead_d = (x["start"] - d0).days
        conf = ("ثقة مرتفعة نسبيًا لقرب موعدها" if lead_d <= 3 else "ثقة متوسطة" if lead_d <= 7
                else "ثقة منخفضة لبعد موعدها")
        pri = ("وهي الأبرز في المدى القادم، وتستحق أن تكون محور المتابعة" if x is top and v >= 1.5 else
               "ولا تمثل أولوية للمتابعة حاليًا" if v < 1 else "وتُتابع مع كل تحديث")
        items.append(f"{per}: موجة {_strength_word(v)} ({R2.n1(v)} من ٥)، مع {conf}، {pri}.")
    try:   # the cold or hot push of section 8 (Fahad 4 Dec 2026: «أرى ليالي باردة على مدن السعودية ١٠ ديسمبر»)
        import thermalreport as TR
        th = TR.read(C["st"], d0)
        if th.get("kind") and th.get("a"):
            lv = ("مؤشرات أولية", "مؤشرات أولية", "احتمال متزايد", "إنذار مبكر", "تأكيد الحالة")[min(th["level"], 4)]
            pk = th.get("peak")
            kind_ = th["type"].replace(" دون موجة", " لا يرقى إلى موجة")
            items.append(f"{ar_date(th['a'])}" + (f" إلى {ar_date(th['end'])}" if th.get("end") else "") + f": {kind_}"
                         + f" يشمل {regions_text(th['regions'][:4])}" + (f"، وذروته {'فجر' if th['kind'] == 'cold' else ''} {ar_date(pk)}"
                                                                .replace("  ", " ") if pk else "")
                         + f"؛ مستواه «{lv}»" + ("، ويسنده متوسط المجموعة" if (th.get("ens") or {}).get("ok") else "")
                         + "، وتفصيله في القسم الثامن.")
    except Exception as e:  # noqa: BLE001
        print("report7: thermal line not written:", repr(e), flush=True)
    tca = (C["st"].get("tc") or {}).get("alert")
    if tca:
        items.append(tca.rstrip(".") + ".")
    for x in [g for g in C.get("wall") or [] if g.get("glimpse") and g["start"] >= d0][:2]:
        regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
        items.append(f"لمحة {ar_date(x['start'])}: فرصة يوم واحد" + (f" على {regions_text(regs)}" if regs else "")
                     + "، لا ترقى إلى موجة.")
    B.append({"p": "الحالات القادمة:"})
    B.append({"ul": items or ["لا تظهر موجة مطرية حتى نهاية مدى التوقع."]})
    # 4. the final assessment
    fin = ("اليوم ضمن موجة مطرية، وتفاصيل أماكنها وأوقاتها في الجدول التالي" if wt else
           "لا توجد حالة مطرية واسعة مرجحة اليوم" + ("، والنشاط محلي على المرتفعات" if regs and any("تضاريس" in m for m in mech) else
                 "، والنشاط محلي" if regs else ""))
    if wa:
        first = min(wa, key=lambda x: x["start"])
        if first is not top or not top:
            fin += f"، وموجة {ar_date(first['start'])} محدودة التأثير وفق المعطيات الحالية"
        if top and (top.get("top") or 0) >= 1.5:
            fin += (f"، وتبقى موجة {ar_date(top['start'])} الإشارة الأهم في التوقعات، مع مراقبة تطور العوامل "
                    "الداعمة لها وتحديث التقييم مع اقتراب موعدها")
    B.append({"p": "التقييم النهائي: " + fin + "."})
    return B


def s_today(C):
    rows = today_rows(C)
    C["t6"] = rows
    C.pop("summary7", None)
    B = [{"note": R6.run_note(C) + " والأوقات بتوقيت مكة (غرينتش + ٣)."}]
    try:
        B += summary(C, rows)
        C["summary7"] = True
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("report7: summary failed:", repr(e), flush=True)
        tca = (C["st"].get("tc") or {}).get("alert")
        if tca:
            B.append({"p": tca})
    try:
        wf = R6.wave_focus(C)
    except Exception as e:  # noqa: BLE001
        print("report7: wave focus failed:", repr(e), flush=True)
        wf = []
    B += wf
    if not rows and not C.get("summary7"):
        B.append({"p": "لا تجتمع الرطوبة الكافية وآلية الرفع وعدم الاستقرار في وقت واحد على أي منطقة اليوم، "
                       "فلا يُتوقع مطر يُذكر على المملكة بحرًا وساحلًا ويابسة."})
    if not rows:
        return sec(HEAD[0], "today", B)
    land = [r for r in rows if "خلايا بحرية" not in r[4]]
    sea = [r for r in rows if "خلايا بحرية" in r[4]]
    rk = lambda r: next((v for k, v in (("متوقعة", 3), ("مرجحة", 2), ("محتملة", 1)) if k in r[3]), 0)
    regs = list(dict.fromkeys(r[0] for r in sorted(land, key=lambda r: -rk(r))))
    heavy = [r for r in land if "غزيرة" in r[3]]
    mech = list(dict.fromkeys(r[4].split(":")[0].split(" يسنده")[0] for r in rows))
    kind = C["kind"][0] if C.get("kind") else ""
    dom = C.get("dom") or ""
    t = [f"حالة {kind} اليوم" + (f"، يسيطر فيها {dom}" if dom else "") + "."]
    if land:
        tim = list(dict.fromkeys(r[2] for r in land))[:2]
        t.append(f"الأوفر حظًا {jl(regs[:4])}" + (f"، وأغلب النشاط {jl(tim)}" if tim else "") + ".")
        ar_ = area_of(C["st"], C["day0"])
        t.append(("زخات رعدية تبلغ الغزارة محليًا على " + jl([r[1].split("، ")[0] for r in heavy][:3])
                  if heavy else "الهطول أغلبه خفيف إلى متوسط ولا تظهر بيئة غزارة")
                 + f"؛ ويشمل {ar(len(regs))} {'مناطق' if 3 <= len(regs) <= 10 else 'منطقة'} إدارية"
                 + (f"، ومساحته المحسوبة {ar_}" if ar_ else f"، أما مساحته ف{NO_DATA}") + ".")
    if sea:
        t.append(f"وليلًا {sea[0][3].replace('زخات رعدية', 'خلايا بحرية رعدية')} على {sea[0][1].split('، وقد')[0]}.")
    sup, lim = R6._supports(C), _limits(C)
    t.append(f"آلياته {jl(mech[:3])}" + (f"، وأبرز ما يدعمه {sup[0]}" if sup else "")
             + (f"، وأبرز ما يحد منه {lim[0]}" if lim else "") + ".")
    if not wf and not C.get("summary7"):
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
        kind = ("لمحة يوم واحد" if x.get("glimpse") else f"إشارة أخدود {x['sign']}" if x.get("sign") else "موجة خصب") + (" (محور القسم)" if x is foc else "")
        regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:3]
        cv = x.get("cover") or 0
        pc = R2.cover_pct(cv).removeprefix("نحو ")
        why = ("فرصة يوم واحد لا ترقى إلى موجة" if x.get("glimpse") else "لا تغذية رطوبية كافية" if x.get("sign")
               else "رطوبة ورفع متزامنان") + f"؛ {pc}"
        rows.append([kind, per, R2.n1(x.get("top") or 0), jl(regs) or "—", why])
    last = C["days"][-1] if C.get("days") else C["day0"] + timedelta(days=15)
    last = last if isinstance(last, date) else date.fromisoformat(str(last))
    top = max(wa, key=lambda x: (x.get("top") or 0, x.get("cover") or 0))
    lead = {"p": f"حتى {ar_date(last)}، وأقواها على مقياس الصورة الكبرى {'موجة' if not top.get('sign') else 'إشارة'} "
                 f"{ar_date(top['peak'])} ({R2.n1(top.get('top') or 0)} من ٥)."}
    return [blk[0], lead, {"table": {"head": ["الموجة", "الفترة", "القوة (الصورة الكبرى، من ٥)", "المناطق",
                                                "سبب التصنيف والمساحة"], "rows": rows}}]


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


# ------------------------------------------------------------------ the four warning stages (Fahad 9 Dec 2026)
# «في دراسة اقرب موجة خصب قادمة.. ادرسها بهذه الطريقة العلمية»: (1) tropical signal 15-20 d, (2) circulation response
# 10-15 d, (3) fertile environment 5-10 d, (4) the case 1-5 d. The windows are analysis windows, not fixed timings
# (the response may come early, late or never): each stage reads its own lead window of tonight's data and answers
# its question in one line; the row of the stage where the section's wave sits is marked. Data not read are said so.
SECT = {"E1": "المحيط الهندي وأفريقيا", "E2": "القارة البحرية وغرب الهادئ", "W1": "وسط الهادئ وشرقه",
        "W2": "الأمريكتين والأطلسي"}
# the three-stage warning sequence (Fahad 9 Dec 2026 18:37 Makkah, replaces the four stages of 9 Dec 07:17): a tropical
# warning 7-10 days ahead (a supportive phase -> moisture), a dynamic watch ~5 days ahead (an upper trough in the
# models), then the confirmation (the trough meeting the moisture; lift, stability and where the rain falls).
# Tested 2019-2026 (Nov-Apr, CHIRPS Kingdom wet weeks, base 34 %): after a supportive phase the Kingdom's precipitable
# water is above normal 7 and 3 days before a trough (+1.3 / +1.5 mm vs -1.8 / -1.3) and moist forecast weeks follow it
# 67 % vs 42 %, but the phase alone does not raise the wet rate (35 %); CFS sees 75 % of trough onsets 5 days ahead
# (+-1 d), a trough alone does not raise it either (34 %); a forecast trough WITH forecast moisture gives 56 %, a dry
# one 13 % -> the third stage decides.
STAGES = (("الأولى: الإنذار المداري", 7, 10, "هل ظهر طور داعم يرجّح ارتفاع الرطوبة؟"),
          ("الثانية: الترقب الديناميكي", 4, 7, "هل تُظهر النماذج أخدودًا علويًا مناسبًا؟"),
          ("الثالثة: تأكيد موجة الخصب", 1, 4, "هل يلتقي الأخدود بالرطوبة، وأين يهطل المطر؟"))
CLS_AR = {"sup": "داعم", "p2": "الطور الثاني غير الداعم", "supr": "كابح", "weak": "ضعيف السعة"}


def _sn(x, k=1):
    x = round(float(x), k)
    return ("‎−" if x < 0 else "") + (R2.n1(abs(x)) if k else ar(int(round(abs(x)))))


def _ndays(n):
    return "يوم واحد" if n == 1 else "يومين" if n == 2 else f"{ar(n)} أيام" if n <= 10 else f"{ar(n)} يومًا"


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _troughs_in(C, a, b):
    """GFS 500 hPa trough tracks with days inside lead days a..b; the part over the eastern Mediterranean,
    North Africa and the Kingdom (20-50E)"""
    d0, out = C["day0"], []
    for t in C["st"].get("troughs") or []:
        ds = [x for x in t["days"] if a <= (_d(x["d"]) - d0).days <= b and 15 <= x["lon"] <= 60]
        if ds:
            out.append(ds)
    # the track whose axis reaches furthest south is the one that matters for the Kingdom
    return sorted(out, key=lambda ds: min(x["tip"][0] for x in ds))[:1]


def _background(st):
    """ENSO / IOD / QBO: the background that modulates, never triggers"""
    bg = []
    e = st.get("enso")
    if e:
        v = e["v"]
        bg.append(("نينيو " if v >= 0.5 else "نينيا " if v <= -0.5 else "تذبذب جنوبي محايد ")
                  + ("قوي " if abs(v) >= 1.5 else "معتدل " if abs(v) >= 1 else "" if abs(v) < 0.5 else "ضعيف ")
                  + f"({_sn(v)})")
    i = st.get("iod")
    if i:
        bg.append(f"ثنائي القطب الهندي {'موجب' if i['v'] >= 0.4 else 'سالب' if i['v'] <= -0.4 else 'محايد'} "
                  f"({_sn(i['v'])}، {AR_MONTHS[int(i['m'][5:7]) - 1]})")
    q = st.get("qbo")
    if q:
        bg.append(f"التذبذب شبه الثنائي {'غربي' if q['v'] > 0 else 'شرقي'} ({_sn(q['v'])} م/ث)")
    return ("الخلفية المعدِّلة لا المحفزة: " + "، ".join(bg)) if bg else None


def _warn1(C):
    """stage 1, the tropical warning, from the doctor's wheel (wheel.py; Fahad 11 Dec 2026: one tropical reference for
    the whole site) and its four-stage Hovmoller departure (the earlier 7-10 day warning). Falls back to the old index
    (_warn1_tv) on a night without the wheel"""
    import wheel as WH
    st, d0 = C["st"], C["day0"]
    wh = WH.of(st)
    v = WH.verdict(wh)
    if not v:
        return _warn1_tv(C)
    now = v["now"]
    AREA = WH.WHERE
    said = []
    if now == "weak":
        said.append(f"عجلة المراحل الثماني من مؤشر الدكتور: التذبذب ضعيف (السعة {_sn(v['amp'])})، فلا طور مؤثر")
    else:
        word = {"sup": "داعم", "supr": "كابح", "sup6": "تمهيد ودعم ضعيف", "mid": "طور انتقالي"}[now]
        said.append(f"عجلة المراحل الثماني من مؤشر الدكتور: الطور {ar(int(v['phase']))} فوق {AREA[v['phase']]} بسعة "
                    f"{_sn(v['amp'])}، {word}")
    sup_from = None
    if now == "sup":
        sup_from = d0
        said.append(f"ويستمر الدعم حتى نحو {ar_date(_d(v['until']), weekday=False)} (ثقة {v['until_conf']})" if v.get("until")
                    else "ويستمر الدعم إلى آخر مدى توقع العجلة (١٥ يومًا)")
    elif v.get("ret"):
        sup_from = _d(v["ret"])
        said.append(f"وتبلغ العجلة الطور الداعم {ar(int(v['ret_phase']))} نحو {ar_date(sup_from, weekday=False)} "
                    f"(ثقة {v['ret_conf']})")
    elif v.get("last"):
        L = v["last"]
        said.append(f"ولا تبلغ العجلة الأطوار الداعمة خلال مدى توقعها، وفي آخره ({ar_date(_d(L['d']), weekday=False)}) "
                    f"الطور {ar(int(L['phase']))} فوق {AREA[L['phase']]}")
    hv = (wh or {}).get("hov") or {}
    if hv.get("now") in ("warm", "cold"):     # short here: the full departure reading is in the section's verdict
        said.append("ومخطط التباين الرباعي: " + ("تباين الغرب دافئ، داعم بعد ٧ إلى ١٠ أيام" if hv["now"] == "warm"
                                                  else "تباين الشرق دافئ، كابح بعد ٧ إلى ١٠ أيام"))
    if sup_from is not None:
        said.append(f"فارتفاع الرطوبة فوق المملكة مرجح من نحو {ar_date(sup_from + timedelta(days=3), weekday=False)}، "
                    "ويبقى نحو عشرة أيام بعد آخر يوم داعم")
    said.append("في اختبار ٢٥ موسمًا كان الأسبوع الذي يبدأ بعد ٣ أيام ممطرًا في ٤٥٪ من المرات في الأطوار الداعمة "
                "مقابل ١٤٪ في الكابحة، والطور الداعم يجهّز الرطوبة ولا يرفع المطر وحده دون أخدود")
    bg = _background(st)
    if bg:
        said.append(bg)
    early = hv.get("now") == "warm"
    if now == "sup":
        return said, "نعم، إنذار مداري قائم: الرطوبة مرجحة الارتفاع، والمطر ينتظر الأخدود"
    if v.get("ret") and v["ret_conf"] == "عالية":
        return said, f"إنذار مداري مرتقب نحو {ar_date(_d(v['ret']), weekday=False)} بثقة عالية"
    if v.get("ret") and v["ret_conf"] == "متوسطة":
        return said, (f"إنذار مداري مبدئي نحو {ar_date(_d(v['ret']), weekday=False)} بثقة متوسطة"
                      + ("، ويؤيده تباين الغرب الدافئ" if early else "") + "، يُثبَّت حين يقترب إلى أسبوع")
    if early:
        return said, "إنذار مبكر من مخطط التباين: تباين الغرب دافئ، والعجلة لم تبلغ الأطوار الداعمة بعد"
    if v.get("ret"):
        return said, "إشارة بعيدة منخفضة الثقة، تُتابع ولا ترفع الإنذار"
    return said, "لا إنذار مداري: " + ("الطور الحالي كابح" if now == "supr" else "الحالة الحالية غير داعمة")


def _warn1_tv(C):
    """stage 1, the tropical warning: the tropical verdict of our MJO index (tropverdict.py) and the moisture it
    makes likely 7-10 days on"""
    st, d0 = C["st"], C["day0"]
    tv = st.get("tv") or {}
    v = tv.get("verdict") or {}
    said = []
    if not v.get("now"):
        return [], NO_DATA
    import tropverdict as TV
    ns = TV.now_state(st, d0, v) or {"src": "ours", "phase": v["phase"], "amp": v["amp"], "cls": v["now"]}
    now = ns["cls"]
    if ns["src"] == "jma":
        amp = "دون ٠٫١" if ns["amp"] < 0.1 else _sn(ns["amp"])
        st_ = (f"ضعيف بلا طور مؤثر (السعة {amp})" if now == "weak"
               else f"الطور {ar(int(ns['phase']))} بسعة {amp}، {CLS_AR.get(now, now)}")
        said.append(f"الحالة الآن من المؤشر الرسمي (الوكالة اليابانية، {ar_date(_d(ns['d']), weekday=False)}): "
                    f"{st_}؛ ومؤشرنا (سحب ورياح ٨٥٠ و٢٠٠) "
                    f"يقرؤها الطور {ar(int(v['phase']))} بسعة {_sn(v['amp'])}، ومنه التنبؤ")
    else:
        said.append(f"مؤشرنا المداري (سحب ورياح ٨٥٠ و٢٠٠): الطور {ar(int(v['phase']))} بسعة {_sn(v['amp'])}، "
                    f"الحالة الآن {CLS_AR.get(now, now)}")
    sup_from = None
    if now == "sup":
        sup_from = d0
        if v.get("until"):
            said.append(f"ويستمر الدعم حتى نحو {ar_date(_d(v['until']), weekday=False)} (ثقة {v.get('until_conf') or 'منخفضة'})")
        else:
            said.append("ويستمر الدعم حتى نهاية مدى التنبؤ المداري")
    elif v.get("ret"):
        sup_from = _d(v["ret"])
        conf = v.get("ret_conf") or "منخفضة"
        said.append(f"ويعود الطور الداعم نحو {ar_date(sup_from, weekday=False)} (ثقة {conf}"
                    + ("، ووافقه تشغيل الأمس" if v.get("ret_agree") else "، ولم يره تشغيل الأمس بعد") + ")")
    else:
        said.append("ولا يعود الطور الداعم خلال مدى التنبؤ المداري")
    if sup_from is not None:
        said.append(f"فارتفاع الرطوبة فوق المملكة مرجح من نحو {ar_date(sup_from + timedelta(days=3), weekday=False)}، "
                    "ويبقى نحو عشرة أيام بعد آخر يوم داعم")
    said.append("في اختبار ٢٠١٩–٢٠٢٦ سبق الطورُ الداعم ارتفاعَ الرطوبة بسبعة إلى عشرة أيام (أسابيع رطبة ٦٧٪ مقابل "
                "٤٢٪)، لكنه وحده لا يرفع نسبة المطر دون أخدود")
    bg = _background(st)
    if bg:
        said.append(bg)
    if now == "sup":
        return said, "نعم، إنذار مداري قائم: الرطوبة مرجحة الارتفاع، والمطر ينتظر الأخدود"
    if v.get("ret") and v.get("ret_conf") == "عالية":
        return said, (f"إنذار مداري مرتقب نحو {ar_date(_d(v['ret']), weekday=False)}"
                      + ("" if v.get("ret_agree") else "، يُثبَّت إذا أكده تشغيل الغد"))
    if v.get("ret") and (v.get("ret_lead") or 99) <= 14:
        return said, (f"إنذار مداري مبدئي نحو {ar_date(_d(v['ret']), weekday=False)} بثقة منخفضة، يُثبَّت حين يقترب "
                      "إلى أسبوع")
    if v.get("ret"):
        return said, "إشارة بعيدة منخفضة الثقة، تُتابع ولا ترفع الإنذار"
    return said, "لا إنذار مداري: " + ("الطور الثاني غير داعم" if now == "p2" else "الحالة الحالية غير داعمة")


def _warn2(C):
    """stage 2, the dynamic watch: an upper trough in the models about 5 days ahead (GFS 500 hPa tracks, 3-8 days)"""
    import troughs as TRG
    st = C["st"]
    said, best = [], None
    for ds in _troughs_in(C, 3, 8):
        k = min(ds, key=lambda x: x["depth"])
        tip = min(ds, key=lambda x: x["tip"][0])["tip"]
        lons = [x["lon"] for x in ds]
        t = (f"أخدود ٥٠٠ هكتوباسكال فوق {TRG.place(k['lat'], k['lon'])} {ar_date(_d(k['d']), weekday=False)} بعمق "
             f"{_sn(abs(k['depth']))} ديكامتر، وطرفه حتى {ar(int(tip[0]))}° شمالًا")
        if len(ds) > 1:
            sp = (lons[-1] - lons[0]) / (len(ds) - 1)
            t += f"، ومحوره {'بطيء شبه ثابت' if abs(sp) < 4 else 'يتقدم شرقًا' if sp > 0 else 'يتراجع غربًا'}"
        said.append(t)
        east = max(ds, key=lambda x: x["tip"][1])      # the furthest east the tip gets in the window
        cand = (tip[0], k["depth"], k["d"], east["tip"][1] >= 32)
        if best is None or (cand[3], -cand[0]) > (best[3], -best[0]):
            best = cand
    said.append("المصدر جي إف إس؛ وفي اختبار ٢٠١٩–٢٠٢٦ التقط النموذج ثلاثة أرباع الأخاديد قبل خمسة أيام، والأخدود "
                "وحده لا يرفع نسبة المطر")
    if best is None:
        return said, "لا، لا أخدود علوي فوق شرق المتوسط أو شمال أفريقيا خلال الأيام الثمانية القادمة"
    if best[0] <= 30 and not best[3]:
        return said, "جزئيًا، أخدود يمتد جنوبًا غرب البحر الأحمر ولا يبلغ طرفه أطوال المملكة بعد، ويُتابع تقدمه شرقًا"
    if best[0] <= 30 and best[1] <= -8:
        return said, f"نعم، أخدود مناسب يصل طرفه إلى عروض المملكة نحو {ar_date(_d(best[2]), weekday=False)}"
    if best[0] <= 30:
        return said, "جزئيًا، أخدود ضحل يصل طرفه إلى عروض المملكة ولم يتعمق بعد"
    return said, "جزئيًا، أخدود شمالي لم يمتد طرفه جنوبًا بعد"


def _warn3(C):
    """stage 3, the confirmation: does the trough meet the moisture over the Kingdom (0-5 days), then lift,
    stability and where the rain falls (the hourly engine of the nearest case)"""
    import engine as E
    st, d0 = C["st"], C["day0"]
    said = []
    tdays = {}                       # days (0-5) when a trough axis reaches the Kingdom's latitudes
    for t in st.get("troughs") or []:
        for x in t["days"]:
            if 0 <= (_d(x["d"]) - d0).days <= 5 and x["tip"][0] <= 30 and 32 <= x["tip"][1] <= 56:
                tdays[x["d"]] = min(tdays.get(x["d"], 99), x["tip"][0])
    reach = bool(tdays)
    reg = {"west": "الغرب", "southwest": "الجنوب الغربي", "central": "الوسط", "east": "الشرق", "north": "الشمال"}
    pw = {r["d"]: r for r in st.get("pw") or [] if 0 <= (_d(r["d"]) - d0).days <= 5}
    both = []                        # trough days with precipitable water >= 120 % of normal somewhere the same day
    for d in sorted(tdays):
        r = pw.get(d)
        if r:
            k = max((k for k in reg if isinstance(r.get(k), dict)), key=lambda k: r[k]["pct"], default=None)
            if k and r[k]["pct"] >= 120:
                both.append((d, k, r[k]["pct"]))
    meet = bool(both)
    if meet:
        d, k, p = max(both, key=lambda x: x[2])
        said.append(f"يلتقي الأخدود بالرطوبة {jl([ar_date(_d(x[0]), weekday=False) for x in both[:3]])}، "
                    f"وأعلاها الماء القابل للهطول {ar(p)}٪ من المعتاد على {reg[k]} {ar_date(_d(d), weekday=False)}")
    elif reach:
        said.append(f"يبلغ الأخدود عروض المملكة {jl([ar_date(_d(x), weekday=False) for x in sorted(tdays)[:3]])} "
                    "والرطوبة دون ١٢٠٪ من المعتاد في أيامه، فلا يلتقيان")
    else:
        said.append("لا يبلغ أخدودٌ عروض المملكة في الأيام الخمسة القادمة")
    said.append("في الاختبار: أخدود مع رطوبة ٥٦٪ أسابيع رطبة، وأخدود جاف ١٣٪")
    w = next((x for x in C.get("wall") or [] if 0 <= (_d(x["start"]) - d0).days <= 5), None)
    if w is not None:
        EW = C.get("ew") if w is C.get("nw") else E.wave(st, _d(w["start"]), _d(w["end"]), d0)
        per = ar_date(_d(w["start"]), weekday=False) + (" (لمحة يوم واحد)" if w.get("glimpse") else "")
        if EW:
            c = EW["comp"]
            said.append(f"حالة {per}: الصعود عند ٥٠٠ {E.comp_word(c['D'])}، ومكوّن الرطوبة {E.comp_word(c['M'])}، "
                        f"ومكوّن الطاقة مع الكبح {E.comp_word(c['I'])}، ومكوّن الرفع {E.comp_word(c['T'])}")
            fav = engine_fav(EW)[:3]
            calls = [z["call"] for _d_, zs in EW["days"] for z in zs if z["call"]]
            best = "متوقعة" if "متوقع" in calls else "مرجحة" if "مرجح" in calls else "محتملة" if calls else "ضعيفة"
            return said, (f"الحالة {best}، شدتها {EW['grade']}" + (f" ({R2.n1(EW['S'])} من ٥)" if w is C.get("nw") else "")
                          + (f"، ومواقعها {jl(fav)}" if fav else "")
                          + ("" if meet else "؛ دون التقاء أخدود ورطوبة على مستوى المملكة"))
        said.append(f"حالة {per} خارج القراءة الساعية")
    if reach and not meet:
        return said, "لا، أخدود جاف: اندفاع بارد محتمل لا موجة خصب"
    if meet:
        return said, "التقاء الأخدود بالرطوبة قائم، والمكونات لا تتزامن بعد في حالة محددة"
    return said, "لا تأكيد: لا يلتقي أخدود بالرطوبة فوق المملكة في الأيام الخمسة القادمة"


def stages(C):
    """the three warning stages inside section 2: one row each (what tonight's data show | the stage's answer)"""
    rows, lead = [], None
    w = C.get("nw")
    if w is not None:
        lead = (_d(w["start"]) - C["day0"]).days
    for k, (name, a, b, q) in enumerate(STAGES):
        try:
            said, v = (_warn1, _warn2, _warn3)[k](C)
        except Exception as e:  # noqa: BLE001
            print("report7: stage", k + 1, "failed:", repr(e), flush=True)
            said, v = [], "تعذرت القراءة الليلة"
        here = lead is not None and (a <= lead <= b or (k == 2 and lead < 1) or (k == 0 and lead > 10))
        rows.append([f"{name} (قبل الحالة {ar(a)}–{ar(b)} {'أيام' if b <= 10 else 'يومًا'})" + (" ◀ الموجة هنا" if here else ""),
                     "؛ ".join(said) or "—", v])
    return [{"h": "تسلسل الإنذار الثلاثي"},
            {"table": {"head": ["المرحلة ونافذتها", "ما تقوله بيانات الليلة", "الحكم"], "rows": rows}}]


def s_wave(C, full, base):
    import engine as E
    C["fav_e"] = engine_fav(C.get("ew")) if C.get("nw") is not None else []
    w = C.get("nw")
    EW = C.get("ew")
    B = []
    skip = False
    st4 = []
    try:
        st4 = stages(C)
    except Exception as e:  # noqa: BLE001
        print("report7: stages failed:", repr(e), flush=True)
    for b in base["blocks"]:
        if st4 and (b.get("h") == "تطور الموجة يومًا بيوم" or b.get("h") == "موجات الخصب وإشاراتها حتى نهاية مدى التوقع"):
            B += st4            # the three warning stages lead the study, before the day-by-day table
            st4 = []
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
            keys = {z["zone"] for _d, zs in EW["days"] for z in zs if z["call"] in ("مرجح", "متوقع")}
            wd = [w["start"] + timedelta(days=k) for k in range((w["end"] - w["start"]).days + 1)] if w else []
            B.append({"p": "مصدر الرطوبة وآلية وصولها: " + moisture_src(C, keys, wd) + "."})
            B.append({"p": "اتجاهها: " + trend(C) + "."})
        elif b.get("h") == "تقييم الموجة":   # the wave is beyond the 3-hourly reading (9 Dec 2026: a 17 Dec wave left
            # both lines out and the self-check blocked the report)
            B.append({"p": "مصدر الرطوبة وآلية وصولها: يُقرأ حين تدخل الموجة مدى القراءة الساعية."})
            B.append({"p": "اتجاهها: " + trend(C) + "."})
        B.append(b)
    if w:
        near = C.get("nw_near")
        ref = near if near is not None else w
        sc = _scenarios(C, full, C["fav_e"] if ref is w and C.get("fav_e") else [x for x in ref.get("regions") or []])
        if sc and ref is not w:      # report4's scenarios are those of the nearest wave: said so
            sc[0] = {"h": f"السيناريوهات (أقرب موجة، {ar_date(ref['start'])})"}
        B += sc
    B = (st4 + B) if st4 else B
    B += _waves_table(C)
    for b in B:
        if b.get("h") == "مصادر قوتها":
            b["h"] = "مصادر قوتها وضعفها"
    return sec(HEAD[1], "wave", B)


# moisture gates of the stored ECMWF transport (river.py): which zones each gate feeds
WEST = {"jeddah_makkah", "taif", "sea_s", "sea_m", "sea_n", "c_madinah", "c_tabuk", "qunf", "madinah", "khaybar",
        "duba", "tabuk"}
SW = {"asir", "jazan", "najran", "bisha", "sharurah"}
GATE = {"rs": "جنوب البحر الأحمر", "sw": "جنوب غرب المملكة", "hj": "ساحل جدة ومكة"}


def moisture_src(C, keys, days, why=True):
    """where the moisture comes from and how it arrives, from the stored transport gates and the Red Sea flow; the
    zones no stored gate covers are said plainly (charter 09:05, part 6: «لا تتوفر بيانات كافية للحسم»)"""
    import troughreach as TR
    st = C["st"]
    riv = {r["d"]: r for r in (st.get("river") or {}).get("rows") or []}
    rsf = {r["d"]: r for r in (st.get("rsflow") or {}).get("rows") or []}
    gates = (["hj", "rs"] if keys & WEST else []) + (["sw", "rs"] if keys & SW else [])
    gates = list(dict.fromkeys(gates))
    parts = []
    if gates and riv:
        best = []
        for g in gates:
            v = max(((riv[d.isoformat()]["g"].get(g) or 0, d) for d in days if d.isoformat() in riv), default=None)
            if v and v[0]:
                best.append(f"{GATE[g]} {ar(int(v[0]))} ({ar_date(v[1], False)})")
        if best:
            parts.append("نقل بخار الماء المتكامل (IVT، الأوروبي) يبلغ أقصاه على بوابة " + jl(best) + " كجم/م/ث")
        fl = next((rsf[d.isoformat()]["text"] for d in days if d.isoformat() in rsf), None)
        if fl and keys & (WEST | SW):
            said = C.setdefault("_rs_said", set())   # the same flow line in sections 2 and 3 blocks the report
            # each sentence is said once (9 Dec 2026: two days shared their first sentences and blocked the report)
            new = [x for x in fl[:3] if x not in said]
            parts.append("وفوق البحر الأحمر: " + jl(new) if new
                         else "وحال التدفق فوق البحر الأحمر كما وُصف في أقرب موجة")
            said.update(fl[:3])
    rest = [TR.NAME.get(k, k) for k in keys if k not in WEST | SW]
    if rest:
        parts.append(f"أما مسار وصول الرطوبة إلى {jl(rest[:3])} ف{NO_DATA}، إذ لا تُقرأ الليلة بوابات الخليج والربع "
                     "الخالي والشمال" if why else f"أما مسار وصول الرطوبة إلى {jl(rest[:3])} ف{NO_DATA}")
    if not parts:
        return NO_DATA + ": لا تُحفظ بوابات النقل الرطوبي لهذه الأيام"
    return "؛ ".join(parts)


def trend(C):
    """is the wave set to develop or to weaken: the substantive changes since the last run, never a guess"""
    up, dn = [], []
    for c in C.get("changes") or []:
        t = c.get("text") or ""
        if re.search(r"تعمق|ارتفعت|اتسع|ازداد|تقوى", t):
            up.append(t)
        elif re.search(r"تراجعت|ضعف|ضاق|انحسر|تقلص", t):
            dn.append(t)
    if up and dn:
        return f"إشارات متعارضة منذ التشغيل السابق: {up[0]}، بينما {dn[0]}؛ فلا يُحسم تطورها أو تراجعها بعد"
    if up:
        return f"مرشحة للتطور، إذ {up[0]} منذ التشغيل السابق"
    if dn:
        return f"مرشحة للتراجع، إذ {dn[0]} منذ التشغيل السابق"
    return "لا تغير جوهري منذ التشغيل السابق، فلا يُحسم تطورها أو تراجعها بعد"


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
        if b.get("h", "").startswith("التطور خلال ٢٤ و٤٨ و٧٢ ساعة"):
            b = {"h": f"التطور خلال ٢٤ و٤٨ و٧٢ ساعة (جي إف إس، {cyc(C['st'])})"}
        if "table" in b and b["table"]["head"][0] == "الوقت":
            hd = list(b["table"]["head"])
            iw = next((k for k, h in enumerate(hd) if h.startswith("أقوى صعود")), None)
            rows = [[re.sub(r"، [^،]*…$", "…", x) if k == len(hd) - 1 else x for k, x in enumerate(r)]
                    for r in b["table"]["rows"]]
            if iw is not None:
                # omega in Pa/s, negative = ascent (charter 09:05, part 3.2): the stored value is the strongest local
                # ascent over the zone's points and the day's frames, so it keeps its sign
                hd[iw] = "أقوى صعود محلي عند ٥٠٠ (أوميغا)"
                for r in rows:
                    v = r[iw]
                    if v and not v.startswith(("‎−", "−", "٠ ")):
                        r[iw] = "‎−" + v
            b = {"table": {"head": hd, "rows": rows}}
            B.append(b)
            if iw is not None:
                B.append({"note": "أوميغا بالباسكال/ث عند ٥٠٠ هكتوباسكال، والسالب صعود؛ وهي أقصى قيمة محلية في "
                                  "قراءات اليوم لا متوسط الرفع، وامتداده في العمود الأخير."})
            continue
        if "table" in b and b["table"]["head"] == ["التغير", "تصنيفه"]:
            rows = [r for r in b["table"]["rows"] if r[1] in ("جوهري", "محدود")]
            if not rows:
                continue
            B.append({"table": {"head": ["التغير", "أثره في التوقع", "تصنيفه"],
                                "rows": [[r[0], next((e for k, e in EFFECT if k in r[0]), "يغير الثقة دون الحكم"), r[1]]
                                         for r in rows]}})
            continue
        if (b.get("p") or "").startswith("التفسير: "):
            continue               # the physical verdict below answers it (charter 09:05: no rewording)
        if b.get("h") == "أهم التغيرات عن التشغيل السابق":
            b = {"h": "التغيرات عن التشغيل السابق"}
        B.append(b)
    if B and B[-1].get("h") == "التغيرات عن التشغيل السابق":
        B.pop()
    B += verdict(C)
    return sec(HEAD[2], "syn", B)


MECH_KIND = (("رفع أخدودي", "ديناميكي"), ("تقارب", "تقارب سطحي"), ("تضاريسي", "تضاريسي حراري"),
             ("طبقي", "صعود واسع فوق طبقة رطبة"), ("خلايا بحرية", "حراري فوق البحر"), ("تفاعل عدة", "مزيج"))


def verdict(C):
    """«الحكم الفيزيائي النهائي للحالة» (charter 09:05, part 3): five answers built from the engine's reading of
    today's zones, the moisture gates and the decisive limits; never a rewording of section 1"""
    import engine as E
    import troughreach as TR
    import report5 as R5
    e0 = C.get("e0") or []
    t6 = C.get("t6") or []
    rk = lambda r: next((v for k, v in (("متوقعة", 3), ("مرجحة", 2), ("محتملة", 1)) if k in r[3]), 0)
    top_regs = {r[0] for r in t6 if rk(r) == max(map(rk, t6))} if t6 else set()
    called = [z for z in e0 if z["call"]]
    # the components are read on the zones of section 1's leading regions, so the verdict and the summary tell
    # one story (3 Dec 2026: the Eastern Province's zero energy set «غائب» beside Asir's thunderstorms)
    called = [z for z in called if R5.ZONE_REG.get(z["zone"]) in top_regs] or called
    nm = lambda z: TR.NAME.get(z["zone"], z["name"]).split(" (")[0]
    out = []
    w, EW = C.get("nw"), C.get("ew")
    if called:
        avg = {k: sum(z["comp"][k] for z in called) / len(called) for k in ("D", "M", "I", "T")}
        top = max(avg, key=avg.get)
        low = min(("D", "M", "I", "T"), key=avg.get)
        q1 = (f"{E.CNAME[top]} ({E.comp_word(avg[top])}) على {jl(sorted(top_regs)) or 'المناطق المرشحة'}"
              + (f"، والدعم الديناميكي {E.comp_word(avg['D'])}، فلا يقود الحالة أخدود" if avg["D"] < 0.35 and top != "D"
                 else ""))
    else:
        q1, avg, low = "لا تجتمع مكونات المطر اليوم على أي منطقة، فلا محرك فعّال", None, None
    if w and EW and EW.get("main") in E.CNAME and (not called or EW["main"] != top):
        q1 += f"؛ وفي موجة {ar_date(w['start'], False)} {E.CNAME[EW['main']]}"
    out.append(f"١. المحرك الأساسي: {q1}.")
    keys = {z["zone"] for z in called}
    out.append("٢. مصدر الرطوبة وطريقها: " + (moisture_src(C, keys, [C["day0"]], why=False) if keys else
                                              "لا حاجة لتتبعها اليوم، إذ لا منطقة تجتمع فيها المكونات") + ".")
    if t6:
        by, seen = {}, set()
        for r in sorted(t6, key=lambda r: -rk(r)):
            if r[0] in seen:
                continue           # a region under its strongest row's mechanism only
            seen.add(r[0])
            k = next((v for key, v in MECH_KIND if key in r[4]), "مزيج")
            by.setdefault(k, []).append(r[0])
        q3 = "؛ ".join(f"{k} على {jl(v[:3])}" for k, v in sorted(by.items(), key=lambda kv: -len(kv[1])))
        q3 = ("تتوزع الآليات: " if len(by) > 1 else "") + q3   # never «مزيج: مزيج على» (8 Dec 2026 block)
    else:
        q3 = "لا آلية رفع تعمل مع رطوبة كافية اليوم"
    called = called if t6 else []
    out.append(f"٣. آلية الرفع الرئيسية: {q3}.")
    lim = _limits(C)
    q4 = (f"{E.CNAME[low]} ({E.comp_word(avg[low])}) على {jl(sorted(top_regs)) or 'المناطق المرشحة'}" if called
          else "غياب اجتماع الرطوبة والرفع")
    if lim:
        q4 += f"، و{lim[0]}"
    out.append(f"٤. العامل المحدد للشدة والانتشار: {q4}.")
    have = " ".join(r[0] + " " + r[1] for r in t6)
    free = lambda z: not z["call"] and nm(z).split(" ")[0] not in have
    noL = [nm(z) for z in e0 if free(z) and z["best"]["M"] >= 0.6 and max(z["best"]["T"], z["best"]["D"]) < 0.35]
    noM = [nm(z) for z in e0 if free(z) and max(z["best"]["T"], z["best"]["D"]) >= 0.5 and z["best"]["M"] < 0.3]
    top = [r for r in t6 if rk(r) == max(map(rk, t6))] if t6 else []
    q5 = (f"ترتفع على {jl(list(dict.fromkeys(r[0] for r in top))[:3])} لأن الرطوبة وآلية الرفع "
          "تجتمعان فيها أطول الساعات" if top else "لا منطقة ترتفع فيها الفرص اليوم")
    if noL:
        q5 += f"؛ وتنخفض على {jl(noL[:3])} لأن الرطوبة فيها بلا رفع"
    if noM:
        q5 += (f"، وعلى {jl(noM[:3])}" if noL else f"؛ وتنخفض على {jl(noM[:3])}") + " لأن الرفع يبلغها بلا رطوبة كافية"
    out.append(f"٥. لماذا هنا لا هناك: {q5}.")
    return [{"h": "الحكم الفيزيائي النهائي للحالة"}, {"ul": out}]


# ------------------------------------------------------------------ 4. factors
LETTER = {"طور التذبذب": "أ. التذبذب المداري", "الرياح": "ب. الرياح والتقارب", "الرطوبة": "ج. الرطوبة",
          "النهر الجوي": "د. نقل بخار الماء", "الحالات المدارية": "د. الحالات المدارية", "الحمل الحراري": "هـ. الحمل الحراري",
"موجات كلفن": "و. موجات كلفن وروسبي", "الحدث الدافئ": "ز. الحدث الدافئ السطحي"}
ORDER = ("أ.", "ب.", "ج.", "د. نقل", "د. الحالات", "هـ. الحمل", "هـ. طاقة", "و.", "ز.")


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


def ivt_text(C):
    """the vertically integrated vapour transport at the stored gates (ECMWF, river.py) with its unit and model; the
    words «نهر جوي» only when the classification criteria are met, which the stored gates cannot show (charter 09:05,
    part 3.4): then «تدفق رطوبي»"""
    st = C["st"]
    riv = st.get("river") or {}
    rows = {r["d"]: r for r in riv.get("rows") or []}
    r0 = rows.get(C["day0"].isoformat())
    if not r0:
        return f"{NO_DATA}: لم يُحفظ نقل بخار الماء الليلة."
    g = r0["g"]
    t = (f"IVT اليوم (الأوروبي، {cyc(st, 'ec_cycle')}) على جنوب البحر الأحمر {ar(int(g.get('rs') or 0))}، "
         f"وجنوب غرب المملكة {ar(int(g.get('sw') or 0))}، وساحل جدة ومكة {ar(int(g.get('hj') or 0))} كجم/م/ث")
    peak = max(((max(x["g"].values()), x["d"]) for x in rows.values() if x.get("g")), default=None)
    if peak and peak[1] != C["day0"].isoformat():
        t += f"، وأقواه {ar(int(peak[0]))} يوم {ar_date(date.fromisoformat(peak[1]), False)}"
    t += (". فهو تدفق رطوبي، ولا يُصنف نهرًا جويًا" + ("؛ تبلغ البوابات عتبته في المدى، أما طول المسار واتجاهه ف"
                                                      + NO_DATA if peak and peak[0] >= 250 else
                                                      "، إذ لا تبلغ البوابات عتبته") + " (المعيار في الملحق).")
    return t


def sounding_rows(C):
    """the convective profile of today's called zones and the strongest-energy zones (GFS, the 12 UTC frame)"""
    import troughreach as TR
    st, d0 = C["st"], C["day0"].isoformat()
    vs = [v for v in st.get("vertical") or [] if v.get("d") == d0]
    if not vs:
        return [], 12
    v = min(vs, key=lambda v: abs((v.get("h") or 12) - 12))
    e0 = C.get("e0") or []
    pick = [z["zone"] for z in e0 if z["call"]][:4]
    cap = sorted(((x.get("mucape") or 0, k) for k, x in v["z"].items()), reverse=True)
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
        sb = int(round(x.get("sbcape") or 0, -1))
        c = int(round(x.get("mucape") or 0, -1))
        cin = int(round(x.get("cin") or 0))
        called = any(z["zone"] == k and z["call"] for z in e0)
        rd = ("تنطلق مع رفع" if called and max(c, sb) >= 150 else "مطر بلا طاقة: رفع فوق طبقة رطبة" if called else
              "كبح قوي" if cin <= -100 else "طاقة بلا رفع" if max(c, sb) >= 150 else "لا طاقة ولا رفع")
        rows.append([TR.NAME.get(k, k), ar(sb), ar(c), ("‎−" + ar(-cin)) if cin < 0 else ar(cin),
                     f"{ar(int(round(x.get('lcl') or 0, -1)))} م" if x.get("lcl") else "—",
                     f"{ar(int(round(x.get('shear') or 0)))} م/ث" if x.get("shear") is not None else "—", rd])
    return rows, v.get("h") if v.get("h") is not None else 12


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
    # the alert itself leads section 1; here only its per-model detail (3 Dec 2026: the same sentence twice blocked
    # the publish)
    out = [{"p": "د. الحالات المدارية: " + ("تنبيهها في القسم الأول، وتفصيلها لكل نموذج:" if tc.get("alert")
                                           else "لا حالة تقترب من المملكة في هذه الدورة.")},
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
        if lab.startswith("د. نقل"):
            B.append({"p": f"{lab}: {ivt_text(C)}"})
            continue
        B.append({"p": f"{lab}: {_row_text(r)}"})
        if lab.startswith("هـ. الحمل"):
            sr, hh = sounding_rows(C)
            if sr:
                B.append({"table": {"head": ["المنطقة", "SBCAPE", "MUCAPE", "CIN", "قاعدة السحاب LCL", "القص الرأسي",
                                             "القراءة"], "rows": sr}})
                B.append({"note": f"جي إف إس، {cyc(C['st'])}، وقت التنبؤ {ar(hh)} غرينتش ({ar((hh + 3) % 24)} بتوقيت "
                                  f"مكة) {ar_date(C['day0'], False)}؛ الطاقة والكبح بالجول/كجم والسالب كبح، والقص بين ١٠ "
                                  f"أمتار و٥٠٠ هكتوباسكال، والاصطلاحات في الملحق. مستوى الحمل الحر LFC ومعدل التناقص: "
                                  f"{NO_DATA}، إذ لا يُحفظان في بيانات الليلة."})
    if not B:
        B.append({"p": "تعذّرت قراءة العوامل الليلة."})
    k = 0   # letters in the order they appear: two «د.» items stood side by side (4 Dec 2026 language review)
    for b in B:
        m = re.match(r"^(أ|ب|ج|د|هـ|و|ز|ح|ط)\. ", b.get("p") or "")
        if m:
            b["p"] = "أبجد"[k] + b["p"][len(m.group(1)):] if k < 4 else ("هـ", "و", "ز", "ح", "ط")[k - 4] + b["p"][len(m.group(1)):]
            k += 1
    return sec(HEAD[3], "factors", B)


# ------------------------------------------------------------------ 5. spatial distribution
# the region groups of the charter (09:05, part 5) on the 30 analysis zones; Makkah and Jeddah share one analysis
# box, so «جدة والسواحل» reads the sea off Jeddah and the Rabigh / Yanbu and Al-Qunfudhah coasts
GROUPS = (("مكة المكرمة والجموم", ("jeddah_makkah",), True),
          ("جدة والسواحل", ("sea_s", "c_madinah", "qunf", "sea_m"), True),
          ("الطائف والمرتفعات", ("taif",), True),
          ("الباحة وعسير", ("asir",), True),
          ("المناطق الشرقية والوسطى", ("eastern", "ahsa", "gulf", "riyadh", "kharj", "majmaah", "qassim", "dawasir",
                                       "hafr"), True),
          ("جازان ونجران وبيشة", ("jazan", "najran", "bisha", "sharurah"), False),
          ("الشمال والشمال الغربي", ("tabuk", "c_tabuk", "duba", "tayma", "jouf", "nb", "hail", "khaybar", "madinah",
                                    "sea_n"), False))
FEM = {"متوقع": "متوقعة", "مرجح": "مرجحة", "محتمل": "محتملة"}
RANK = {"متوقع": 3, "مرجح": 2, "محتمل": 1}


def window(C):
    """the days section 5 reads: tomorrow to 72 h, stretched to the end of the nearest wave when it starts within a
    week (today is section 1's)"""
    d0 = C["day0"]
    end = d0 + timedelta(days=3)
    w = C.get("nw")
    if w and w["start"] <= d0 + timedelta(days=R6.FOCUS_DAYS):
        end = max(end, min(w["end"], d0 + timedelta(days=R6.FOCUS_DAYS)))
    return [d0 + timedelta(days=k) for k in range(1, (end - d0).days + 1)]


def _rtype(z):
    if "طبقي" in (z.get("mech") or ""):
        return "مطر طبقي"
    base = "زخات رعدية" if z["comp"]["I"] >= 0.35 else "زخات"
    return f"{base} {'غزيرة' if z['inten'] == 'غزير' else 'متوسطة' if z['inten'] == 'متوسط' else 'خفيفة'}"


def region_rows(C, reads):
    """one row per region group: chance, type, timing, driver, what enhances or limits it"""
    import engine as E
    import timing
    rows = []
    for name, keys, always in GROUPS:
        cand = [(d, z) for d, zs in reads for z in zs if z["zone"] in keys]
        if not cand:
            continue
        hit = [(d, z) for d, z in cand if z["call"]]
        if not hit and not always:
            continue
        d, z = max(hit or cand, key=lambda dz: (RANK.get(dz[1]["call"], 0), dz[1]["S"]))
        comp = {k: z["comp"][k] for k in ("D", "M", "I", "T")}
        hi, lo = max(comp, key=comp.get), min(comp, key=comp.get)
        lim = f"يحدها {E.CNAME[lo]}"
        if not z["call"]:
            rows.append([name, "ضعيفة", "—", "—", "—", lim])
            continue
        hs = z.get("hours") or [z.get("peak", 12)]
        n = len({dd for dd, zz in hit})
        tm = (f"أقواها {ar_date(d, False)}، " + "، ثم ".join(timing.ep_word(e) for e in timing.episodes(sorted(set(hs))))
              + (f"؛ ونشطة {ar(n)} أيام" if n >= 3 else "؛ ونشطة يومين" if n == 2 else ""))
        rows.append([name, FEM[z["call"]], _rtype(z), tm, z.get("mech") or "—", f"تدعمها {E.CNAME[hi]}، و{lim}"])
    return rows


def measures(C, reads):
    """count, computed area and intensity of each day, kept apart (charter 09:05, part 5)"""
    out = []
    for d, zs in reads:
        called = [z for z in zs if z["call"] in ("مرجح", "متوقع")]
        r = ingr_day(C["st"], d)
        area = (R2.cover_pct(r.get("cover") or 0) + " من المملكة") if r else NO_DATA
        if called:
            inten = max(called, key=lambda z: ("خفيف", "متوسط", "غزير").index(z["inten"]) if z["inten"] in
                        ("خفيف", "متوسط", "غزير") else 0)["inten"]
            it = f"أقصاها {inten}" + (f"، والقلب {ar(int(round(r['core'])))} من ١٠٠" if r and (r.get("core") or 0) >= 1 else "")
        else:
            it = "—"
        out.append([ar_date(d, False), f"{ar(len(called))} من ٣٠", area, it])
    return out


def s_maps(C, s):
    import engine as E
    B = []
    try:
        days = window(C)
        reads = [(d, E.day_read(C["st"], d, C["day0"])) for d in days]
        rr = region_rows(C, reads)
        if rr:
            B.append({"p": f"الفترة من {ar_date(days[0])} إلى {ar_date(days[-1])}، واليوم في القسم الأول. والفرص من "
                           "تزامن المكونات في كل منطقة، لا من مطر النماذج."})
            B.append({"table": {"head": ["المنطقة", "فرصة الهطول", "النوع", "التوقيت المرجح", "المحرك",
                                         "ما يعززها أو يحدها"], "rows": rr}})
            B.append({"note": "مكة وجدة في مربع تحليل واحد، فصف «جدة والسواحل» للبحر المقابل وسواحل رابغ والقنفذة."})
        B.append({"h": "العدد والمساحة والشدة"})
        B.append({"table": {"head": ["اليوم", "مناطق التحليل المرشحة", "المساحة المحسوبة", "الشدة"],
                            "rows": measures(C, reads)}})
        B.append({"note": "العدد مناطق التحليل بحكم «مرجح» فأكثر؛ والمساحة حيث يبلغ مؤشر قابلية الهطول ٤٠ من ١٠٠ على "
                          "شبكة جي إف إس، " + cyc(C["st"]) + "، لا من عدد المناطق."})
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("report7: region distribution failed:", repr(e), flush=True)
    m = [b for b in s["blocks"] if b.get("note") != R6.METHOD]
    if any(b.get("img") for b in m):
        B.append({"h": "خرائط قابلية الهطول"})
    B += m
    if C.get("wmaps") or any(b.get("img") for b in m):
        B.append({"note": "الخرائط والمؤشر أدوات مساعدة لا إثبات لوقوع المطر؛ وطريقة الحساب وأوزانه وعتباته في الملحق "
                          "المنهجي الثابت أسفل التقرير."})
    return sec(HEAD[4], "maps", B)


METHOD_LINES = None


def method():
    """the fixed methodology appendix (charter part 5): published once with the report, never inside a section"""
    import engine as E
    import thermalreport as TR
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
        "تسلسل الإنذار الثلاثي في أقرب موجة: الإنذار المداري (قبل الحالة ٧–١٠ أيام: طور داعم من مؤشرنا المداري يرجّح "
        "ارتفاع الرطوبة)، ثم الترقب الديناميكي (٤–٧ أيام: أخدود ٥٠٠ هكتوباسكال مناسب في جي إف إس)، ثم تأكيد موجة الخصب "
        "(١–٤ أيام: التقاء الأخدود بالرطوبة، ثم الرفع والاستقرار والتوزيع من المحرك الساعي). واختبار ٢٠١٩–٢٠٢٦: الطور "
        "الداعم يسبق الرطوبة بسبعة إلى عشرة أيام ولا يرفع المطر وحده، والأخدود يُلتقط قبل خمسة أيام في ثلاثة أرباع الحالات "
        "ولا يرفع المطر وحده، والتقاؤهما ٥٦٪ أسابيع رطبة مقابل ١٣٪ للأخدود الجاف. والنوافذ نوافذ تحليل لا مواعيد ثابتة.",
        "مطر النماذج يُقرأ بعد تثبيت التوقع فقط، ويُسجل الفرق في سجل الاستقلالية، ولا يغيّر الحكم.",
        "التحقق: يُحفظ حكم كل ليلة على المناطق الثلاث عشرة ويُقارن بأمطار الأقمار الصناعية (بيرسيان الآني، بالأشعة "
        "تحت الحمراء، وهي تقلل من عواصف الجبال الصغيرة) بعد يومين؛ والحدث حكم «متوسطة» فأكثر ورصد ملم فأكثر على ٢٪ من "
        "مساحة المنطقة. وسجل مناطق التحليل الثلاثين يحفظ حكم المحرك لليوم وما بعده بيوم ويومين بقراءاته الثماني، "
        "ويقابله مطر الأقمار في الساعات الثلاث نفسها؛ والحدث حكم «مرجح» أو «متوقع». ولا تُعرض المقاييس قبل ٣٠ حالة، "
        "ومقياس المهارة الجزئية ينتظر حفظ حقل رصد شبكي.",
        "توقع الأمس يُحكم على المنطقة كلها: نسبة مساحتها التي نالت ملمًا فأكثر من مطر الأقمار، والإصابة ٢٪ فأكثر؛ "
        "ولا تُعد المنطقة مصابة بأغزر نقطة فيها. ويُفصل خطأ الموقع والانتشار والشدة، والتوقيت حين يُحفظ بالساعة.",
        "المساحة المحسوبة نسبة مساحة المملكة على شبكة جي إف إس (ربع درجة) التي يبلغ فيها مؤشر قابلية الهطول عتبته، "
        "ولا تُستنتج من عدد المناطق أو المدن؛ وعدد المناطق والشدة يُذكران منفصلين عنها.",
        "الاصطلاحات: أوميغا بالباسكال/ث والسالب صعود؛ SBCAPE لجسيم السطح وMUCAPE لأكثر الجسيمات قابلية بالجول/كجم ولا "
        "يُقارن أحدهما بالآخر؛ CIN بالجول/كجم والسالب كبح؛ نقل بخار الماء المتكامل (IVT) بالكيلوجرام/م/ث، ولا يُسمى "
        "نهرًا جويًا إلا ببلوغه ٢٥٠ فأكثر على مسار متصل نحو ٢٠٠٠ كم فأكثر، وإلا فهو تدفق رطوبي.",
        TR.METHOD,
    ]


# ------------------------------------------------------------------ 6. verification
YHEAD = ["المنطقة", "توقعنا", "الرصد (من مساحتها)", "التطابق", "نوع الخطأ", "الدرس"]
WET = 0.02          # verif.py: an event = 1 mm or more on 2 % of the region


def yesterday_rows(st, day0):
    """our call by region for yesterday against the observed satellite rain on the WHOLE region (the share of its
    area with 1 mm or more, verif.py's 2 % event), never its wettest point (charter 09:05, part 6); returns
    (rows, observed day, (verified, not verifiable))"""
    import verif as V
    d = (day0 - timedelta(days=1)).isoformat()
    fc = ((st.get("verif") or {}).get("fc") or {}).get(d) or {}
    ob = st.get("obsday") or {}
    if not fc.get("regions") or not ob:
        return None, ob, (0, len(fc.get("regions") or {}))
    regs = ob.get("regions")
    if not regs:
        return None, ob, (0, len(fc["regions"]))
    # one decimal under 10 %: 1.95 % must not read «٢٪» beside a 2 % criterion it missed
    pc = lambda x: "أقل من ١٪" if x < 0.01 else f"{R2.n1(100 * x)}٪" if x < 0.1 else f"{ar(int(round(100 * x)))}٪"
    rows, nv = [], 0
    calls = dict(fc["regions"])
    for reg in regs:
        if reg not in calls and regs[reg]["wet1"] >= WET:
            calls[reg] = "بلا حكم"
    for reg, call in calls.items():
        o = regs.get(reg)
        if o is None:
            nv += 1
            rows.append([reg, call, "—", "تعذر التحقق", "—", "—"])
            continue
        w1, w5 = o["wet1"], o.get("wet5") or 0
        obs = f"{pc(w1)} بملم فأكثر" + (f"، و{pc(w5)} بخمسة" if w5 >= 0.01 else "")
        yes, wet = call in V.YES, w1 >= WET
        if yes and wet:
            if w5 >= 0.05 and call != "قوية":
                rows.append([reg, call, obs, "إصابة في المكان", "الشدة: أعلى من التوقع",
                             "تُراجع بيئة الغزارة"])
            else:
                rows.append([reg, call, obs, "إصابة", "—", "—"])
        elif yes:
            if w1 >= 0.005:
                rows.append([reg, call, obs, "جزئي: محلي دون معيار المنطقة", "الانتشار: أضيق من التوقع",
                             "يُراجع وزن الانتشار إن تكرر"])
            else:
                rows.append([reg, call, obs, "لم يتحقق", "إنذار كاذب",
                             "يُراجع الرفع والرطوبة في التحليل"])
        elif wet:
            rows.append([reg, call, obs, "مطر فات التوقع",
                         "الانتشار: أوسع من التوقع" if call == "ضعيفة" else "الموقع: منطقة خارج التوقع",
                         "يُراجع ما فات التحليل"])
        else:
            rows.append([reg, call, obs, "إصابة (لا مطر)", "—", "—"])
    order = {"مطر فات التوقع": 0, "لم يتحقق": 1, "جزئي: محلي دون معيار المنطقة": 2, "إصابة في المكان": 3}
    rows.sort(key=lambda r: order.get(r[3], 5))
    return rows, ob, (len(rows) - nv, nv)


def yesterday_note(fc, ob, nv_ok, nv_no):
    part = (ob.get("frames") or 8) < 8
    return (f"توقعنا من {cyc({'cycle': fc.get('cycle')})}. الإصابة ملم فأكثر على ٢٪ من مساحة المنطقة، لا أغزر نقطة "
            f"فيها. جرى التحقق في {ar(nv_ok)} {'مناطق' if 3 <= nv_ok <= 10 else 'منطقة'}"
            + (f"، وتعذر {ar(nv_no)}" if nv_no else "")
            + "؛ وتعذر التحقق من التوقيت، إذ لا يُحفظ بالساعة لكل منطقة."
            + (f" والرصد جزئي ({ar(ob.get('frames') or 0)} من ٨ ملفات)، فالأحكام مؤقتة وتُستكمل بعد منتصف الليل."
               if part else ""))


def s_verif(C, s):
    blocks = s["blocks"]
    obs_i = [i for i, b in enumerate(blocks) if b.get("h", "").startswith("المطر المرصود") or b.get("img")
             or (b.get("note") or "").startswith("المطر الذي نزل") or (b.get("p") or "").startswith("لم تنشر ملفات المطر")]
    B = [{"h": "أ. توقع الأمس"}]
    B += [blocks[i] for i in obs_i if not blocks[i].get("h")]
    yd = C["day0"] - timedelta(days=1)
    B[0] = {"h": f"أ. توقع الأمس ({ar_date(yd)})"}
    yr, ob, (nv_ok, nv_no) = yesterday_rows(C["st"], C["day0"])
    fc = ((C["st"].get("verif") or {}).get("fc") or {}).get(yd.isoformat()) or {}
    if yr:
        B.append({"table": {"head": YHEAD, "rows": yr}})
        B.append({"note": yesterday_note(fc, ob, nv_ok, nv_no)})
    elif not obs_i:
        B.append({"p": "تعذر التحقق: لم تكتمل ملفات المطر المرصود لأمس بعد، فيُضاف في التحديث القادم."})
    else:
        B.append({"p": "تعذر التحقق المساحي: لم تُحفظ نسب المناطق من رصد الأمس، ولا يُحكم بأغزر نقطة وحدها."})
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
        if "table" in b and b["table"]["head"][0] == "حكم اليوم نفسه":
            continue
        if (b.get("note") or "").startswith("وقعت ذروة المطر المرصود"):
            continue
        rest.append(b)
    indep = [b for b in rest if (b.get("p") or "").startswith("سجل الاستقلالية")]
    rest = [b for b in rest if b not in indep]
    B += rest
    if indep:
        B.append({"h": "سجل الاستقلالية عن النماذج"})
        B.append({"p": indep[0]["p"].removeprefix("سجل الاستقلالية: ")})
    return sec(HEAD[5], "verif", B)


# ------------------------------------------------------------------ 7. what could change the forecast
def _direction(alt_effect):
    """strengthen / weaken / move the areas (charter 09:05, part 7), from the alternative's effect"""
    w = lambda x: rf"(?<!\w)و?(?:{x})(?!\w)"
    if re.search(w("تنتقل|ينتقل|ينزاح|تنزاح"), alt_effect):
        return "تغيير المناطق"
    if re.search(w("يتسع|تعود|يمتد|يشتد|تزداد|يقوى|تتسع"), alt_effect):
        return "تعزيز"
    if re.search(w("يقل|تقل|يضعف|تضعف|يتأخر|يقتصر|تتراجع|تجف") + "|يبقى القلب بحريًا", alt_effect):
        return "إضعاف"
    return "تغيير المناطق"


def wave_vars(C):
    """the open variables of the nearest wave when report6 found no named factor: its decisive limiter, the timing of
    lift against moisture, and the trough's track"""
    import engine as E
    w, EW = C.get("nw"), C.get("ew")
    if not w or not EW:
        return []
    fav = C.get("fav_e") or [x for x in w.get("regions") or []]
    at = jl(fav[:2]) or "مناطق الموجة"
    lim = min(("D", "M", "I", "T"), key=lambda k: EW["comp"][k])
    out = [[E.CNAME[lim] + " في الموجة", E.comp_word(EW["comp"][lim]), f"يتحسن {E.CNAME[lim]} في ساعات الرطوبة",
            f"يشتد المطر على {at} وقد يتسع"],
           ["توقيت الرفع مع الرطوبة", f"يتزامنان {ar_date(w['start'], False)}" + (
               "" if w["end"] == w["start"] else f" إلى {ar_date(w['end'], False)}"),
            "يسبق الأخدود ذروة الرطوبة أو يتأخر عنها", f"يضعف المطر ويقتصر على {fav[0] if fav else 'أنشط المناطق'}"]]
    if C.get("no_trough") is False or any("أخدود" in (c.get("text") or "") for c in C.get("changes") or []):
        out.append(["مسار الأخدود وسرعته", "محوره غرب المملكة", "يتقدم أسرع شرقًا أو ينكسر شمالًا",
                    "تنتقل مناطق المطر شرقًا أو شمالًا"])
    return out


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
        if r[1] == "لا موجة قريبة" and C.get("nw"):
            continue           # 3 Dec 2026: «لا موجة قريبة» stood beside a wave in section 2
        out.append([r[0], r[1], r[3], f"{_direction(r[4])}: {r[4]}", "منخفضة" if r[0].startswith("حالة مدارية") else alt_conf])
    if not out:
        out = [[a, b, c, f"{_direction(d)}: {d}", alt_conf] for a, b, c, d in wave_vars(C)]
    B = []
    if out:
        B.append({"table": {"head": ["المتغير", "الوضع الحالي", "البديل", "الأثر", "الثقة في البديل"], "rows": out[:3]}})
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
    import thermalreport as TR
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
    C["_rs_said"] = set()       # Red Sea flow line said once per build (moisture_src)
    S6 = {x.get("kind"): x for x in r6.get("sections") or []}
    plan = (s_today, lambda c: s_wave(c, full, S6["wave"]), lambda c: s_syn(c, full), s_factors,
            lambda c: s_maps(c, S6["maps"]), lambda c: s_verif(c, S6["verif"]),
            lambda c: R6_on_running(c, lambda cc: s_change(cc, full)), lambda c: TR.section(c, out_dir))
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
    for x in out:
        no_river(x)
    new = dict(r6)
    new.update({"layout": LAYOUT, "sections": out, "method": method(), "charter": "docs/REPORT.md"})
    new["words"] = R5.report_words(new)
    return new


RIVER = ((re.compile(r"النهر الجوي"), "التدفق الرطوبي"), (re.compile(r"نهر جوي"), "تدفق رطوبي"),
         (re.compile(r"(?<!\w)للنهر(?!\w)"), "للتدفق الرطوبي"), (re.compile(r"(?<!\w)النهر(?!\w)"), "التدفق الرطوبي"))


def no_river(section):
    """«نهر جوي» only when its criteria are met, which the stored data cannot show (charter 09:05, part 3.4): every
    other use becomes «تدفق رطوبي»; the classification sentence of section 4 («نهرًا جويًا») is kept"""
    def fix(t):
        if not isinstance(t, str):
            return t
        for rx, to in RIVER:
            t = rx.sub(to, t)
        return t
    for b in section.get("blocks") or []:
        for k in ("p", "note", "h"):
            if k in b:
                b[k] = fix(b[k])
        if "ul" in b:
            b["ul"] = [fix(x) for x in b["ul"]]
        if "table" in b:
            b["table"]["rows"] = [[fix(x) for x in r] for r in b["table"]["rows"]]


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
