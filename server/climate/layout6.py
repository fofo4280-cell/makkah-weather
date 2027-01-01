"""The six-section nightly report (Fahad 17 Dec 2026, thread «مراجعة التقرير واقتراح صيغة جديدة»: «عدل التقرير من الان
وانشره»; the preview he approved). Built by report8.build from the same readings as the four-section layout 8, which it
replaces on the page:

  ١ خلاصة اليوم        his 4 Dec model in prose: الوضع الراهن / العوامل الجوية / الحرارة / التقييم النهائي; no per-region
                        list (the table carries it), then the glimpses
  ٢ أين تمطر اليوم      four columns (region | places | time | rain and its cause), south-west first, a town never in two
                        rows, the verification record once under the table
  ٣ مكة وما حولها       towns with the same day in ONE line, Taif with its peaks, one line of highs and lows
  ٤ الأخاديد القادمة     one row per trough: arrives, the high against it, moisture, expected effect; the analog record
  ٥ نافذة الخصب القادمة  the answer, why (bullets), the core's motion
  ٦ الموجة الباردة       dates + cause, the start by region, frost, the map, the confidence with its reason, snow

Every builder takes a small context dict X so the layout can be rebuilt from a saved mjo.json (test_layout6.py):
  X = {st, d0, rows, src, trough (today's trough phrase or None), reach (regions it acts on), cw (fertile wave today
       or None), glimpses (list), wglimpses (window one-day chances), th (thermalreport.read), nw (nextwin dict),
       trop (fluent.tropical paragraph), towns (fluent.cities lines), coldtoday (report8._cold_today), cold (dict from
       report8.s_coldplain pieces)}
"""
import re
from datetime import date, timedelta

from report2 import ar, jl, sec, ar_date

HEAD = ("خلاصة اليوم", "أين تمطر اليوم", "مكة وما حولها", "الأخاديد القادمة", "نافذة الخصب القادمة", "الموجة الباردة")
HEAD_HOT = "الموجة الحارة"
KIND = ("today", "rain", "cities", "troughs", "wave", "thermal")
AR_DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")

# south-west first, then the west, the north, the centre and the east (the order of the approved preview)
ORDER = ("جازان", "الباحة", "مكة المكرمة", "عسير", "نجران", "المدينة المنورة", "تبوك", "الجوف", "الحدود الشمالية",
         "حائل", "القصيم", "الرياض", "الشرقية")
SOUTH = ("جازان", "نجران", "عسير", "الباحة", "مكة المكرمة")
# governorates that a region row of another region must not repeat (17 Dec: «بيشة ورنية» under Asir while Ranyah sits
# in the Makkah row; Ranyah, Turabah and Al-Khurmah are Makkah region)
TOWN_REG = {"رنية": "مكة المكرمة", "تربة": "مكة المكرمة", "الخرمة": "مكة المكرمة", "الطائف": "مكة المكرمة",
            "ميسان": "مكة المكرمة", "أضم": "مكة المكرمة", "الليث": "مكة المكرمة", "القنفذة": "مكة المكرمة",
            "بيشة": "عسير", "تثليث": "عسير", "النماص": "عسير", "محايل": "عسير", "بلقرن": "عسير",
            "بلجرشي": "الباحة", "المندق": "الباحة", "المخواة": "الباحة", "قلوة": "الباحة",
            "تيماء": "تبوك", "الوجه": "تبوك", "ضباء": "تبوك", "حقل": "تبوك", "أملج": "تبوك",
            "العلا": "المدينة المنورة", "ينبع": "المدينة المنورة", "خيبر": "المدينة المنورة",
            "طبرجل": "الجوف", "القريات": "الجوف", "دومة الجندل": "الجوف",
            "طريف": "الحدود الشمالية", "رفحاء": "الحدود الشمالية", "عرعر": "الحدود الشمالية",
            "الزلفي": "الرياض", "المجمعة": "الرياض", "شقراء": "الرياض", "الدوادمي": "الرياض"}
