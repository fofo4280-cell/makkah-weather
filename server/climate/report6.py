"""The published nightly report under Fahad's master charter (29 Nov 2026, «البرومبت الرئيسي – منظومة Fahad AlEissa
للتنبؤ العددي عالي الدقة», saved verbatim in docs/MASTER.md on main). It replaces the 28 Nov short bulletin (report5)
where they differ. Seven fixed sections, in this order:

  ١ خلاصة اليوم                       what happens today and why (case, dominant system, favoured areas, timing, type,
                                      intensity, heavy foci, mechanisms, spread, sea cells, supporting factors); the run
                                      cycle and data time; one table: region | places | timing | nature and intensity |
                                      mechanism | confidence
  ٢ أقرب موجة خصب قادمة               dates, peak, stages; class; day by day table; drivers (main and supporting); the
                                      assessment table (strength /5 from the five weighted components of engine.py,
                                      grade, core, spread, favoured, heavy, confidence x4); the components table
  ٣ التشخيص السينوبتيكي للصورة الكبرى  the systems, their position, depth and motion, the 24-72 h evolution, the trough's
                                      reach, the main changes from the last run
  ٤ تحليل المؤشرات الجوية             the eight indicators, each: value | expected change | meaning | effect on the
                                      forecast areas | limits
  ٥ خرائط التراكم المكاني لمؤشر قابلية الهطول   the index maps (refwave, out of 100, never mm), with the method
  ٦ ما قد يغير التوقع                 1-3 decisive factors (expected state, base, alternative, effect) and the scenarios
  ٧ التحقق من التوقعات السابقة        the verification log: POD / FAR / CSI / BIAS only from enough observed events; the
                                      independence log (our calls against the model rain, compared afterwards only)

The forecast is built from the ingredients only (report4.read and engine.py); model rain (qpf.py) is read only after
the forecast is fixed, to log the differences, and never changes it. The ten-section analysis of report4 still runs
inside, saved to reports/analysis_YYYYMMDD.json. reportcheck.check6 audits this layout before publishing.
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone

import report2 as R2
from report2 import ar, jl, sec, ar_date


def span(a, b):
    """«الأحد ٢٩ نوفمبر إلى الثلاثاء ١ ديسمبر», or the day alone when the wave lasts one day (7 Dec 2026)"""
    return ar_date(a) if a == b else f"{ar_date(a)} إلى {ar_date(b)}"

LAYOUT = 6
HEAD = ("خلاصة اليوم", "أقرب موجة خصب قادمة", "التشخيص السينوبتيكي للصورة الكبرى", "تحليل المؤشرات الجوية",
        "خرائط التراكم المكاني لمؤشر قابلية الهطول", "ما قد يغير التوقع", "التحقق من التوقعات السابقة")
D = tuple(ar(k) for k in range(1, 8))
MAX_WORDS = 3500
FOCUS_DAYS = 7
# report5 system class -> the seven mechanism classes of the charter (part 3)
MECH = {"حمل حراري محلي": "حمل حراري تضاريسي", "نشاط مداري ورطوبي": "هطول طبقي", "نظام أخدودي": "رفع أخدودي",
        "نظام مختلط (مداري وأخدودي)": "تفاعل عدة آليات", "حمل حراري تضاريسي": "حمل حراري تضاريسي",
        "خلايا بحرية": "خلايا بحرية"}
CONF_OF_PROB = {"متوقعة": "عالية", "مرجحة": "متوسطة", "محتملة": "منخفضة"}
L3 = ("منخفضة", "متوسطة", "عالية")


def count_ar(n, one, few, many, two):
    """Arabic counted noun: يوم واحد، يومان، ٣ أيام، ١١ يومًا (4 Dec 2026: «٦ يومًا»)"""
    if n == 1:
        return f"{one} واحد" if one != "حالة" else "حالة واحدة"
    if n == 2:
        return two
    if 3 <= n % 100 <= 10:
        return f"{ar(n)} {few}"
    return f"{ar(n)} {many}"


def _clean(t):
    """drop the cross references of the internal analysis («(القسم ٧)», «وتفصيله في القسم ٧»)"""
    t = re.sub(r"\s*\((?:[^()]*?)القسم [٠-٩]+(?:[^()]*?)\)", "", t)
    t = re.sub(r"[،,]?\s*و?(?:تفصيله|التفصيل|جدول المسح|لياليها وأرقامها)\s*في القسم [٠-٩]+", "", t)
    t = re.sub(r"\s*بالتعريف في القسم [٠-٩]+", "", t)
    t = re.sub(r"\s+([.،])", r"\1", t)
    return t.replace("..", ".").strip()


def _full_sec(full, kind):
    return next((s for s in full.get("sections") or [] if s.get("kind") == kind), None)


def _blocks_like(s, *starts):
    if not s:
        return []
    return [b for b in s["blocks"] if any((b.get("p") or "").startswith(x) for x in starts)]


def _table_with(s, first_head):
    if not s:
        return None
    return next((b for b in s["blocks"] if "table" in b and b["table"]["head"][0] == first_head), None)


# ------------------------------------------------------------------ the run
def run_note(C):
    """«التشغيل: دورة ١٢ غرينتش السبت ٢٨ نوفمبر ...»; stale data said plainly (charter part 10)"""
    st = C["st"]
    cy = str(st.get("cycle") or "")
    try:
        c0 = date(int(cy[:4]), int(cy[4:6]), int(cy[6:8]))
    except Exception:  # noqa: BLE001
        return "دورة التشغيل غير معروفة الليلة، فتُقرأ أرقام التقرير بحذر."
    t = (f"دورة التشغيل: {ar(int(cy[8:10]))} غرينتش {ar_date(c0)}، جي إف إس للديناميكا والأوروبي للرطوبة، "
         "والقراءة كل ثلاث ساعات من حقولهما العددية.")
    up = st.get("updated")
    if up:
        try:
            u = datetime.strptime(up[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc) + timedelta(hours=3)
            t += f" آخر تحديث للبيانات {ar(u.hour)}:{ar(u.minute).rjust(2, '٠')} بتوقيت مكة {ar_date(u.date(), weekday=False)}."
        except Exception:  # noqa: BLE001
            pass
    lag = (C["day0"] - c0).days
    if lag > 1:
        t += f" تنبيه: هذه الدورة أقدم من المعتاد بـ{ar(lag - 1)} يوم، فلم تكتمل دورة الليلة بعد."
    return t


# ------------------------------------------------------------------ 1. today
def _zone_regs():
    import report5 as R5
    out = {}
    for z, r in R5.ZONE_REG.items():
        out.setdefault(r, []).append(z)
    out["البحر الأحمر وسواحله"] = ["sea_n", "sea_m", "sea_s", "c_tabuk", "c_madinah"]
    out["ساحل الخليج"] = ["gulf"]
    return out


def _engine_for(C, region, places=""):
    """the engine's strongest zone-day of today in the region (or the zone named in the places)"""
    zs = _zone_regs().get(region) or []
    E0 = {z["zone"]: z for z in C.get("e0") or []}
    cand = [E0[z] for z in zs if z in E0]
    named = [z for z in cand if z["name"].split(" (")[0] in places]
    pool = named or cand
    return max(pool, key=lambda z: z["S"]) if pool else None


def _mech(row_sys, places, ez):
    m = MECH.get(row_sys.split(" يسنده")[0], row_sys)
    if "يسنده أخدود" in row_sys:
        return "حمل حراري تضاريسي يسنده رفع أخدودي"
    if m == "حمل حراري تضاريسي" and ("وقد تبلغ" in places):
        return m
    if m == "هطول طبقي":
        return "هطول طبقي: رفع واسع لطبقة رطبة عند ٧٠٠ هكتوباسكال (رطوبة الأوروبي)"
    if m == "خلايا بحرية":
        return "خلايا بحرية: التقاء الرياح ليلًا فوق بحر دافئ"
    if ez and ez.get("call") and ez["mech"] != m and ez["mech"] in ("تقارب سطحي", "رفع أخدودي"):
        return f"{m} يسنده {ez['mech']}"
    return m


def _conf(nat, ez):
    prob = next((p for p in CONF_OF_PROB if p in nat), "محتملة")
    c = CONF_OF_PROB[prob]
    if ez is None:
        return c
    if not ez.get("call"):           # the two ingredient readings disagree: one step down
        return L3[max(0, L3.index(c) - 1)]
    return min(c, ez["conf"], key=L3.index) if ez["conf"] != "عالية" else c


