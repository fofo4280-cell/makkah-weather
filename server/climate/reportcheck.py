"""The self-check run on the night's report before it is published (Fahad 27 Nov 2026: «انت تحلل السعودية كاملة بحرا
وساحل ويابسة واي نشاط فيها يذكر.. ولا أريد اي أخطاء أخرى مره ثانية»). A report that fails is not published: the site
keeps the last good report and the failure is written to the status (status["report_check"]) and the job log.

    check(report, st, img=None) -> [error, ...]   ([] = publish)

What it checks:
  1. the central charter's 10 sections (Fahad 27 Nov 2026, replacing the 9 of 26 Nov), in order, none empty;
  2. Arabic only (no Latin letter in any text) and no broken text (None, nan, braces, doubled commas or spaces);
  3. no repetition: no clause of 45+ characters in two blocks, no two identical paragraphs;
  4. one story: the nearest wave's period in the summary = in the waves section, and the wave map is of that period;
  5. nothing left out: every coast stretch with any sea-cell reading (passing showers or more) on the coming nights,
     and every zone of the Kingdom-wide sweep with activity, is named in the report; every wave area of the table is
     named in the summary or the waves section text;
  6. the reading covers the whole Kingdom: the sea-cell stretches run without a gap from Haql to Jazan and the Gulf
     coast is read; the trough/activity zones include every administrative region;
  7. the independent scientific auditor of the central charter (part 13), its twelve checks: audit(report, st).
"""
import re
from datetime import date, timedelta

ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
NSEC = 10
SEC = {"sum": 0, "dyn": 1, "moist": 2, "vert": 3, "geo": 4, "cells": 5, "waves": 6, "season": 7, "change": 8, "conf": 9}


def _ar(n):
    return "".join(ARABIC_DIGITS[int(c)] for c in str(n))


def _int(t):
    return float(t.translate(str.maketrans(ARABIC_DIGITS + "٫", "0123456789.")))
REGIONS = {   # administrative region -> the sweep zones that cover it (troughreach.ZONES keys)
    "الرياض": ("riyadh", "kharj", "majmaah", "dawasir"), "مكة المكرمة": ("jeddah_makkah", "taif", "qunf"),
    "المدينة المنورة": ("madinah", "khaybar"), "القصيم": ("qassim",), "الشرقية": ("eastern", "ahsa", "gulf", "hafr"),
    "عسير": ("asir", "bisha"), "تبوك": ("tabuk", "duba", "c_tabuk"), "حائل": ("hail",), "الحدود الشمالية": ("nb",),
    "جازان": ("jazan",), "نجران": ("najran", "sharurah"), "الباحة": ("asir",), "الجوف": ("jouf",)}


def _span(t, day0):
    """«الأحد ٢٩ نوفمبر إلى الثلاثاء ١ ديسمبر» or «السبت ١٢ ديسمبر» -> (first day, last day); (None, None) if unread"""
    ds = []
    for dd, mm in re.findall(r"([٠-٩]+) (" + "|".join(MONTHS) + r")", t):
        m = MONTHS.index(mm) + 1
        y = day0.year + (1 if m < day0.month - 6 else -1 if m > day0.month + 6 else 0)
        try:
            ds.append(date(y, m, int(_int(dd))))
        except ValueError:
            pass
    return (ds[0], ds[-1]) if ds else (None, None)


def _texts(report):
    """[(section index, block index, text)] of every text in the report"""
    out = []
    for i, s in enumerate(report.get("sections") or []):
        out.append((i, -1, s.get("heading") or ""))
        for j, b in enumerate(s.get("blocks") or []):
            for k in ("p", "h", "note"):
                if isinstance(b.get(k), str):
                    out.append((i, j, b[k]))
            if "table" in b:
                t = b["table"]
                out.append((i, j, " | ".join(map(str, t.get("head") or []))))
                for r in t.get("rows") or []:
                    out.append((i, j, " | ".join(map(str, r))))
            if "alt" in b:
                out.append((i, j, b["alt"]))
    return out


def polish(o):
    """Collapse a word typed twice with only a space between («في في») in every report text, in place (8 Dec 2026:
    the nightly report was held again for one doubled word). Numbers are left alone."""
    rx = re.compile(r"(?<![\w٪°])([^\W\d٠-٩][\w٪°]*)(\s+\1)+(?![\w٪°])")
    if isinstance(o, dict):
        for k, v in o.items():
            o[k] = rx.sub(r"\1", v) if isinstance(v, str) else polish(v)
    elif isinstance(o, list):
        for k, v in enumerate(o):
            o[k] = rx.sub(r"\1", v) if isinstance(v, str) else polish(v)
    return o


