"""The report's early-warning section of cold and heat waves over the Kingdom (Fahad, 3 Dec 2026 10:40 Makkah,
«قسم الرصد الاستباقي للموجات الباردة والحارة على السعودية», verbatim in docs/REPORT.md).

It reads, never recomputes: st["thermal"] (thermalwave.scan: the upstream GFS reading and the GEFS ensemble mean and
spread), st["coldwaves"] / st["heatwaves"] (coldwave.waves: the surface minima / maxima of 2-3 towns per region
against their ERA5 normals) and st["troughreach"] (the upper troughs of the coming days). It keeps the evolution
log of the signal in <out>/thermal_log.json, one entry per report day, and compares tonight's reading with the last
earlier entry, so a signal that weakens or drops is said, never dropped silently.

Warning levels (the charter's five), never raised on one model's signal alone:
  لا توجد مؤشرات   no surface wave and no upstream signal
  مؤشرات أولية     an upstream signal only, or a surface wave of one GFS run that no other source confirms
  احتمال متزايد    a GFS surface wave kept by the previous report (start within 2 days), or one the GEFS mean
                   supports beyond 7 days
  إنذار مبكر       a GFS surface wave the GEFS mean supports, starting within 7 days
  تأكيد الحالة     the same, starting within 3 days and kept by the previous report
"""
import json
import os
from datetime import date, timedelta

from sa_geo import ar, ar_date, num

HEAD = "الرصد الاستباقي للموجات الباردة والحارة القادمة على السعودية"
LEVELS = ("لا توجد مؤشرات", "مؤشرات أولية", "احتمال متزايد", "إنذار مبكر", "تأكيد الحالة")
SEVERITY = ("محدودة", "ملحوظة", "قوية", "شديدة")
CONF = ("منخفضة", "متوسطة", "مرتفعة")
ROWS = ("نوع الحالة", "مستوى الإنذار", "مصدر الكتلة الهوائية", "المسار المتوقع", "موعد البداية", "موعد الذروة",
        "موعد الانحسار", "شدة الحالة", "المناطق المستهدفة", "أبرز التأثيرات المتوقعة", "درجة الثقة")
TABLE_HEAD = ["العنصر", "التحليل"]
LOG_HEAD = ["التقرير", "الحالة", "المستوى", "البداية", "الشدة", "التغير عن التقرير السابق"]
NO_DATA = "لا تتوفر بيانات كافية للحسم"
LOG = "thermal_log.json"


def _d(x):
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _deg(x):
    return f"{num(x, 1)}°م"


def ndays(n, acc=False):
    """an Arabic count of days: يوم واحد / يومين / ٣ أيام / ١١ يومًا (acc: يومًا واحدًا / يومين ...)"""
    n = abs(int(n))
    if n == 1:
        return "يومًا واحدًا" if acc else "يوم واحد"
    if n == 2:
        return "يومين"
    return f"{ar(n)} أيام" if n <= 10 else f"{ar(n)} يومًا"


def season(day0):
    return "heat" if 5 <= day0.month <= 9 else "cold"


