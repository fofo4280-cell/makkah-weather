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


def read(st, d0):
    d0 = _d(d0)
    A, B = st.get("river") or {}, st.get("river_ec") or {}
    if A.get("model") != "icon" or not _fresh(st.get("icon_cycle"), d0) or not _fresh(st.get("ecriv_cycle"), d0):
        return None
    I, E = _days(A), _days(B)
    hit = []
    for d in sorted(set(I) & set(E)):
        lead = (_d(d) - d0).days
        if not 1 <= lead <= MAX_LEAD:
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
    p = f"الحالة القادمة: {when}" + (f"، وذروتها قرابة {dm(pk)}" if a != b else "") + f"، على {where}."
    p += (f" يصل النهر إلى الساحل في النموذجين الألماني والأوروبي، وأعلى احتمال للعواصف في يوم الذروة {ar(int(ti))}٪ في "
          f"الألماني و{ar(int(te))}٪ في الأوروبي.")
    if gi != ge:
        p += f" ويختلفان في المكان: أقواها في الأوروبي على {WHERE[ge]}، وفي الألماني على {WHERE[gi]}."
    if lead > CONFIRM:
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