def today_table(C):
    import report5 as R5
    rows = R5.today_rows(C)
    C["today_rows"] = rows
    out = []
    for r in rows:
        ez = _engine_for(C, r[0], r[1])
        out.append([r[0], r[1], r[2], r[3], _mech(r[4], r[1], ez), _conf(r[3], ez)])
    # zones the engine calls «مرجح» or stronger that no row names (whole Kingdom, sea included)
    import troughreach as TR
    have = " ".join(x[1] + " " + x[0] for x in out)
    for z in C.get("e0") or []:
        if z["call"] not in ("مرجح", "متوقع"):
            continue
        nm = z["name"].split(" (")[0]
        reg = R5.ZONE_REG.get(z["zone"], "")
        parts = [p_.strip() for p_ in re.split(r"، | و(?=\S)", nm) if p_.strip()]
        if nm in have or all(p_ in have for p_ in parts) or (z["zone"].startswith("sea_") and "البحر الأحمر" in have):
            continue   # 4 Dec 2026: «الباحة وعسير» was added again under عسير although both had their own rows
        import timing
        hs = z["hours"] or [z["peak"]]
        wh = "، ثم ".join(timing.ep_word(e) for e in timing.episodes(sorted(set(hs))))
        nat = f"{'زخات رعدية' if z['inten'] != 'خفيف' else 'زخات خفيفة'} {z['call'].replace('متوقع', 'متوقعة').replace('مرجح', 'مرجحة')}"
        out.append([reg or TR.NAME[z["zone"]], TR.NAME[z["zone"]], wh, nat, z["mech"], z["conf"]])
        have += " " + nm
    return out


def _supports(C):
    """the strongest components of today's called zones, in words"""
    import engine as E
    called = [z for z in C.get("e0") or [] if z["call"]]
    if not called:
        return []
    avg = {k: sum(z["comp"][k] for z in called) / len(called) for k in ("D", "M", "I", "T", "O")}
    return [E.CNAME[k] for k, v in sorted(avg.items(), key=lambda kv: -kv[1]) if v >= 0.35][:3]



# ------------------------------------------------------------------ the wave of today (Fahad 29 Nov 2026, 07:25: «حالة
# اليوم في التقرير المفترض جل تركيزها على بداية الموجة لكنك كتبت التقرير بأسلوبك المعتاد»): when the report's day is
# the start of a wave or inside one, section 1 is built around it: where it starts, every 3 hours, how strong and how
# wide, and how it moves on to Jeddah, Makkah, Al-Jumum and Khulais in the next days. «الأوروبي يتفوق في المطر الطبقي»:
# the 700 hPa humidity of each hour is ECMWF's (the site's hourly maps), beside our ingredients reading.
JM_W = "جدة ومكة والجموم وخليص"


def wave_today(C):
    w = C.get("cw")
    d0 = C["day0"]
    if not w or not (w["start"] <= d0 <= w["end"]):
        return None
    return w


def _ec_hour(C, h):
    K = C["st"].get("ksa") or {}
    ds = C["day0"].isoformat()
    if ds not in (K.get("days") or []) or not K.get("hrs"):
        return "—"
    x = next((x for x in K["hrs"][K["days"].index(ds)] if x.get("h") == h), None)
    t = ((x or {}).get("t") or {}).get("krh7") or "—"
    return t.replace("رطوبة عالية (٧٠٪ فأكثر) فوق ", "٧٠٪ فأكثر فوق ")


def wave_focus(C):
    import engine as E
    import timing
    w = wave_today(C)
    if not w:
        return []
    d0 = C["day0"]
    n = (d0 - w["start"]).days
    called = [z for z in C.get("e0") or [] if z["call"]]
    stage = ("اليوم بداية الموجة" if n == 0 else "اليوم ذروة الموجة" if d0 == w["peak"] else
             "اليوم آخر أيام الموجة" if d0 == w["end"] else f"اليوم {('الثاني', 'الثالث', 'الرابع')[min(n, 3) - 1]} من الموجة")
    if w["start"] == w["end"]:   # a one-day wave: never «from Monday 7 to Monday 7» (7 Dec 2026)
        stage = "اليوم موجة يوم واحد"
    B = [{"h": stage + f" ({span(w['start'], w['end'])})"}]
    if called:
        top = called[:4]
        mech = list(dict.fromkeys(z["mech"] for z in top))
        heavy = [z["name"] for z in called if z["inten"] == "غزير محليًا"]
        pk = max(called, key=lambda z: z["S"])
        # each zone named once in the paragraph (29 Nov 2026: the core zone was named in the start list, as the
        # core and again as the heavy focus, and the auditor blocked the 30 Nov report for the repeated words)
        others = [z["name"] for z in top if z["name"] != pk["name"]]
        hv = [h for h in heavy if h != pk["name"]]
        t = (f"{'تبدأ' if n == 0 else 'تتركز'} الموجة اليوم وأقوى قلبها على {pk['name']} نحو "
             f"{timing.HOUR_W[pk['peak']]} ({R2.n1(pk['S'])} من ٥)" + (f"، ومعه {jl(others)}" if others else "") + ". "
             f"تجتمع المكونات على {ar(len(called))} من {ar(len(E.TR.ZONES))} منطقة تحليل، وآليتها {jl(mech[:2])}"
             + ((f"، وقد تبلغ الغزارة محليًا في قلبها" + (f" وعلى {jl(hv[:2])}" if hv else ""))
                if pk["name"] in heavy else f"، وقد تبلغ الغزارة محليًا على {jl(hv[:3])}" if hv
                else "، وأغلبها زخات خفيفة إلى متوسطة") + ".")
    else:
        t = "الموجة في مدتها، لكن المكونات لا تجتمع اليوم في ساعة واحدة على أي منطقة، فنشاطها اليوم ضعيف."
    B.append({"p": t.replace("تجتمع المكونات على", "يتزامن فيها الرفع والرطوبة على")})
    # every 3 hours: the zones whose ingredients meet in that frame (engine), and ECMWF's 700 hPa humidity
    rows = []
    for h in timing.HOURS:
        act = sorted([(f[1], z["name"]) for z in C.get("e0") or [] for f in z.get("frames") or []
                      if f[0] == h and f[2] >= 0.8 and f[1] >= 0.3], reverse=True)
        rows.append([timing.HOUR_W[h], jl([nm for _s, nm in act[:4]]) + (" وغيرها" if len(act) > 4 else "") if act else "—",
                     _ec_hour(C, h)])
    B.append({"table": {"head": ["الساعة", "حيث يتزامن الرفع والرطوبة (قراءتنا)", "رطوبة ٧٠٠ هكتوباسكال (الأوروبي)"],
                        "rows": rows}})
    # how it moves on: Jeddah, Makkah, Al-Jumum and Khulais day by day, and where the activity goes
    prog = []
    d = d0
    seen = {z["zone"] for z in called}
    while d <= w["end"] + timedelta(days=1):
        r = E.day_read(C["st"], d, d0) if d != d0 else C.get("e0") or []
        if not r:
            break
        jm = next((z for z in r if z["zone"] == "jeddah_makkah"), None)
        ss = next((z for z in r if z["zone"] == "sea_s"), None)
        if jm and jm["call"]:
            jt = (f"زخات {({'خفيف': 'خفيفة', 'متوسط': 'متوسطة'}.get(jm['inten'], 'غزيرة محليًا'))} {jm['call']}ة، "
                  f"أشدها {timing.HOUR_W[jm['peak']]}")
        elif ss and ss["call"]:
            jt = f"خلايا بحرية {ss['call']}ة أمام الساحل {timing.HOUR_W[ss['peak']]}، وقد تدخل اليابسة"
        else:
            jt = "لا تتزامن المكونات" + (f" ({jl(jm['held'][:2])})" if jm and jm.get("held") else "")
        new = [z["name"] for z in r if z["call"] in ("مرجح", "متوقع") and z["zone"] not in seen]
        seen |= {z["zone"] for z in r if z["call"]}
        prog.append([ar_date(d), jt, ("يتقدم إلى " + jl(new[:4])) if new else ("تبدأ على مناطقها المذكورة أعلاه" if d == d0 and n == 0 else "يبقى على مناطقه" if d <= w["end"] else "ينحسر")])
        d += timedelta(days=1)
    if prog:
        B.append({"h": "تقدم الموجة نحو " + JM_W})
        B.append({"table": {"head": ["اليوم", JM_W, "أين يتقدم النشاط"], "rows": prog}})
    B.append({"note": "في المطر الطبقي (رفع واسع لطبقة رطبة دون حمل قوي) يُحكم بالرطوبة في الأوروبي لأنه أدق فيه من "
                      "جي إف إس، أما الحمل والتصادم فمن جي إف إس كل ثلاث ساعات."})
    return B


