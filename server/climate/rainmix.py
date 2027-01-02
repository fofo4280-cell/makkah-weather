"""«اجتماع عناصر المطر» (Fahad, 1 Jan 2027: fertile environment, river, lift, moisture and trough together raise the chance
of rain; «نعم» to publishing after the test): per region and Makkah day, which of four ingredients ECMWF puts over it.

Block `mix_ec` in mjo.json: {"days": [{"d", "r": {region: [lift, moisture, river, trough] as 0/1}}]}. The page draws the map
(model/rainmix.js); the tropical environment is one line for the whole Kingdom there, from the warm event's core.

  lift      the rise of airmove.py >= 1 hPa/h over at least half of the region's area and hours of the day
  moisture  the region's mean humidity at 700 hPa >= 60 %
  river     vapour transport between the ground and 700 hPa >= 200 kg/m/s over at least 10 % of the region
  trough    at 500 hPa a trough 2-16 degrees to the west, >= 50 m under the mean of its latitude over 5-70 E, where the wind
            has a southerly part
The last three: mean of the two best of the day's 6-hourly times. Test on satellite rain and its limits: docs/PROJECT.md on main.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import numpy as np
from scipy.ndimage import gaussian_filter as smooth

import airmove as A

NEED = [("q", p) for p in A.LEV] + [("r", "700"), ("gh", "500"), ("v", "500"), ("r", "500"), ("w", "500")]   # the last two for verdict.py
J = (A.LAT >= 9) & (A.LAT <= 36)
W5, W = (A.LON >= 5) & (A.LON <= 70), (A.LON >= 30) & (A.LON <= 60)
LIM = (.5, 60., .1, 50.)


def _ivt(d):
    P, ps = [70000., 85000., 92500., 100000.], d["sp"]
    out = []
    for c in "uv":
        V, f = [d[c + str(int(p / 100))] * d["q" + str(int(p / 100))] for p in P], np.zeros_like(ps)
        for i in range(3):
            a, b = P[i], P[i + 1]
            f += np.where(ps >= b, (V[i] + V[i + 1]) / 2 * (b - a), np.where(ps > a, (V[i] + V[i + 1]) / 2 * (ps - a), 0))
        out.append(f / 9.81)
    return np.hypot(*out)[np.ix_(J, W)]


def _trough(d):
    """metres; a trough reaches 5 degrees south of its base"""
    z = smooth(d["gh500"][np.ix_(J, W5)], 3)
    a = z - z.mean(1, keepdims=True)
    up = lambda n: np.r_[a[n:], np.repeat(a[-1:], n, 0)]  # noqa: E731
    a = np.minimum(a, np.minimum(up(12), up(20)))
    o = np.stack([-a[:, 100 + k - 64:100 + k - 7].min(1) for k in range(int(W.sum()))], 1)
    return np.where(smooth(d["v500"][np.ix_(J, W5)], 3)[:, 100:100 + o.shape[1]] > 3, o, 0)


def regions():
    import sa_geo
    S = sa_geo.regions()
    LA, LO = np.meshgrid(A.LAT[J], A.LON[W], indexing="ij")
    w = sa_geo.region_of_points(S, LA.ravel(), LO.ravel()).reshape(LA.shape)
    return [(s["name"], w == n) for n, s in enumerate(S)]


def measure(Y, D, R):
    """{region: (lift, moisture, river, trough)} of one day: Y rise frames, D 6-hourly fields"""
    Y, I, H, T = Y[:, J][:, :, W], np.array([_ivt(d) for d in D]), np.array([d["r700"][np.ix_(J, W)] for d in D]), np.array([_trough(d) for d in D])
    two = lambda x: float(np.sort(x)[-2:].mean())  # noqa: E731
    return {n: (float((Y[:, m] > 1).mean()), two(H[:, m].mean(1)), two((I[:, m] >= 200).mean(1)), two(T[:, m].mean(1))) for n, m in R}


def run(cycle, air):
    """air: {"T": Makkah times, "Y": rise, "F": {step: winds and surface pressure}} of airmove.run of the same cycle"""
    steps = sorted(air["F"])
    with ThreadPoolExecutor(8) as ex:
        raw = list(ex.map(lambda s: A._raw(cycle, s, NEED), steps))
    F = {s: {**air["F"][s], **{c + q: A._decode(b) for (c, q), b in zip(NEED, r)}} for s, r in zip(steps, raw)}
    air["F6"] = F                                  # for verdict.py
    t = {s: air["T"][0] + timedelta(hours=s) for s in steps}
    R, out = regions(), []
    for d in sorted({x.date() for x in t.values()}):
        f, k = [F[s] for s in steps if t[s].date() == d], [n for n, x in enumerate(air["T"]) if x.date() == d]
        if len(f) < 3 or len(k) < 6:
            continue
        M = measure(air["Y"][k], f, R)
        out.append({"d": d.isoformat(), "r": {n: [int(x >= q) for x, q in zip(v, LIM)] for n, v in M.items()}})
    if not out:
        raise RuntimeError("no whole day")
    print("rain ingredients:", cycle, len(out), "days", [max(map(sum, o["r"].values())) for o in out], flush=True)
    return {"days": out}
