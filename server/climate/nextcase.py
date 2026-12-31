"""The coming rain case, named in the report before it arrives (Fahad 30 Dec 2026: «قم بتعديلاتك»; the report of that night
had only today's trough while the maps gave the moisture flow at 588/498 on the Al-Lith - Rabigh coast on 3 Jan).

Read from the two maps the page already shows: the moisture transport at the three Red Sea gates (river.py; the middle
gate was tested: 200 or more -> rain on 50 % of days against 10 %) and the storm chance along it (riverstorm.py), from
the German run (st.river) and the ECMWF run (st.river_ec). Never model rain.

A case day = both models bring the flow to a gate that day (>= 200), one of them gives a storm chance >= 40 % and the
other >= 25 %. Days at most one apart are one case; the first one is told. Its peak = the day with the highest mean of
the two chances. Fahad's rule (22 Dec 2026): a case is confirmed three days before, not earlier; in winter the European
model is the better one, so its peak hour and place are named first when the two differ.

    read(st, d0) -> {"a", "b", "peak", "gates": [k], "lead", "agree", "p", "line", "short"} or None
"""
from datetime import date, timedelta

from nextwin import _d, dm, span
from report2 import ar, jl

GATE = 200.0
HI, LO = 40, 25
KEYS = ("gn", "gm", "gs")            # the order of storm_hrs z: north, middle, south
NAME = {"gn": "من رابغ إلى حقل", "gm": "من الليث إلى رابغ", "gs": "من جازان إلى الليث"}
WHERE = {"gn": "سواحل المدينة المنورة وتبوك", "gm": "ساحل جدة ورابغ", "gs": "ساحل القنفذة وجازان"}
MAX_LEAD = 7
CONFIRM = 3
FRESH_H = 36                          # an older run of either model does not count


def _days(r):
    """{iso day: {"g": {gate: transport}, "s": {gate: (chance, hour)}}} of one model's river block"""
    out = {}
    hrs = r.get("storm_hrs") or []
    for i, row in enumerate(r.get("rows") or []):
        g = {k: (row.get("g") or {}).get(k) for k in KEYS}
        s = {}
        for o in (hrs[i] if i < len(hrs) else None) or []:
            for k, v in zip(KEYS, o.get("z") or []):
                if v is not None and (k not in s or v > s[k][0]):
                    s[k] = (v, o["h"])
        out[row["d"]] = {"g": g, "s": s}
    return out


def _fresh(c, d0):
    try:
        t = date(int(c[:4]), int(c[4:6]), int(c[6:8]))
    except (TypeError, ValueError):
        return False
    return (d0 - t).days * 24 - int(c[8:10] or 0) <= FRESH_H


def _top(x):
    return max([v for v, _h in x["s"].values()] or [0])


def with_ec(st, out_dir):
    """st with the ECMWF river of the published page when it has none of its own. The night job writes its own mjo.json
    over the copy in out_dir, without that river, so the rain-table rewrite after it finds the river only in the page
    just published (climate.yml, publish_night.sh: pub and latest beside out). 31 Dec 2026: the rewrite dropped the
    line of the coming case that the first issue of the same night had"""
    import json
    import os
    if st.get("river_ec") or not out_dir:
        return st
    up = os.path.dirname(os.path.abspath(out_dir))
    for d in (out_dir, os.path.join(up, "pub"), os.path.join(up, "latest")):
        try:
            with open(os.path.join(d, "mjo.json")) as f:
                b = json.load(f)
        except (OSError, ValueError):
            continue
        if b.get("river_ec"):
            return {**st, "river_ec": b["river_ec"], "ecriv_cycle": b.get("ecriv_cycle")}
    print("coming case: no ECMWF river on the page", flush=True)
    return st