def check(report, st, img=None):
    if report.get("layout") == 8:      # the short report (report8.py, Fahad 9 Dec 2026)
        return check8(report, st, img)
    if report.get("layout") == 7:      # the daily report charter (report7.py, Fahad 3 Dec 2026, docs/REPORT.md)
        return check7(report, st, img)
    if report.get("layout") == 6:      # the master charter's seven sections (report6.py, Fahad 29 Nov 2026)
        return check6(report, st, img)
    if report.get("layout") == 5:      # the short published report (report5.py, Fahad 28 Nov 2026)
        return check5(report, st, img)
    err = []
    secs = report.get("sections") or []
    # 1. the 10 sections
    if len(secs) != NSEC:
        err.append(f"sections: {len(secs)} instead of {NSEC}")
    for i, s in enumerate(secs):
        if not (s.get("heading") or "").startswith(_ar(i + 1) + "."):
            err.append(f"section {i + 1}: heading out of order: {s.get('heading')!r}")
        if not s.get("blocks"):
            err.append(f"section {i + 1}: empty")
        if any("تعذّر بناء هذا القسم" in (b.get("p") or "") for b in s.get("blocks") or []):
            err.append(f"section {i + 1}: failed to build")
    T = _texts(report)
    alltext = "\n".join(t for *_, t in T)
    # 2. Arabic only, no broken text
    for i, j, t in T:
        lat = re.findall(r"[A-Za-z]+", t)
        if lat:
            err.append(f"section {i + 1} block {j}: Latin letters {lat[:3]}")
        for bad in ("None", "nan", "{", "}", "،،", "، ،", "  ", "..", " ،", " .", "()"):
            if bad in t and not (bad == "  " and "|" in t):
                err.append(f"section {i + 1} block {j}: broken text {bad!r}")
    # 3. repetition
    seen, paras = {}, {}
    for i, j, t in T:
        if " | " in t or j < 0:
            continue
        if len(t) >= 60:
            if t in paras and paras[t] != (i, j):
                err.append(f"repeated paragraph in sections {paras[t][0] + 1} and {i + 1}: {t[:60]}")
            paras.setdefault(t, (i, j))
        for c in re.split(r"[؛.:]\s*|\(|\)", t):
            c = c.strip(" ،")
            if len(c) < 45:
                continue
            if c in seen and seen[c] != (i, j):
                err.append(f"repeated clause (sections {seen[c][0] + 1} and {i + 1}): {c[:70]}")
            seen.setdefault(c, (i, j))
    # 4. one story: the nearest wave's period, the map
    try:
        summ = " ".join(b.get("p", "") for b in secs[0]["blocks"])
        wsec = secs[SEC["waves"]]["blocks"]
        m = re.search(r"أقرب موجة: ([^،]+)،", summ)
        tab = next((b["table"] for b in wsec if "table" in b and b["table"]["head"][0] == "الفترة"), None)
        # the nearest RAIN wave: the table's first row may be a weaker trough signal («أقرب إشارة»), so the wave's own
        # paragraph («أقرب موجة: …» or «أقرب موجة مطرية: …») wins over the first row (28 Nov 2026 report was blocked)
        para = next((b["p"] for b in wsec if re.match(r"أقرب موجة( مطرية)?: ", b.get("p", ""))), "")
        mp = re.match(r"أقرب موجة(?: مطرية)?: ([^،]+)،", para)
        per = mp.group(1) if mp else (tab["rows"][0][0] if tab else None)
        if tab and per and per.strip() not in [str(r[0]).strip() for r in tab["rows"]]:
            err.append(f"nearest wave {per!r} is not a row of the waves table")
        if m and per and m.group(1).strip() != per.strip():
            err.append(f"nearest wave: summary says {m.group(1)!r}, waves section {per!r}")
        c = st.get("ref_cmp")
        if m and c and per and c.get("head", "").split(": ", 1)[-1] != per.strip():
            err.append(f"wave map is of {c.get('head')!r}, the wave is {per!r}")
        if img is not None and c and not img:
            err.append("wave map not drawn")
        # every wave area of the table named in prose (summary or waves section)
        if tab:
            prose = summ + " ".join(b.get("p", "") for b in wsec)
            for a in re.split(r"، و?|، ", tab["rows"][0][4]):
                a = a.strip()
                if a and a not in prose and a.replace("البحر والساحل ", "") not in prose:
                    err.append(f"wave area in the table only: {a}")
    except Exception as e:  # noqa: BLE001
        err.append(f"wave consistency not checked: {e!r}")
    # 4b. the current wave is never dropped (Fahad 28 Nov 2026: «كيف تتحدث عن موجة في ١٢ ديسمبر كموجة قادمة وموجتنا
    # من ٢٩ الى ٢ لم تبدأ بعد»): every day of the next 5 that gathers the rain-making ingredients (the pulse rule of
    # report3) lies inside a period of the waves table, and the summary's nearest wave is the earliest of them
    try:
        import report3 as R3
        day0_ = date.fromisoformat(report.get("day") or date.today().isoformat())
        rows = {r["d"]: r for r in st.get("wave_rain") or [] if r.get("kind") == "ingr"}
        tab = next((b["table"] for b in secs[SEC["waves"]]["blocks"] if "table" in b and b["table"]["head"][0] == "الفترة"), None)
        spans = [_span(str(r[0]), day0_) for r in (tab or {}).get("rows") or []]
        for k in range(0, 6):
            d = day0_ + timedelta(days=k)
            r = rows.get(d.isoformat())
            if r and ((r.get("core") or 0) >= R3.PULSE_CORE or (r.get("cover") or 0) >= R3.PULSE_COVER):
                if not any(a and a <= d <= b for a, b in spans):
                    err.append(f"current wave dropped: {d} gathers the ingredients (core {r.get('core')}, cover "
                               f"{r.get('cover')}) but is in no wave of section 7")
                    break
        m = re.search(r"أقرب موجة: ([^،]+)،", " ".join(b.get("p", "") for b in secs[0]["blocks"]))
        if m and spans and spans[0][0] and _span(m.group(1), day0_) != spans[0]:
            err.append(f"summary's nearest wave {m.group(1)!r} is not the first wave of section 7")
    except Exception as e:  # noqa: BLE001
        err.append(f"current wave not checked: {e!r}")
    # 4c. one timing (Fahad 28 Nov 2026: the hourly maps): the summary's busiest hour of the wave = the waves' hourly
    # reading; each place in section 5 driven from the terrain carries the hours of its region's trigger; every row of
    # the hourly table has its peak inside its hours; the summary's trigger window = the regions' trigger hours
    try:
        import timing
        day0_ = date.fromisoformat(report.get("day") or date.today().isoformat())
        TT = st.get("timing")
        summ_ = " ".join(b.get("p", "") for b in secs[0]["blocks"])
        geo_ = secs[SEC["geo"]]["blocks"]
        m = re.search(r"وأوسع ساعاتها ([^٠-٩]+?) [^ ]+ ([٠-٩]+ \S+) على ([٠-٩]+) منطقة", summ_)
        if m and TT:
            a, b = _span(summ_[summ_.find("أقرب موجة: "):].split("،")[0], day0_)
            bz = timing.busiest(TT, a, b) if a else None
            if not bz or timing.HOUR_W[bz[1]] != m.group(1) or _ar(len(bz[2])) != m.group(3):
                err.append(f"timing: the summary's busiest hour «{m.group(1)}» is not the hourly reading {bz and bz[:2]}")
        trig = timing.trigger_hours(st, day0_)
        tab = next((b_["table"] for b_ in geo_ if "table" in b_ and b_["table"]["head"][:2] == ["المنطقة", "المكان"]), None)
        reg = None
        for r in (tab or {}).get("rows") or []:
            reg = r[0] or reg
            w = timing.day_window(trig.get(reg, []))
            if w and ("يصعد الحافة" in r[4] or r[4].startswith("التقاء الرياح")) and r[3] != w:
                err.append(f"timing: {r[1]} ({reg}) says «{r[3]}», its trigger is {w}")
        ht = next((b_["table"] for b_ in geo_ if "table" in b_ and b_["table"]["head"][0] == "اليوم"
                   and "الذروة" in b_["table"]["head"]), None)
        HW = {v: k for k, v in timing.HOUR_W.items()}

        def hours_of(t):
            out = set()
            for e in t.split("، ثم "):
                mm_ = re.match(r"من (.+) إلى (.+)$", e)
                if mm_:
                    out |= set(range(HW[mm_.group(1)], HW[mm_.group(2)] + 1, 3))
                else:
                    out.add(HW[e])
            return out
        for r in (ht or {}).get("rows") or []:
            pk = r[4].split(" (")[0]
            if HW.get(pk) not in hours_of(r[3]):
                err.append(f"timing: the peak {pk} of {r[1]} ({r[0]}) is outside its hours «{r[3]}»")
        mw = re.search(r"والحافز قائم (.+?) بحسب خريطة", summ_)
        if mw and tab:
            regs = {r[0] for r in tab["rows"] if r[0]}
            hs = sorted({h for k in regs for h in trig.get(k, []) if h >= 9})
            if mw.group(1) != timing.day_window(hs):
                err.append(f"timing: the summary's trigger window «{mw.group(1)}» is not {timing.day_window(hs)}")
    except Exception as e:  # noqa: BLE001
        err.append(f"timing not checked: {e!r}")
    # 4d. every relative day beside its date agrees with the report's day (Fahad 28 Nov 2026: «اليوم 28 اذا كنت لا تعلم»)
    try:
        day0_ = date.fromisoformat(report.get("day") or date.today().isoformat())
        dp = r"(" + "|".join(WEEKDAYS) + r") ([٠-٩]+) (" + "|".join(MONTHS) + r")"

        def _d(dd, mm):
            m_ = MONTHS.index(mm) + 1
            y = day0_.year + (1 if m_ < day0_.month - 6 else -1 if m_ > day0_.month + 6 else 0)
            return date(y, m_, int(_int(dd)))
        for i, j, t in T:
            for rel, wd, dd, mm in re.findall(r"(اليوم|غدًا|بعد غد) " + dp, t):
                n = {"اليوم": 0, "غدًا": 1, "بعد غد": 2}[rel]
                if (_d(dd, mm) - day0_).days != n:
                    err.append(f"relative day: «{rel} {wd} {dd} {mm}» in section {i + 1}, the report's day is {day0_}")
            for wd, dd, mm, nn, unit in re.findall(dp + r"، بعد ([٠-٩]+|يومين) ?(أيام|يومًا)? من اليوم", t):
                n = 2 if nn == "يومين" else int(_int(nn))
                if (_d(dd, mm) - day0_).days != n:
                    err.append(f"relative day: «{wd} {dd} {mm}» is not {nn} days from {day0_} (section {i + 1})")
            if "لأن ذروتها بعد" in t or "لأن ذروتها غدًا" in t:
                err.append(f"relative day: a lead without its date in section {i + 1}")
    except Exception as e:  # noqa: BLE001
        err.append(f"relative days not checked: {e!r}")
    # 3b. no repetition inside a paragraph: the same run of 6 words twice in one text, a word doubled, «س إلى س»
    for i, j, t in T:
        if " | " in t:
            continue
        w = re.findall(r"[\w٪°]+", t)
        seen6 = {}
        for k in range(len(w) - 5):
            g = " ".join(w[k:k + 6])
            if g in seen6 and k - seen6[g] >= 6:
                err.append(f"repeated words in section {i + 1} block {j}: «{g}»")
                break
            seen6.setdefault(g, k)
        for a, b in zip(w, w[1:]):
            if a == b and not re.fullmatch(r"[٠-٩]+", a):
                err.append(f"doubled word in section {i + 1} block {j}: «{a} {b}»")
                break
        mm = re.search(r"(?<![٠-٩])([٠-٩]+) إلى \1(?![٠-٩])", t)
        if mm:
            err.append(f"empty range in section {i + 1} block {j}: «{mm.group(0)}»")
        for bad in ("بعد يومًا", "الحكم: ثم", "بعد ١ يوم"):
            if bad in t:
                err.append(f"broken wording in section {i + 1} block {j}: «{bad}»")
    # 5. nothing left out
    import seacell
    import troughreach
    day0 = date.fromisoformat(report.get("day") or st.get("report", {}).get("day") or date.today().isoformat())
    for r in st.get("seacell") or []:
        if not (day0.isoformat() <= r["d"] <= (day0 + timedelta(days=7)).isoformat()) or not r.get("times"):
            continue
        lv = seacell.levels(r)
        for k in set([k for k, v in lv.items() if v >= 1] + seacell.passing(r)):
            if seacell.NAME[k] not in alltext:
                err.append(f"sea cells on {seacell.NAME[k]} ({r['d']}) not named in the report")
    for d, by in troughreach.activity(st.get("troughreach"), day0 + timedelta(days=1), day0 + timedelta(days=8)).items():
        for ks in by.values():
            for k in ks:
                if troughreach.NAME[k] not in alltext:
                    err.append(f"activity on {troughreach.NAME[k]} ({d}) not named in the report")
    # 6. the whole Kingdom is read
    st_ = [(a, b) for k, _n, a, b, _r in seacell.STRETCHES if k not in seacell.GULF]
    if max(b for a, b in st_) < 29.3 or min(a for a, b in st_) > 16.5:
        err.append("sea cells do not run from Haql to Jazan")
    for (a1, b1), (a2, b2) in zip(st_, st_[1:]):
        if abs(a1 - b2) > 1e-6:
            err.append(f"gap between sea-cell stretches at {a1}-{b2} N")
    if not seacell.GULF or seacell.BOX[3] < 50.5 or seacell.BOX[0] > 16.3 or seacell.BOX[1] < 29.5:
        err.append("the sea-cell box does not cover the Gulf coast, Haql and Jazan")
    zk = set(troughreach.NAME)
    for reg, ks in REGIONS.items():
        if not zk & set(ks):
            err.append(f"no sweep zone over {reg}")
    try:
        err += audit(report, st)
    except Exception as e:  # noqa: BLE001
        err.append(f"auditor crashed: {e!r}")
    return sorted(set(err), key=err.index)