# ------------------------------------------------------------------ the reading
def read(st, day0, prev=None):
    """tonight's case as a dict (kind, level, dates, source, severity, regions, effects, confidence, notes);
    prev = the last earlier log entry, for consistency"""
    import thermalwave as TW
    tw = st.get("thermal") or None
    kind = season(day0)
    cold = kind == "cold"
    if tw and tw.get("season") and tw["season"] != kind:
        tw = None                      # a scan of the other season (the turn of a month): not tonight's reading
    surf = st.get("coldwaves" if cold else "heatwaves")
    days = [_d(x) for x in (tw or {}).get("days") or []]
    idx = {d: k for k, d in enumerate(days)}
    out = {"season": kind, "cycle": (tw or {}).get("cycle") or str(st.get("cycle") or ""), "tw": bool(tw),
           "surf_read": surf is not None}
    waves = [w for w in surf or [] if _d(w["b"]) >= day0]
    w = min(waves, key=lambda x: x["a"]) if waves else None
    dyn = [k for k in (TW.dynamic(tw) if tw else []) if days[k] >= day0]
    box = (tw or {}).get("box", {}).get("north" if cold else "centre") or []
    troughs = {r.get("d") for r in st.get("troughreach") or [] if any((z or {}).get("act") for z in (r.get("z") or {}).values())}

    def src_at(k, k0=None):
        if not tw or k is None:
            return None
        name, flow, core = TW.source(tw, k, k0)
        return name, flow, core, TW.nature(tw, k, days[k].isoformat() in troughs)

    if w:
        a, b, pk = _d(w["a"]), _d(w["b"]), _d(w["peak"])
        ka = idx.get(a)
        kb = idx.get(b, len(days) - 1 if days else None)
        ens = TW.ens_support(tw, ka, kb) if tw and ka is not None else None
        lead = (a - day0).days
        same = bool(prev and prev.get("kind") == ("cold" if cold else "heat") and prev.get("wave") and prev.get("a")
                    and abs((_d(prev["a"]) - a).days) <= 2)
        if ens and ens["ok"]:
            lv = 4 if lead <= 3 and same else 3 if lead <= 7 else 2
        else:
            lv = 2 if same else 1
        an, nreg, nd = abs(w["anom"]), len(w["regions"]), w["days"]
        sev = (3 if an >= 8 or (an >= 6 and nreg >= 8 and nd >= 5) else
               2 if an >= 6 or (an >= 5 and nd >= 4 and nreg >= 5) else
               1 if an >= 4 or nreg >= 4 else 0)
        cf = (2 if ens and ens["ok"] and same else 1 if (ens and ens["ok"]) or same else 0)
        kp = idx.get(pk, ka)
        s = src_at(kp, None if ka is None else ka - 1)
        out.update({"wave": True, "kind": kind, "type": "موجة باردة" if cold else "موجة حارة", "level": lv,
                    "a": a, "b": b, "peak": pk, "end": b + timedelta(days=1), "sev": sev, "conf": cf, "src": s,
                    "regions": list(w.get("reach") or {r: w["a"] for r in w["regions"]}), "w": w, "ens": ens,
                    "same": same, "lead": lead, "kx": kp})
        return out
    if dyn:
        # the first run of upstream days: its coldest (hottest) day, the surface peak the next dawn (afternoon)
        run = [dyn[0]]
        for k in dyn[1:]:
            if k == run[-1] + 1:
                run.append(k)
        lo, hi = run[0], min(len(box) - 1, run[-1] + 1)
        kx = (min if cold else max)(range(lo, hi + 1), key=lambda k: box[k])
        kpre = max(0, run[0] - 2)
        end = next((days[j] for j in range(kx + 1, len(box)) if (box[j] - box[kx]) * (1 if cold else -1) >= 3), None)
        ens = TW.ens_support(tw, run[0], hi)
        fall = {}
        order = ("north", "east", "centre", "west", "south") if cold else tuple(TW.BOX_NAME)
        for bk in order:
            nm = TW.BOX_NAME[bk]
            v = tw["box"][bk]
            # each area at its own coldest (hottest) day of the push: the centre and east bottom out a day after the north
            ch = (v[kpre] - min(v[lo:hi + 1])) if cold else (max(v[lo:hi + 1]) - v[kpre])
            if ch >= 3:
                fall[nm] = ch
        regs = list(fall) or [TW.BOX_NAME["north" if cold else "centre"]]
        out.update({"wave": False, "kind": kind, "type": "اندفاع بارد عابر دون موجة" if cold else
                    "ارتفاع حراري عابر دون موجة", "level": 1, "a": days[run[0]], "b": days[kx],
                    "peak": days[kx] + timedelta(days=1) if cold else days[kx], "end": end, "sev": 0,
                    "conf": 1 if ens and ens["ok"] else 0, "src": src_at(kx, run[0] - 1), "regions": regs, "ens": ens,
                    "kx": kx, "kpre": kpre, "box": box, "lead": (days[run[0]] - day0).days})
        return out
    out.update({"wave": False, "kind": None, "type": "لا توجد", "level": 0, "conf": 1 if tw and surf is not None else 0})
    return out