def s_today(C):
    import report5 as R5
    rows = today_table(C)
    C["t6"] = rows
    B = [{"note": run_note(C)}]
    tca = (C["st"].get("tc") or {}).get("alert")
    if tca:          # an Arabian Sea system within 500 km of Oman, Yemen or Jazan: said first, every night it holds
        B.append({"p": tca})
    try:
        wf = wave_focus(C)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("report6: wave focus failed:", repr(e), flush=True)
        wf = []
    B += wf
    if wf:
        B.append({"h": "تفصيل المطر اليوم على المناطق"})
    land = [r for r in rows if "خلايا بحرية" not in r[4]]
    sea = [r for r in rows if "خلايا بحرية" in r[4]]
    if not rows:
        B.append({"p": "لا تجتمع الرطوبة الكافية وآلية الرفع وعدم الاستقرار في وقت واحد على أي منطقة اليوم، "
                       "فلا يُتوقع مطر يُذكر على المملكة بحرًا وساحلًا ويابسة."})
        return sec(HEAD[0], "today", B)
    regs = list(dict.fromkeys(r[0] for r in land))
    heavy = [r for r in land if "غزيرة" in r[3]]
    mech = list(dict.fromkeys(r[4].split(":")[0].split(" يسنده")[0] for r in rows))
    dom = C.get("dom") or ""
    kind = C["kind"][0] if C.get("kind") else ""
    t = [f"حالة {kind} اليوم" + (f"، يسيطر فيها {dom}" if dom else "") + "."]
    if land:
        tim = list(dict.fromkeys(r[2] for r in land))[:2]
        t.append(f"الأوفر حظًا {jl(regs[:4])}" + (f"، وأغلب النشاط {jl(tim)}" if tim else "") + ".")
        t.append(("زخات رعدية تبلغ الغزارة محليًا على " + jl([r[1].split("، ")[0] for r in heavy][:3])
                  if heavy else "زخات أغلبها خفيفة إلى متوسطة") + f"، وانتشارها العام {C['band']}.")
    if sea:
        t.append(f"وليلًا {sea[0][3].replace('زخات رعدية', 'خلايا بحرية رعدية')} على {sea[0][1].split('، وقد')[0]}.")
    t.append(f"آلياته: {jl(mech[:3])}" + (f"؛ وأقوى ما يدعمه {jl(_supports(C))}." if _supports(C) else "."))
    if not wf:      # on a wave day the wave paragraph above is the summary; the table follows it
        B.append({"p": " ".join(t)})
    B.append({"table": {"head": ["المنطقة", "المدن والمحافظات والقرى", "التوقيت", "طبيعة الهطول وشدته", "آلية الهطول",
                                 "الثقة"], "rows": rows}})
    B.append({"note": "«متوقعة» أقوى من «مرجحة» وهذه أقوى من «محتملة»، بحسب تزامن المكونات وعدد ساعاته، وليست نسبًا "
                      "احتمالية. والثقة تنزل درجة حين لا تتفق قراءتا المكونات في المنظومة على المنطقة."})
    return sec(HEAD[0], "today", B)


# ------------------------------------------------------------------ 2. the nearest fertile wave
def day_rows(C, w, EW):
    """اليوم | تطور النظام الجوي | مناطق التأثير | التوقيت | آلية الهطول"""
    import timing
    dyn = {r[0]: r for r in (C.get("dyn72") or [])}
    out = []
    by = dict(EW["days"]) if EW else {}
    d = w["start"]
    while d <= w["end"]:
        zs = [z for z in by.get(d, []) if z["call"] in ("مرجح", "متوقع")]
        sysw = _sys_of_day(C, d)
        if zs:
            regs = list(dict.fromkeys(z["name"] for z in zs))
            pk = max(zs, key=lambda z: z["S"])
            mech = list(dict.fromkeys(z["mech"] for z in zs))
            tim = f"أشده {timing.HOUR_W[pk['peak']]} على {pk['name']}"
            out.append([ar_date(d), sysw, jl(regs[:5]) + (" وغيرها" if len(regs) > 5 else ""), tim, jl(mech[:3])])
        else:
            wr = C.get("wr", {}).get(d.isoformat()) or {}
            import refwave
            regs = [refwave.label(r) for r in wr.get("regions") or []][:4]
            out.append([ar_date(d), sysw, jl(regs) if regs else "تُحدد حين تدخل مدى القراءة الساعية", "خارج القراءة الساعية" if not by else "—",
                        "من قراءة الصورة الكبرى"])
        d += timedelta(days=1)
    return out


def _sys_of_day(C, d):
    """the system on day d from the trough reach (troughreach rows): the strongest 500 hPa fall and where"""
    import troughreach as TR
    r = next((x for x in C["st"].get("troughreach") or [] if x["d"] == d.isoformat()), None)
    if not r:
        return "خارج مدى القراءة"
    z = min(r["z"].items(), key=lambda kv: kv[1].get("dz", 0))
    dz = z[1].get("dz", 0)
    if dz <= -30:
        return f"أخدود يهبط فيه سطح ٥٠٠ هكتوباسكال {ar(-dz)} مترًا في يوم على {TR.NAME[z[0]]}"
    if dz <= -10:
        return f"تبريد علوي ضعيف، أكبر هبوط {ar(-dz)} مترًا على {TR.NAME[z[0]]}"
    return "لا هبوط علوي يُعتد به"


def _all_waves_block(C):
    """every fertile wave and trough sign after the running wave up to the end of the forecast range, strongest first
    marked (Fahad 29 Nov 2026, 20:19: «في موجات الخصب القادمة حاول تحصيها حتى اقصى ما يمكنك ان تقرأ من الخرائط
    والأكثر قوة وشدة ركز عليه في التقرير مع ذكر الموجات الأخرى وحدود تأثيرها»)"""
    wa = C.get("wall") or []
    if not wa:
        return []
    last = C["days"][-1] if C.get("days") else C["day0"] + timedelta(days=15)
    last = last if isinstance(last, date) else date.fromisoformat(str(last))
    fert = [x for x in wa if not x.get("sign")]
    sig = [x for x in wa if x.get("sign")]
    foc = C.get("nw")
    rows = []
    for x in wa:
        per = ar_date(x["start"]) + ("" if x["end"] == x["start"] else " إلى " + ar_date(x["end"]))
        kind = ("لمحة يوم واحد" if x.get("glimpse") else f"إشارة أخدود {x['sign']}" if x.get("sign") else "موجة خصب") + (" (محور هذا القسم)" if x is foc else "")
        regs = list(dict.fromkeys((x.get("regions") or []) + (x.get("land") or [])))[:5]
        lim = []
        if x.get("sign"):
            lim.append("لا ترقى إلى موجة: لا تجتمع معها تغذية رطوبية كافية")
        cv = x.get("cover") or 0
        pc = R2.cover_pct(cv).removeprefix("نحو ")
        lim.append(("أثرها " if pc.startswith("أقل") else "لا يتجاوز أثرها " if cv < 0.03 else "يغطي أثرها ") + pc
                   + " من مساحة المملكة في ذروتها")
        lim += (x.get("con") or [])[:2]
        rows.append([kind, per, ar_date(x["peak"]), R2.n1(x.get("top") or 0), jl(regs) or "—", "؛ ".join(lim)])
    top = max(wa, key=lambda x: (x.get("top") or 0, x.get("cover") or 0))
    t = f"حتى آخر ما تبلغه خرائط الليلة ({ar_date(last)})" + (" وبعد الموجة الجارية" if C.get("cw") else "")
    cnt = lambda n, one, two, few: (one + (" واحدة" if n == 1 else "") if n == 1 else two if n == 2
                                    else f"{ar(n)} " + (few if n <= 10 else one))
    t += (": " + cnt(len(fert), "موجة خصب", "موجتا خصب", "موجات خصب")) if fert else ": لا تظهر موجة خصب"
    if sig:
        t += "، و" + ("تظهر " if not fert else "") + cnt(len(sig), "إشارة أخدود", "إشارتا أخدود", "إشارات أخدود")
    t += f". أقواها {'موجة' if not top.get('sign') else 'إشارة'} {ar_date(top['peak'])} بقوة {R2.n1(top.get('top') or 0)} من خمسة على مقياس الصورة الكبرى"
    t += ("، وعليها يركز هذا القسم، والبقية في الجدول بحدود تأثيرها." if top is foc else "، والبقية في الجدول بحدود تأثيرها.")
    return [{"h": "موجات الخصب وإشاراتها حتى نهاية مدى التوقع"}, {"p": t},
            {"table": {"head": ["الموجة", "الفترة", "الذروة", "القوة (من خمسة، الصورة الكبرى)", "المناطق", "حدود تأثيرها"],
                       "rows": rows}}]