# ------------------------------------------------------------------ the independent scientific auditor
WEEKDAYS = ("السبت", "الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة")
MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")
LEVELS = {"٢٠٠", "٢٥٠", "٣٠٠", "٥٠٠", "٦٠٠", "٧٠٠", "٨٠٠", "٨٥٠", "٩٢٥", "١٠٠٠"}
SOURCES = ("الأوروبي", "جي إف إس", "الأقمار الصناعية", "الوكالة اليابانية", "بيرسيان", "إعادة التحليل", "رصد")
LEVEL_RANK = {"ضعيفة": 0, "متوسطة": 1, "مرجحة": 2, "قوية": 3}


def _blocks_text(b):
    if "table" in b:
        t = b["table"]
        return [" | ".join(map(str, t.get("head") or []))] + [" | ".join(map(str, r)) for r in t.get("rows") or []]
    return [b[k] for k in ("p", "note", "h") if isinstance(b.get(k), str)]


def audit(report, st):
    """the twelve checks of the central charter (part 13) -> [error]"""
    err = []
    secs = report.get("sections") or []
    if len(secs) != NSEC:
        return err
    day0 = date.fromisoformat(report.get("day") or st["days"][0])
    by = [[t for b in s.get("blocks") or [] for t in _blocks_text(b)] for s in secs]
    alltext = "\n".join(t for x in by for t in x)
    # 1. calculations and percentages: «a من b» never above b; shares of the Kingdom at most 100 %
    for i, x in enumerate(by):
        for t in x:
            for a, b in re.findall(r"(?<![٠-٩٫])([٠-٩][٠-٩٫]*) من ([٠-٩][٠-٩]*)(?![٠-٩٫])", t):
                if _int(a) > _int(b):
                    err.append(f"audit 1: «{a} من {b}» in section {i + 1}")
            for a in re.findall(r"([٠-٩][٠-٩٫]*)٪ من (?:المملكة|مساحة)", t):
                if _int(a) > 100:
                    err.append(f"audit 1: a share of {a}% of the Kingdom in section {i + 1}")
    # 2. the source of every value: a paragraph with values in the moisture and vertical sections names its model
    for k in ("moist", "vert"):
        seen_src = False
        for b in secs[SEC[k]].get("blocks") or []:
            t = " ".join(_blocks_text(b))
            seen_src = seen_src or any(w in t for w in SOURCES)
            if "p" in b and re.search(r"[٠-٩]+ ?(?:٪|جول/كغ|ملم|كغ/م/ث)", t) and not seen_src:
                err.append(f"audit 2: a value without its model in section {SEC[k] + 1}: {t[:60]}")
    # 3. the run and the valid time: the report day is the day after the evening run; the readings are of that run
    cyc = st.get("cycle") or ""
    try:
        cd = date(int(cyc[:4]), int(cyc[4:6]), int(cyc[6:8]))
        if cyc[8:10] == "12" and day0 != cd + timedelta(days=1):
            err.append(f"audit 3: report day {day0} is not the day after the run {cyc}")
        for key in ("troughreach", "vertical", "seacell"):
            rows = st.get(key) or []
            if rows and not (day0 - timedelta(days=1) <= date.fromisoformat(rows[0]["d"]) <= day0 + timedelta(days=1)):
                err.append(f"audit 3: {key} starts {rows[0]['d']}, not with the report day {day0}")
    except ValueError:
        err.append(f"audit 3: the run {cyc!r} cannot be read")
    # 4. pressure levels: only the levels the system reads
    for i, x in enumerate(by):
        for t in x:
            for lv in re.findall(r"([٠-٩]+) هكتوباسكال", t):
                if lv not in LEVELS:
                    err.append(f"audit 4: level {lv} hPa in section {i + 1}")
    # 5. the summary agrees with the details: each region's chance in the summary = its judgement in section 5
    summ = " ".join(by[0])
    geo = next((b["table"] for b in secs[SEC["geo"]].get("blocks") or [] if "table" in b
                and b["table"]["head"][-1] == "الحكم"), None)
    if geo:
        for r in geo["rows"]:
            v = str(r[-1]).split("،")[0]
            if f"{r[0]} ({v})" not in summ:
                err.append(f"audit 5: {r[0]} is «{v}» in section 5 but not so in the summary")
    # 6. no forecast time already past (forecast sections only; the change and limits sections look back)
    pat = r"(" + "|".join(WEEKDAYS) + r") ([٠-٩]+) (" + "|".join(MONTHS) + r")"
    for k in ("sum", "dyn", "moist", "vert", "geo", "cells", "waves", "season"):
        for t in by[SEC[k]]:
            for wd, dd, mm in re.findall(pat, t):
                m = MONTHS.index(mm) + 1
                y = day0.year + (1 if m < day0.month - 6 else -1 if m > day0.month + 6 else 0)
                try:
                    d = date(y, m, int(_int(dd)))
                except ValueError:
                    err.append(f"audit 6: impossible date {wd} {dd} {mm}")
                    continue
                if d < day0 - timedelta(days=1) or (d < day0 and not re.search("(ليلة|مساء|أمس) " + wd, t)):
                    err.append(f"audit 6: past date {wd} {dd} {mm} in section {SEC[k] + 1}")
                if WEEKDAYS[(d.weekday() + 2) % 7] != wd:
                    err.append(f"audit 6: {dd} {mm} is not a {wd}")
    # 7. no conclusion beyond the evidence: a high judgement needs the coincidence tests; heavy places need it too
    if geo:
        for r in geo["rows"]:
            n = int(_int(str(r[3]).split(" ")[0]))
            v = str(r[-1])
            if ("مرجحة" in v.split("،")[0] and n < 3) or ("قوية" in v.split("،")[0] and n < 4):
                err.append(f"audit 7: {r[0]} judged «{v}» with {n} of 4 tests")
    places = next((b["table"] for b in secs[SEC["geo"]].get("blocks") or [] if "table" in b
                   and b["table"]["head"][:3] == ["المنطقة", "المكان", "الشدة"]), None)
    if places and geo:
        lvl = {r[0]: str(r[-1]).split("،")[0] for r in geo["rows"]}
        reg = None
        for r in places["rows"]:
            reg = r[0] or reg
            if r[2] == "غزيرة" and not any(w in lvl.get(reg, "") for w in ("مرجحة", "قوية")):
                err.append(f"audit 7: heavy rain at {r[1]} under a «{lvl.get(reg)}» judgement")
    # 8. the chance of rain is not the chance of heavy rain: a heavy-rain chance states its threshold
    for i, x in enumerate(by):
        for t in x:
            if re.search(r"(فرصة|احتمال)[^.؛]{0,20}(المطر الغزير|الغزارة)[^.؛]*[٠-٩]+٪", t) and "ملم" not in t:
                err.append(f"audit 8: heavy-rain chance without its threshold in section {i + 1}: {t[:60]}")
    # 9. no comparison of different units
    for i, x in enumerate(by):
        for t in x:
            for a, u1, b, u2 in re.findall(r"([٠-٩][٠-٩٫]*) ?(٪|ملم|م/ث|م|جول/كغ) مقابل ([٠-٩][٠-٩٫]*) ?(٪|ملم|م/ث|م|جول/كغ)", t):
                if u1 != u2:
                    err.append(f"audit 9: {a}{u1} against {b}{u2} in section {i + 1}")
    # 10. repetition: in check() (clauses and paragraphs); here, no sentence said in two sections word for word
    sent = {}
    for i, x in enumerate(by):
        for t in x:
            if " | " in t:
                continue
            for c in re.split(r"[.؛]\s*", t):
                c = c.strip()
                if len(c) >= 80:
                    if c in sent and sent[c] != i:
                        err.append(f"audit 10: sentence in sections {sent[c] + 1} and {i + 1}: {c[:60]}")
                    sent.setdefault(c, i)
    # 11. the confidence follows the model disagreement
    mo = next((b["table"] for b in secs[SEC["moist"]].get("blocks") or [] if "table" in b
               and b["table"]["head"][:3] == ["المتغير والمنطقة", "الأوروبي", "جي إف إس"]), None)
    cf = next((b["table"] for b in secs[SEC["conf"]].get("blocks") or [] if "table" in b
               and b["table"]["head"][0] == "البند"), None)
    if mo and cf and geo:
        rain = {r[0] for r in geo["rows"]} | {"غرب المملكة (مكة والمدينة)", "جنوب غرب المملكة"}
        hit = [r for r in mo["rows"] if r[-1] == "مؤثر" and any(n in r[0] for n in rain)]
        today = next((r for r in cf["rows"] if r[0] == "اليوم"), None)
        if hit and today and today[3] != "منخفضة":
            err.append("audit 11: the models differ over the rain regions but the intensity confidence is not low")
    # 12. read and missing told apart: the coverage log and the missing variables are in section 10
    conf = " ".join(by[SEC["conf"]])
    for h in ("سجل التغطية", "المتغيرات غير المتوفرة وأثرها", "حصر الخرائط"):
        if h not in conf:
            err.append(f"audit 12: «{h}» missing from section 10")
    # no score without its method
    if "من ٥" in alltext and "تعريف القوة من ٥" not in alltext:
        err.append("audit: a score out of 5 without its method")
    if "من ١٠٠" in alltext and "تعريف قوة مكونات الهطول من ١٠٠" not in alltext:
        err.append("audit: a score out of 100 without its method")
    wt = next((b["table"] for b in secs[SEC["waves"]].get("blocks") or [] if "table" in b
               and b["table"]["head"][:3] == ["الفترة", "النوع", "القوة"]), None)
    if wt and any(str(r[2]).endswith("٪") for r in wt["rows"]):
        err.append("audit: wave strength given as a bare percentage")
    return err