def _effects(r, tw, cold):
    w = r.get("w")
    if w:
        ex = w.get("tmin" if cold else "tmax")
        t = [f"{'أدنى صغرى' if cold else 'أعلى عظمى'} نحو {_deg(ex)} في {w.get('town') or 'أبرد المدن'}، "
             f"وانحراف {num(abs(w['anom']), 1)} درجات {'تحت' if cold else 'فوق'} المعدل في ذروتها"]
        if w.get("frost"):
            t.append(("صقيع محتمل في " if cold else "حرارة ٤٦°م فأكثر في ") + "، ".join(w["frost"][:4]))
        if w.get("near"):
            t.append(("صغرى قريبة من الصفر في " if cold else "عظمى بين ٤٣ و٤٦°م في ") + "، ".join(w["near"][:4]))
    else:
        k, kp, box = r["kx"], r["kpre"], r["box"]
        t = [f"{'هبوط' if cold else 'ارتفاع'} حرارة مستوى ٨٥٠ هكتوباسكال فوق "
             f"{'شمال' if cold else 'وسط'} المملكة من {_deg(box[kp])} إلى {_deg(box[k])}",
             ("ولم تبلغ الصغرى عند السطح انحراف الموجة المعتمد (٣ درجات تحت المعدل يومين متتاليين)" if cold else
              "ولم تبلغ العظمى عند السطح انحراف الموجة المعتمد (٣ درجات فوق المعدل يومين متتاليين)")]
        if cold:
            t[0] += f"، والسماكة بين ١٠٠٠ و٥٠٠ هكتوباسكال نحو {num(tw['thick'][k])} ديكامتر"
    if tw and cold:
        k = r.get("kx", None)
        if k is None and r.get("peak") in [_d(x) for x in tw["days"]]:
            k = [_d(x) for x in tw["days"]].index(r["peak"])
        if k is not None:
            u, v = tw["wind"][k]
            if (u * u + v * v) ** 0.5 >= 8:
                import thermalwave as TW
                t.append(f"رياح {TW._dir(u, v)} نشطة عند ٨٥٠ هكتوباسكال تزيد الإحساس بالبرودة")
    return "؛ ".join(t)


def table(r, st):
    """the fixed table (العنصر | التحليل), eleven rows in the charter's order"""
    tw = st.get("thermal")
    cold = r["season"] == "cold"
    if r["level"] == 0:
        nd = "لا ينطبق" if r["tw"] else NO_DATA
        vals = ["لا توجد موجة " + ("باردة" if cold else "حارة") + " في مدى ١٦ يومًا", LEVELS[0], nd, nd, nd, nd, nd,
                nd, nd, "لا تأثيرات غير معتادة على الحرارة", CONF[r["conf"]]]
        return [[a, b] for a, b in zip(ROWS, vals)]
    s = r.get("src")
    src = s[0] if s else NO_DATA
    path = (f"{s[1]}؛ تبدأ من {r['regions'][0]}" + (f" ثم {'، ثم '.join(r['regions'][1:3])}" if len(r["regions"]) > 1 else "")) \
        if s else ("تبدأ من " + r["regions"][0])
    tm = "فجر " if cold else "عصر "
    vals = [r["type"] + (f" ({s[3]})" if s else ""), LEVELS[r["level"]], src, path, ar_date(r["a"]),
            tm + ar_date(r["peak"]), ar_date(r["end"]) if r.get("end") else "بعد نهاية مدى التوقع (١٦ يومًا)",
            SEVERITY[r["sev"]] + ("" if r["wave"] else " (في الطبقات العليا دون انحراف سطحي يبلغ حد الموجة)"),
            "، ".join(r["regions"]), _effects(r, tw, cold), CONF[r["conf"]]]
    return [[a, b] for a, b in zip(ROWS, vals)]