def s_wave(C):
    import engine as E
    import report5 as R5
    import report4 as R4
    w = C.get("nw")
    cw = C.get("cw")
    if not w:
        if cw:     # the wave of today is running (section 1); nothing fertile after it
            t = (f"الموجة الجارية ({span(cw['start'], cw['end'])}) مكانها خلاصة اليوم. وبعد نهايتها لا "
                 "تظهر في توقع الليلة موجة خصب حقيقية حتى نهاية مدى التوقع: لا يجتمع أخدود فعّال مع تغذية رطوبية كافية، "
                 "فلا يُصنع توقع لموجة غير موجودة.")
            sg = C.get("nsign")
            if sg:
                t += (f" وأقرب إشارة بعدها أخدود {sg['sign']} {ar_date(sg['start'])} على {jl(sg.get('regions') or [])}، "
                      "لا ترقى إلى موجة.")
            return sec(HEAD[1], "wave", [{"p": t}] + _all_waves_block(C))
        return sec(HEAD[1], "wave", [{"p": "لا تظهر في توقع الليلة موجة خصب حقيقية على المملكة خلال الأيام الخمسة عشر "
                                          "القادمة: لا يجتمع أخدود فعّال مع تغذية رطوبية كافية في أي فترة، فلا يُصنع "
                                          "توقع لموجة غير موجودة."}] + _all_waves_block(C))
    base = R5.s_wave(C)          # date, stages, class, drivers, the change sentence (report5 wording, tested)
    if cw:     # the run-to-run change belongs to the running wave, not to the next one
        base["blocks"] = [b for b in base["blocks"] if not (b.get("p") or "").startswith("التغير عن التشغيل السابق")]
        base["blocks"].insert(0, {"note": f"الموجة الجارية ({span(cw['start'], cw['end'])}) في خلاصة "
                                          "اليوم؛ وهذه " + ("أقوى" if C.get("nw_near") not in (None, w) else "أقرب")
                                          + " موجة خصب بعدها."})
    EW = E.wave(C["st"], w["start"], w["end"], C["day0"])
    C["ew"] = EW
    B = []
    for b in base["blocks"]:
        if "table" in b or b.get("h") == "مصادر قوتها":
            continue
        if isinstance(b.get("ul"), list) and C.get("_drv_list") is None and b["ul"] and b["ul"][0].startswith(("مد رطوبي", "أخدود", "تصادم", "التقاء", "عائلة", "موجة", "التذبذب", "نهر")):
            C["_drv_list"] = b["ul"]
            continue
        B.append(b)
    # day by day
    B.append({"h": "تطور الموجة يومًا بيوم"})
    B.append({"table": {"head": ["اليوم", "تطور النظام الجوي", "مناطق التأثير", "التوقيت", "آلية الهطول"],
                        "rows": day_rows(C, w, EW)}})
    # the drivers, main and supporting
    B.append({"h": "مصادر قوتها"})
    drv = C.get("_drv_list") or []
    if EW:
        main = E.CNAME[EW["main"]]
        sup = [E.CNAME[k] for k in EW["support"]]
        B.append({"p": f"المحرك الأساسي: {main}" + (f"؛ والعوامل المساندة: {jl(sup)}" if sup else "")
                       + (f"؛ والغائب أو الضعيف: {jl([E.CNAME[k] for k in EW['weak']])}" if EW["weak"] else "") + "."})
    if drv:
        B.append({"ul": drv})
    # assessment
    sc = R5._sea_core(C)
    rows_c, _w = R4.conf_rows(C)
    cf = next((r for r in rows_c if r[0] == "الموجة القادمة"), None)
    heavy = []
    if sc and sc["heavy"]:
        heavy.append("البحر والساحل " + sc["where"].removeprefix("على "))
    if EW:
        hv = [z for _d, zs in EW["days"] for z in zs if z["inten"] == "غزير محليًا" and z["call"]]
        for z in hv:
            if z["name"] not in " ".join(heavy):
                heavy.append(z["name"])
    fav = [x for x in w.get("regions") or []][:6]
    if EW:
        S, gr = EW["S"], EW["grade"]
        core = EW["core"]
        core_t = f"{R2.n1(core['S'])} من ٥ على {core['name']} {ar_date(date.fromisoformat(core['d']))}"
        spread = (f"{ar(len(EW['called']))} من {ar(EW['n_zones'])} منطقة تحليل، ونحو "
                  f"{R2.cover_pct(w.get('cover') or 0).removeprefix('نحو ')} من مساحة المملكة في يوم الذروة")
    else:
        S, gr = w["top"], R2.grade(w["top"]) if hasattr(R2, "grade") else ""
        core_t = "خارج مدى القراءة الساعية (ستة أيام)، يُقدّر من الصورة الكبرى"
        spread = f"{R2.cover_pct(w.get('cover') or 0)} من مساحة المملكة في يوم الذروة"
    s_lab = ("(المكونات الخمسة الموزونة)" if EW else
             "بمقياس الصورة الكبرى (التذبذب والموجات المدارية والرطوبة والأخدود)، وتُحسب المكونات الخمسة حين تدخل الموجة مدى القراءة الساعية")
    tab = [["القوة العامة", f"{R2.n1(S)} من ٥ {s_lab}"], ["تصنيف الشدة", gr],
           ["قوة القلب المطري", core_t], ["الانتشار المكاني", spread], ["الأوفر حظًا", jl(fav) or "—"],
           ["الغزير المحتمل", jl(heavy[:4]) if heavy else "لا تظهر بيئة داعمة للغزارة"]]
    if cf:
        tab += [["الثقة في التوقيت", cf[1]], ["الثقة في المكان", cf[2]], ["الثقة في الشدة", cf[3]],
                ["الثقة في الانتشار", cf[4]]]
    B.append({"h": "تقييم الموجة"})
    B.append({"table": {"head": ["عنصر التقييم", "النتيجة"], "rows": tab}})
    if EW:
        B.append({"table": {"head": ["المكون", "الوزن", "قراءته في أنشط مناطق الموجة"],
                            "rows": [[E.CNAME[k], f"{ar(E.CWEIGHT[k])}٪", E.comp_word(EW["comp"][k])]
                                     for k in ("D", "M", "I", "T", "O")]}})
        B.append({"note": "القوة من ٥ = مجموع المكونات الخمسة بأوزانها، مضروبًا في معامل التزامن: لا ترتفع إلا إذا اجتمعت "
                          "الرطوبة وآلية رفع في الساعة نفسها، فلا ترفعها طاقة الحمل أو الماء القابل للهطول وحدهما. وتُقرأ "
                          "كل منطقة كل ثلاث ساعات على ثالث أقوى قراءة، والموجة متوسط أنشط ربع مناطقها وأيامها. مقياس "
                          "تشغيلي لا احتمال، ويُضبط بسجل التحقق."})
    near = C.get("nw_near")
    if near is not None and near is not w:
        B.insert(0, {"note": f"أقرب موجة خصب تبدأ {ar_date(near['start'])}، لكن الأقوى في مدى التوقع موجة "
                             f"{ar_date(w['start'])}، فهي محور هذا القسم، وأقربها في جدول الموجات بحدود تأثيرها."})
    B += _all_waves_block(C)
    return sec(HEAD[1], "wave", B)


# ------------------------------------------------------------------ 3. synoptic
def s_syn(C, full):
    dyn = _full_sec(full, "dyn")
    wav = _full_sec(full, "waves")
    chg = _full_sec(full, "change")
    B = []
    for b in _blocks_like(dyn, "تظهر", "يظهر", "العلامات", "وعند ٥٠٠", "والتيار النفاث", "لا أخدود", "أخدود"):
        B.append({"p": _clean(b["p"])})
    t = _table_with(dyn, "الوقت")
    if t:
        B.append({"h": "التطور خلال ٢٤ و٤٨ و٧٢ ساعة (جي إف إس)"})
        B.append(t)
    for b in _blocks_like(dyn, "التفسير", "تمييز الأخدود"):
        B.append({"p": _clean(b["p"])})
    for b in _blocks_like(wav, "نمط الموجة", "منطقة تأثير الأخدود", "وبعد الموجة"):
        B.append({"p": _clean(b["p"])})
    ct = _table_with(chg, "التغير")
    if ct and ct["table"]["rows"]:
        rows = [r for r in ct["table"]["rows"] if not re.search(r"[A-Za-z]", " ".join(r))][:4]
        if rows:
            B.append({"h": "أهم التغيرات عن التشغيل السابق"})
            B.append({"table": {"head": ["التغير", "تصنيفه"], "rows": rows}})
    if not B:
        B.append({"p": "تعذّرت قراءة الصورة الكبرى الليلة، وتُعاد في التحديث القادم."})
    return sec(HEAD[2], "syn", B)