# ------------------------------------------------------------------ the short published report (report5.py)
HEAD5 = ("توقعات الأمطار اليوم", "أقرب موجة خصب", "خرائط الأمطار التراكمية", "ما قد يغير التوقع")
BANNED = ("تجتمع المكونات", "تدعم الحالة", "تتراجع الفرصة")
DRY = ("لا مطر", "جاف", "لا يُتوقع", "دون مطر", "لا تظهر")


def _dates_ok(T, day0):
    """every «weekday day month» is the right weekday, every relative day agrees with the report's day"""
    err = []
    dp = r"(" + "|".join(WEEKDAYS) + r") ([٠-٩]+) (" + "|".join(MONTHS) + r")"

    def _d(dd, mm):
        m_ = MONTHS.index(mm) + 1
        y = day0.year + (1 if m_ < day0.month - 6 else -1 if m_ > day0.month + 6 else 0)
        return date(y, m_, int(_int(dd)))
    for i, j, t in T:
        for wd, dd, mm in re.findall(dp, t):
            try:
                d = _d(dd, mm)
            except ValueError:
                err.append(f"date: impossible «{dd} {mm}» in section {i + 1}")
                continue
            if WEEKDAYS[(d.weekday() + 2) % 7] != wd:
                err.append(f"date: «{wd} {dd} {mm}» is a {WEEKDAYS[(d.weekday() + 2) % 7]} (section {i + 1})")
        for rel, wd, dd, mm in re.findall(r"(اليوم|غدًا|بعد غد) " + dp, t):
            n = {"اليوم": 0, "غدًا": 1, "بعد غد": 2}[rel]
            if (_d(dd, mm) - day0).days != n:
                err.append(f"relative day: «{rel} {wd} {dd} {mm}» in section {i + 1}, the report's day is {day0}")
    return err