def reasons(r):
    """why this level and this confidence, in one sentence"""
    e = r.get("ens")
    ens = ("ويدعمها متوسط مجموعة جي إف إس بأعضائها الواحد والثلاثين" + (f" ({_deg(e['mean'])} بانتشار {num(e['spread'], 1)} درجة)" if e else "")
           if e and e["ok"] else "ومتوسط المجموعة لا يدعمها بعد" + (f" (انتشار {num(e['spread'], 1)} درجة)" if e else "")
           if e is not None else "ولم تُقرأ المجموعة الليلة")
    if r["level"] == 0:
        return ""
    if not r["wave"]:
        return (f"المستوى «{LEVELS[r['level']]}» لأن الإشارة في الطبقات العليا وحدها، {ens}، ولا يرتفع المستوى قبل أن "
                "تظهر الموجة في الحرارة عند السطح.")
    same = "وأبقاها التقرير السابق في الموعد نفسه تقريبًا" if r["same"] else "وهي جديدة أو تغير موعدها عن التقرير السابق"
    return f"مستوى «{LEVELS[r['level']]}» لأن الموجة تظهر في جي إف إس {ens}، {same}، وتبدأ {'اليوم' if r['lead'] <= 0 else 'بعد ' + ndays(r['lead'])}."


def long_range(st, day0, r):
    """the signs past the case (or instead of it) worth watching: the GEFS mean at the end of the range and the
    Siberian high (cold season) or the 500 hPa ridge (heat season)"""
    tw = st.get("thermal")
    if not tw:
        return NO_DATA + " عن العلامات البعيدة الليلة (لم تُقرأ الطبقات العليا)."
    cold = tw["season"] == "cold"
    days = [_d(x) for x in tw["days"]]
    t = []
    g = tw.get("gefs") or {}
    m = [x for x in g.get("mean") or []]
    if len(m) >= 12 and m[0] is not None:
        tail = [(k, m[k]) for k in range(10, len(m)) if m[k] is not None]
        head = [x for x in m[1:10] if x is not None]
        if tail and head:
            k, v = (min if cold else max)(tail, key=lambda kv: kv[1])
            ref = min(head) if cold else max(head)
            sp = (g.get("spread") or [None] * len(m))[k]
            sig = (v <= ref - 1 or v <= 0) if cold else (v >= ref + 1 or v >= 30)
            t.append(f"متوسط المجموعة في آخر المدى ({ar_date(days[10], False)} إلى {ar_date(days[-1], False)}) "
                     + (f"يميل إلى {'تبريد' if cold else 'تسخين'} أشد مما قبله حتى {_deg(v)} {ar_date(days[k], False)} "
                        f"(انتشار {num(sp or 0, 1)} درجة)" if sig else
                        f"لا يُظهر {'تبريدًا' if cold else 'تسخينًا'} أشد مما قبله"))
        bx = tw["box"]["north" if cold else "centre"]
        dt = [(k, bx[k]) for k in range(10, len(bx))]
        if dt:
            k, v = (min if cold else max)(dt, key=lambda kv: kv[1])
            if (cold and (v <= 2 or v < min(bx[1:10]) - 1)) or (not cold and v > max(bx[1:10]) + 1):
                mk = m[k] if k < len(m) else None
                t.append(f"جي إف إس وحده يُظهر {'اندفاعًا باردًا' if cold else 'ارتفاعًا حراريًا'}"
                         + (" آخر " if r.get("level") else " ")
                         +
                         f"{ar_date(days[k], False)} ({_deg(v)} عند ٨٥٠ هكتوباسكال)"
                         + (f" لا يدعمه متوسط المجموعة ({_deg(mk)})" if mk is not None and
                            ((mk - v >= 3) if cold else (v - mk >= 3)) else ""))
    if cold:
        sib = tw.get("sib") or []
        if sib:
            k = max(range(len(sib)), key=lambda k: sib[k][0])
            if sib[k][0] >= 1045:
                t.append(f"المرتفع السيبيري قوي ({num(sib[k][0])} هكتوباسكال {ar_date(days[k], False)})، وامتداده نحو "
                         "العراق وشمال المملكة هو ما يحول البرودة الحالية إلى موجة")
    else:
        z = tw.get("z5") or []
        if z and max(z) >= 5900:
            k = z.index(max(z))
            t.append(f"المرتفع العلوي يبلغ {ar(max(z))} م عند ٥٠٠ هكتوباسكال {ar_date(days[k], False)}")
    if not t:
        return "لا علامات بعيدة تستحق المتابعة في مدى التوقع."
    return "علامات بعيدة تستحق المتابعة: " + "؛ و".join(t) + "."


