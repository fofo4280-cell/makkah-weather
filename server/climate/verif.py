"""The verification log of the nightly report (Fahad, 27 Nov 2026, the central charter part 14: «عند توافر بيانات الرصد
بعد انتهاء الحالة، قارن التوقع بالواقع ... أنشئ سجلاً تراكمياً لأداء النماذج ... لا تصدر أحكاماً إحصائية من عينات صغيرة»).

verif.json in the published data folder (climate-data) keeps
  fc[day]  = {"cycle", "regions": {region: level}}  the report's ingredients judgement for each of the 13 regions
             (a region missing = no rain read), recorded every night;
  obs[day] = {"regions": {region: wet1}}            the share of the region with 1 mm or more in the observed day
             (Makkah day; PERSIANN-PDIR-Now 3-hourly kept only where the microwave blend CMORPH2 has rain, obsday.py;
             src "mw"), fetched two days or more after the day. Days without src "mw" are left out of the scores.
The event: forecast «rain» = level «متوسطة» or stronger; observed «rain» = 2 % of the region or more with 1 mm. Scores
(probability of detection, false alarm ratio, critical success index) are given only from MIN_EVENTS events (forecast or
observed rain) up; below that the report says the sample is too small.

    load(out) -> log;  record(log, day, cycle, rows);  fill_obs(log, today, n=3);  save(out, log);  words(log, day0)
"""
import json
import os
from datetime import date, timedelta

YES = ("متوسطة", "مرجحة", "قوية")
WET = 0.02
MIN_EVENTS = 30
KEEP = 400


def load(out):
    try:
        return json.load(open(os.path.join(out, "verif.json")))
    except Exception:  # noqa: BLE001
        return {"v": 1, "fc": {}, "obs": {}}


def save(out, log):
    days = sorted(log["fc"])[-KEEP:]
    log["fc"] = {d: log["fc"][d] for d in days}
    log["obs"] = {d: v for d, v in log["obs"].items() if d in log["fc"]}
    if log.get("zf"):
        zd = sorted(log["zf"])[-KEEP:]
        log["zf"] = {d: log["zf"][d] for d in zd}
        log["obsz"] = {d: v for d, v in (log.get("obsz") or {}).items() if d in log["zf"]}
    json.dump(log, open(os.path.join(out, "verif.json"), "w"), ensure_ascii=False, separators=(",", ":"))


def record(log, day, cycle, rows):
    log["fc"][day.isoformat()] = {"cycle": cycle, "regions": {r["name"]: r["level"] for r in rows if not r.get("vague")}}


def region_obs(day):
    """the observed rain of a Makkah day by region, the same reading as the picture «أمطار أمس» (obsday.grid): the
    satellite rain kept only where the microwave blend has rain too; None unless all 8 frames and the check are there"""
    import numpy as np
    import obsday
    import sa_geo as G
    g = obsday.grid(day)
    if g is None:
        return None
    a, lat, lon, _t0, _t1, n, chk = g
    if n < 8 or not chk.get("used"):
        return None
    regs = G.regions()
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    ri = G.region_of_points(regs, LA.ravel(), LO.ravel()).reshape(a.shape)
    v = np.nan_to_num(a)
    return {"src": "mw", "regions": {r["name"].removeprefix("منطقة "): round(float((v[ri == k] >= 1).mean()), 4)
                                     for k, r in enumerate(regs) if (ri == k).any()},
            "ksa1": round(float((v[ri >= 0] >= 1).mean()), 4)}


def fill_obs(log, today, n=2):
    """up to n past days that have no microwave-checked observation yet. Until 30 Dec 2026 the truth was the raw
    infrared product, which paints rain under cold high cloud (28 Dec, Madinah: 42 % of the region against 1.8 %)"""
    seed = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verif_mw.json")
    try:   # the past days read again with the check (sea_test.py on 30 Dec 2026)
        for d, v in json.load(open(seed)).items():
            if d in log["fc"] and (log["obs"].get(d) or {}).get("src") != "mw":
                log["obs"][d] = v
    except Exception as e:  # noqa: BLE001
        print("verif: seed not read", repr(e)[:120], flush=True)
    got = 0
    for d in sorted(log["fc"], reverse=True):
        dd = date.fromisoformat(d)
        if (log["obs"].get(d) or {}).get("src") == "mw" or dd > today - timedelta(days=2) \
                or dd < today - timedelta(days=30) or got >= n:
            continue
        got += 1
        try:
            r = region_obs(dd)
        except Exception as e:  # noqa: BLE001
            print("verif: observed rain failed", d, repr(e)[:120], flush=True)
            continue
        if r:
            log["obs"][d] = r