# the cause in short plain words (report8.mech_class -> table cell)
CAUSE = {"الحمل الحراري": "تسخين النهار",
         "الحمل الحراري التضاريسي": "سحب تتولد فوق الجبال",
         "الأخدود البارد القادم من الشمال": "الأخدود البارد القادم من الشمال",
         "الحمل الحراري مع الأخدود البارد معًا": "تسخين النهار مع الأخدود البارد",
         "هطول طبقي فوق طبقة رطبة": "سحب طبقية",
         "خلايا بحرية ليلية": "خلايا تتولد فوق البحر ليلًا",
         "نموذجنا وحده، والمكونات لا تفسره": "يظهره نموذجنا وحده"}
CONV = ("الحمل الحراري", "الحمل الحراري التضاريسي")
DIG = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def dm(d):
    """«٨ يناير»"""
    return ar_date(_d(d), weekday=False)


def wd(d):
    """«الجمعة ١٨ ديسمبر»"""
    return ar_date(_d(d))


def rel_day(d, d0):
    k = (_d(d) - d0).days
    return "اليوم" if k == 0 else "غدًا " + AR_DAYS[_d(d).weekday()] if k == 1 else wd(d)


def _mech_class(m):
    import report8 as R8
    return R8.mech_class(m)


def _level(t):
    """the grade word and the kind without it: «زخات خفيفة متوقعة» -> («زخات خفيفة», «متوقعة»)"""
    m = re.search(r"\s*(متوقعة|مرجحة|متوقع|مرجح)$", t.strip())
    if not m:
        return t.strip(), ""
    return t.strip()[:m.start()].strip(), m.group(1)


def _agree(kind, lv):
    """the grade agrees with the noun (17 Dec: «مطر خفيف متوقعة» was wrong)"""
    if not lv:
        return ""
    base = lv.removesuffix("ة")
    fem = kind.startswith(("زخات", "أمطار", "عواصف", "رشات", "خلايا"))
    return base + "ة" if fem else base


def _share(r):
    m = re.search(r"يبلل ([٠-٩0-9]+)٪", str(r[5]) if len(r) > 5 else "")
    return int(m.group(1).translate(DIG)) if m else None


def _rate(r):
    m = re.search(r"تحقق مثله ([٠-٩0-9]+)٪ من ([٠-٩0-9]+) حالة", str(r[5]) if len(r) > 5 else "")
    return (m.group(1), m.group(2)) if m else None


def _grades(r):
    """[(grade word, places)] of a row our model alone calls, strongest first; None when all its places share one grade"""
    import report8 as R8
    g = R8.GRADES.get(r[0]) or {}
    by = {}
    for x in [x.strip() for x in re.split(r"،|\sو(?=\S)", str(r[1])) if x.strip()]:
        x = x if x in g else x.removeprefix("و")
        if x in g:
            by.setdefault(g[x][0].split()[-1], []).append(x)
    by = [(w, by[w]) for w in ("غزيرة", "متوسطة", "خفيفة") if w in by]
    return by if len(by) > 1 else None


def tidy_rows(rows):
    """rows sorted south-west first, a governorate kept only in its own region's row"""
    rows = sorted([list(r) for r in rows or []], key=lambda r: ORDER.index(r[0]) if r[0] in ORDER else 99)
    regs = {r[0] for r in rows}
    for r in rows:
        toks = [x.strip() for x in re.split(r"،|\sو(?=\S)", str(r[1])) if x.strip()]
        keep = []
        for x in toks:
            home = next((v for k, v in TOWN_REG.items() if x == k or x.endswith(" " + k) or x.startswith(k + " ")), None)
            if home and home != r[0] and home in regs:
                continue
            keep.append(x)
        r[1] = jl(keep) if keep else r[1]
    return rows