# ------------------------------------------------------------------ 4. indicators
def _at(seq, days, d):
    try:
        return seq[days.index(d.isoformat())]
    except (ValueError, IndexError, TypeError):
        return None


def indicators(C):
    import bigreport as BR
    st, d0 = C["st"], C["day0"]
    d3 = d0 + timedelta(days=3)
    out = []
    # طور التذبذب
    fc = st.get("rmm_fc") or []
    now = next((x for x in fc if x["d"] == d0.isoformat()), None) or st.get("rmm_today") or st.get("rmm_now")
    later = next((x for x in fc if x["d"] == (d0 + timedelta(days=7)).isoformat()), None)
    if now:
        ph, amp = int(now["phase"]), float(now["amp"])
        wet = ph in (7, 8, 1)
        mean = ("طور داعم للأمطار لكنه ضعيف الشدة" if wet and amp < 1 else "طور داعم للأمطار" if wet else
                "طور غير داعم" if amp >= 1 else "ضعيف الشدة، أثره قريب من المعتاد")
        out.append(["طور التذبذب (مادن-جوليان)", f"الطور {ar(ph)} بشدة {R2.n1(amp)}",
                    f"بعد أسبوع الطور {ar(int(later['phase']))} بشدة {R2.n1(float(later['amp']))}" if later else "—",
                    mean, "خلفية للمملكة كلها في الأسابيع القادمة لا لمنطقة بعينها",
                    "لا يحدد يوم المطر ولا مكانه، ويضعف أثره دون شدة واحد"])
    # الرياح
    rs = (st.get("rsflow") or {}).get("rows") or []
    r0 = next((x for x in rs if x.get("d") == d0.isoformat()), rs[0] if rs else None)
    col = (st.get("collide") or {}).get("zones") or []
    if r0 or col:
        txt = (r0 or {}).get("text") or []
        val = txt[0].split(":")[0] if txt else "—"
        cz = list(dict.fromkeys(z.get("region") for z in col if z.get("region")))
        out.append(["الرياح وتصادمها", val + (f"، وتصادم سطحي على {jl(cz[:4])}" if cz else ""),
                    (f"يلتقي التياران فوق البحر عند محاذاة {r0['at']}" if r0 and r0.get("at") else "—"),
                    "التقاء الرياح يرفع الهواء الرطب من غير أخدود، وهو محفز الخلايا البحرية والساحلية",
                    jl(cz[:4]) if cz else "سواحل البحر الأحمر", "رياح ١٠ أمتار من جي إف إس، لا تُحل فيها نسائم البحر الصغيرة"])
    # الرطوبة
    pe = next((x for x in st.get("pw_ec") or st.get("pw") or [] if x["d"] == d0.isoformat()), None)
    p3 = next((x for x in st.get("pw_ec") or st.get("pw") or [] if x["d"] == d3.isoformat()), None)
    if pe:
        k = max(R2.BOX_NAME, key=lambda q: pe.get(q, {}).get("pct", 0))
        w_ = pe.get("west", {}).get("pct")
        out.append(["الرطوبة (الماء القابل للهطول)", f"أعلاها {ar(pe[k]['pct'])}٪ من المعدل فوق {R2.BOX_NAME[k]}"
                    + (f"، وغرب المملكة {ar(w_)}٪" if w_ and k != "west" else ""),
                    f"بعد ثلاثة أيام {ar(p3[k]['pct'])}٪ فوق {R2.BOX_NAME[k]}" if p3 and k in p3 else "—",
                    "مخزون الرطوبة في العمود، لا النقل النشط", "يرفع كفاءة الهطول حيث يوجد رفع فقط",
                    "وارتفاع الرطوبة في الشمال لا يدل على تغذية من البحر الأحمر والحجاز"])
    # النهر الجوي
    rv = st.get("river") or {}
    rr = next((x for x in rv.get("rows") or [] if x["d"] == d0.isoformat()), None)
    if rr:
        g, gate = rr.get("g") or {}, rv.get("gate") or {"hj": 200}
        hj = g.get("hj", 0)
        nxt = max((x for x in rv.get("rows") or [] if d0.isoformat() <= x["d"] <= d3.isoformat()),
                  key=lambda x: (x.get("g") or {}).get("hj", 0), default=None)
        out.append(["النهر الجوي (الأوروبي)", f"النقل الرطوبي على ساحل جدة ومكة {ar(int(hj))} كجم/م/ث "
                    + ("فوق" if hj >= gate.get("hj", 200) else "دون") + f" عتبة {ar(int(gate.get('hj', 200)))}",
                    f"أقواه {ar_date(date.fromisoformat(nxt['d']))} بـ{ar(int((nxt.get('g') or {}).get('hj', 0)))}" if nxt else "—",
                    "تدفق رطوبي نشط من البحر نحو الساحل", "يرفع فرصة المطر على ساحل جدة ومكة إن وُجد رافع",
                    "اختُبرت عتبة الساحل وحدها (المطر ٥٠٪ من الأيام فوقها مقابل ١٠٪ دونها)، وجنوب البحر غير مختبر"])
    # الحمل الحراري
    e0 = C.get("e0") or []
    conv = [z for z in e0 if z["best"]["I"] >= 0.5 and z["best"]["K"] >= 0.8]
    cand = [z for z in e0 if z["best"]["I"] >= 0.5 and z["best"]["K"] < 0.8]
    if e0:
        out.append(["الحمل الحراري", (f"بيئة حمل فعّالة على {jl([z['name'] for z in conv][:4])}" if conv else
                                     "لا تجتمع الطاقة مع الرفع والرطوبة في ساعة واحدة"),
                    "يتبع الأخدود والتسخين النهاري", "الطاقة مع رفع ورطوبة في الساعة نفسها تطلق الخلايا",
                    jl([z["name"] for z in conv][:4]) or "—",
                    (f"طاقة بلا رفع أو رطوبة كافية على {jl([z['name'] for z in cand][:3])} فلا تُعد فرصة" if cand else
                     "قراءة كل ثلاث ساعات من جي إف إس، والخلايا الفردية أصغر من شبكته")])
    # كلفن وروسبي
    tw = st.get("tw") or {}
    if tw.get("days"):
        ro, ke = _at(tw.get("ros_ksa"), tw["days"], d0), _at(tw.get("kel_ksa"), tw["days"], d0)
        ro3, ke3 = _at(tw.get("ros_ksa"), tw["days"], d3), _at(tw.get("kel_ksa"), tw["days"], d3)
        rr_, kr = tw.get("ros_ref") or 1.0, tw.get("kel_ref") or 1.0
        if ro is not None and ke is not None:
            EW = C.get("ew") or {}
            dsup = (EW.get("comp") or {}).get("D")
            out.append(["موجات كلفن وعائلة روسبي (جهد السرعة ٢٠٠ هكتوباسكال)",
                        f"روسبي {R2.n1(ro) if ro >= 0 else '‎−' + R2.n1(-ro)} ({BR.tw_word(ro, rr_)})، وكلفن "
                        f"{R2.n1(ke) if ke >= 0 else '‎−' + R2.n1(-ke)} ({BR.tw_word(ke, kr)}) مليون م²/ث",
                        (f"بعد ثلاثة أيام روسبي {BR.tw_word(ro3, rr_)} وكلفن {BR.tw_word(ke3, kr)}" if ro3 is not None and ke3 is not None else "—"),
                        "السالب تباعد علوي واسع يساعد الصعود", "المملكة كلها، ويُربط بالصعود الفعلي عند ٥٠٠",
                        "قيمة جهد السرعة وحدها ليست دليل دعم" + (f"؛ والصعود الفعلي في أنشط مناطق الموجة {('قوي' if dsup >= 0.6 else 'متوسط' if dsup >= 0.35 else 'ضعيف')}" if dsup is not None else "")])
    # الحدث الدافئ السطحي وطاقة الحمل
    lw = st.get("lowwarm") or {}
    if lw.get("days"):
        lo, hi = _at(lw.get("low"), lw["days"], d0), _at(lw.get("high"), lw["days"], d0)
        lo3 = _at(lw.get("low"), lw["days"], d3)
        if lo is not None:
            out.append(["الحدث الدافئ السطحي", f"المؤشر على المنخفضات الغربية {R2.n1(lo) if lo >= 0 else '‎−' + R2.n1(-lo)}"
                        + (f" وعلى المرتفعات {R2.n1(hi) if hi >= 0 else '‎−' + R2.n1(-hi)}" if hi is not None else ""),
                        f"بعد ثلاثة أيام {R2.n1(lo3) if lo3 >= 0 else '‎−' + R2.n1(-lo3)}" if lo3 is not None else "—",
                        "هواء قرب الأرض أدفأ وأرطب من معدله: بيئة للحمل العميق" if lo >= 1 else
                        "قريب من المعتاد" if lo > -1 else "حدث بارد يكبح المطر على المنخفضات",
                        "تهامة وسهل مكة والطائف", "يضيف ثقة للمكونات الأخرى ولا يصنع مطرًا وحده"])
        cap = [(z["best"]["cape"], z["name"]) for z in e0]
        if cap:
            mx = max(cap)
            out.append(["طاقة الحمل", f"أعلاها نحو {ar(int(round(mx[0], -2)))} جول/كجم على {mx[1]}",
                        "تشتد بعد الظهر وتبقى فوق البحر ليلًا", "وقود الحمل إن وُجد رفع وكسر للكبح",
                        jl([n for c, n in sorted(cap, reverse=True)[:3]]),
                        "الطاقة المرتفعة وحدها لا تعني عواصف قوية، وتُقرأ مع الكبح والرطوبة الوسطى"])
    # الحالات المدارية في بحر العرب (tropic.py; Fahad 2 Dec 2026: مثلها مثل الأخاديد، لا يُغفل عنها)
    try:
        import tropic
        r_ = tropic.indicator_row(st.get("tc"))
        if r_:
            out.append(r_)
    except Exception as e:  # noqa: BLE001
        print("report6: tropical row failed:", repr(e), flush=True)
    return out