def table(log):
    """(hits, false alarms, misses, correct negatives, days) over the days with both a forecast and an observation"""
    a = b = c = d_ = 0
    days = 0
    for d, o in log.get("obs", {}).items():
        f = log["fc"].get(d)
        if not f or o.get("src") != "mw":
            continue
        days += 1
        for reg, wet in o["regions"].items():
            fy = f["regions"].get(reg) in YES
            oy = wet >= WET
            a += fy and oy
            b += fy and not oy
            c += oy and not fy
            d_ += not fy and not oy
    return a, b, c, d_, days


def words(log, day0):
    from report2 import ar, jl, ar_date
    if not log or not log.get("fc"):
        return None
    first = date.fromisoformat(min(log["fc"]))
    a, b, c, d_, days = table(log)
    t = (f"سجل التحقق بعد الحالة: يُحفظ حكم كل ليلة على المناطق الثلاث عشرة منذ {ar_date(first, weekday=False)}، ويُقارن بأمطار "
         "الأقمار الصناعية (الأشعة تحت الحمراء مصححة برصد الموجات الدقيقة، وهي تقلل من عواصف الجبال الصغيرة) بعد يومين من كل يوم. "
         "والحدث: حكم «متوسطة» فأكثر، ورصد ملم فأكثر على ٢٪ من مساحة المنطقة فأكثر. ")
    n = a + b + c
    if days == 0:
        t += "ولم يكتمل رصد أي يوم بعد."
    elif n < MIN_EVENTS:
        t += (f"واكتمل رصد {ar(days)} {'يوم' if days == 1 or days > 10 else 'أيام'} فيها {ar(n)} حالة مطر توقعًا أو رصدًا، "
              f"وهي عينة صغيرة دون {ar(MIN_EVENTS)} حالة، فلا تُحسب منها مؤشرات الأداء بعد.")
    else:
        pod, far, csi = a / max(a + c, 1), b / max(a + b, 1), a / max(n, 1)
        t += (f"وفي {ar(days)} يومًا ({ar(n)} حالة): نسبة الاكتشاف {ar(int(round(100 * pod)))}٪، ونسبة الإنذار الكاذب "
              f"{ar(int(round(100 * far)))}٪، ومؤشر النجاح الحرج {ar(int(round(100 * csi)))}٪.")
    return t


# ------------------------------------------------------------------ the zone log, every 3 hours (29 Nov 2026)
# Fahad 29 Nov 2026 (thread «فحص الموقع لرفع دقة رصد الموجات», item 1, «تم.. قم بعملك»): the log also keeps the
# engine's call for every zone of the Kingdom (troughreach.ZONES, sea and coast included) at leads 0, 1 and 2 days,
# with its 8 three-hour frames, and the observed rain of every zone in the same 8 frames (PERSIANN-PDIR-Now
# 3-hourly, 0.04 deg). From them: detection and false alarms by lead, what each call word («محتمل»/«مرجح»/«متوقع»)
# turned into, whether the timing was right (peak frame within 3 hours) and how much of the rain fell at night.
#   zf[day][lead]  = {"cycle", "z": {zone: [call code 0..3, strength /5, peak hour, [frame score x100 at HOURS], mech]}}
#   obsz[day]      = {"src", "z": {zone: [[share x1000 with 1 mm or more in each frame], [max x10 in each frame],
#                                         share x1000 with 1 mm or more in the day, day max x10]}}
# Frames: the 3 hours that start at each of HOURS (Makkah time); the day is midnight to midnight, Makkah.
# A seed of past days rebuilt from the archived GFS runs (verif_hind.py, `hind` = true) starts the sample.
HOURS = (0, 3, 6, 9, 12, 15, 18, 21)
NIGHT_H = (21, 0, 3)
CALL_CODE = {"محتمل": 1, "مرجح": 2, "متوقع": 3}
CALL_NAME = {0: "بلا حكم", 1: "محتمل", 2: "مرجح", 3: "متوقع"}
MECHS = ["حمل حراري تضاريسي", "خلايا بحرية", "رفع أخدودي", "تقارب سطحي", "نشاط مداري ورطوبي", "هطول طبقي",
         "تفاعل عدة آليات"]
ZWET_DAY = 20      # x1000: 2 % of the zone with 1 mm or more in the day = rain observed on the zone that day
ZWET_FRAME = 10    # x1000: 1 % of the zone with 1 mm or more in the 3 hours = rain observed in that frame
YES_CODE = 2       # the forecast event: «مرجح» or «متوقع»
LEADS = (0, 1, 2)
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verif_hind.json")