# ------------------------------------------------------------------ ١ the summary
def s_today(X):
    d0, rows = X["d0"], X["rows"]
    B = []
    if X.get("note"):
        B.append({"note": X["note"]})
    B.append({"h": f"الخلاصة الجوية | {ar_date(d0)} {ar(d0.year)}"})
    conv, strat, other = [], [], []
    heavy = False
    for r in rows:
        c = _mech_class(r[4])
        heavy = heavy or "غزير" in r[3]
        (conv if c in CONV else strat if c == "هطول طبقي فوق طبقة رطبة" else other).append(r)
    # الوضع الراهن
    if not rows:
        now = "يوم مستقر بلا أمطار تُذكر على المملكة."
    else:
        wide = heavy or sum(1 for r in rows if (_share(r) or 0) >= 10) >= 4
        light = all("خفيف" in r[3] for r in rows)
        now = ("يوم ممطر على مساحة واسعة." if wide else "يوم قليل المطر بلا حالة واسعة." if light
               else "أمطار متفرقة بلا حالة واسعة.")
        parts = []
        if conv:
            k = "زخات خفيفة متفرقة" if all("خفيف" in r[3] for r in conv) else "زخات"
            parts.append(f"{k} على {jl([r[0] for r in conv])} من سحب تتولد فوق الجبال وتسخين النهار")
        if strat:
            k = "مطر خفيف متقطع" if all("خفيف" in r[3] for r in strat) else "مطر"
            parts.append(f"{k} على {jl([r[0] for r in strat])} من سحب طبقية")
        for r in other:
            gr = _grades(r)
            kind = (f"أمطار متفاوتة على {r[0]}، {gr[0][0]} على {jl(gr[0][1])} و{gr[-1][0]} على {jl(gr[-1][1])}" if gr
                    else f"{_level(r[3])[0]} على {r[0]}")
            parts.append(f"{kind}، {CAUSE.get(_mech_class(r[4]), 'سببها ' + _mech_class(r[4]))}")
        if parts:
            now += " " + "، و".join(parts) + "."
    if X.get("cw"):
        w = X["cw"]
        now += (" واليوم أول يوم من موجة الخصب" if _d(w["start"]) == d0 else " واليوم ضمن موجة الخصب") \
            + f"، وتستمر حتى {dm(w['end'])}."
    B.append({"p": "الوضع الراهن: " + now})
    # العوامل الجوية: the main factor first, then why the case stays as it is
    f = []
    tr, reach = X.get("trough"), X.get("reach") or []
    south_conv = [r[0] for r in conv if r[0] in SOUTH]
    if tr:
        t = f"العامل الأبرز {tr}"
        t += f"، ويؤثر على {jl(reach)}" if reach else "، ولا يبلغ أثره منطقة بعينها اليوم"
        hi = X.get("high")
        if south_conv and not any(x in SOUTH for x in reach):
            t += "، ولا يصل إلى الجنوب الغربي" + (f"، إذ يحصره مرتفع فوق {hi}" if hi else "")
        f.append(t + ".")
        if south_conv:
            f.append("ومطر الجبال من تسخين النهار وحده، فيبقى " + ("خفيفًا قصيرًا" if all("خفيف" in r[3] for r in conv)
                                                              else "محليًا") + " ولا يتسع إلا بموجة رطوبة أعلى من الحالية.")
    elif conv:
        f.append("العامل الأبرز تسخين النهار فوق المرتفعات، بلا أخدود يسنده، فيبقى المطر محليًا قصيرًا.")
    elif rows:
        f.append("لا أخدود مؤثر اليوم، والمطر من طبقة رطبة قليلة السماكة.")
    else:
        f.append("لا أخدود مؤثر ولا رطوبة كافية لتكوين السحب الممطرة.")
    B.append({"p": "العوامل الجوية: " + " ".join(f)})
    # الحرارة
    t = X.get("coldtoday") or ""
    th = X.get("th") or {}
    if th.get("kind") and th.get("a"):
        a = _d(th["a"])
        word = ("موجة باردة" if th.get("wave") else "اندفاع بارد") if th["kind"] == "cold" else \
            ("موجة حارة" if th.get("wave") else "ارتفاع حراري")
        end = _d(th.get("b") if th.get("wave") else (th.get("end") or th["a"]))
        frost = X.get("frost")
        if a == d0 + timedelta(days=1):
            t += f" وغدًا {AR_DAYS[a.weekday()]} تبدأ {word}" + (" قوية" if th.get("sev", 0) >= 2 else "") \
                 + f" حتى {dm(end)}" + (" مع صقيع على مدن الشمال" if frost else "") + " (القسم السادس)."
        elif a == d0:
            t += f" واليوم أول يوم من {word} تستمر حتى {dm(end)} (القسم السادس)."
        elif a < d0 <= end:
            t += f" واليوم ضمن {word} تستمر حتى {dm(end)} (القسم السادس)."
        elif (a - d0).days <= 7:
            t += f" وتبدأ {word} {wd(a)} (القسم السادس)."
    if t.strip():
        B.append({"p": "الحرارة: " + t.strip()})
    # التقييم النهائي
    nw = X.get("nw") or {}
    if not rows:
        v = "يوم مستقر"
    elif heavy:
        v = "يوم ممطر يستحق المتابعة"
    elif conv and not strat:
        v = "يوم هادئ إلا من زخات جبلية خفيفة" if all("خفيف" in r[3] for r in conv) else "زخات جبلية محلية"
    else:
        v = "يوم هادئ إلا من أمطار خفيفة متفرقة" if all("خفيف" in r[3] for r in rows) else "أمطار متفرقة"
    if nw.get("state") == "now":
        v += "، ونحن داخل نافذة خصب" + (f" حتى {dm(nw['b'])}" if nw.get("b") else "")
    elif nw.get("a"):
        v += f"، ولا نافذة خصب قبل نحو {dm(nw['a'])}"
    else:
        v += "، ولا نافذة خصب في مدى التوقع"
    case = X.get("case")
    if case and nw.get("state") != "now":      # the case of section 4 comes first, the window after it
        v = v.split("، ولا نافذة خصب")[0] \
            + (f"، والحالة الساحلية مستمرة حتى {dm(case['b'])}" if case["state"] == "on" else
               f"، والحالة الساحلية القادمة تبدأ {dm(case['a'])}") \
            + (f" وذروتها قرابة {dm(case['peak'])}" if case["a"] != case["b"] else "") \
            + (f"، أما نافذة الخصب الأوسع فنحو {dm(nw['a'])}" if nw.get("a") else "")
    B.append({"p": "التقييم النهائي: " + v + "."})
    g = X.get("glimpses") or []
    if g:
        B.append({"p": "لمحات:"})
        B.append({"ul": g})
    return sec(HEAD[0], KIND[0], B)