def _core(report, st, img, P):
    """the auditor of the short report: the four sections in order; Arabic only; at most 700 words; the today table
    holds rainy places only, none twice; no banned stock phrase, no repeated clause or run of 6 words; the dates;
    the wave of section 2 is the current one; tonight's sea cells and sweep activity named; the maps present, dated,
    quantitative or labelled qualitative; the change sentence only when a change was found, one sentence"""
    import report5
    HEAD5 = P['heads']
    err = []
    secs = report.get("sections") or []
    if len(secs) != len(HEAD5):
        err.append(f"sections: {len(secs)} instead of {len(HEAD5)}")
    for i, s in enumerate(secs):
        if s.get("heading") != f"{_ar(i + 1)}. {HEAD5[i] if i < len(HEAD5) else ''}":
            err.append(f"section {i + 1}: heading {s.get('heading')!r}")
        if not s.get("blocks"):
            err.append(f"section {i + 1}: empty")
        if any("تعذّر بناء هذا القسم" in (b.get("p") or "") for b in s.get("blocks") or []):
            err.append(f"section {i + 1}: failed to build")
    T = _texts(report)
    for s in secs:
        for j, b in enumerate(s.get("blocks") or []):
            for x in b.get("ul") or []:
                T.append((secs.index(s), j, x))
    alltext = "\n".join(t for *_, t in T)
    for i, j, t in T:
        lat = [x for x in re.findall(r"[A-Za-z]+", t) if x not in P.get("latin", ())]
        if lat:
            err.append(f"section {i + 1} block {j}: Latin letters {lat[:3]}")
        for bad in ("None", "nan", "{", "}", "،،", "، ،", "  ", "..", " ،", " .", "()"):
            if bad in t:
                err.append(f"section {i + 1} block {j}: broken text {bad!r}")
        for bad in BANNED:
            if bad in t:
                err.append(f"stock phrase «{bad}» in section {i + 1}")
    n = report5.report_words(report)
    cap = P['cap'](report)
    if n > cap:
        err.append(f"length: {n} words, over {cap}")
    # repetition: a clause of 45+ characters twice, a run of 6 words twice in one text, a doubled word
    seen = {}
    for i, j, t in T:
        if " | " in t or j < 0:
            continue
        for c in re.split(r"[؛.:]\s*|\(|\)", t):
            c = c.strip(" ،")
            if len(c) >= 45:
                if c in seen and seen[c] != (i, j):
                    err.append(f"repeated clause (sections {seen[c][0] + 1} and {i + 1}): {c[:70]}")
                seen.setdefault(c, (i, j))
        w = re.findall(r"[\w٪°]+", t)
        s6 = {}
        for k in range(len(w) - 5):
            g = " ".join(w[k:k + 6])
            if g in s6 and k - s6[g] >= 6:
                err.append(f"repeated words in section {i + 1}: «{g}»")
                break
            s6.setdefault(g, k)
        for a, b in zip(w, w[1:]):
            if a == b and not re.fullmatch(r"[٠-٩]+", a):
                err.append(f"doubled word in section {i + 1}: «{a} {b}»")
                break
    # the today table: rainy places only, each place once
    if secs:
        tab = next((b["table"] for b in secs[0]["blocks"] if "table" in b and b["table"]["head"][0] == "المنطقة"), None)
        if tab:
            if len(tab["head"]) != P['ncol']:
                err.append(f"today table: not {P['ncol']} columns")
            places = []
            for r in tab["rows"]:
                if any(x in r[3] for x in DRY) or not r[3].strip():
                    err.append(f"today table: a dry row {r[1]!r}")
                if not r[2].strip() or not r[4].strip():
                    err.append(f"today table: empty timing or system for {r[1]!r}")
                for p in re.split(r"، ", r[1]):
                    p = p.strip()
                    if p.startswith("وقد تبلغ"):
                        continue
                    if p in places:
                        err.append(f"today table: «{p}» twice")
                    places.append(p)
        summ = " ".join(b.get("p", "") for b in secs[0]["blocks"] if "p" in b)
        if summ and len(re.findall(r"[.؟!](?:\s|$)", summ)) > P['sent']:
            err.append(f"today summary: more than {P['sent']} sentences")
    day0 = date.fromisoformat(report.get("day") or date.today().isoformat())
    err += _dates_ok(T, day0)
    # the wave: the current one, never dropped (a day of the next five gathering the ingredients lies in its window)
    try:
        import report3 as R3
        wb = secs[1]["blocks"] if len(secs) > 1 else []
        para = next((b["p"] for b in wb if b.get("p", "").startswith("الموعد: ")), "")
        a, b = _span(para.split("،")[0], day0) if para else (None, None)
        if P.get("running") and secs:   # layout 6: a running wave lives in section 1 (its heading carries its days)
            hd = next((x["h"] for x in secs[0]["blocks"] if (x.get("h") or "").startswith("اليوم") and "موجة" in x["h"]), "")
            if hd:
                if a and a <= day0:
                    err.append("wave: the running wave is shown again as the nearest fertile wave in section 2")
                a, b = _span(hd[hd.find("("):], day0)
                wb = []
        rows = {r["d"]: r for r in st.get("wave_rain") or [] if r.get("kind") == "ingr"}
        # the table of every wave to the end of the range (layout 6, 29 Nov 2026): a wave listed there is not dropped
        listed = [_span(r[1], day0) for b_ in (secs[1]["blocks"] if len(secs) > 1 else []) if "table" in b_
                  and (b_["table"].get("head") or [""])[0] == "الموجة" for r in b_["table"]["rows"]]
        listed = [x for x in listed if x[0]]
        for k in range(0, 6):
            d = day0 + timedelta(days=k)
            r = rows.get(d.isoformat())
            if r and ((r.get("core") or 0) >= R3.PULSE_CORE or (r.get("cover") or 0) >= R3.PULSE_COVER):
                if any(x <= d <= y + timedelta(days=1) for x, y in listed):
                    continue
                if not (a and a <= d <= b + timedelta(days=1)) and not (a and d < a and k == 0):
                    err.append(f"current wave dropped: {d} gathers the ingredients but section 2 gives {a}..{b}")
                    break
        if para and a and b and a > b:
            err.append("wave: start after end")
        chs = [b_ for b_ in wb if b_.get("p", "").startswith("التغير عن التشغيل السابق")]
        if len(chs) > 1 or (chs and not report.get("changed")):
            err.append("change sentence without a real change, or more than one")
        if chs and len(re.findall(r"[.؟!](?:\s|$)", chs[0]["p"])) > 1:
            err.append("change: more than one sentence")
        # the maps: our reading, never model rain (Fahad 28 Nov 2026, 04:07), dated, of the wave's days
        mb = secs[P['maps']]["blocks"] if len(secs) > P['maps'] else []
        imgs = [b_ for b_ in mb if b_.get("img")]
        mt = " ".join(b_.get("note") or b_.get("p") or "" for b_ in mb)
        if a and not imgs:
            err.append("maps: none")
        if a and imgs and len(imgs) < min(3, (b - a).days + 2):
            err.append(f"maps: {len(imgs)} maps for a wave of {(b - a).days + 1} days")
        if "ملم" in mt or "النموذج" in mt.replace("لا من مطر النماذج", ""):
            err.append("maps: amounts or model rain in the maps section")
        for b_ in mb:
            if b_.get("note", "").startswith(("التراكم", "تراكم المؤشر", "إجمالي")) and "بتوقيت مكة" not in b_["note"]:
                err.append("maps: a map without its period")
            if b_.get("note", "").startswith(("التراكم", "تراكم المؤشر", "إجمالي")) and a:
                d1_, d2_ = _span(b_["note"], day0)
                if d1_ and (d1_ < a or d2_ > b):
                    err.append(f"maps: a map outside the wave's days ({d1_}..{d2_})")
        if img and out_missing(imgs, st):
            err.append("maps: a picture file is missing")
    except Exception as e:  # noqa: BLE001
        err.append(f"wave not checked: {e!r}")
    # tonight: every coast stretch with sea cells (محتملة or more) and every zone of the sweep with thunder showers
    try:
        import seacell
        import troughreach
        s0 = next((r for r in st.get("seacell") or [] if r["d"] == day0.isoformat()), None)
        if s0 and s0.get("times"):
            for k, v in seacell.levels(s0).items():
                if v >= 1 and seacell.SHORT[k] not in alltext and seacell.NAME[k] not in alltext:
                    err.append(f"tonight's sea cells on {seacell.NAME[k]} not named")
        for d, by in troughreach.activity(st.get("troughreach"), day0 + timedelta(days=1), day0 + timedelta(days=1)).items():
            for k in by.get(2, []):
                nm = troughreach.NAME[k]
                if nm not in alltext and not any(x in alltext for x in re.split(r" و| \(|\) ?|، ", nm) if len(x) > 3):
                    err.append(f"tonight's activity on {nm} not named")
    except Exception as e:  # noqa: BLE001
        err.append(f"tonight not checked: {e!r}")
    return sorted(set(err), key=err.index)



def check5(report, st, img=None):
    """the auditor of the short report (layout 5, report5.py)"""
    import report5
    return _core(report, st, img, {"heads": HEAD5, "cap": report5.word_cap, "ncol": 5, "sent": 3, "maps": 2})


HEAD6 = ("خلاصة اليوم", "أقرب موجة خصب قادمة", "التشخيص السينوبتيكي للصورة الكبرى", "تحليل المؤشرات الجوية",
         "خرائط التراكم المكاني لمؤشر قابلية الهطول", "ما قد يغير التوقع", "التحقق من التوقعات السابقة")


