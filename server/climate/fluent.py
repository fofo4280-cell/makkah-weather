"""The report's plain, flowing sentences (Fahad 16 Dec 2026: «جميل جدا.. اكتب بهذه اللغة الرشيقة في التقرير ... خصص سطر في
التقرير للطقس اليوم في الجموم، مكة وجدة والطائف»).

tropical(st, d0, nw, C, th): the tropical source in one paragraph, from the night's data only (the tested wheel, the
warm event's place on the 800 hPa convergence map (lowwarm pool rows), the one next-window answer (nextwin.read) and
the cold troughs ahead): where the warm event is now, where it is heading, what that means for our chances and why,
with the window's dates. Nothing is hard-coded: every place, phase and date comes from st.

cities_fetch(om, d0): the hourly ECMWF (IFS 0.25, corrected to each town's height by Open-Meteo; GFS only if ECMWF
does not answer) of Al-Jumum, Makkah, Jeddah and Taif for the Makkah day and the next dawn -> st["cities"].
cities(st, d0, rows): one sentence per town: the sky by part of the day, rain (our 3 km model's table first, then
ECMWF), the wind and its turn between day and night, the maximum and minimum. Taif's line ends with its peaks and
heights (الشفا، الهدا، السيل الكبير) only on a day of rain, fog (RH >= 95 % under >= 80 % low cloud for 2 h) or a
dawn of 5 °C or colder (peaks()).
"""
from datetime import date, timedelta

from report2 import ar

AR_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر")
AR_DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")
ORD = {1: "الأول", 2: "الثاني", 3: "الثالث", 4: "الرابع", 5: "الخامس", 6: "السادس", 7: "السابع", 8: "الثامن"}


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def dm(d):
    d = _d(d)
    return f"{ar(d.day)} {AR_MONTHS[d.month - 1]}"


def span(a, b):
    a, b = _d(a), _d(b)
    if a == b:
        return dm(a)
    if a.month == b.month:
        return f"{ar(a.day)} إلى {ar(b.day)} {AR_MONTHS[a.month - 1]}"
    return f"{dm(a)} إلى {dm(b)}"


def place(lon, lat=0.0):
    """the warm event's place in plain words, from its longitude (and latitude near Australia)"""
    lon = lon % 360
    if 40 <= lon < 62:
        return "غرب المحيط الهندي"
    if 62 <= lon < 80:
        return "وسط المحيط الهندي"
    if 80 <= lon < 100:
        return "شرق المحيط الهندي"
    if 100 <= lon < 135:
        return "شمال أستراليا" if lat <= -12 else "القارة البحرية (إندونيسيا)"
    if 135 <= lon < 180:
        return "غرب المحيط الهادئ"
    if 180 <= lon < 250:
        return "وسط المحيط الهادئ"
    if 250 <= lon < 310:
        return "شرق المحيط الهادئ والأمريكتين"
    return "الأطلسي وأفريقيا"


def _in_io(lon):
    return 40 <= lon % 360 < 100


def _warm_rows(st):
    rows = (((st.get("lowwarm") or {}).get("pool") or {}).get("rows")) or []
    out = []
    for r in rows:
        m = (r.get("cst") or {}).get("max")
        if m and len(m) >= 3 and m[0] is not None:
            out.append((_d(r["d"]), float(m[1]), float(m[2]), float(m[0])))
    return out