# ------------------------------------------------------------------ ٢ the rain table
def s_table(X):
    rows, src = X["rows"], X.get("src")
    if not rows:
        t = ("لا يُظهر نموذجنا ٣ كم مطرًا يُذكر على أي منطقة اليوم." if src == "ours" else
             "لا يُظهر النموذج الأمريكي مطرًا يُذكر على أي منطقة اليوم (مؤقت حتى يكتمل نموذجنا)." if src == "gfs"
             else "لا توجد اليوم أماكن بمطر مرجح أو متوقع.")
        return sec(HEAD[1], KIND[1], [{"p": t}])
    body, rates = [], {}
    for r in rows:
        kind, lv = _level(r[3])
        gr, places = _grades(r), r[1]
        if gr:       # each place with its own grade
            kind = f"أمطار {gr[-1][0]} إلى {gr[0][0]}"
            places = "، و".join(f"{jl(ps)} ({w})" for w, ps in gr)
        cell = f"{kind}، {_agree(kind, lv)}" if lv else kind
        sh = _share(r)
        if sh is not None and src == "ours":
            cell += f" على {ar(sh)}٪ من المنطقة"
        cell += "؛ " + CAUSE.get(_mech_class(r[4]), _mech_class(r[4]))
        body.append([r[0], places, r[2], cell])
        rt = _rate(r)
        if rt:
            rates.setdefault(rt, []).append(r[0])
    B = [{"table": {"head": ["المنطقة", "الأماكن", "الوقت", "المطر وسببه"], "rows": body}}]
    if src == "gfs":
        B.append({"note": "الجدول مؤقت من النموذج الأمريكي (دقة ٢٥ كم) حتى يكتمل تشغيل نموذجنا ٣ كم الليلة، ثم يُعاد بناؤه منه."})
    elif src == "ours":
        t = "لا تُذكر منطقة إلا إذا أظهر نموذجنا ٣ كم المطر فيها."
        if rates:
            rs = sorted(rates.items(), key=lambda kv: -len(kv[1]))
            parts = []
            for k, ((p, n), regs) in enumerate(rs):
                s_ = f"{p}٪ من {n} حالة"
                if len(rs) > 1 and k > 0:
                    s_ += f" ({jl(regs)})"
                parts.append(s_)
            t += " وسجله: حين أظهر مطرًا بهذا القدر ثبت بالأقمار الصناعية في " + "، وفي ".join(parts) + "."
        B.append({"note": t})
    return sec(HEAD[1], KIND[1], B)


