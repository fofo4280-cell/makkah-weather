"""ONE answer to «متى نافذة الخصب القادمة؟» (Fahad 12 Dec 2026: «حسن جميع الكتابات ... واجعلها بلغة واضحة مباشرة
وبسيطة ومتى نافذة الخصب القادمة، لا نريد تفاصيل أخرى»).

The report's section ٣ and the top of the «المصدر المداري» tab read the same dict (st["nextwin"], written when the
nightly report is built), so the page and the report never tell two stories. Order of evidence, nearest first, and
nothing untested decides:
  1. a real fertile wave (several days, trough + moisture) inside the models' range (report6 C["cw"] / C["nw"]);
  2. the eight-phase wheel (the tested tropical verdict): support now, or its forecast return to phases 7, 8, 1
     (phases 7 and 8 wet the week that starts 3 days later, phase 1 its own week);
  3. the unified verdict of the coming two weeks (wheel.unified) when it leans to support;
  4. the GEFS weekly windows, weeks 2-4, when one is wetter than usual (>= 45 %, tested 48/45/37 % wet weeks);
  5. the wheel's 40-day projection (a candidate, not a date).
Else: no window up to the last day any of them reaches.
Confidence by lead: the wheel's tested bands (high to day 7, medium to 12, low after), weekly/projection low.
"""
from datetime import date, timedelta

from report2 import ar, jl

AR_MONTHS = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر")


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


def _conf(lead):
    return "عالية" if lead <= 7 else "متوسطة" if lead <= 12 else "منخفضة"


def with_case(nw, case):
    """the answer with the coast case of section 4 (nextcase.py) named beside it while the window itself is still to
    come: the window's dates stay as they are, but the report no longer says «no window before the 8th» over a case
    whose peak is the 4th (1 Jan 2027)"""
    if not case or nw.get("state") == "now":
        return nw
    pk = _d(case["peak"])
    before = not nw.get("a") or pk < _d(nw["a"])
    t = f"{'وقبلها' if before and nw.get('a') else 'ومعها' if nw.get('a') else 'لكن تمر'} حالة على سواحل البحر الأحمر ذروتها قرابة {dm(pk)}."
    return {**nw, "case": t, "line": f"{nw['line']} {t}"}