def s_ind(C):
    rows = indicators(C)
    B = [{"table": {"head": ["المؤشر", "القيمة أو الوضع الحالي", "التغير المتوقع", "الدلالة الجوية",
                             "التأثير على مناطق التنبؤ", "حدود الدلالة"], "rows": rows}}] if rows else \
        [{"p": "تعذّرت قراءة المؤشرات الليلة."}]
    return sec(HEAD[3], "ind", B)


# ------------------------------------------------------------------ 5. maps
METHOD = ("مؤشر قابلية الهطول من ١٠٠ لكل نقطة، من حقول جي إف إس كل ثلاث ساعات، وليس كمية مطر: الرطوبة (الماء القابل "
          "للهطول مع رطوبة ٧٠٠ هكتوباسكال) × الرفع (أقوى ما يكون من البرودة العلوية عن معدلها، ودوامية ٥٠٠ هكتوباسكال، "
          "والتباعد عند ٢٠٠ هكتوباسكال، ويقوى بالتقاء الرياح قرب الأرض بنسبة حتى النصف) × عدم الاستقرار (معدل تناقص "
          "الحرارة ٩٢٥-٥٠٠، بوزن ٤٠ إلى ١٠٠٪). تُعد النقطة ممطرة حين يبلغ المؤشر ٤٠ في ثالث أقوى قراءة من ثماني قراءات "
          "يومية (أو ثاني أقوى قراءة ليلية). والانتشار نسبة مساحة المملكة فوق هذه العتبة، والقلب متوسط المؤشر في أقوى "
          "عُشر من المساحة. والتراكم هو أقصى قراءة لكل نقطة حتى ذلك اليوم. والمرجع موجة ١٠ نوفمبر، أقوى موجة واسعة في "
          "سجلنا، بالطريقة نفسها. ضُبطت العتبة على ١٠-١٨ نوفمبر ٢٠٢٦ بأمطار الأقمار الصناعية.")


def s_maps(C, out_dir):
    import report5 as R5
    s = R5.s_maps(C, out_dir)
    blocks = []
    for b in s["blocks"]:
        if b.get("note", "").startswith("من قراءتنا للصورة الكبرى"):
            blocks.append({"note": "خرائط مؤشر مركب لا كميات أمطار بالملليمتر، ولا تدخلها أمطار النماذج."})
            continue
        if b.get("note"):
            b = dict(b, note=b["note"].replace("قلبها", "قلب الموجة").replace("التراكم", "تراكم المؤشر", 1))
        blocks.append(b)
    if C.get("wmaps"):
        blocks.append({"note": METHOD})
    return sec(HEAD[4], "maps", blocks)


# ------------------------------------------------------------------ 6. what could change the forecast
def factors(C, full):
    """1-3 decisive factors: [factor, expected state, base, alternative, effect]"""
    import report5 as R5
    out = []
    w = C.get("nw")
    J = C.get("jm") or (R5._jm_hours(C) if w else None)
    if w and J and J["meet"]:
        cvh = [x for x in J["meet"] if "cv" in x[2]]
        rh = max(x[3] for x in J["meet"])
        if cvh:
            out.append(["تصادم الرياح السطحية أمام جدة", f"يتشكل {R5._hours_w(cvh)} مع رطوبة ٧٠٠ حتى {ar(rh)}٪",
                        "يثبت التصادم فيمتد المطر من الساحل إلى جدة ومكة", "يتأخر أو ينزاح إلى البحر",
                        "يبقى القلب بحريًا بين ينبع ورابغ، ويقل المطر على جدة ومكة"])
        else:
            out.append(["الصعود عند ٥٠٠ فوق جدة ومكة", f"{R5._hours_w(J['meet'])} مع رطوبة حتى {ar(rh)}٪",
                        "يثبت الصعود في ساعات الرطوبة فيمتد المطر إلى جدة ومكة", "يضعف الصعود",
                        "يبقى القلب بحريًا"])
    nb = C.get("nb")
    if w and nb:
        lon = nb.get("lon_max")
        out.append(["طرف الأخدود والمرتفع الشرقي",
                    ("الأخدود محجوز غرب البحر الأحمر" if nb.get("blocked") else "الأخدود يتقدم شرقًا")
                    + (f" عند خط الطول {ar(int(lon))}°" if lon else ""),
                    "يعمل الأخدود أمام محوره على البحر والساحل الشمالي الغربي",
                    "يضعف المرتفع فوق إيران فيتقدم الأخدود شرقًا" if nb.get("blocked") else "يشتد المرتفع فينكسر الأخدود شمالًا",
                    "يتسع المطر نحو الحجاز ووسط المملكة" if nb.get("blocked") else "يقل المطر جنوبًا ويبقى في الشمال"])
    an = C.get("an") or C["st"].get("analogs") or {}
    if w and an.get("rh") is not None:
        out.append(["الرطوبة عند ٧٠٠ هكتوباسكال غرب المملكة", f"{ar(int(an['rh']))}٪ في توقع الأوروبي",
                    "تبقى قريبة من عتبة الحالات الغزيرة المشابهة (٤٥٪)", "تجف الطبقة الوسطى",
                    "تقل الغزارة وتبقى زخات متفرقة قصيرة العمر"])
    try:            # a tropical system nearing the Peninsula leads the decisive factors
        import tropic
        r_ = tropic.factor_row(C["st"].get("tc"))
        if r_:
            out.insert(0, r_)
    except Exception as e:  # noqa: BLE001
        print("report6: tropical factor failed:", repr(e), flush=True)
    if not out:
        out.append(["عودة الرطوبة مع أخدود قادم", "لا موجة قريبة", "يستمر الاستقرار", "يتقدم أخدود من الشمال الغربي مع رطوبة البحر الأحمر",
                    "تعود الزخات إلى الحجاز والشمال الغربي"])
    return out[:3]


def s_change(C, full):
    B = [{"table": {"head": ["العامل الحاسم", "الوضع المتوقع", "السيناريو الأساسي", "السيناريو البديل", "الأثر"],
                    "rows": factors(C, full)}}]
    wav = _full_sec(full, "waves")
    t = _table_with(wav, "السيناريو")
    if t:
        B.append({"h": "السيناريوهات"})
        B.append(t)
    return sec(HEAD[5], "change", B)


# ------------------------------------------------------------------ 7. verification
def obs_blocks(C, out_dir):
    """the rain observed on the day that just ended: one picture, map and the five wettest places (obsday.py)"""
    import obsday
    d = C["day0"] - timedelta(days=1)
    r = obsday.run(d, out_dir)
    C["st"]["obsday"] = r
    if not r:
        return [{"h": f"المطر المرصود يوم {ar_date(d)}"},
                {"p": "لم تنشر ملفات المطر المرصود بالأقمار الصناعية لهذا اليوم بعد، فتُضاف الخريطة في التحديث القادم."}]
    from datetime import datetime as _dt
    return [{"h": f"المطر المرصود يوم {ar_date(d)}"}, {"img": r["img"], "v": _dt.utcnow().strftime("%Y%m%d%H%M%S"),
            "alt": "المطر المرصود"}, {"note": obs_text(d, r)}]