# ------------------------------------------------------------------ ٣ Makkah and around
TEMP = re.compile(r"؛ العظمى (\S+) والصغرى (\S+)\.$")
GUST = re.compile(r"(،? ?مع هبات تبلغ ([٠-٩]+) كم/س)")


def _soft(t):
    """drizzle in the towns' lines in plain words, without the banned grade word (17 Dec review)"""
    t = re.sub(r"ورذاذ محتمل ([^\s،]+)", r"ورذاذ خفيف ممكن \1 لا يُعد مطرًا", t)
    t = re.sub(r"ومطر خفيف محتمل ([^\s،]+)", r"ومطر خفيف ممكن \1", t)
    t = re.sub(r"(رذاذ|مطر خفيف) محتمل", r"\1 ممكن", t)
    return t


def s_cities(X):
    lines = X.get("towns") or []
    if not lines:
        return sec(HEAD[2], KIND[2], [{"p": "لم تُقرأ مدن مكة وما حولها الليلة."}])
    groups, temps, gusts, extra = [], [], [], {}
    for ln in lines:
        nm, _c, body = ln.partition(": ")
        m = TEMP.search(body)
        if m:
            temps.append((nm, m.group(1).rstrip("°"), m.group(2).rstrip("°")))
            body = body[:m.start()]
        g = GUST.search(body)
        if g:
            gusts.append((nm, g.group(2)))
            body = body.replace(g.group(1), "")
        if nm == "الطائف":          # Taif keeps its own line with its peaks
            groups.append([[nm], _soft(body).strip(" .")])
            continue
        same = next((gp for gp in groups if gp[1] == _soft(body).strip(" .") and "الطائف" not in gp[0]), None)
        if same:
            same[0].append(nm)
        else:
            groups.append([[nm], _soft(body).strip(" .")])
    B = []
    for names, body in groups:
        nm = jl([n.replace("مكة المكرمة", "مكة") for n in names]) if len(names) > 1 else names[0]
        t = f"{nm}: {body}."
        gs = [(n, v) for n, v in gusts if n in names]
        if gs:
            t += (f" وهبات تبلغ {gs[0][1]} كم/س." if len(names) == 1 else
                  " وهبات " + "، و".join(f"في {n} تبلغ {v} كم/س" for n, v in gs) + ".")
        B.append({"p": t})
    if temps:
        B.append({"p": "العظمى والصغرى: " + "، ".join(f"{n.replace('مكة المكرمة', 'مكة')} {a} و{b}" for n, a, b in temps)
                       + " درجة."})
    return sec(HEAD[2], KIND[2], B)


# ------------------------------------------------------------------ ٤ the coming troughs
def _moist(r):
    import troughhigh as TH
    up, dry = [], []
    for k in ("SW", "W", "C", "N"):
        x = (r.get("reg") or {}).get(k) or {}
        a = x.get("pwa")
        nm = TH.REG[k].split(" (")[0]
        if a is not None and a >= 1:
            up.append(nm)
        elif a is not None and a <= -1:
            dry.append(nm)
    if len(up) >= 2 or (up and not dry):
        t = "فوق المعتاد في " + jl(up)
        if dry:
            t += "، وأجف في " + jl(dry)
        return t, True
    if dry:
        return "أجف من المعتاد في " + jl(dry), False
    return "قريبة من المعتاد", False


