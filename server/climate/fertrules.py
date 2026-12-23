"""«شروط الخصب» — the daily check of Fahad's rule (19 Dec 2026, thread «دراسة حالة ٢٩ نوفمبر–٢ ديسمبر بأدواتنا»:
«احفظ القواعد هذه لكي تنشرها كل يوم في التقرير عشان نتابع المستجدات أول بأول»).

Two tropical doors, either one with a trough, then the rivers and the moisture:
  door 1, the spread east (29 Nov-2 Dec 2026): the warm event over the west sectors (pool row wcls "sup"; tested Nov-Apr
         top/bottom third wet week 51/26 %), the core past 160E (trigger: rain from +2 d, peak +8 d; GFS forecasts of the
         crossing came true 10 of 12 at 12-14 days but the real crossing came 5-7 days EARLIER than forecast, and the
         model missed 9 of 14 crossings), the tested wheel in 7/8 (amp >= 1).
  door 2, the birth near us (8-13 Nov 2026): the warm Hovmoller over Africa / the western Indian Ocean (E1 in the run's
         window path) and the index over the Arabian Sea 50-75E >= 10 (8 Nov: 14; the 12-15 Dec door opened with
         7-12 and no trough: 0-8 % of the Kingdom wet). E1 warm departure Nov-Apr 2021-26: wet week 48 % vs 33 % the
         same week, back to normal a week later: it travels WITH the rain, so it is read in the forecast.
  both: a trough that reaches (troughhigh.conf >= 0.3), then the moisture flow / rivers (river.first) from ~8 days
         before.
Everything reads tonight's mjo.json; nothing new is computed.
"""
from datetime import date, timedelta

AS_ON = 10.0          # the index over the Arabian Sea (50-75E, 15S-15N) for door 2
TRIG = 160.0


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _ard(d):
    from report2 import ar
    M = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    d = _d(d)
    return f"{ar(d.day)} {M[d.month - 1]}"


def _span(a, b):
    a, b = _d(a), _d(b)
    if a == b:
        return _ard(a)
    from report2 import ar
    return (f"{ar(a.day)}–{_ard(b)}" if a.month == b.month else f"{_ard(a)} إلى {_ard(b)}")


def _days(rows, ok, d0):
    """first run of consecutive days (>= d0) where ok(row) holds -> (a, b) or None"""
    a = b = None
    for r in rows:
        d = _d(r["d"])
        if d < d0:
            continue
        if ok(r):
            if a is None:
                a = d
            b = d
        elif a is not None:
            break
    return (a, b) if a else None