def read(st, d0):
    d0 = _d(d0)
    A, B = st.get("river") or {}, st.get("river_ec") or {}
    if A.get("model") != "icon" or not _fresh(st.get("icon_cycle"), d0) or not _fresh(st.get("ecriv_cycle"), d0):
        return None
    I, E = _days(A), _days(B)
    hit = []
    for d in sorted(set(I) & set(E)):
        lead = (_d(d) - d0).days
        if not 0 <= lead <= MAX_LEAD:
            continue
        i, e = I[d], E[d]
        flow = all(any((x["g"].get(k) or 0) >= GATE for k in KEYS) for x in (i, e))
        ti, te = _top(i), _top(e)
        if flow and max(ti, te) >= HI and min(ti, te) >= LO:
            hit.append((d, ti, te))
    if not hit:
        return None
    case = [hit[0]]
    for h in hit[1:]:
        if (_d(h[0]) - _d(case[-1][0])).days > 2:
            break
        case.append(h)
    a, b = _d(case[0][0]), _d(case[-1][0])
    if b <= d0:                       # today alone: the first sections of the report have it
        return None
    on = a <= d0                      # under way: said as such, no verdict day
    peak, ti, te = max(case, key=lambda h: h[1] + h[2])
    pk = _d(peak)
    # a gate is named when the mean of the two models' best chances over the case reaches LO, strongest first
    best = {k: sum(max(M[h[0]]["s"].get(k, (0, 0))[0] for h in case) for M in (I, E)) / 2 for k in KEYS}
    gates = [k for k in sorted(KEYS, key=lambda k: -best[k]) if best[k] >= LO]
    lead = (pk - d0).days               # the verdict day is counted from the peak
    days = [h[0] for h in case]
    # where each model puts its strongest chance
    gi = max(KEYS, key=lambda k: max(I[d]["s"].get(k, (0, 0))[0] for d in days))
    ge = max(KEYS, key=lambda k: max(E[d]["s"].get(k, (0, 0))[0] for d in days))
    where = jl([WHERE[k] for k in gates])
    when = f"يوم {dm(a)}" if a == b else f"من {span(a, b)}"
    p = (f"الحالة القائمة: مستمرة حتى {dm(b)}" if on else f"الحالة القادمة: {when}") + (f"، وذروتها قرابة {dm(pk)}" if a != b else "") + f"، على {where}."
    p += (f" يصل النهر إلى الساحل في النموذجين الألماني والأوروبي، وأعلى احتمال للعواصف في يوم الذروة {ar(int(ti))}٪ في "
          f"الألماني و{ar(int(te))}٪ في الأوروبي.")
    if gi != ge:
        p += f" ويختلفان في المكان: أقواها في الأوروبي على {WHERE[ge]}، وفي الألماني على {WHERE[gi]}."
    if on:
        state = "on"
    elif lead > CONFIRM:
        ok = pk - timedelta(days=CONFIRM)
        p += f" وهي حالة نتابعها ولم تتأكد بعد، ويصدر الحكم عليها {dm(ok)} أي قبل ذروتها بثلاثة أيام."
        state = "watch"
    else:
        same = min(ti, te) >= HI
        p += (" ودخلت مدى الأيام الثلاثة والنموذجان متفقان عليها، فهي متوقعة، ويبقى تحديد مواضع الغزارة ليومها." if same else
              " ودخلت مدى الأيام الثلاثة والنموذجان مختلفان في قوتها، والأوروبي أرجح في الحالات الشتوية.")
        state = "expected" if same else "split"
    return {"a": a.isoformat(), "b": b.isoformat(), "peak": pk.isoformat(), "gates": gates, "lead": lead, "state": state,
            "chance": [int(ti), int(te)], "p": p,
            "short": f"وأبرز أيامها {when.removeprefix('يوم ').removeprefix('من ')} على {where}"}


# ------------------------------------------------------------------ the case run by run («تتبع الحالة», Fahad 30 Dec 2026)
# mjo.json carries case_runs = {"icon"|"ec": {cycle: {day: [chance N, M, S, hour of the highest, flow]}}}, one entry per
# published run (pubmaps.py adds it when it lays a river group), and case_track = the card's text and table.
MODELS = (("icon", "river", "icon_cycle"), ("ec", "river_ec", "ecriv_cycle"))
KEEP_RUNS, SHOW = 16, 8
CITY = {"gn": "المدينة وتبوك", "gm": "جدة ورابغ", "gs": "القنفذة وجازان"}     # the coast of WHERE, short


def compact(r):
    out = {}
    for d, x in _days(r).items():
        if not x["s"]:
            continue
        top = max(x["s"].values())
        out[d] = [int(x["s"].get(k, (0, 0))[0]) for k in KEYS] + [top[1], int(max((x["g"].get(k) or 0) for k in KEYS))]
    return out


def add_runs(b, *others):
    """the runs of page b, of the other copies of the page and of the seed, plus the two runs on b now"""
    import json
    import os
    runs = {m: {} for m, _k, _c in MODELS}
    src = [b.get("case_runs")] + [o.get("case_runs") for o in others]
    if not any(src):
        try:
            src.append(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "case_runs_seed.json"))))
        except Exception as e:  # noqa: BLE001
            print("case runs: no seed", repr(e)[:80], flush=True)
    for m, k, c in MODELS:
        for x in src:
            runs[m].update((x or {}).get(m) or {})
        if b.get(k) and b.get(c) and (k != "river" or b[k].get("model") == "icon"):
            runs[m][b[c]] = compact(b[k])
        runs[m] = {q: runs[m][q] for q in sorted(runs[m])[-KEEP_RUNS:]}
    b["case_runs"] = runs
    return runs


def _peak(run, a, b, need):
    """[day, chance, gate, flow] of the run's highest chance from a to b; None: no run; "short": its range ends before
    the day `need` (the peak), so its own highest day would only be the edge of its range"""
    if run is None:
        return None
    days = [d for d in run if a <= d <= b]
    if not days or max(run) < need:
        return "short"
    d = max(days, key=lambda q: max(run[q][:3]))
    v = run[d][:3]
    return [d, max(v), KEYS[v.index(max(v))], run[d][4]]