def check6(report, st, img=None):
    """the auditor of the master charter's report (layout 6, report6.py, Fahad 29 Nov 2026): everything check5 checks
    (Arabic only, no repetition, dates, the current wave never dropped, tonight's sea cells and sweep named, maps of the
    wave's days with no model rain or mm), on the seven sections; plus the charter's own rules: «خلاصة اليوم» and
    «أقرب موجة خصب قادمة» always present and never empty, a six-column today table with a mechanism and a confidence,
    no percentage next to a confidence or a probability word, the strength out of 5 explained by its components, the
    run cycle stated, the verification scores only from enough events"""
    import report6
    err = _core(report, st, img, {"heads": HEAD6, "cap": lambda r: report6.MAX_WORDS, "ncol": 6, "sent": 10, "maps": 4, "running": True})
    secs = report.get("sections") or []
    alltext = "\n".join(t for *_, t in _texts(report))
    if secs and not any("دورة التشغيل" in (b.get("note") or "") for b in secs[0].get("blocks") or []):
        err.append("today: the run cycle is not stated")
    if re.search(r"(?:الثقة|احتمال(?:ية)?)[^.؛|]{0,25}[٠-٩]+٪", alltext):
        err.append("a percentage given as confidence or probability")
    if len(secs) > 1:
        wt = " ".join(" ".join(map(str, r)) for b in secs[1]["blocks"] if "table" in b for r in b["table"]["rows"])
        if "من ٥" in wt and "الوزن" not in " ".join(" ".join(b["table"]["head"]) for b in secs[1]["blocks"] if "table" in b) \
                and not any("لا موجة" in (b.get("p") or "") or "خارج مدى القراءة" in wt for b in secs[1]["blocks"]):
            err.append("wave: a strength out of 5 without its components and weights")
    # a wave running on the report's day: section 1 is built around it (Fahad 29 Nov 2026, 07:25)
    try:
        day0 = date.fromisoformat(report.get("day") or "")
        wb = secs[1]["blocks"] if len(secs) > 1 else []
        hd = next((x["h"] for x in secs[0]["blocks"] if (x.get("h") or "").startswith("اليوم") and "موجة" in x["h"]), "")
        para = next((b["p"] for b in wb if (b.get("p") or "").startswith("الموعد: ")), "")
        a_, b2 = _span(hd[hd.find("("):] if hd else para.split("،")[0], day0) if (hd or para) else (None, None)
        if a_ and b2 and a_ <= day0 <= b2:
            s1 = secs[0]["blocks"]
            hs = [x.get("h") or "" for x in s1[:3]]
            if not any(h.startswith("اليوم") and "الموجة" in h for h in hs):
                err.append("today: the wave runs today but section 1 does not lead with it")
            if not any("table" in x and x["table"]["head"][0] == "الساعة" for x in s1):
                err.append("today: the wave runs today but its 3-hourly timeline is missing")
    except Exception as e:  # noqa: BLE001
        err.append(f"wave focus not checked: {e!r}")
    # an Arabian Sea system near Oman, Yemen or Jazan is never dropped (Fahad 2 Dec 2026)
    tca = (st.get("tc") or {}).get("alert")
    has_tc = lambda bs: any((b.get("p") or "") == tca or any(tca.rstrip(".") in x for x in b.get("ul") or [])
                            for b in bs)   # the summary's «الحالات القادمة» list carries it since 4 Dec 2026
    if tca and secs and not has_tc(secs[0].get("blocks") or []):
        err.append("today: the Arabian Sea tropical system near the Peninsula is not stated")
    if len(secs) > 6:
        vt = " ".join(b.get("p") or "" for b in secs[6]["blocks"])
        import verif
        if re.search(r"نسبة الاكتشاف|الإنذار الكاذب", " ".join(" ".join(map(str, r)) for b in secs[6]["blocks"] if "table" in b for r in b["table"]["rows"])):
            if "دون" in vt and "فلا تُحسب" in vt:
                err.append("verification: scores shown from too small a sample")
    return sorted(set(err), key=err.index)

HEAD7 = ("خلاصة اليوم", "أقرب موجة خصب قادمة", "التشخيص السينوبتيكي للصورة الكبرى", "العوامل الجوية المؤثرة",
         "التوزيع المكاني وقابلية الهطول", "التحقق من التوقعات السابقة", "ما قد يغير التوقع",
         "الرصد الاستباقي للموجات الباردة والحارة القادمة على السعودية")
GRADE = ((1.5, "ضعيفة"), (3.0, "متوسطة"), (9.9, "قوية"))
# the English equivalents the charter allows beside the Arabic term (3 Dec 2026 09:05, part 5)
LATIN7 = ("SBCAPE", "MUCAPE", "MLCAPE", "CAPE", "CIN", "LCL", "LFC", "IVT", "MJO")