def upstream(st, r):
    """one or two sentences: what the upper air shows tonight"""
    tw = st.get("thermal")
    if not tw:
        return None
    cold = tw["season"] == "cold"
    days = [_d(x) for x in tw["days"]]
    bx = tw["box"]["north" if cold else "centre"]
    k = (min if cold else max)(range(1, len(bx)), key=lambda k: bx[k]) if len(bx) > 1 else 0
    if r.get("level") and r.get("kx") is not None:
        k = r["kx"]
        if cold:
            return (f"عند ذروة {'الموجة' if r.get('wave') else 'الاندفاع'}: حرارة مستوى ٨٥٠ هكتوباسكال فوق شمال المملكة {_deg(bx[k])} {ar_date(days[k])}، "
                    f"والسماكة بين ١٠٠٠ و٥٠٠ هكتوباسكال {num(tw['thick'][k])} ديكامتر، وأعمق أخدود عند ٥٠٠ هكتوباسكال "
                    f"{ar(min(tw['z5'][max(0, k - 1):k + 1]))} م.")
    if cold:
        kt = min(range(len(tw["thick"])), key=lambda k: tw["thick"][k])
        kz = min(range(len(tw["z5"])), key=lambda k: tw["z5"][k])
        return (f"حرارة مستوى ٨٥٠ هكتوباسكال فوق شمال المملكة تبلغ أدناها {_deg(bx[k])} {ar_date(days[k])}، "
                f"وأدنى سماكة بين ١٠٠٠ و٥٠٠ هكتوباسكال {num(tw['thick'][kt])} ديكامتر {ar_date(days[kt], False)}، "
                f"وأعمق أخدود عند ٥٠٠ هكتوباسكال {ar(tw['z5'][kz])} م {ar_date(days[kz], False)}.")
    return (f"حرارة مستوى ٨٥٠ هكتوباسكال فوق وسط المملكة تبلغ أعلاها {_deg(bx[k])} {ar_date(days[k])}، "
            f"وأعلى ارتفاع عند ٥٠٠ هكتوباسكال {ar(max(tw['z5']))} م.")


def cause(st, r):
    """what drives the case, in one sentence (Fahad 4 Dec 2026: «واذكر المسبب للموجة»): the synoptic driver, the
    flow that carries the air and where it comes from, and the system that holds it (trough depth / Siberian high /
    upper ridge / thermal low)"""
    tw = st.get("thermal")
    s = r.get("src")
    if not tw or not s or r.get("kx") is None:
        return None
    cold = tw["season"] == "cold"
    days = [_d(x) for x in tw["days"]]
    k = r["kx"]
    name, flow, _core, nat = s
    t = f"المسبب: {nat}"
    extra = []
    if cold:
        z = min(tw["z5"][max(0, k - 1):k + 1])
        if z <= 5550:
            extra.append(f"يهبط فيه سطح ٥٠٠ هكتوباسكال إلى {ar(z)} م")
        sib = tw.get("sib") or []
        if sib and sib[k][0] >= 1040:
            extra.append(f"ويسنده المرتفع السيبيري ({num(sib[k][0])} هكتوباسكال)")
        if tw["ridge"][k] >= 1020:
            extra.append(f"ومرتفع سطحي فوق شمال المملكة ({num(tw['ridge'][k])} هكتوباسكال) يصفّي السماء ليلًا فيشتد البرد فجرًا")
    else:
        if tw["z5"][k] >= 5850:
            extra.append(f"يبلغ فيه المرتفع العلوي {ar(tw['z5'][k])} م عند ٥٠٠ هكتوباسكال")
    t += ("، " + " ".join(extra) if extra else "") + f"؛ والكتلة تأتي من {name} مع {flow.split('؛')[0]}، " \
         f"ابتداءً من {ar_date(r['a'])}."
    return t.replace("  ", " ")