def obs_text(d, r):
    """the caption of the observed rain picture; the whole day once its last 3-hour file is out (obsday.patch)"""
    h1 = (int(r["window"][1][11:13]) + 3) % 24
    till = ("إلى منتصف الليل" if h1 == 0 else
            f"حتى الساعة {ar(h1 % 12 or 12)} {'صباحًا' if h1 < 12 else 'مساءً'}، ويكتمل اليوم في الخريطة بعد منتصف الليل")
    top = r["top"]
    t = (f"المطر الذي نزل على المملكة يوم {ar_date(d)} من منتصف الليل {till} بتوقيت مكة، بتقدير الأقمار الصناعية "
         f"(بيرسيان الآني، دقة أربعة كيلومترات)، وغطى ملم فأكثر {R2.cover_pct(r['cover'])} من مساحة المملكة.")
    if top:
        t += f" وأغزر المواقع {top[0]['name']} في {top[0]['region']}، وجدولها في الخريطة."
    else:
        t += " ولم يُرصد مطر يبلغ ملمًا في أي موضع."
    return t


def s_verif(C, out_dir):
    import verif
    vl = verif.load(out_dir) if out_dir else {"fc": {}, "obs": {}}
    a, b, c, d_, days = verif.table(vl)
    n = a + b + c
    B = []
    try:     # Fahad 29 Nov 2026: the observed rain of the day, at midnight with the report
        if out_dir:
            B += obs_blocks(C, out_dir)
    except Exception as e:  # noqa: BLE001
        print("observed rain map not written:", repr(e), flush=True)
    first = min(vl["fc"]) if vl.get("fc") else None
    t = ("يُحفظ حكم كل ليلة على المناطق الثلاث عشرة" + (f" منذ {ar_date(date.fromisoformat(first), weekday=False)}" if first else "")
         + "، ويُقارن بأمطار الأقمار الصناعية (بيرسيان الآني، بالأشعة تحت الحمراء، وهي تقلل من عواصف الجبال الصغيرة) بعد "
         "يومين من كل يوم. الحدث: حكم «متوسطة» فأكثر، ورصد ملم فأكثر على ٢٪ من مساحة المنطقة. ")
    if days == 0:
        t += "ولم يكتمل رصد أي يوم بعد، فلا تُحسب مقاييس الأداء."
    elif n < verif.MIN_EVENTS:
        t += (f"واكتمل رصد {ar(days)} {'يوم' if days == 1 or days > 10 else 'أيام'} فيها {ar(n)} حالة مطر توقعًا أو رصدًا، "
              f"وهي دون {ar(verif.MIN_EVENTS)} حالة، فلا تُحسب منها المقاييس بعد.")
    B.append({"p": t})
    if days and n >= verif.MIN_EVENTS:
        pod, far, csi, bias = a / max(a + c, 1), b / max(a + b, 1), a / max(n, 1), (a + b) / max(a + c, 1)
        B.append({"table": {"head": ["المقياس", "القيمة", "معناه"], "rows": [
            ["نسبة الاكتشاف", f"{ar(int(round(100 * pod)))}٪", "من الحالات الممطرة التي توقعناها"],
            ["نسبة الإنذار الكاذب", f"{ar(int(round(100 * far)))}٪", "من توقعاتنا التي لم تمطر"],
            ["مؤشر النجاح الحرج", f"{ar(int(round(100 * csi)))}٪", "الإصابات من مجموع الإصابات والأخطاء"],
            ["الانحياز", R2.n1(bias), "فوق ١ يعني توقعًا زائدًا، ودونه توقعًا ناقصًا"]]}})
        B.append({"note": f"الفترة: {count_ar(days, 'يوم', 'أيام', 'يومًا', 'يومان')}، {count_ar(n, 'حالة', 'حالات', 'حالة', 'حالتان')}. مقياس المهارة الجزئية لا يُحسب بعد لأنه يحتاج حقل رصد "
                          "شبكيًا يقارن بحقل التوقع، وسيُضاف حين يُحفظ حقل الرصد اليومي."})
    else:
        B.append({"note": "مقياس المهارة الجزئية لا يُحسب بعد: يحتاج حقل رصد شبكيًا مع عينة كافية."})
    try:
        B += zone_verif(verif, out_dir)
    except Exception as e:  # noqa: BLE001
        print("zone verification not written:", repr(e), flush=True)
    q = C["st"].get("qpf_cmp") or {}
    if q.get("d") == C["day0"].isoformat() and q.get("models"):
        parts = []
        for m, nm in (("ec", "الأوروبي"), ("gfs", "جي إف إس")):
            x = q["models"].get(m)
            if x and not parts:
                parts.append(f"{nm}: اتفاق على {ar(len(x['both']))}، وانفردت قراءتنا بـ{ar(len(x['ours_only']))}، "
                             f"وانفرد النموذج بـ{ar(len(x['model_only']))}")
            elif x:  # second model in other words, so equal counts never repeat a 6-word run (3 Dec 2026 block)
                z_ = lambda n, w: f"و{ar(n)} {w}" if n else f"ولا شيء {w}"  # noqa: E731
                parts.append(f"{nm}: {ar(len(x['both']))} مشتركة، {z_(len(x['ours_only']), 'لقراءتنا وحدها')}، "
                             f"{z_(len(x['model_only']), 'له وحده')}")
        if parts:
            B.append({"p": "سجل الاستقلالية: بعد تثبيت توقع اليوم من المكونات قورنت مناطقه الثلاثون بمطر النموذجين، ولم "
                           "يُعدَّل التوقع بها؛ " + "؛ و".join(parts) + ". ويُحفظ السجل لتقييم استقلالية التحليل بعد الرصد."})
    return sec(HEAD[6], "verif", B)


LEAD_W = {0: "اليوم نفسه", 1: "قبل يوم", 2: "قبل يومين"}


def zone_verif(verif, out_dir):
    """the blocks of the 3-hourly zone log (verif.zone_scores; Fahad 29 Nov 2026): one paragraph while the sample is
    small, then the scores by lead, what each call word turned into, the timing and the night share"""
    vl = verif.merge_seed(verif.load(out_dir) if out_dir else {"fc": {}, "obs": {}})
    sc = verif.zone_scores(vl)
    s0 = sc[0]
    n0 = s0["a"] + s0["b"] + s0["c"]
    t = ("وسجل المناطق بالساعات: يُحفظ حكم المحرك على كل منطقة من مناطق التحليل الثلاثين، برًا وساحلًا وبحرًا، لليوم "
         "وما بعده بيوم ويومين، بقراءاته الثماني كل ثلاث ساعات، ويقابله مطر الأقمار الصناعية في الساعات الثلاث نفسها. "
         "والحدث هنا: حكم «مرجح» أو «متوقع»، ورصد ملم فأكثر على ٢٪ من مساحة المنطقة في يومها.")
    if s0["hind"]:
        t += (f" ومن أيام العينة {ar(s0['hind'])} يومًا أعيد بناؤها من تشغيلات الأمريكي المحفوظة، كما كانت ليلتها، "
              "لتبدأ العينة كبيرة.")
    out = [{"p": t}]
    if n0 < verif.MIN_EVENTS:
        out.append({"note": f"اكتمل في سجل المناطق {ar(s0['days'])} يومًا فيها {ar(n0)} حالة مطر، والمقاييس تنتظر "
                            f"{ar(verif.MIN_EVENTS)} حالة."})
        return out
    rows = []
    for k, s in sc.items():
        n = s["a"] + s["b"] + s["c"]
        if n < verif.MIN_EVENTS:
            continue
        rows.append([LEAD_W[k], f"{ar(verif.pct(s['a'], s['a'] + s['c']))}٪", f"{ar(verif.pct(s['b'], s['a'] + s['b']))}٪",
                     f"{ar(verif.pct(s['a'], n))}٪", R2.n1((s["a"] + s["b"]) / max(s["a"] + s["c"], 1)), ar(s["days"])])
    out.append({"table": {"head": ["التوقع", "نسبة الاكتشاف", "الإنذار الكاذب", "النجاح الحرج", "الانحياز", "الأيام"],
                          "rows": rows}})
    rel = []
    for c in (3, 2, 1, 0):
        x = s0["rel"][c]
        if x[0]:
            rel.append([verif.CALL_NAME[c], ar(x[0]), f"{ar(verif.pct(x[1], x[0]))}٪"])
    out.append({"table": {"head": ["حكم اليوم نفسه", "مناطق وأيام", "أمطرت فعلًا"], "rows": rel}})
    tm, nt = s0["time"], s0["night"]
    words = []
    if tm[0]:
        words.append(f"وقعت ذروة المطر المرصود في حدود ثلاث ساعات من الذروة المتوقعة في {ar(verif.pct(tm[1], tm[0]))}٪ "
                     f"من الإصابات ({ar(tm[0])})")
    if nt[0]:
        words.append(f"وهطل {ar(verif.pct(nt[1], nt[0]))}٪ من قراءات المطر المرصودة ليلًا بين التاسعة مساءً والسادسة صباحًا")
    if words:
        out.append({"note": "، ".join(words) + ". ومطر الأقمار بالأشعة تحت الحمراء يقلل من خلايا الجبال الصغيرة."})
    return out