def s_troughs(X):
    import troughhigh as TH
    d0, rows = X["d0"], X["rows"]
    T = [x for x in X["st"].get("troughhigh") or [] if _d(x["d"]) >= d0][:3]
    th = X.get("th") or {}
    # the coming case from the river and storm maps, named before it arrives (nextcase.py; Fahad 30 Dec 2026)
    case = [{"p": X["case"]["p"]}] if X.get("case") else []
    if not T:
        return sec(HEAD[3], KIND[3], case + [{"p": "لا أخدود مؤثر في الأيام العشرة القادمة."}])
    body = []
    for r in T:
        d = _d(r["d"])
        hi = TH.WNAMES.get(r.get("k500"))
        moist, wet = _moist(r)
        lead = (d - d0).days
        if lead == 0:
            st_ = [x[0] for x in rows if _mech_class(x[4]) in ("هطول طبقي فوق طبقة رطبة", "الأخدود البارد القادم من الشمال",
                                                              "الحمل الحراري مع الأخدود البارد معًا")]
            reach = X.get("reach") or []
            st_ = [x for x in st_ if x in reach] or st_      # its rain where its axis really acts first
            eff = f"مطر خفيف على {jl(st_)}" if st_ else "لا مطر يُذكر منه"
            if not any(x in SOUTH for x in reach):
                eff += "؛ لا يصل الجنوب الغربي"
        else:
            try:
                p, _sp, reg = TH.conf(r)
                top = [n for n, q in reg if q >= 0.5][:3]
                eff = ("حالة مطرية واسعة مرجحة" if p >= 0.6 else "مطر محدود ممكن" if p >= 0.3 or wet
                       else "لا مطر يُذكر منه") + (f" على {jl(top)}" if top and p >= 0.3 else "")
            except Exception:  # noqa: BLE001
                eff = "مطر محدود ممكن" if wet else "لا مطر يُذكر منه"
        if th.get("kind") == "cold" and th.get("a") and 0 <= (_d(th["a"]) - d).days <= 1:
            eff += ("، ويفتح خلفه الموجة الباردة" if th.get("wave") else "، ويدفع خلفه هواءً باردًا") \
                + (" غدًا" if (_d(th["a"]) - d0).days == 1 else f" {wd(th['a'])}")
            if not wet:
                eff = "برد لا مطر" + eff[eff.index("،"):]
        body.append([f"أخدود {AR_DAYS[d.weekday()]}", rel_day(d, d0) if lead <= 1 else wd(d),
                     f"فوق {hi}" if hi else "لا مرتفع واضح", moist, eff])
    B = case + [{"table": {"head": ["الأخدود", "يصل", "المرتفع المقابل", "الرطوبة", "أثره المتوقع"], "rows": body}}]
    try:
        r = T[0]
        h = TH.H["w500"].get(r["k500"]) or TH.H["all"]
        if h["n"] < 40:
            h = TH.H["all"]
        A = TH.H["all"]
        rel = sum(h[k] for k in TH.REG) / max(sum(A[k] for k in TH.REG), 1)
        best = sorted(("C", "W", "SW", "N"), key=lambda k: -h[k])[:2]
        # no «light rain only» under a row that says a wide case, or under the coming case itself (1 Jan 2027)
        quiet = rel < 1.2 and not X.get("case") and not any("واسعة" in b_[-1] for b_ in body)
        B.append({"p": f"وفي {ar(h['n'])} أخدودًا مشابهًا بين ١٩٨٠ و٢٠٢٢ أمطر "
                       + " و".join(f"{TH.REG[k].split(' (')[0]} في {ar(round(h[k]))}٪" for k in best)
                       + " من أيامها، وهذا " + ("أعلى من المعتاد" if rel >= 1.2 else "أقل من المعتاد" if rel <= 0.8
                                               else "قريب من المعتاد")
                       + ("؛ فلا يُنتظر منه أكثر من مطر خفيف محدود." if quiet and len(T) == 1 else
                          "؛ فلا يُنتظر من أخاديد هذه الأيام أكثر من مطر خفيف محدود." if quiet else ".")})
    except Exception as e:  # noqa: BLE001
        print("layout6: trough analogs not read:", repr(e), flush=True)
    return sec(HEAD[3], KIND[3], B)