# ------------------------------------------------------------------ the evolution log
def _entry(r):
    if r["level"] == 0:
        return {"cycle": r["cycle"], "kind": None, "level": 0}
    s = r.get("src")
    return {"cycle": r["cycle"], "kind": r["kind"], "wave": r["wave"], "type": r["type"], "level": r["level"],
            "a": r["a"].isoformat(), "peak": r["peak"].isoformat(), "sev": r["sev"], "conf": r["conf"],
            "src": s[0] if s else None, "regions": r["regions"], "anom": (r.get("w") or {}).get("anom")}


def change(e, p):
    """what changed from the previous report's entry p to tonight's e, in words; never silent"""
    if p is None:
        return "أول قراءة في السجل"
    if not e.get("kind") and not p.get("kind"):
        return "لا تغير: لا إشارة"
    if not e.get("kind"):
        return (f"سقطت إشارة التقرير السابق ({p.get('type')} {ar_date(_d(p['a']), False)})، ولم تعد النماذج تظهرها")
    if not p.get("kind"):
        return "إشارة جديدة لم تكن في التقرير السابق"
    if p["kind"] != e["kind"]:
        return "تغير نوع الحالة"
    t = []
    if e["level"] != p["level"]:
        t.append(f"{'ارتفع' if e['level'] > p['level'] else 'انخفض'} المستوى من «{LEVELS[p['level']]}»")
    da = (_d(e["a"]) - _d(p["a"])).days
    if da:
        t.append(f"{'تأخرت' if da > 0 else 'تقدمت'} البداية {ndays(da, True)}")
    if e["sev"] != p["sev"]:
        t.append("اشتدت" if e["sev"] > p["sev"] else "ضعفت")
    elif e.get("anom") is not None and p.get("anom") is not None and abs(abs(e["anom"]) - abs(p["anom"])) >= 1:
        t.append("اشتد الانحراف" if abs(e["anom"]) > abs(p["anom"]) else "ضعف الانحراف")
    if e.get("wave") != p.get("wave"):
        t.append("صارت موجة عند السطح" if e.get("wave") else "تراجعت إلى إشارة في الطبقات العليا فقط")
    if e.get("src") and p.get("src") and e["src"] != p["src"]:
        t.append(f"تغير المصدر من {p['src']}")
    n, m = len(e.get("regions") or []), len(p.get("regions") or [])
    if n != m:
        t.append("اتسع النطاق" if n > m else "ضاق النطاق")
    return "، و".join(t) if t else "دون تغير يُذكر"


def log_update(out_dir, day0, r):
    """tonight's entry in the log (a rebuild of the same day replaces it); returns the log and the previous entry"""
    p = os.path.join(out_dir, LOG) if out_dir else None
    L = {}
    try:
        if p and os.path.exists(p):
            L = json.load(open(p))
    except Exception as e:  # noqa: BLE001
        print("thermal log unreadable:", repr(e), flush=True)
    return L, p