def _trend(R):
    """one sentence on one model from its last runs, oldest first: [[cycle, peak]]"""
    if len(R) < 3:
        return ""
    days = [p[0] for _c, p in R]
    n = 1
    while n < len(days) and days[-1 - n] == days[-1]:
        n += 1
    if n >= 3:
        t = f"ثبتت ذروته على {dm(_d(days[-1]))} في آخر {ar(n)} {'تشغيلات' if n <= 10 else 'تشغيلًا'}"
    else:
        # against the last run that had another day
        o = days[-1 - n]
        t = f"نقل ذروته من {dm(_d(o))} إلى {dm(_d(days[-1]))}"
    k = -3                                       # a day earlier: runs come every 12 hours
    dv = R[-1][1][1] - R[k][1][1]
    t += (f"، وارتفع احتماله من {ar(R[k][1][1])}٪ إلى {ar(R[-1][1][1])}٪ خلال يوم" if dv >= 10 else
          f"، وانخفض احتماله من {ar(R[k][1][1])}٪ إلى {ar(R[-1][1][1])}٪ خلال يوم" if dv <= -10 else
          "، واحتماله ثابت تقريبًا")
    return t


def track(b, d0, prev=None):
    """the card of page b: {"a", "b", "title", "rows": [{"c", "icon", "ec"}], "read"} or None when no case is followed.
    prev: the card before this run; its case stays on the card while its days last, so a run that drops it is seen"""
    d0 = _d(d0)
    runs = b.get("case_runs") or {}
    try:
        c = read(b, d0)
    except Exception as e:  # noqa: BLE001
        print("case track:", repr(e), flush=True)
        c = None
    old = prev if prev and _d(prev["b"]) >= d0 else None
    if not c and not old:
        return None
    if c:
        a, z = c["a"], c["b"]
        need = c["peak"]
        if old and old["a"] <= z and old["b"] >= a:
            a = min(a, old["a"])
    else:
        a, z, need = old["a"], old["b"], old["peak"]
    lo, hi = ((_d(a) - timedelta(days=1)).isoformat(), (_d(z) + timedelta(days=1)).isoformat())
    cyc = sorted({q for m in runs.values() for q in m})[-SHOW:]
    rows = [{"c": q, **{m: _peak((runs.get(m) or {}).get(q), lo, hi, need) for m, _k, _c in MODELS}} for q in reversed(cyc)]
    rows = [x for x in rows if any(isinstance(x[m], list) for m, _k, _c in MODELS)]
    R = {m: [(q, p) for q in sorted(runs.get(m) or {}) for p in [_peak(runs[m][q], lo, hi, need)] if isinstance(p, list)]
         for m, _k, _c in MODELS}
    s = []
    for m, nm in (("ec", "الأوروبي"), ("icon", "الألماني")):
        t = _trend(R[m])
        if t:
            s.append(f"{nm}: {t}.")
    late = not (_fresh(b.get("icon_cycle"), d0) and _fresh(b.get("ecriv_cycle"), d0))
    if not c and not late:
        s.insert(0, "لم يعد النموذجان متفقين على هذه الحالة في آخر تشغيل.")
    elif not c:
        s.insert(0, "تأخر آخر تشغيل لأحد النموذجين، فالجدول على ما وصل.")
    elif R["ec"] and R["icon"]:
        e, i = R["ec"][-1][1], R["icon"][-1][1]
        gap = abs((_d(e[0]) - _d(i[0])).days)
        s.append(("والنموذجان متفقان على يوم الذروة" if gap == 0 else f"وبين ذروتيهما {'يوم واحد' if gap == 1 else ar(gap) + ' أيام'}")
                 + ("، وعلى المكان." if e[2] == i[2] else "، ويختلفان في المكان."))
    st = {"watch": "نتابعها ولم تتأكد بعد", "expected": "متوقعة", "split": "النموذجان مختلفان", "on": "قائمة الآن"}.get(
        (c or {}).get("state"), "تنتظر اكتمال التشغيل" if late else "تراجعت")
    if c and c["state"] == "watch":
        st += f"، والحكم {dm(_d(c['peak']) - timedelta(days=CONFIRM))}"
    return {"a": a, "b": z, "peak": need, "title": f"حالة {span(_d(a), _d(z)) if a != z else dm(_d(a))}", "state": st, "rows": rows,
            "gates": CITY, "read": " ".join(s)}


def update(b, *others):
    """called by pubmaps.py whenever the page data is saved"""
    from datetime import datetime, timezone
    add_runs(b, *others)
    prev = b.get("case_track") or next((o.get("case_track") for o in others if o.get("case_track")), None)
    b["case_track"] = track(b, (datetime.now(timezone.utc) + timedelta(hours=3)).date(), prev)