# ------------------------------------------------------------------ ٥ the next fertile window
def _sentences(t):
    return [s.strip() for s in re.split(r"(?<=\.)\s+", t or "") if s.strip()]


def s_window(X):
    nw = X.get("nw") or {}
    B = []
    a, b = nw.get("a"), nw.get("b")
    if nw.get("state") == "now":
        ans = "نحن الآن داخل نافذة خصب" + (f" تمتد حتى {dm(b)}" if b else "") + "، فأي أخدود يلتقي بالرطوبة يجد البيئة مهيأة."
    else:
        if a and b and nw.get("src") != "wave":
            A, Bd = _d(a), _d(b)
            rng = (f"من {ar(A.day)} إلى {dm(Bd)}" if (A.year, A.month) == (Bd.year, Bd.month) else f"من {dm(A)} إلى {dm(Bd)}")
            ans = f"لا نافذة خصب في مدى التوقع. والنافذة المرشحة {rng}، بشرط أن يصلها أخدود يلتقي بالرطوبة."
        else:
            ans = nw.get("line") or "لا نافذة خصب في مدى التوقع."
    if nw.get("case") and nw["case"] not in ans:
        ans += " " + nw["case"]
    if nw.get("conf") and "الثقة" not in ans:
        ans += f" والثقة {nw['conf']}" + (" لبعد الموعد." if a and (_d(a) - X['d0']).days > 14 else ".")
    B.append({"p": "الجواب: " + ans})
    why = []
    S = _sentences(X.get("trop"))
    warm = [s for s in S if s.startswith(("الحدث الدافئ", "وهو ")) and "يغطي" in s or s.startswith("الحدث الدافئ")]
    if warm:
        why.append(" ".join(warm[:2]))
    # the troughs have their own section (٤): a trough line here told a different moisture story (17 Dec)
    why += [w for w in nw.get("why") or [] if "أخدود" not in w]
    if why:
        B.append({"p": "لماذا:"})
        B.append({"ul": why})
    # the warm event's core, named as in the box at the top; the MJO core is another reading (30 Dec 2026: 148W vs 168W)
    core = next((s for s in S if "قلب الحدث الدافئ عند خط" in s), None)
    if core:
        # today's place is the run's forecast; the box at the top gives the last analysed day (22 Dec 2026: 142 vs 118)
        B.append({"p": "حركة القلب: " + core.removeprefix("و").replace("قلب الحدث الدافئ عند خط", "قلب الحدث الدافئ متوقع اليوم عند خط", 1)})
    try:   # the measured timing rule (wheel.timing; Fahad 18 Dec 2026 «نعم اضفها»): once, unless it already set the answer
        import wheel as WH
        tm = WH.timing(X.get("st"), X["d0"]) if X.get("st") else None
        if tm and tm.get("short") and not (nw.get("src") == "timing" and tm["short"] in (nw.get("why") or [])):
            B.append({"p": "التوقيت: " + tm["short"]})
    except Exception as e:  # noqa: BLE001
        print("layout6: timing line failed:", repr(e), flush=True)
    try:   # the early path (wheel.early; Fahad 19 Dec 2026 «نعم»)
        import wheel as WH
        ep = WH.early(X.get("st"), X["d0"]) if X.get("st") else None
        if ep:
            B.append({"p": "الطريق المبكر: " + ep})
    except Exception as e:  # noqa: BLE001
        print("layout6: early path line failed:", repr(e), flush=True)
    try:   # Fahad's two-door rule, every night (19 Dec 2026 «احفظ القواعد هذه لكي تنشرها كل يوم في التقرير»)
        import fertrules as FR
        fr = FR.read(X.get("st"), X["d0"]) if X.get("st") else None
        if fr:
            B.append({"p": "شروط الخصب: الباب الأول انتقال الدفء شرقًا (ثلاثة شروط)، والباب الثاني ميلاد الدفء قربنا "
                           "(شرطان)، ويكفي أحدهما مع أخدود."})
            B.append({"table": fr["table"]})
            B.append({"p": "الحكم: " + fr["p"]})
    except Exception as e:  # noqa: BLE001
        print("layout6: fertility rules failed:", repr(e), flush=True)
    g = X.get("wglimpses") or []
    if g and not X.get("glimpses"):     # the summary's «لمحات» already name them (no repetition)
        B.append({"p": "فرص يوم واحد لا ترقى إلى موجة: " + "؛ و".join(g[:3]) + "."})
    B.append({"note": "الجواب نفسه في أعلى تبويب المصدر المداري."})
    return sec(HEAD[4], KIND[4], B)