def section(C, out_dir=None):
    from report2 import sec
    st, day0 = C["st"], C["day0"]
    L, path = log_update(out_dir, day0, None)
    earlier = sorted(k for k in L if k < day0.isoformat())
    prev = L[earlier[-1]] if earlier else None
    r = read(st, day0, prev)
    e = _entry(r)
    e["change"] = change(e, prev)
    L[day0.isoformat()] = e
    for k in sorted(L)[:-60]:
        L.pop(k)
    if path:
        try:
            json.dump(L, open(path, "w"), ensure_ascii=False, indent=0)
        except Exception as ex:  # noqa: BLE001
            print("thermal log not written:", repr(ex), flush=True)
    tw = st.get("thermal")
    cold = r["season"] == "cold"
    B = []
    prov = (f"المصدر: جي إف إس {_cyc(tw.get('cycle'))} لحرارة ٨٥٠ هكتوباسكال والسماكة والضغط يومًا بيوم إلى ١٦ يومًا، "
            f"ومتوسط مجموعة جي إف إس وانتشارها من الدورة نفسها، و{'الصغرى' if cold else 'العظمى'} المتوقعة لمدينتين "
            "أو ثلاث في كل منطقة مقابل معدلاتها (إيرا٥، ٢٠٠١-٢٠٢٠). ومجموعة الأوروبي لا تدخل قراءتنا الليلية بعد.") \
        if tw else f"المصدر: {NO_DATA}، فلم تُقرأ الطبقات العليا ولا المجموعة الليلة."
    if r["surf_read"] is False:
        prov += f" و{'الصغرى' if cold else 'العظمى'} عند السطح لم تُقرأ الليلة."
    B.append({"note": f"الموسم: {'البرد (نوفمبر إلى أبريل)' if cold else 'الحر (مايو إلى سبتمبر)'}. " + prov})
    # surface first (Fahad 4 Dec 2026): the cause, then the surface reading and a map of each day, then the table
    if r["level"]:
        try:
            cs = cause(st, r)
            if cs:
                B.append({"p": cs})
        except Exception as ex:  # noqa: BLE001
            print("thermal cause not written:", repr(ex), flush=True)
        try:
            import thermalmap
            B += thermalmap.blocks(st, r, out_dir)
        except Exception as ex:  # noqa: BLE001
            print("thermal maps not drawn:", repr(ex), flush=True)
    B.append({"table": {"head": TABLE_HEAD, "rows": table(r, st)}})
    up = upstream(st, r)
    why = reasons(r)
    if up or why:
        B.append({"p": " ".join(x for x in (up, why) if x)})
    if r["level"] == 0:
        B.append({"p": f"لا توجد موجة {'باردة' if cold else 'حارة'} قادمة في مدى التوقع. " + long_range(st, day0, r)})
    else:
        B.append({"p": long_range(st, day0, r)})
    rows = []
    for k in sorted(L)[-5:]:
        x = L[k]
        rows.append([ar_date(_d(k), False), x.get("type") or "لا توجد", LEVELS[x.get("level") or 0],
                     ar_date(_d(x["a"]), False) if x.get("a") else "—",
                     SEVERITY[x["sev"]] if x.get("kind") else "—", x.get("change") or "—"])
    B.append({"h": "سجل تطور الإشارة"})
    B.append({"table": {"head": LOG_HEAD, "rows": rows}})
    C["thermal_read"] = r
    return sec(HEAD, "thermal", B)


def _cyc(cy):
    cy = str(cy or "")
    try:
        return f"دورة {ar(int(cy[8:10]))} غرينتش {ar_date(date(int(cy[:4]), int(cy[4:6]), int(cy[6:8])))}"
    except Exception:  # noqa: BLE001
        return "دورة غير معروفة"


METHOD = ("الرصد الاستباقي للموجات الباردة والحارة: الموجة عند السطح انحراف الصغرى (العظمى صيفًا) ٣ درجات فأكثر عن "
          "معدل المنطقة يومين متتاليين فأكثر. والإشارة العليا قاعدة تشغيلية لا حد فيزيائي: حرارة ٨٥٠ هكتوباسكال صفر "
          "فأقل فوق شمال المملكة، أو هبوطها ٦ درجات في يومين، أو سماكة ١٠٠٠-٥٠٠ هكتوباسكال ٥٤٠ ديكامتر فأقل؛ وصيفًا ٣٠ "
          "درجة فأكثر عند ٨٥٠ فوق وسطها أو ٥٩٠٠ م عند ٥٠٠. ولا يرتفع المستوى على إشارة نموذج واحد: «إنذار مبكر» يحتاج "
          "دعم متوسط المجموعة بانتشار ٣ درجات فأقل، و«تأكيد الحالة» يحتاج معه ثبات الموعد في التقرير السابق وبداية "
          "خلال ٣ أيام. والشدة من أكبر انحراف وعدد المناطق والأيام: محدودة، ملحوظة (٤ درجات)، قوية (٦)، شديدة (٨).")