def read(st, d0):
    """{"table": {head, rows}, "p": the verdict sentence} or None"""
    from report2 import ar
    pool = ((st or {}).get("lowwarm") or {}).get("pool") or {}
    rows = pool.get("rows") or []
    wce = pool.get("wce") or {}
    wh = pool.get("wheel") or {}
    out = []
    got1, got2 = [], []

    # 1 the warm event over the west sectors
    w = _days(rows, lambda r: r.get("wcls") == "sup", d0)
    r0 = next((r for r in rows if _d(r["d"]) == d0), None)
    now = bool(r0 and r0.get("wcls") == "sup")
    if now:
        s1 = "متحقق اليوم" + (f" حتى {_ard(w[1])}" if w and w[1] > d0 else "")
    elif w:
        s1 = f"متوقع {_span(*w)}"
    else:
        s1 = "غير متحقق في أيام التوقع" + ("، والحدث جاثم على الشرق" if r0 and r0.get("wcls") == "supr" else "")
    got1.append(now or bool(w))
    out.append(["الحدث الدافئ في القطاعات الغربية", s1])

    # 2 the core past 160E (analysed history + this run)
    S = {}
    for d, c in wce.get("hist") or []:
        S[_d(d)] = float(c)
    for r in wce.get("rows") or []:
        if r.get("core") is not None and not r.get("part"):
            S[_d(r["d"])] = float(r["core"])
    s2, c2 = "غير مقروء الليلة", False
    if S:
        ser = sorted(S.items())
        try:
            import wheel as WH
            cr = [d for d in WH._tm_cross(ser, TRIG) if d + timedelta(days=11) >= d0]
            cr = [WH.pick_cross(cr, d0)] if cr else []
        except Exception:  # noqa: BLE001
            cr = []
        r_now = next((r for r in wce.get("rows") or [] if r.get("core") is not None and _d(r["d"]) >= d0), None)
        cnow = (float(r_now["core"]) if r_now else next((c for d, c in reversed(ser) if d <= d0), ser[0][1])) % 360
        lw = lambda x: f"{ar(int(round(x)))} شرقًا" if x <= 180 else f"{ar(int(round(360 - x)))} غربًا"
        at = "متوقع اليوم عند" if r_now else "عند"      # the run's value for today; the top box gives the last analysed day
        if cr and cr[-1] <= d0:
            s2, c2 = f"عبر يوم {_ard(cr[-1])}، والنافذة {_span(cr[-1] + timedelta(days=2), cr[-1] + timedelta(days=11))}", True
        elif cr:
            s2, c2 = (f"القلب {at} {lw(cnow)}، ويتوقع النموذج عبوره قرابة {_ard(cr[-1])} "
                      "(والعبور الفعلي يأتي عادة أبكر من موعد النموذج)"), True
        elif TRIG <= cnow < TRIG + 110:
            s2, c2 = f"القلب شرق ١٦٠ عند {lw(cnow)}", True
        else:
            far = max((c % 360 for d, c in ser if d >= d0), default=cnow)
            s2 = (f"القلب {at} {lw(cnow)}، ولا يعبر ١٦٠ في مدى التوقع"
                  + (f" (يبلغ {lw(far)})" if far - cnow >= 10 else ""))
    got1.append(c2)
    out.append(["القلب يعبر خط ١٦٠ شرقًا", s2])

    # 3 the tested wheel in 7/8 with amplitude >= 1
    obs, fc = wh.get("obs") or [], wh.get("fc") or []
    good = lambda r: r.get("phase") in (7, 8) and (r.get("amp") or 0) >= 1
    o = next((r for r in reversed(obs) if _d(r["d"]) <= d0), None)
    f = next((r for r in fc if good(r)), None)
    if o and good(o):
        s3, c3 = f"متحقق اليوم (الطور {ar(o['phase'])} بسعة {ar(o['amp'])})", True
    elif f:
        s3, c3 = f"متوقع من {_ard(f['d'])} (الطور {ar(f['phase'])})", True
    else:
        s3, c3 = ("غير متحقق" + (f"؛ العجلة اليوم في الطور {ar(o['phase'])} بسعة {ar(o['amp'])}" if o else "")
                  + " ولا تبلغ ٧ أو ٨ بقوة في مدى التوقع"), False
    got1.append(c3)
    out.append(["العجلة في الطورين ٧ و٨ بقوة", s3])

    # 4 the Hovmoller warm over Africa / the western Indian Ocean (the run's window path)
    path = (wh.get("hov") or {}).get("path") or []
    e1 = next((p for p in path if p.get("sec") == "E1" and _d(p["to"]) >= d0), None)
    if e1:
        a = max(_d(e1["from"]), d0)
        s4, c4 = (("متحقق اليوم" if a == d0 else f"متوقع {_span(a, e1['to'])}") + " في تشغيلة النموذج الأمريكي"
                  + (f" حتى {_ard(e1['to'])}" if a == d0 and _d(e1["to"]) > d0 else "")), True
    else:
        s4, c4 = "غير متحقق في مدى التوقع", False
    got2.append(c4)
    out.append(["هوف ملر: أفريقيا وغرب الهندي دافئ", s4])

    # 5 the index over the Arabian Sea (wce rows "prof": every 2 degrees from 0E)
    def asea(r):
        p = r.get("prof") or []
        v = p[25:38]
        return sum(v) / len(v) if v else None
    wr = [r for r in wce.get("rows") or [] if _d(r["d"]) >= d0 and asea(r) is not None]
    if wr:
        top = max(wr, key=asea)
        on = _days(wr, lambda r: asea(r) >= AS_ON, d0)
        if on:
            s5, c5 = (f"متحقق اليوم ({ar(round(asea(wr[0]), 1))})" if on[0] == d0 else
                      f"متوقع {_span(*on)} (يبلغ {ar(round(asea(top), 1))})"), True
        else:
            s5, c5 = f"غير متحقق؛ أعلى قيمة {ar(round(asea(top), 1))} يوم {_ard(top['d'])}، والحد ١٠", False
    else:
        s5, c5 = "غير مقروء الليلة", False
    got2.append(c5)
    out.append(["مؤشر الحدث فوق بحر العرب ١٠ فأكثر", s5])

    # 6 a trough that reaches
    th = []
    try:
        import troughhigh as TH
        for r in st.get("troughhigh") or []:
            if _d(r["d"]) < d0:
                continue
            try:
                p = TH.conf(r)[0]
            except Exception:  # noqa: BLE001
                p = 0.0
            th.append((_d(r["d"]), p))
    except Exception:  # noqa: BLE001
        pass
    tr = [d for d, p in th if p >= 0.3]
    s6 = (f"أخدود مؤثر {'اليوم' if tr[0] == d0 else _ard(tr[0])}" if tr else
          "أخاديد ضعيفة الأثر فقط" if th else "لا أخدود في الأيام العشرة القادمة")
    out.append(["أخدود يصل ويلتقي بالرطوبة", s6])

    # 7 the moisture flow / rivers (river.first: first day each gate is reached)
    fr = ((st or {}).get("river") or {}).get("first") or {}
    fd = sorted(_d(v) for v in fr.values() if v)
    s7 = (f"أول وصول للتدفق الرطوبي إلى بوابات المملكة {_ard(fd[0])}" + (
        "؛ تبدأ متابعته الآن" if (fd[0] - d0).days <= 8 else "") if fd else "لا تدفق رطوبي يبلغ بوابات المملكة في مدى التوقع")
    out.append(["الأنهار الجوية والتدفق الرطوبي", s7])

    n1, n2 = sum(got1), sum(got2)
    door1 = n1 == 3
    door2 = n2 == 2
    if (door1 or door2) and tr:
        v = ("الباب " + ("الأول" if door1 else "الثاني") + " مفتوح ومعه أخدود"
             + f" {'اليوم' if tr[0] == d0 else _ard(tr[0])}: هذه فترة خصب، فتُتابع الأنهار والرطوبة يومًا بيوم.")
    elif door1 or door2:
        v = ("الباب " + ("الأول" if door1 else "الثاني") + " مفتوح، لكن لا أخدود مؤثر يدخل منه بعد، "
             "فلا مطر واسع حتى يصل أخدود يلتقي بالرطوبة.")
    else:
        v = (f"لم يكتمل أي باب: الأول {ar(n1)} من ٣ شروط، والثاني {ar(n2)} من شرطين؛ "
             "فلا فترة خصب مؤكدة في مدى التوقع.")
    tag = ["الأول"] * 3 + ["الثاني"] * 2 + ["البابان"] * 2
    return {"table": {"head": ["الباب", "الشرط", "الحالة"], "rows": [[t, *r] for t, r in zip(tag, out)]},
            "p": v, "door1": n1, "door2": n2}