def qpf_log(C, out_dir):
    """the model rain of today read AFTER the forecast is fixed (charter part 6): zones we call against the zones each
    model wets with 1 mm; saved to st["qpf_cmp"] and reports/qpf_cmp_YYYYMMDD.json; the call is never changed"""
    import engine as E
    import qpf
    st = C["st"]
    cy = str(st.get("cycle") or "")
    if len(cy) != 10:
        return None
    d = C["day0"]
    a, b = qpf.end_utc(d - timedelta(days=1)), qpf.end_utc(d)
    F = qpf.fetch(cy, sorted({qpf.fh_of(cy, a), qpf.fh_of(cy, b)}))
    la, lo, _, _ = qpf._grid()
    fields = {m: F[m][qpf.fh_of(cy, b)] - F[m][qpf.fh_of(cy, a)] for m in F
              if qpf.fh_of(cy, a) in F[m] and qpf.fh_of(cy, b) in F[m]}
    if not fields:
        return None
    ours = [z["zone"] for z in C.get("e0") or [] if z["call"]]
    res = {"d": d.isoformat(), "cycle": cy, "ours": ours, "models": E.qpf_compare(ours, fields, la, lo)}
    st["qpf_cmp"] = res
    if out_dir:
        rd = os.path.join(out_dir, "reports")
        os.makedirs(rd, exist_ok=True)
        json.dump(res, open(os.path.join(rd, "qpf_cmp_" + d.strftime("%Y%m%d") + ".json"), "w"), ensure_ascii=False)
    return res


# ------------------------------------------------------------------ build
def _dominant(C, full):
    dyn = _full_sec(full, "dyn")
    p = next((b["p"] for b in (dyn or {}).get("blocks") or [] if (b.get("p") or "").startswith(("تظهر", "يظهر", "أخدود", "لا أخدود"))), "")
    p = _clean(p).split(":")[0].removeprefix("تظهر ملامح ").removeprefix("يظهر ").rstrip(".")
    return p


def build(rep, st, out_dir=None):
    import engine as E
    import report4 as R4
    import report5 as R5
    out_dir = out_dir or R4.OUT_DIR
    try:
        import reportcheck
        reportcheck.OUT_DIR = out_dir
    except Exception:  # noqa: BLE001
        pass
    full = R4.build(rep, st)
    full.pop("layout", None)
    C = R4.LAST_C
    try:
        import reportcheck
        st["analysis_check"] = {"errors": reportcheck.check(full, st)}
    except Exception as e:  # noqa: BLE001
        st["analysis_check"] = {"errors": [f"internal auditor crashed: {e!r}"]}
    if out_dir:
        try:
            rd = os.path.join(out_dir, "reports")
            os.makedirs(rd, exist_ok=True)
            json.dump(full, open(os.path.join(rd, "analysis_" + C["day0"].strftime("%Y%m%d") + ".json"), "w"),
                      ensure_ascii=False)
        except Exception as e:  # noqa: BLE001
            print("report6: internal analysis not saved:", repr(e), flush=True)
    # the engine's reading of today, zone by zone (independent of any model rain)
    try:
        C["e0"] = E.day_read(st, C["day0"], C["day0"])
    except Exception as e:  # noqa: BLE001
        print("report6: engine failed:", repr(e), flush=True)
        C["e0"] = []
    try:
        C["dom"] = _dominant(C, full)
    except Exception:  # noqa: BLE001
        C["dom"] = ""
    C["_drv_list"] = None
    # the running wave (Fahad 29 Nov 2026, 07:38: «خلاص اليوم بدأت موجتنا تتحول للخلاصة وتقرير اليوم. أقرب موجة خصب
    # قادمة تبحث عن غير هذه الموجة»): a wave that has started goes to section 1; section 2 looks for the next one
    w0 = C.get("nw")
    C["cw"] = w0 if w0 and w0["start"] <= C["day0"] <= w0["end"] else None
    if C["cw"]:
        after = [x for x in C.get("wl") or [] if x["start"] > C["cw"]["end"]]
        C["nw"] = next((x for x in after if not x.get("sign")), None)
        C["nsign"] = next((x for x in after if x.get("sign") and not x.get("glimpse")), None)
    # every wave to the end of the range; the section's focus is the STRONGEST fertile wave, not only the nearest
    # (Fahad 29 Nov 2026, 20:19); a placeholder for today's own spell («cur») stays as it was
    C["wall"] = [x for x in C.get("wl") or [] if not x.get("cur") and x is not C["cw"]
                 and (not C["cw"] or x["start"] > C["cw"]["end"])]
    fert = [x for x in C["wall"] if not x.get("sign")]
    C["nw_near"] = C.get("nw")
    # the strongest wave takes the focus only inside FOCUS_DAYS (daily report charter, Fahad 3 Dec 2026: «ركز على
    # الموجات ذات القيمة التنبؤية»): a two-week-out wave with every confidence low stays a row of the waves table
    near = [x for x in fert if (x["start"] - C["day0"]).days <= FOCUS_DAYS]
    if near and C.get("nw") is not None and not C["nw"].get("cur"):
        best = max(near, key=lambda x: (x.get("top") or 0, x.get("cover") or 0))
        if (best.get("top") or 0) >= (C["nw"].get("top") or 0) + 0.3:
            C["nw"] = best
    out = []
    def _on_running(f):
        """the maps and the decisive factors follow the running wave when there is one"""
        def g(c):
            if not c.get("cw"):
                return f(c)
            keep, kj = c.get("nw"), c.pop("jm", None)
            c["nw"] = c["cw"]
            try:
                return f(c)
            finally:
                c["nw"] = keep
                if kj is not None:
                    c["jm"] = kj
        return g

    plan = (s_today, s_wave, lambda c: s_syn(c, full), s_ind, _on_running(lambda c: s_maps(c, out_dir)),
            _on_running(lambda c: s_change(c, full)), None)
    for k, f in enumerate(plan):
        if f is None:
            break
        try:
            out.append(f(C))
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("report6: section failed:", HEAD[k], repr(e), flush=True)
            out.append(sec(HEAD[k], "error", [{"p": "تعذّر بناء هذا القسم الليلة، وسيُعاد بناؤه في التحديث القادم."}]))
    # the model rain only now, after the forecast is fixed
    try:
        if os.environ.get("QPF_LOG", "1") == "1":
            qpf_log(C, out_dir)
    except Exception as e:  # noqa: BLE001
        print("report6: model rain comparison not made:", repr(e), flush=True)
    try:
        out.append(s_verif(C, out_dir))
    except Exception as e:  # noqa: BLE001
        print("report6: verification failed:", repr(e), flush=True)
        out.append(sec(HEAD[6], "verif", [{"p": "تعذّر قراءة سجل التحقق الليلة."}]))
    for k, x in enumerate(out):
        x["heading"] = f"{D[k]}. {x['heading']}"
    new = dict(rep)
    new.update({"v": 2, "layout": LAYOUT, "brand": R2.BRAND, "credit": R2.CREDIT, "date": ar_date(C["day0"]),
                "sections": out, "changed": bool(R5._change(C)), "cycle": st.get("cycle")})
    if C.get("ew"):
        new["engine"] = {"S": C["ew"]["S"], "grade": C["ew"]["grade"], "comp": {k: round(v, 2) for k, v in C["ew"]["comp"].items()},
                         "core": {k: C["ew"]["core"][k] for k in ("zone", "d", "S")}, "called": C["ew"]["called"]}
    new["words"] = R5.report_words(new)
    st.pop("qpf", None)
    return new