def read(st, d0, C=None, case=None):
    """{"state": now|coming|none, "a", "b" (iso or None), "conf", "line" (one plain sentence), "why" [short lines],
    "src"}"""
    import wheel as WH
    d0 = _d(d0)
    why = []
    wh = WH.of(st)
    v = WH.verdict(wh) if wh else None
    o = (wh or {}).get("obs", [None])[-1] if wh else None
    fc = (wh or {}).get("fc") or []

    # the tropical source in one plain line
    if o:
        c = WH.cls(o)
        place = WH.WHERE.get(o["phase"], "")
        if c == "sup":
            why.append(f"التذبذب المداري فوق {place} في طور يدعم أمطار المملكة.")
        elif c == "weak":
            why.append("التذبذب المداري ضعيف الآن، فلا يدعم الأمطار ولا يكبحها.")
        elif c == "sup6":
            why.append(f"التذبذب المداري فوق {place} في طور يمهّد للدعم ولا يكفي وحده.")
        else:
            why.append(f"التذبذب المداري فوق {place} في طور يكبح أمطار المملكة.")
        weak_from = next((r for r in fc if r["amp"] < 1), None) if c != "weak" else None
        tail = ""
        if v and v.get("ret"):
            tail = f"، ويتوقع أن يبلغ طور الدعم قرابة {dm(v['ret'])}"
        elif weak_from and c != "sup":
            tail = f"، ثم يضعف قرابة {dm(weak_from['d'])} ولا يبلغ طور الدعم حتى {dm(fc[-1]['d'])}"
        elif fc and c != "sup":
            tail = f"، ولا يبلغ طور الدعم حتى {dm(fc[-1]['d'])}"
        if tail:
            why[-1] = why[-1][:-1] + tail + "."

    # troughs and moisture: from the night's wave list (report6 C) when the report builds it
    wave = None
    if C is not None:
        wave = C.get("cw") or C.get("nw")
        signs = [x for x in C.get("wall") or [] if x.get("sign") and not x.get("glimpse") and _d(x["start"]) > d0]
        if wave is None:
            if signs:
                s = signs[0]
                why.append(f"أقرب أخدود يصل قرابة {dm(s['start'])} لكن بلا رطوبة كافية، فهو برد أكثر منه مطر.")
            else:
                why.append("ولا يلتقي أخدود فعّال مع رطوبة كافية في مدى النماذج (١٥ يومًا).")

    out = {"d0": d0.isoformat(), "why": why}
    if wave is not None:
        a, b = _d(wave["start"]), _d(wave["end"])
        lead = (a - d0).days
        regs = list(dict.fromkeys((C.get("fav_e") or []) + (wave.get("regions") or []) + (wave.get("land") or [])))[:4]
        if a <= d0:
            # high only while the wheel itself supports today; it was «عالية» every night (30 Dec 2026: phase 6 and a
            # fertility index of 26-44 under a «high» window)
            t = next((r for r in fc if r["d"] == d0.isoformat()), o)
            cf = "عالية" if t and WH.cls(t) == "sup" else "متوسطة"
            # the days that matter inside the window, when the maps show a case (nextcase.py)
            inside = case and _d(case["a"]) <= b and _d(case["b"]) >= d0
            out.update(state="now", a=d0.isoformat(), b=b.isoformat(), conf=cf, src="wave",
                       line=f"نحن الآن داخل نافذة خصب تمتد حتى {dm(b)}"
                            + (f"، {case['short']}" if inside else f"، وأكثر أمطارها على {jl(regs)}" if regs else "") + ".")
        else:
            out.update(state="coming", a=a.isoformat(), b=b.isoformat(), conf=_conf(lead), src="wave",
                       line=f"نافذة الخصب القادمة: من {span(a, b)}"
                            + (f"، على {jl(regs)}" if regs else "") + f". الثقة {_conf(lead)}.")
        return out

    if o and WH.cls(o) == "sup":
        end = v.get("until") if v else None
        out.update(state="now", a=d0.isoformat(), b=end, conf=(v or {}).get("until_conf") or "عالية", src="wheel",
                   line="الدعم المداري قائم الآن" + (f" حتى {dm(end)}" if end else "")
                        + "، لكن لا يكتمل معه أخدود ورطوبة في مدى النماذج بعد، فهي نافذة مفتوحة تنتظر أخدودًا.")
        return out

    if v and v.get("ret"):
        r = _d(v["ret"])
        a = r if v.get("ret_phase") == 1 else r + timedelta(days=3)
        b = a + timedelta(days=6)
        lead = (r - d0).days
        out.update(state="coming", a=a.isoformat(), b=b.isoformat(), conf=_conf(lead), src="wheel",
                   line=f"نافذة الخصب القادمة: نحو {span(a, b)}، حين يعود التذبذب إلى طور الدعم. الثقة {_conf(lead)}"
                        + ("، وتُحسم حين يظهر أخدود ورطوبة في مدى النماذج." if lead > 5 else "."))
        return out

    u = None
    try:
        u = WH.unified(st, d0)
    except Exception as e:  # noqa: BLE001
        print("nextwin: unified not read:", repr(e), flush=True)
    for key, k0 in (("a", 3), ("b", 7)):
        if u and u.get(key) in ("داعم", "يميل إلى الدعم"):
            a, b = d0 + timedelta(days=k0), d0 + timedelta(days=k0 + 6)
            out.update(state="coming", a=a.isoformat(), b=b.isoformat(), conf="منخفضة" if k0 == 7 else "متوسطة",
                       src="unified",
                       line=f"نافذة الخصب القادمة مرشحة نحو {span(a, b)}: إشارات المصدر المداري تميل إلى الدعم، "
                            "ولم يظهر بعد أخدود ورطوبة يؤكدانها.")
            return out

    # the measured timing rule of the warm event's core (wheel.timing; Fahad 18 Dec 2026 «نعم اضفها»): 160E crossed
    # = trigger (+2..+11 d), 140E crossed with the wheel agreeing = watch (+7..+18 d); tested on 25 seasons, so it
    # comes before the untested projection and the weekly ensemble line
    tm = (u or {}).get("timing")
    if tm and tm.get("kind") in ("trigger", "watch") and _d(tm["b"]) >= d0:
        a, b = max(_d(tm["a"]), d0), _d(tm["b"])
        if tm.get("short"):
            why.append(tm["short"])
        if tm["kind"] == "trigger":
            cf = "متوسطة" if (a - d0).days <= 7 else "منخفضة"
            out.update(state="coming", a=a.isoformat(), b=b.isoformat(), conf=cf, src="timing",
                       line=f"نافذة الخصب القادمة: من {span(a, b)}، بعد عبور قلب الحدث الدافئ خط ١٦٠ شرقًا. الثقة {cf}، "
                            "وتُحسم حين يظهر أخدود ورطوبة في مدى النماذج.")
        else:
            out.update(state="coming", a=a.isoformat(), b=b.isoformat(), conf="منخفضة", src="timing",
                       line=f"نافذة الخصب المرشحة من {span(a, b)}: يعبر قلب الحدث الدافئ خط ١٤٠ شرقًا والعجلة توافقه، "
                            "وتتأكد حين يعبر خط ١٦٠. الثقة منخفضة.")
        return out

    W = (st.get("weekly") or {}).get("weeks") or []
    wet = next((w for w in W if w.get("cls") == "wet" and _d(w["a"]) > d0), None)
    if wet:
        out.update(state="coming", a=wet["a"], b=wet["b"], conf="منخفضة", src="weekly",
                   line=f"نافذة الخصب القادمة مرشحة في أسبوع {span(wet['a'], wet['b'])}: مجموعة النموذج الأمريكي "
                        f"تجعله أكثر مطرًا من المعتاد ({ar(wet['p'])}٪ مقابل ٣٣٪). الثقة منخفضة لبعد الموعد.")
        return out

    # the wheel's projection beyond its forecast (a candidate window, never a date)
    if fc and fc[-1]["amp"] >= 1:
        try:
            import season as SE
            last = fc[-1]
            for k in range(1, 26):
                d = _d(last["d"]) + timedelta(days=k)
                if SE._proj(last, d) in WH.SUP:
                    out.update(state="coming", a=d.isoformat(), b=(d + timedelta(days=6)).isoformat(), conf="ضعيفة",
                               src="projection",
                               line=f"لا نافذة خصب في مدى التوقع؛ وأقرب نافذة مرشحة نحو {dm(d)} من إسقاط مسار "
                                    "التذبذب، وهي ترقّب لا موعد.")
                    return out
        except Exception as e:  # noqa: BLE001
            print("nextwin: projection failed:", repr(e), flush=True)

    sure = _d(fc[-1]["d"]) if fc else d0 + timedelta(days=15)
    t = f"لا نافذة خصب حتى {dm(sure)} على الأقل"
    if W and all(w.get("cls") != "wet" for w in W):
        t += (f"، والأسابيع بعده حتى {dm(W[-1]['b'])} قريبة من المعتاد بلا إشارة واضحة"
              if all(w.get("cls") == "mid" for w in W) else
              f"، ولا يظهر بعده حتى {dm(W[-1]['b'])} أسبوع أكثر مطرًا من المعتاد")
    out.update(state="none", a=None, b=None, conf=None, src="none", horizon=sure.isoformat(), line=t + ".")
    return out