def tropical(st, d0, nw, C=None, th=None):
    """the tropical source paragraph (see the module text), or None when the wheel is not read"""
    import wheel as WH
    d0 = _d(d0)
    wh = WH.of(st)
    if not wh or not wh.get("obs"):
        return None
    o = wh["obs"][-1]
    fc = wh.get("fc") or []
    c = WH.cls(o)
    S = []
    # 1. where the warm event is and where it is heading
    W = _warm_rows(st)
    now = next((w for w in W if w[0] == d0), W[0] if W else None)
    lon0 = None
    if now:
        lon0, lat0 = now[1], now[2]
        word = "نشط" if o["amp"] >= 1.5 else "واضح" if o["amp"] >= 1 else "ضعيف"
        t = f"الحدث الدافئ {word} الآن فوق {place(lon0, lat0)}"
        ahead = sorted(w[1] % 360 for w in W if 5 <= (w[0] - d0).days <= 12)
        if len(ahead) >= 3:
            med = ahead[len(ahead) // 2]
            mv = (med - lon0 % 360 + 180) % 360 - 180
            p2 = place(med, -15 if med > 110 and any(w[2] <= -12 for w in W if (w[0] - d0).days >= 5) else 0)
            if mv >= 8 and p2 != place(lon0, lat0):
                t += f"، ويتجه شرقًا نحو {p2}"
            elif mv >= 8:
                t += "، ويتقدم شرقًا ببطء"
            elif mv <= -8:
                t += f"، ويتراجع غربًا نحو {p2}"
            else:
                t += "، ويبقى قريبًا منه في الأيام القادمة"
        S.append(t + ".")
        # the switch of deep tropical convection (Fahad 16 Dec 2026: «فكر في الحدث الدافئ كمفتاح التشغيل للحمل
        # الحراري العميق القوي»): its strength (wheel amplitude) and its extent (share of the 45 N-45 S band in a
        # warm event, the corner figure of the warm-event map)
        r0 = next((r for r in (((st.get("lowwarm") or {}).get("pool") or {}).get("rows") or [])
                   if _d(r["d"]) == d0), None)
        cov = ((r0 or {}).get("cst") or {}).get("cov")
        if cov is not None:
            ext = "واسع" if cov >= 55 else "متوسط الاتساع" if cov >= 45 else "محدود"
            strong = o["amp"] >= 1.5
            t = f"وهو {ext} يغطي {ar(int(cov))}٪ من الحزام المداري"
            if strong and cov >= 45 and _in_io(lon0):
                t += "، فمفتاح الحمل العميق مفتوح بقوة فوق الهندي، وتُستهلك الطاقة والرطوبة هناك بدل أن تتجه شمالًا إلينا"
            elif strong and cov >= 45:
                t += f"، فمفتاح الحمل العميق مفتوح بقوة فوق {place(lon0, lat0)}، وأثره يصل أنماط المطر عالميًا بعد أيام"
            elif not strong:
                t += "، فمفتاح الحمل العميق مفتوح بلا قوة كافية ليقود الأنماط وحده"
            if strong and cov >= 55:   # Fahad 16 Dec 2026: a wide, strong warm event damps Kelvin and lifts Rossby
                t += "؛ وفي بيئة دافئة بهذا الاتساع والقوة يخفت نشاط موجات كلفن ويعلو نشاط روسبي"
            S.append(t + ".")
        # the core and the countries under the warm event with heavy rain or floods (wcevent.py; Fahad 16 Dec 2026:
        # «اذكر الدول المتأثرة بالحدث الدافئ والمتوقع يكون عليها أمطار غزيرة أو فيضانات»)
        wce = (((st.get("lowwarm") or {}).get("pool") or {}).get("wce")) or {}
        for k in ("core_read", "countries_read"):
            if wce.get(k):
                S.append(wce[k])
    else:
        S.append(f"التذبذب المداري الآن فوق {WH.WHERE.get(o['phase'], '')}.")
    # 2. what the phase means, and how it evolves (the tested wheel)
    role = {"supr": "كابح لأمطار المملكة", "sup": "داعم لأمطار المملكة", "sup6": "يمهّد للدعم ولا يكفي وحده",
            "mid": "محايد لأمطار المملكة"}.get(c)
    if role:
        t = f"والطور {ORD.get(o['phase'], ar(o['phase']))} {role}"
        nxt = []
        for r in fc:
            if r["amp"] >= 1 and r["phase"] != o["phase"] and r["phase"] not in [x["phase"] for x in nxt]:
                nxt.append(r)
        weak = next((r for r in fc if r["amp"] < 1), None)
        if nxt:
            r = nxt[0]
            rr = {"supr": "كابح", "sup": "داعم", "sup6": "ممهّد", "mid": "محايد"}.get(WH.cls(r), "")
            t += f"، ثم ينتقل إلى الطور {ORD.get(r['phase'], ar(r['phase']))} {rr} قرابة {dm(r['d'])}"
        elif weak:
            t += f"، ثم يضعف التذبذب من {dm(weak['d'])}"
        S.append(t + ".")
    else:
        S.append("والتذبذب ضعيف الآن، فلا يدعم أمطارنا ولا يكبحها.")
    # 3. what that means for our chances, and what brings anything before the window
    nw = nw or {}
    st_ = nw.get("state")
    a = _d(nw["a"]) if nw.get("a") else None
    b = _d(nw["b"]) if nw.get("b") else None
    cold_before = None
    if C is not None:
        signs = [x for x in C.get("wall") or [] if x.get("sign") and not x.get("glimpse") and _d(x["start"]) > d0
                 and (a is None or _d(x["start"]) < a)]
        if signs:
            cold_before = _d(signs[0]["start"])
    if cold_before is None and th and th.get("kind") == "cold" and th.get("a"):
        if _d(th["a"]) >= d0 and (a is None or _d(th["a"]) < a):
            cold_before = _d(th["a"])
    # one name for the same cold spell across the report (17 Dec 2026: «دفعة» here, «موجة» in the cold section)
    wave_ = bool(th and th.get("wave") and th.get("a") and cold_before == _d(th["a"]))
    like = ((f"، مثل الموجة الباردة الجافة التي تبدأ {AR_DAYS[cold_before.weekday()]}" if wave_ else
             f"، مثل دفعة {AR_DAYS[cold_before.weekday()]} الباردة الجافة") if cold_before else "")
    if st_ == "now":
        S.append("ونحن الآن داخل نافذة خصب" + (f" تمتد حتى {dm(b)}" if b else "")
                 + "، فأي أخدود يلتقي بالرطوبة فيها يجد البيئة مهيأة.")
    elif st_ == "coming" and a:
        if c in ("supr", "weak", "mid"):
            S.append(f"لذلك فرص المطر على المملكة محدودة حتى نحو {dm(a)}، وما يحدث قبلها يأتي من الأخاديد الباردة "
                     f"وحدها{like}.")
        src = nw.get("src")
        if src == "wave":
            cond = "ويكتمل فيها أخدود يلتقي بالرطوبة"
        else:
            cond = "بشرط أن يصلها أخدود يلتقي بالرطوبة"
        if lon0 is not None and _in_io(lon0) and src != "wave":
            lead = "وحين تبتعد بيئة الدفء عن الهندي تفتح نافذة الخصب"
        elif src == "wheel":
            lead = "وحين يعود التذبذب إلى طور الدعم تفتح نافذة الخصب"
        else:
            lead = "وتفتح نافذة الخصب"
        conf = nw.get("conf")
        S.append(f"{lead} من {span(a, b or a)}، {cond}."
                 + (f" والثقة {conf}" + (" لبعد الموعد." if conf in ("منخفضة", "ضعيفة") else ".") if conf else ""))
    else:
        hz = nw.get("horizon")
        S.append("لذلك لا نافذة خصب قريبة" + (f" حتى {dm(hz)} على الأقل" if hz else "")
                 + f"، وما يحدث قبلها يأتي من الأخاديد الباردة وحدها{like}.")
    return " ".join(S)


# ------------------------------------------------------------------ today in the four towns of Makkah's area
TOWNS = (("الجموم", 21.617, 39.698), ("مكة المكرمة", 21.422, 39.826), ("جدة", 21.543, 39.173),
         ("الطائف", 21.270, 40.416))
# Taif's peaks and heights (Fahad 17 Dec 2026: «ضع بالاعتبار مع الطائف الشفا والهدا والسيل ... اذا كان عليها مطر او ضباب
# او اجواء باردة جدا اذكرها»): named after Taif's line only on a day of rain, fog or a very cold dawn
PEAKS = (("الشفا", 21.070, 40.345), ("الهدا", 21.360, 40.285), ("السيل الكبير", 21.630, 40.420))
HOURLY = ("temperature_2m", "relative_humidity_2m", "cloud_cover", "cloud_cover_low", "precipitation",
          "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
FOG_RH, FOG_LOW, FOG_HOURS = 95, 80, 2      # cloud on the ground: near-saturated air under a low deck, >= 2 hours
COLD, VCOLD = 5, 2                           # «باردة جدًا» / «شديدة البرودة» at the dawn minimum (°C)
EC, GFS = "ecmwf_ifs025", "gfs_seamless"


def cities_fetch(om, d0, log=print):
    """the hourly ECMWF of the four towns for the Makkah day d0 and the next morning; GFS where ECMWF is empty"""
    import sa_geo as G
    d0 = _d(d0)
    q = {"hourly": ",".join(HOURLY), "models": f"{EC},{GFS}", "timezone": "Asia/Riyadh",
         "start_date": d0.isoformat(), "end_date": (d0 + timedelta(days=1)).isoformat(), "wind_speed_unit": "kmh"}
    pl = TOWNS + PEAKS
    js = om.get(G.FORECAST, q, [t[1] for t in pl], [t[2] for t in pl], weight=2)
    out = {"day": d0.isoformat(), "c": {}, "src": {"ec": 0, "gfs": 0}}
    for (nm, _la, _lo), j in zip(pl, js):
        h = j.get("hourly") or {}
        tm = h.get("time") or []
        rec = {"time": tm}
        for v in HOURLY:
            e = h.get(f"{v}_{EC}") or []
            g = h.get(f"{v}_{GFS}") or []
            col = []
            for k in range(len(tm)):
                x = e[k] if k < len(e) else None
                if x is None:
                    x = g[k] if k < len(g) else None
                    if x is not None and v == "temperature_2m":
                        out["src"]["gfs"] += 1
                elif v == "temperature_2m":
                    out["src"]["ec"] += 1
                col.append(x)
            rec[v] = col
        rec["elev"] = j.get("elevation")
        out["c"][nm] = rec
    log(f"cities: {len(out['c'])} towns and peaks, hours ECMWF {out['src']['ec']}, GFS {out['src']['gfs']}")
    return out


DIRS = ("شمالية", "شمالية شرقية", "شرقية", "جنوبية شرقية", "جنوبية", "جنوبية غربية", "غربية", "شمالية غربية")
PARTS = (("فجرًا", 3, 6), ("صباحًا", 6, 12), ("بعد الظهر", 12, 17), ("مساءً", 17, 21), ("ليلًا", 21, 24))
PARTS3 = (("حتى الظهر", 3, 12), ("بعد الظهر", 12, 18), ("ليلًا", 18, 24))


def _dir(ds):
    import math
    if not ds:
        return None
    x = sum(math.sin(math.radians(d)) for d in ds)
    y = sum(math.cos(math.radians(d)) for d in ds)
    a = (math.degrees(math.atan2(x, y)) + 360) % 360
    return DIRS[int((a + 22.5) // 45) % 8]


def _speed(v):
    return "خفيفة" if v < 12 else "معتدلة" if v < 25 else "نشطة" if v < 40 else "قوية"


def _sky(tc, lc):
    """three plain classes, and low cloud named when it is most of the cloud (stratocumulus from the sea)"""
    if tc is None:
        return None
    if tc < 25:
        return "صحو"
    if lc is not None and lc >= 35 and lc >= 0.6 * tc:
        return "سحب منخفضة"
    return "غائم جزئيًا" if tc < 65 else "غائم"


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def _deg(v):
    v = int(round(v))
    return ("‎−" + ar(-v) if v < 0 else ar(v)) + "°"


def _town(nm, rec, d0, rows):
    tm = rec.get("time") or []
    idx = {}
    for k, s in enumerate(tm):
        idx[(s[:10], int(s[11:13]))] = k
    day, nxt = d0.isoformat(), (d0 + timedelta(days=1)).isoformat()

    def col(v, d, h0, h1):
        return [rec[v][idx[(d, h)]] for h in range(h0, h1) if (d, h) in idx and idx[(d, h)] < len(rec[v])]

    T = [x for x in col("temperature_2m", day, 0, 24) if x is not None]
    if not T:
        return None
    # the sky part by part, consecutive parts with the same sky joined
    sk = []
    for lab, h0, h1 in PARTS3:
        w = _sky(_mean(col("cloud_cover", day, h0, h1)), _mean(col("cloud_cover_low", day, h0, h1)))
        if w:
            if sk and sk[-1][0] == w:
                sk[-1][1].append(lab)
            else:
                sk.append([w, [lab]])
    if len(sk) == 1:
        sky = f"{sk[0][0]} طوال اليوم"
    elif len(sk) == 3 and sk[0][0] == sk[2][0]:
        sky = f"{sk[0][0]} أغلب اليوم، و{sk[1][0]} بعد الظهر"
    else:      # in the order of the day
        parts = []
        for n, (w, p) in enumerate(sk):
            when = "بقية اليوم" if n == len(sk) - 1 and len(p) >= 2 and n > 0 else " و".join(p)
            parts.append(f"{w} {when}")
        sky = "، ثم ".join(parts)
    # rain: our 3 km model's table first (the report's own rows), then ECMWF
    import report8
    tg = report8.town_grade(nm)       # the town's own grade, never the strongest one of its region
    rain = f"و{tg[0]} {tg[1]} {tg[2]}" if tg else None
    for r in rows or []:
        if rain:
            break
        toks = [x.strip() for x in str(r[1]).replace(" و", "،").split("،")]
        # «هضبة الطائف» counts for Taif (17 Dec 2026: the table gave the plateau showers, Taif's line had none)
        if any(x in (nm, nm.replace("مكة المكرمة", "مكة")) or x.endswith(" " + nm) for x in toks):
            rain = f"و{r[3]} {r[2]}"
            break
    if rain is None:
        best = None
        for lab, h0, h1 in PARTS:
            p = sum(x for x in col("precipitation", day, h0, h1) if x is not None)
            if best is None or p > best[0]:
                best = (p, lab)
        if best and best[0] >= 1:
            rain = f"ومطر خفيف محتمل {best[1]}"
        elif best and best[0] >= 0.1:
            rain = f"ورذاذ محتمل {best[1]}"
        else:
            rain = "ولا مطر"
    # the wind: day and night, and its turn
    ws_d, wd_d = col("wind_speed_10m", day, 9, 18), col("wind_direction_10m", day, 9, 18)
    ws_n, wd_n = col("wind_speed_10m", day, 20, 24) + col("wind_speed_10m", nxt, 0, 6), \
        col("wind_direction_10m", day, 20, 24) + col("wind_direction_10m", nxt, 0, 6)
    dd, dn = _dir([x for x in wd_d if x is not None]), _dir([x for x in wd_n if x is not None])
    sd, sn = _mean(ws_d), _mean(ws_n)
    gust = max([x for x in col("wind_gusts_10m", day, 0, 24) if x is not None] or [0])
    wind = ""
    if dd and sd is not None:
        wind = f"ورياح {dd} {_speed(sd)} نهارًا"
        if dn and sn is not None and (dn != dd or _speed(sn) != _speed(sd)):
            wind += f" تصير {dn} {_speed(sn)} ليلًا" if dn != dd else f" وتصير {_speed(sn)} ليلًا"
        if gust >= 40:
            wind += f" مع هبات تبلغ {ar(int(round(gust)))} كم/س"
    # the next dawn, when it changes the picture (rain or a turn of the wind)
    pn = sum(x for x in col("precipitation", nxt, 0, 9) if x is not None)
    if pn >= 0.1 and rain == "ولا مطر":
        rain = (f"ولا مطر اليوم، ثم {'مطر خفيف' if pn >= 1 else 'رذاذ'} محتمل فجر "
                f"{AR_DAYS[(d0 + timedelta(days=1)).weekday()]}")
    hi, lo = max(T), min(T)
    s = f"{nm}: {sky}، {rain}" + (f"، {wind}" if wind else "")
    return s + f"؛ العظمى {_deg(hi)} والصغرى {_deg(lo)}."


def _peak(nm, rec, d0, rows):
    """what is worth saying on one of Taif's peaks today: rain, fog, a very cold dawn; None when nothing"""
    tm = rec.get("time") or []
    idx = {(t[:10], int(t[11:13])): k for k, t in enumerate(tm)}
    day = d0.isoformat()

    def col(v, h0, h1):
        c = rec.get(v) or []
        return [c[idx[(day, h)]] if idx.get((day, h), 10 ** 6) < len(c) else None for h in range(h0, h1)]

    def part(h):
        for lab, h0, h1 in PARTS:
            if h0 <= h < h1:
                return lab
        return "ليلًا" if h >= 21 else "فجرًا"

    said = []
    # rain: our own table first, then ECMWF
    import report8
    tg = report8.town_grade(nm)
    rain = f"{tg[0]} {tg[1]} {tg[2]}" if tg else None
    short = nm.replace("السيل الكبير", "السيل")
    for r in rows or []:
        if rain:
            break
        if short in str(r[1]):
            rain = f"{r[3]} {r[2]}"
            break
    if rain is None:
        best = None
        for lab, h0, h1 in PARTS:
            p = sum(x for x in col("precipitation", h0, h1) if x is not None)
            if best is None or p > best[0]:
                best = (p, lab)
        if best and best[0] >= 1:
            rain = f"مطر خفيف محتمل {best[1]}"
        elif best and best[0] >= 0.2:
            rain = f"رذاذ محتمل {best[1]}"
    if rain:
        said.append(rain)
    # fog: the cloud sits on the peak (near-saturated air under a low deck) for two hours or more
    rh, lc = col("relative_humidity_2m", 0, 24), col("cloud_cover_low", 0, 24)
    fog = [h for h in range(24) if rh[h] is not None and lc[h] is not None and rh[h] >= FOG_RH and lc[h] >= FOG_LOW]
    if len(fog) >= FOG_HOURS:
        ps = []
        for h in fog:
            if part(h) not in ps:
                ps.append(part(h))
        said.append("ضباب " + " و".join(ps[:2]))
    # a very cold dawn
    T = [x for x in col("temperature_2m", 0, 12) if x is not None]
    if T and min(T) <= COLD:
        said.append(("فجر شديد البرودة" if min(T) <= VCOLD else "فجر بارد جدًا") + f" بصغرى {_deg(min(T))}")
    if not said:
        return None
    return f"في {nm} " + "، و".join(said)


def peaks(st, d0, rows=None):
    """one clause for Taif's peaks, or None when none of them has rain, fog or a very cold dawn today"""
    cx = st.get("cities") or {}
    if cx.get("day") != _d(d0).isoformat():
        return None
    out = []
    for nm, _la, _lo in PEAKS:
        rec = (cx.get("c") or {}).get(nm)
        if rec and rec.get("relative_humidity_2m") is not None:
            try:
                t = _peak(nm, rec, _d(d0), rows)
                if t:
                    out.append(t)
            except Exception as e:  # noqa: BLE001
                print("cities: peak failed", nm, repr(e), flush=True)
    if not out:
        return None
    return "و" + "؛ و".join(out) + "."


def cities(st, d0, rows=None):
    """the four towns' lines, or None when not read for this day"""
    cx = st.get("cities") or {}
    if cx.get("day") != _d(d0).isoformat() or not cx.get("c"):
        return None
    out = []
    for nm, _la, _lo in TOWNS:
        rec = cx["c"].get(nm)
        if rec:
            try:
                t = _town(nm, rec, _d(d0), rows)
                if t and nm == "الطائف":
                    pk = peaks(st, d0, rows)
                    if pk:
                        t += " " + pk
                if t:
                    out.append(t)
            except Exception as e:  # noqa: BLE001
                print("cities: town failed", nm, repr(e), flush=True)
    return out or None