def zone_entry(r):
    fr = {h: s for h, s, *_k in r["frames"]}
    return [CALL_CODE.get(r["call"], 0), r["S"], r["peak"], [int(round(100 * fr[h])) if h in fr else -1 for h in HOURS],
            MECHS.index(r["mech"]) if r["mech"] in MECHS else -1]


def record_zones(log, day0, cycle, st, hind=False):
    """the engine's call for every zone, days day0 .. day0+2, from the night's state st (timing, vertical, seacell, tw)"""
    import engine
    for k in LEADS:
        d = day0 + timedelta(days=k)
        rows = engine.day_read(st, d, day0)
        if not rows:
            continue
        x = {"cycle": cycle, "z": {r["zone"]: zone_entry(r) for r in rows}}
        if hind:
            x["hind"] = True
        log.setdefault("zf", {}).setdefault(d.isoformat(), {})[str(k)] = x


def fill_obs_zones(log, today, n=6):
    """the observed rain of up to n past days that have a zone forecast and no observation yet (all 8 frames needed)"""
    import obs_rain
    got = 0
    for d in sorted(log.get("zf") or {}, reverse=True):
        dd = date.fromisoformat(d)
        if d in (log.get("obsz") or {}) or dd > today - timedelta(days=1) or dd < today - timedelta(days=60) or got >= n:
            continue
        try:
            z = obs_rain.zones_day(dd)
        except Exception as e:  # noqa: BLE001
            print("verif: zone rain failed", d, repr(e)[:120], flush=True)
            continue
        if z:
            log.setdefault("obsz", {})[d] = {"src": "pdir3h", "z": z}
            got += 1


def merge_seed(log, path=SEED):
    """past days rebuilt from archived runs, for days the nightly log does not hold"""
    try:
        s = json.load(open(path))
    except Exception:  # noqa: BLE001
        return log
    for d, leads in (s.get("zf") or {}).items():
        cur = log.setdefault("zf", {}).setdefault(d, {})
        for k, x in leads.items():
            cur.setdefault(k, x)
    for d, x in (s.get("obsz") or {}).items():
        log.setdefault("obsz", {}).setdefault(d, x)
    return log


def zone_scores(log, leads=LEADS):
    """{lead: {"n", "a", "b", "c", "d", "rel": {code: [n, wet]}, "time": [hits with frames, on time], "night": [obs rain
    frames, at night], "mech": {mech: [called, wet]}, "days", "hind"}} over zone-days with both a call and an observation"""
    out = {}
    obs = log.get("obsz") or {}
    for k in leads:
        s = {"a": 0, "b": 0, "c": 0, "d": 0, "rel": {c: [0, 0] for c in range(4)}, "time": [0, 0], "night": [0, 0],
             "mech": {}, "days": 0, "hind": 0, "S": []}
        for d, leadmap in (log.get("zf") or {}).items():
            f = leadmap.get(str(k))
            o = obs.get(d)
            if not f or not o:
                continue
            s["days"] += 1
            s["hind"] += bool(f.get("hind"))
            for zk, e in f["z"].items():
                ob = o["z"].get(zk)
                if not ob:
                    continue
                code, S, peak, frames, mech = e
                wet = ob[2] >= ZWET_DAY
                fy = code >= YES_CODE
                s["a" if fy and wet else "b" if fy else "c" if wet else "d"] += 1
                s["rel"][code][0] += 1
                s["rel"][code][1] += wet
                s["S"].append((S, wet))
                if code >= 1 and mech >= 0:
                    m = s["mech"].setdefault(MECHS[mech], [0, 0])
                    m[0] += 1
                    m[1] += wet
                if wet:
                    fr = ob[0]
                    for h, v in zip(HOURS, fr):
                        if v >= ZWET_FRAME:
                            s["night"][0] += 1
                            s["night"][1] += h in NIGHT_H
                    if fy and peak is not None and max(fr) >= ZWET_FRAME:
                        oh = HOURS[fr.index(max(fr))]
                        dh = min(abs(oh - peak), 24 - abs(oh - peak))
                        s["time"][0] += 1
                        s["time"][1] += dh <= 3
        out[k] = s
    return out


def best_threshold(S):
    """the zone-day strength (/5) above which a call gives the best critical success index on the sample, and that CSI"""
    best = (None, 0.0)
    for t in [x / 10 for x in range(5, 41)]:
        a = sum(1 for v, w in S if v >= t and w)
        b = sum(1 for v, w in S if v >= t and not w)
        c = sum(1 for v, w in S if v < t and w)
        if a + b + c and a / (a + b + c) > best[1]:
            best = (t, a / (a + b + c))
    return best


def pct(x, n):
    return int(round(100 * x / n)) if n else 0