def check7(report, st, img=None):
    """the auditor of the daily report charter (layout 7, report7.py, Fahad 3 Dec 2026, docs/REPORT.md): check5's
    core on the seven sections (Arabic only, no repetition, dates, the current wave never dropped, tonight's sea cells
    and sweep named, the index maps of the wave's days, never mm or model rain), the master charter's rules that stay
    (run cycle, no percentage beside a confidence, the strength /5 with its components and weights, the running wave
    in section 1, the Arabian Sea alert), and the charter's own final ten-point review where a machine can check it"""
    import report7
    P = {"heads": HEAD7, "cap": report7.word_cap, "ncol": 6, "sent": 10, "maps": 4, "running": True,
         "latin": LATIN7}
    err = _core(report, st, img, P)
    secs = report.get("sections") or []
    T = _texts(report)
    alltext = "\n".join(t for *_, t in T)
    blk = lambda i: (secs[i].get("blocks") or []) if len(secs) > i else []
    tabs = lambda i: [b["table"] for b in blk(i) if "table" in b]
    sec_text = lambda i: " ".join(t for k, _j, t in T if k == i)
    # the master charter's rules that stay
    if secs and not any("دورة التشغيل" in (b.get("note") or "") for b in blk(0)):
        err.append("today: the run cycle is not stated")
    if re.search(r"(?:الثقة|احتمال(?:ية)?)[^.؛|]{0,25}[٠-٩]+٪", alltext):
        err.append("a percentage given as confidence or probability")
    wt = " ".join(" ".join(map(str, r)) for t in tabs(1) for r in t["rows"])
    if "من ٥" in wt and not any("الوزن" in " ".join(t["head"]) for t in tabs(1)) and "خارج مدى القراءة" not in wt \
            and not any("لا موجة" in (b.get("p") or "") for b in blk(1)):
        err.append("wave: a strength out of 5 without its components and weights")
    tca = (st.get("tc") or {}).get("alert")
    if tca and not any((b.get("p") or "") == tca or any(tca.rstrip(".") in x for x in b.get("ul") or [])
                       for b in blk(0)):
        err.append("today: the Arabian Sea tropical system near the Peninsula is not stated")
    try:
        day0 = date.fromisoformat(report.get("day") or "")
        hd = next((x["h"] for x in blk(0) if (x.get("h") or "").startswith("اليوم") and "موجة" in x["h"]), "")
        para = next((b["p"] for b in blk(1) if (b.get("p") or "").startswith("الموعد: ")), "")
        a_, b2 = _span(hd[hd.find("("):] if hd else para.split("،")[0], day0) if (hd or para) else (None, None)
        if a_ and b2 and a_ <= day0 <= b2:
            if not hd:
                err.append("today: the wave runs today but section 1 does not lead with it")
            if not any(t["head"][0] == "الساعة" for t in tabs(0)):
                err.append("today: the wave runs today but its 3-hourly timeline is missing")
        # review 3: the peak and the days agree between the date line and the day-by-day table
        dd = next((t for t in tabs(1) if t["head"][0] == "اليوم"), None)
        if para and dd and dd["rows"] and not hd:
            a1, _b1 = _span(para.split("،")[0], day0)
            f1, _f2 = _span(dd["rows"][0][0], day0)
            if a1 and f1 and a1 != f1:
                err.append(f"wave: the day-by-day table starts {f1} but the date line gives {a1}")
    except Exception as e:  # noqa: BLE001
        err.append(f"wave focus not checked: {e!r}")
    # the charter's sections: their own pieces
    tt = next((t for t in tabs(0) if t["head"][0] == "المنطقة"), None)
    if tt and tt["head"] != report7.TODAY_HEAD:
        err.append("today: table columns are not the charter's")
    if tt and not any((b.get("p") or "").startswith("الثقة لليوم") for b in blk(0)):
        err.append("today: the day's confidence is not split timing / place / intensity / spread")
    if len(secs) > 1 and not any("لا موجة" in (b.get("p") or "") or "لا تظهر في توقع الليلة موجة" in (b.get("p") or "")
                                 for b in blk(1)):
        hs = [b.get("h") or "" for b in blk(1)]
        for need in ("تطور الموجة يومًا بيوم", "مصادر قوتها وضعفها", "تقييم الموجة"):
            if need not in hs:
                err.append(f"wave: «{need}» missing")
        if not any((b.get("p") or "").startswith("المكون الحاسم") for b in blk(1)) and "الوزن" in " ".join(
                " ".join(t["head"]) for t in tabs(1)):
            err.append("wave: the decisive limiting component is not named")
    if len(secs) > 1 and not any(t["head"][0] == "الموجة" for t in tabs(1)) and "لا تظهر" not in sec_text(1):
        err.append("wave: the table of waves and trough signs to the end of the range is missing")
    ct = next((t for t in tabs(2) if t["head"][0] == "التغير"), None)
    if ct and (ct["head"] != ["التغير", "أثره في التوقع", "تصنيفه"] or any(r[2] == "غير مؤثر" for r in ct["rows"])):
        err.append("synoptic: the changes table is not «change | effect | class» of substantive changes")
    if len(secs) > 5:
        hs = [b.get("h") or "" for b in blk(5)]
        if not any(h.startswith("أ. توقع الأمس") for h in hs) or "ب. الأداء التراكمي" not in hs:
            err.append("verification: yesterday and the cumulative log are not kept apart")
        q = st.get("qpf_cmp") or {}
        if q.get("d") == report.get("day") and q.get("models") and "سجل الاستقلالية عن النماذج" not in hs:
            err.append("verification: the independence log is missing")
        vt = " ".join(b.get("p") or "" for b in blk(5))
        if re.search(r"نسبة الاكتشاف|الإنذار الكاذب", " ".join(" ".join(map(str, r)) for t in tabs(5) for r in t["rows"])) \
                and "دون" in vt and "فلا تُحسب" in vt:
            err.append("verification: scores shown from too small a sample")
    vt7 = next((t for t in tabs(6)), None)
    if vt7 and vt7["head"] != ["المتغير", "الوضع الحالي", "البديل", "الأثر", "الثقة في البديل"]:
        err.append("change: the variables table is not «state | alternative | effect | confidence»")
    if len(secs) > 4 and "الملحق المنهجي" in sec_text(4) and not report.get("method"):
        err.append("maps: the methodology appendix is missing")
    if len(secs) > 4 and "معدل تناقص الحرارة ٩٢٥" in sec_text(4):
        err.append("maps: the index method is repeated in the section (it lives in the appendix)")
    # the final ten-point review (charter part 7), where a machine can check it
    if tt:
        import report7 as R7
        for r in tt["rows"]:
            if "تضاريسي" in r[4] and (r[0] in R7.FLAT or any(f in r[1] for f in ("ساحل الخليج", "الأحساء", "حفر الباطن"))):
                err.append(f"review 2: a terrain mechanism on flat land ({r[1]})")
            if r[4].startswith("هطول طبقي") and "رعد" in r[3]:
                err.append(f"review 7: stratiform mechanism with thunder ({r[1]})")
            if r[5] not in ("عالية", "متوسطة", "منخفضة"):
                err.append(f"today: confidence word {r[5]!r}")
    at = next((t for t in tabs(1) if t["head"][:2] == ["عنصر التقييم", "النتيجة"]), None)
    if at:
        rr = {r[0]: r[1] for r in at["rows"]}
        m = re.match(r"([٠-٩]+(?:٫[٠-٩])?) من ٥", rr.get("القوة العامة", ""))
        if m and rr.get("تصنيف الشدة"):
            v = float(m.group(1).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")))
            g = next(w for x, w in GRADE if v < x)
            if rr["تصنيف الشدة"] != g:
                err.append(f"review 4: grade «{rr['تصنيف الشدة']}» for a strength of {v}")
        if "قوتها على مستوى المملكة" not in rr and "(تزامن المكونات" in rr.get("القوة العامة", ""):
            err.append("wave: the Kingdom-scale strength is not kept apart from the local coincident strength")
    if len(secs) > 3:
        s4 = sec_text(3)
        if "و. موجات كلفن" in s4 and "ليست دليل" not in s4:
            err.append("review 6: velocity potential given without its limit (not a lift by itself)")
        if (st.get("river") or {}).get("rows") and not re.search(r"(^|\s)(أ|ب|ج|د|هـ|و|ز)\. نقل بخار الماء", s4):
            err.append("review 5: the active moisture feed (river) is missing beside the stored moisture")
    for i in (0, 1, 4):
        if len(secs) > i and re.search(r"[٠-٩]\s*ملم", sec_text(i)):
            err.append(f"review 9: millimetres in section {i + 1} (model rain is never our call)")
    err += _review13(report, st, secs, T, blk, tabs, sec_text)
    err += _thermal8(secs, blk, tabs)
    return sorted(set(err), key=err.index)


def _thermal8(secs, blk, tabs):
    """section 8, the early warning of cold and heat waves (Fahad 3 Dec 2026 10:40): the fixed table with its eleven
    rows in order, the charter's words for level, severity and confidence, a reading that names no wave said
    explicitly, and the evolution log"""
    import thermalreport as TR
    if len(secs) < 8:
        return ["thermal: section 8 (early warning of cold and heat waves) is missing"]
    err = []
    t = next((x for x in tabs(7) if x["head"] == TR.TABLE_HEAD), None)
    if not t:
        return ["thermal: the fixed table «العنصر | التحليل» is missing"]
    if [r[0] for r in t["rows"]] != list(TR.ROWS):
        err.append("thermal: the table rows are not the charter's eleven in order")
    v = {r[0]: r[1] for r in t["rows"]}
    if v.get("مستوى الإنذار") not in TR.LEVELS:
        err.append("thermal: the warning level is not one of the five")
    if v.get("درجة الثقة") not in TR.CONF:
        err.append("thermal: the confidence is not منخفضة / متوسطة / مرتفعة")
    lv = v.get("مستوى الإنذار")
    sv = v.get("شدة الحالة") or ""
    if lv != TR.LEVELS[0] and not any(sv.startswith(x) for x in TR.SEVERITY):
        err.append("thermal: the severity is not محدودة / ملحوظة / قوية / شديدة")
    ps = " ".join(b.get("p") or "" for b in blk(7))
    if lv == TR.LEVELS[0] and "لا توجد موجة" not in ps:
        err.append("thermal: no wave, but the section does not say so explicitly")
    if "علامات بعيدة" not in ps and "العلامات البعيدة" not in ps:
        err.append("thermal: the long-range signs are not stated")
    if not any(x["head"] == TR.LOG_HEAD and x["rows"] for x in tabs(7)):
        err.append("thermal: the evolution log is missing")
    if not any("المصدر" in (b.get("note") or "") for b in blk(7)):
        err.append("thermal: the data provenance is missing")
    return err


def _review13(report, st, secs, T, blk, tabs, sec_text):
    """the expanded charter's final 13-point review (Fahad 3 Dec 2026 09:05, docs/REPORT.md) where a machine can
    check it: the physical verdict, units and sign conventions, the word «نهر جوي», count vs area, the areal
    verification, provenance, section 7's direction and no contradiction with section 2, no assertive «ستحدث»"""
    import report7 as R7
    err = []
    allt = "\n".join(t for *_, t in T) + "\n" + "\n".join(x for i in range(len(secs)) for b in blk(i) for x in b.get("ul") or [])
    # 4: the physical verdict closes section 3 with its five answers
    hs3 = [b.get("h") for b in blk(2)]
    if len(secs) > 2:
        if "الحكم الفيزيائي النهائي للحالة" not in hs3:
            err.append("review 4: the physical verdict «الحكم الفيزيائي النهائي للحالة» is missing from section 3")
        else:
            k = hs3.index("الحكم الفيزيائي النهائي للحالة")
            ul = (blk(2)[k + 1].get("ul") if k + 1 < len(blk(2)) else None) or []
            if [x[:2] for x in ul] != ["١.", "٢.", "٣.", "٤.", "٥."]:
                err.append("review 4: the physical verdict does not answer its five questions in order")
    # 6: units and sign conventions
    for i in range(len(secs)):
        t = sec_text(i) + " " + " ".join(" ".join(tb["head"]) for tb in tabs(i))
        if ("باسكال/ث" in t or "أوميغا" in t) and "السالب صعود" not in t:
            err.append(f"review 6: omega in section {i + 1} without its sign convention")
        if "CIN" in t and "السالب كبح" not in t:
            err.append(f"review 6: CIN in section {i + 1} without its sign convention")
        for tb in tabs(i):
            h = " ".join(tb["head"])
            if "طاقة الحمل" in h and "CAPE" not in h:
                err.append(f"review 6: a CAPE column in section {i + 1} without its type")
    # 7: «نهر جوي» never without its criteria (the stored data cannot show them)
    if re.search(r"نهر جوي|النهر الجوي|(?<!\w)النهر(?!\w)|(?<!\w)للنهر(?!\w)", allt):
        err.append("review 7: «نهر جوي» used though its classification criteria cannot be shown; say «تدفق رطوبي»")
    # 8: count, computed area and intensity kept apart; the area from the grid, never from a count
    if len(secs) > 4 and not any(tb["head"][:3] == ["اليوم", "مناطق التحليل المرشحة", "المساحة المحسوبة"] for tb in tabs(4)):
        err.append("review 8: section 5 does not keep the count, the computed area and the intensity apart")
    if len(secs) > 4 and not any(tb["head"][:2] == ["المنطقة", "فرصة الهطول"] for tb in tabs(4)):
        err.append("section 5: the region distribution table is missing")
    try:
        d0 = date.fromisoformat(report.get("day") or "")
        want = R7.area_of(st, d0)
        m = re.search(r"مساحته المحسوبة ([^؛.]+?من مساحة المملكة)", sec_text(0))
        if m and want and m.group(1) != want:
            err.append(f"review 8: today's area «{m.group(1)}» is not the computed «{want}»")
    except Exception:  # noqa: BLE001
        pass
    if re.search(r"(?:انتشار|انتشاره)[^.؛]{0,12}(?:محدود|متوسط|واسع)، (?:أقل|أكثر|بين)", sec_text(0)):
        err.append("review 8: a spread band from a count of regions in section 1")
    # 10: yesterday on the whole region, never its wettest point
    if len(secs) > 5:
        yt = next((tb for tb in tabs(5) if tb["head"][:2] == ["المنطقة", "توقعنا"]), None)
        if yt is None and any(tb["head"][:2] == ["المنطقة", "حكمنا"] for tb in tabs(5)):
            err.append("review 10: yesterday is judged on its wettest points, not on the region's area")
        if yt is not None:
            if yt["head"] != R7.YHEAD:
                err.append("review 10: yesterday's table is not «region | forecast | observed | match | error | lesson»")
            if any(re.search(r"ملم في ", str(x)) for r in yt["rows"] for x in r):
                err.append("review 10: a point reading judges a region")
            if "جرى التحقق" not in sec_text(5):
                err.append("review 10: the counts of verified and unverifiable cases are not given")
    # provenance: the model and its run beside the important values
    if len(secs) > 2 and any(tb["head"][0] == "الوقت" for tb in tabs(2)) and not any(
            "دورة" in (b.get("h") or "") for b in blk(2)):
        err.append("provenance: the 24-72 h table has no model run")
    if len(secs) > 3 and any("SBCAPE" in tb["head"] for tb in tabs(3)) and "وقت التنبؤ" not in sec_text(3):
        err.append("provenance: the sounding table has no run and valid time")
    # 11: section 7 says strengthen / weaken / move, and never «no wave» beside a wave
    ct = next(iter(tabs(6)), None) if len(secs) > 6 else None
    if ct:
        if any(not str(r[3]).startswith(("تعزيز", "إضعاف", "تغيير المناطق")) for r in ct["rows"]):
            err.append("review 11: a variable of section 7 without its direction (strengthen / weaken / move)")
        if any("لا موجة قريبة" in str(r[1]) for r in ct["rows"]) and any(
                (b.get("p") or "").startswith("الموعد: ") for b in blk(1)):
            err.append("review 11: section 7 says «لا موجة قريبة» while section 2 holds a wave")
    if any((b.get("p") or "").startswith("الموعد: ") for b in blk(1)):
        for need in ("مصدر الرطوبة وآلية وصولها: ", "اتجاهها: "):
            if not any((b.get("p") or "").startswith(need) for b in blk(1)):
                err.append(f"wave: «{need.strip(': ')}» missing")
    # 13: no assertive wording the data cannot carry
    m = re.search(r"(?<!\w)(?:ستحدث|سيحدث|ستهطل|سيهطل|ستمطر|حتمًا)(?!\w)", allt)
    if m:
        err.append(f"review 13: assertive «{m.group(0)}»")
    return err


OUT_DIR = None


def out_missing(imgs, st):
    import os
    d = OUT_DIR or ""
    return bool(d) and any(not os.path.exists(os.path.join(d, "fig", b["img"])) for b in imgs)


# the words of a rain window («منتصف الليل، ثم من الثالثة عصرًا إلى التاسعة ليلًا»)
TIME_W = set("""من إلى حتى ثم أو بعد قبل بين منتصف الليل الليلة الفجر الصباح الظهر العصر المغرب العشاء المساء الواحدة الثانية
الثالثة الرابعة الخامسة السادسة السابعة الثامنة التاسعة العاشرة الحادية الثانية عشرة فجرًا صباحًا ظهرًا عصرًا مساءً ليلًا
نهارًا وليلًا وفجرًا ومساءً""".split())


def _hours_only(words, least=4):
    """a run of words that is little more than a rain window. The table and the town's line must give the SAME hours, so
    equal hours are agreement, not repetition (1 Jan 2027: Taif's two windows held back the whole report of 2 Jan)"""
    return sum(1 for x in words if x.strip("،؛.:|()") and x.strip("،؛.:|()") not in TIME_W) < least


def check8(report, st, img=None):
    """the auditor of the nightly report (layout 8): since 17 Dec 2026 the six sections of layout6.py in order (Fahad:
    «عدل التقرير من الان وانشره»), the run cycle, Arabic only, the rain table «مرجحة»/«متوقعة» only, no trough credited
    to a region it does not reach, a town in one row only, no «محتمل» in the summary/table, ONE tropical phase across
    the report, a glimpse never called a wave, no repeated run of 8 words across sections, the word cap"""
    import report8
    err = []
    secs = report.get("sections") or []
    heads = list(report8.HEAD)
    if len(secs) != len(heads):
        err.append(f"sections: {len(secs)} instead of {len(heads)}")
    for i, s_ in enumerate(secs):
        h = s_.get("heading") or ""
        ok = h == f"{_ar(i + 1)}. {heads[i] if i < len(heads) else ''}" or (i == 5 and h == f"{_ar(6)}. {report8.HEAD_HOT}")
        if not ok:
            err.append(f"section {i + 1}: heading {h!r}")
        if not s_.get("blocks"):
            err.append(f"section {i + 1}: empty")
        if s_.get("kind") == "error":
            err.append(f"section {i + 1}: failed to build")
    T = _texts(report)
    alltext = "\n".join(t for *_, t in T)
    blk = lambda i: (secs[i].get("blocks") or []) if len(secs) > i else []
    if secs and not any("دورة التشغيل" in (b.get("note") or "") for b in blk(0)):
        err.append("today: the run cycle is not stated")
    al = report.get("alert") or {}
    if al:      # the 160E alert box (wheel.alert): Arabic only, as the sections
        alltext += "\n" + "\n".join([al.get("title") or "", al.get("p") or ""] + list(al.get("ul") or []))
    lat = sorted(set(x for x in re.findall(r"[A-Za-z]+", alltext) if x not in LATIN7))
    if lat:
        err.append(f"latin words: {lat[:5]}")
    towns = {}
    for b in blk(1):
        for r in (b.get("table") or {}).get("rows") or []:
            if not any(w in r[-1] for w in ("مرجح", "متوقع")):
                err.append(f"rain table: a row below «مرجحة»: {r[0]} {r[-1]}")
            if "أخدود" in r[-1] and r[0] in report8.SOUTH:
                err.append(f"rain table: trough credited to the south-west: {r[0]}")
            if str(r[1]).strip() == report8.NO_TOWN:      # not a town: several regions may carry it
                continue
            for x in re.split(r"،|\sو(?=\S)", str(r[1])):
                x = x.strip()
                if x and x in towns and towns[x] != r[0]:
                    err.append(f"rain table: {x} in two rows ({towns[x]}, {r[0]})")
                towns.setdefault(x, r[0])
    for i in (0, 1):
        for b in blk(i):
            t = " ".join([b.get("p") or ""] + list(b.get("ul") or []) +
                         [str(c) for r in (b.get("table") or {}).get("rows") or [] for c in r])
            if re.search(r"\bمحتمل(ة)?\b", t) and "لا ترقى" not in t:
                err.append(f"section {i + 1}: «محتمل» used")
    ph = set()
    for _k, _j, t in _texts(report):
        for m in re.finditer(r"(?:في|بين) (?:الطور|طوره|الطورين) (ال\S+)", t):
            ph.add(m.group(1))
    if len(ph) > 1:
        err.append(f"tropical phase not one story: {sorted(ph)}")
    for b in blk(0):
        for x in b.get("ul") or []:
            if x.startswith("لمحة") and "موجة" in x and "لا ترقى إلى موجة" not in x:
                err.append("summary: a glimpse called a wave")
    seen = {}
    for k, _j, t in T:
        w = re.findall(r"\S+", t)
        for i in range(len(w) - 7):
            if _hours_only(w[i:i + 8]):
                continue
            g = " ".join(w[i:i + 8])
            if g in seen and seen[g] != k:
                err.append(f"repeated clause (sections {seen[g] + 1} and {k + 1}): {g[:60]}")
                break
            seen.setdefault(g, k)
    if (report.get("words") or 0) > report8.word_cap(report):
        err.append(f"words: {report.get('words')} > {report8.word_cap(report)}")
    return err
