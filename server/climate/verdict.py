"""«لوحة الحكم» (Fahad, 2 Jan 2027: «طيب ابدأ ثم أعرض علي قبل النشر»): for each region and each of the next five Makkah
days one verdict, its hour, its reason and a confidence that was MEASURED, not chosen.

Block `vd_ec` in mjo.json: {"cycle", "days": [{"d", "lead", "r": {region: {"p", "s", "h", "on", "pv"}}}], "runs": {cycle: {d: {region: p}}}}
  p   times in 100 that rain fell on the region in days like this one (rain = 1 mm or more on a tenth of the region)
  s   "sure" / "watch" / "no";  "sure" only inside three days and when the run of the day before said so too
      (Fahad's rule of 22 Dec 2026: a case is confirmed three days before)
  h   the nine hours (Makkah) that hold most of the rain, only inside three days: further out the hour has no skill
  on  [lift, moisture, river, trough] as on the map of the ingredients (rainmix.LIM)
  pv  p of the run about a day older, None when there is none

p = a logistic curve on how strong the four ingredients of rainmix.py are, not only on how many are there, with the ascent and
the humidity at 500 hPa. ECMWF alone, never its rain. How it was fitted and tested:
docs/PROJECT.md on main («لوحة الحكم»).
"""
import math
from datetime import date, datetime, timedelta

import numpy as np
from scipy.ndimage import gaussian_filter as smooth

import airmove as A
import rainmix as M

NDAYS = 5
# lead group -> (constant, lift, moisture, river, trough, ascent 500, humidity 500): ECMWF 00 UTC runs and satellite rain
# (CMORPH) of 302 days, November to March 2024-25 and 2025-26 together
COEF = {"near": (-8.924, -.155, 1.31, 3.026, .479, 1.776, .707), "far": (-8.039, -.078, 1.15, 2.648, .58, .963, .758)}
SURE, SURE_PREV, WATCH = .8, .5, .1
SURE_LEAD = 3
KEEP_RUNS = 4


COAST, NORTH = .65, 29.3       # degrees of longitude from the sea; north of this the western border is land
SPLIT = ("تبوك", "المدينة المنورة", "مكة المكرمة")


def zones():
    """[(name, shapely shape)]: the 13 regions, three of them parted into their Red Sea coast and their interior, because a
    case on the coast covers too little of these wide regions to show in the reading of the whole"""
    import sa_geo
    from shapely.affinity import translate
    from shapely.geometry import box
    from shapely.ops import unary_union
    S = [(s["name"], s["geom"].buffer(0)) for s in sa_geo.regions()]
    east = unary_union([translate(unary_union([g.buffer(.01) for _, g in S]), COAST), box(30, NORTH, 60, 40)])
    out = []
    for n, g in S:
        if n in SPLIT:
            out += [("ساحل " + n, g.difference(east)), (n, g.intersection(east))]
        else:
            out.append((n, g))
    return out


def masks(lat, lon):
    import shapely
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    return [(n, shapely.contains_xy(g, LO.ravel(), LA.ravel()).reshape(LA.shape)) for n, g in zones()]


def features(m, up, h5):
    """m: (lift, moisture, river, trough) of rainmix.measure; up: the highest mean ascent at 500 hPa of the day (hPa/h);
    h5: humidity at 500 hPa, mean of the two best times"""
    return [m[0], m[1] / 20, math.sqrt(max(0., m[2])), min(m[3], 120.) / 40, min(max(up, 0.), 40.) / 10, h5 / 20]


def chance(f, lead):
    c = COEF["near" if lead <= SURE_LEAD else "far"]
    return 1 / (1 + math.exp(-(c[0] + sum(a * b for a, b in zip(c[1:], f)))))


def state(p, pv, lead):
    """pv None (no older run on the page): never sure"""
    if p < WATCH:
        return "no"
    return "sure" if p >= SURE and lead <= SURE_LEAD and pv is not None and pv >= SURE_PREV else "watch"



def hours(H, rise, moist):
    """[from, to] Makkah: the nine hours with the most rise over moist air. rise: mean rise of the region at each 3-hourly
    time of the day, moist: its humidity at 700 hPa at the same times"""
    v = np.maximum(rise, 0) * np.clip((np.asarray(moist) - 40) / 30, 0, 1.5)
    if len(H) < 8 or v.max() <= 0:
        return None
    w = [v[j:j + 3].mean() for j in range(6)]
    j = int(np.argmax(w))
    return [int(H[j]), int(H[j]) + 9]


def run(cycle, air, old=None):
    """air: what airmove.run leaves for rainmix.py, with the 6-hourly fields rainmix.run added; old: the block on the page"""
    R, T, Y = masks(A.LAT[M.J], A.LON[M.W]), air["T"], air["Y"][:, M.J][:, :, M.W]
    F = air["F6"]
    steps = sorted(F)
    t = {s: T[0] + timedelta(hours=s) for s in steps}
    d0 = datetime.strptime(cycle, "%Y%m%d%H").date()
    rh = {s: F[s]["r700"][np.ix_(M.J, M.W)] for s in steps}
    r5 = {s: F[s]["r500"][np.ix_(M.J, M.W)] for s in steps}
    w5 = {s: -36 * smooth(F[s]["w500"][np.ix_(M.J, M.W)], 2) for s in steps}      # Pa/s -> hPa/h, upward
    runs = dict((old or {}).get("runs") or {})
    runs.pop(cycle, None)
    was = [c for c in sorted(runs) if 18 <= (datetime.strptime(cycle, "%Y%m%d%H") - datetime.strptime(c, "%Y%m%d%H")).total_seconds() / 3600 <= 30]
    was = runs[min(was, key=lambda c: abs((datetime.strptime(cycle, "%Y%m%d%H") - datetime.strptime(c, "%Y%m%d%H")).total_seconds() - 86400))] if was else {}
    days, mine = [], {}
    for d in sorted({x.date() for x in T}):
        f, k = [s for s in steps if t[s].date() == d], [n for n, x in enumerate(T) if x.date() == d]
        if len(f) < 3 or len(k) < 6:
            continue
        lead = (d - d0).days
        me = M.measure(air["Y"][k], [F[s] for s in f], R)
        row = {}
        for n, g in R:
            up, h5 = max(float(w5[q][g].mean()) for q in f), float(np.sort([r5[q][g].mean() for q in f])[-2:].mean())
            p = round(chance(features(me[n], up, h5), lead), 2)
            pv = (was.get(d.isoformat()) or {}).get(n)
            s = state(p, None if pv is None else pv / 100, lead)
            hh = [T[q].hour for q in k]
            m3 = np.interp(k, [q // 3 for q in steps], [float(rh[q][g].mean()) for q in steps])
            row[n] = {"p": round(100 * p), "s": s, "on": [int(x >= q) for x, q in zip(me[n], M.LIM)], "pv": pv,
                      "h": hours(hh, [float(Y[q][g].mean()) for q in k], m3) if s != "no" and lead <= SURE_LEAD else None}
        days.append({"d": d.isoformat(), "lead": lead, "r": row})
        mine[d.isoformat()] = {n: v["p"] for n, v in row.items()}
    if len(days) < 4:
        raise RuntimeError(f"verdict: {len(days)} whole days")
    runs[cycle] = mine
    print("verdict:", cycle, [{s: sum(v["s"] == s for v in x["r"].values()) for s in ("sure", "watch")} for x in days], flush=True)
    return {"cycle": cycle, "days": days[:NDAYS], "runs": {c: runs[c] for c in sorted(runs)[-KEEP_RUNS:]}}