# ------------------------------------------------------------------ ٦ the cold wave
def s_cold(X):
    """X["cold"] = {text (dates + cause), most, part, frost, near, lo, img, v, note, conf, why, snow, reach, none}"""
    c = X.get("cold") or {}
    B = []
    if c.get("none"):
        B.append({"p": c["none"]})
    else:
        if c.get("text"):
            B.append({"p": c["text"]})
        reach = c.get("reach") or {}
        if reach:
            by = {}
            for reg, d in reach.items():
                by.setdefault(d, [])
                if reg not in by[d]:
                    by[d].append(reg)
            B.append({"table": {"head": ["المنطقة", "تبدأ"],
                                "rows": [["، ".join(v), f"{AR_DAYS[_d(d).weekday()]} {ar(_d(d).day)}"]
                                         for d, v in sorted(by.items())]}})
            rest = [x for x in (c.get("most") or []) + (c.get("part") or [])
                    if not any(x in k or k in x for k in reach)]
            if rest:
                B.append({"p": "ويبلغ البرد ليلًا أجزاء من " + jl(rest) + "."})
        elif c.get("most") or c.get("part"):
            B.append({"p": "وتنخفض الحرارة فجرًا ثلاث درجات فأكثر عن معتادها على "
                           + (f"أغلب {jl(c['most'])}" if c.get("most") else "")
                           + ("، و" if c.get("most") and c.get("part") else "")
                           + (f"أجزاء من {jl(c['part'])}" if c.get("part") else "") + "."})
        fr = c.get("frost") or []
        t = ""
        if fr:
            t = "الصقيع: متوقع على " + jl(fr)
        if c.get("lo"):
            t += ("، و" if t else "") + c["lo"]
        if c.get("near"):
            t += (". و" if t else "") + "تقترب الحرارة من الصفر في " + jl(c["near"])
        if t:
            B.append({"p": t + "."})
        if c.get("img"):
            B.append({"img": c["img"], "v": c.get("v", ""), "alt": "خريطة الليالي الباردة"})
            B.append({"note": "الخريطة: عدد الليالي التي يبرد فيها الفجر ثلاث درجات فأكثر عن معتاده"
                              + (c.get("src_note") or "، من النموذج الأوروبي") + "."})
        if c.get("conf"):
            B.append({"p": f"الثقة: {c['conf']}" + (f"، {c['why']}" if c.get("why") else "") + "."})
    if c.get("snow"):
        B.append({"p": "الثلج: " + c["snow"]})
    return sec(c.get("head") or HEAD[5], KIND[5], B)


def build(X):
    out = []
    for k, f in enumerate((s_today, s_table, s_cities, s_troughs, s_window, s_cold)):
        try:
            out.append(f(X))
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("layout6: section failed:", HEAD[k], repr(e), flush=True)
            out.append(sec(HEAD[k], "error", [{"p": "تعذّر بناء هذا القسم الليلة، وسيُعاد بناؤه في التحديث القادم."}]))
    for k, x in enumerate(out):
        x["heading"] = f"{ar(k + 1)}. {re.sub(r'^[٠-٩]+\. ', '', x['heading'])}"
    return out
