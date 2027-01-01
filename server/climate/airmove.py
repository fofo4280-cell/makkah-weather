"""«حركة الهواء: أين يصعد وأين يهبط» (Fahad, 1 Jan 2027, adopted «اعتمد هذا», and published alone after the satellite test):
where the air of the lowest 3 km gathers and rises and where it spreads and sinks, every 3 hours, from ECMWF alone. The
page draws the map itself (model/airmove.js), so it needs numbers, not pictures:

    fig/ecair.webp   lossless, a frame under a frame on the 0.5 deg box, one pixel per point:
                     red = rise (hPa/h) x 8 + 128, green, blue = the spreading wind east and north (m/s) x 20 + 128
The block `air_ec` in mjo.json: {"f", "nx", "ny", "lat0", "lon0", "t": Makkah hours, "days": [{"d", "up", "dn"}]}.

Method: the mass the wind brings between the ground and 700 hPa (10 m wind, 1000, 925, 850, 700; the part under the ground
left out), its convergence = the air that must rise through 700 hPa. The usual daily cycle (sea breeze, mountain wind) is
taken out: the mean of each hour over the first day of the ten runs before. The arrows are the divergent part of the wind
alone (velocity potential solved over 0-100 E, 15 S-60 N), which the eye cannot see on a wind map.

Test on satellite rain (CMORPH, 151 days of November 2025 - March 2026, region by region): docs/PROJECT.md on main.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np
from scipy.ndimage import gaussian_filter as smooth

HOURS = 144                                   # IFS steps are 3-hourly up to here; no step is made up between two
PAST = 10                                     # days of the usual daily cycle
LAT, LON = np.arange(-15, 60.01, .25), np.arange(0, 100.01, .25)
BOX = (13.5, 34.0, 34.0, 56.5)                # south, north, west, east of the page's map, with a margin
A, RAD = 6.371e6, np.pi / 180
LEV = ("1000", "925", "850", "700")
NEED = [("sp", ""), ("10u", ""), ("10v", "")] + [(c, q) for c in "uv" for q in LEV]
UP, DN = .5, .2                               # share of a region's hours and area with rise >= 1 hPa/h in a day


def _cut(a):
    """global 90..-90, 0..359.75 -> LAT x LON, south to north"""
    j, i = np.rint((90 - LAT) * 4).astype(int), np.rint(LON * 4).astype(int)
    return a[np.ix_(j, i)].astype(np.float32)


def _raw(cycle, fh, need=None):
    """the messages of one step, as bytes (run in threads: the network is the slow part)"""
    import ecmwf
    u = ecmwf._url_real(cycle, fh)
    ix = [json.loads(x) for x in ecmwf._get(u + ".index").decode().splitlines()]
    out = []
    for par, lev in need or NEED:
        it = next(x for x in ix if x["param"] == par and x.get("levelist", "") == lev)
        out.append(ecmwf._get(u + ".grib2", (it["_offset"], it["_offset"] + it["_length"] - 1)))
    return out


def _decode(b):
    import pygrib
    g = pygrib.fromstring(b)
    a = np.asarray(g.values, np.float32)
    if a.shape != (721, 1440):
        raise ValueError(f"grid {a.shape}")
    if g["latitudeOfFirstGridPointInDegrees"] < 0:
        a = a[::-1]
    return _cut(np.roll(a, 720, axis=1) if g["longitudeOfFirstGridPointInDegrees"] in (180, -180) else a)


def rise(d):
    """hPa/h through 700 hPa: minus the divergence of the mass carried between the ground and 700 hPa"""
    P, cs = [70000., 85000., 92500., 100000.], np.cos(LAT * RAD)[:, None]
    ps = d["sp"]

    def flux(c):
        V, s = [d[c + str(int(p / 100))] for p in P], d["10" + c]
        o = np.zeros_like(ps)
        for i in range(3):
            a, b = P[i], P[i + 1]
            o += np.where(ps >= b, (V[i] + V[i + 1]) / 2 * (b - a), np.where(ps > a, (V[i] + s) / 2 * (ps - a), 0))
        return o + np.where(ps > P[3], (V[3] + s) / 2 * (ps - P[3]), 0)
    div = np.gradient(flux("u"), .25 * RAD, axis=1) / (A * cs) + np.gradient(flux("v") * cs, .25 * RAD, axis=0) / (A * cs)
    return smooth(-div * 36., 2)


def frames(jobs, pool=8, keep=None):
    """[(cycle, step)] -> {job: rise}; a job that cannot be read is left out. keep: {job: None} filled with the job's fields"""
    def one(j):
        try:
            return _raw(*j)
        except Exception as e:  # noqa: BLE001
            print("air: not read", j, repr(e)[:120], flush=True)
            return None
    out = {}
    with ThreadPoolExecutor(pool) as ex:
        for k in range(0, len(jobs), 24):            # a few steps in memory at a time; decoding stays in this thread
            part = jobs[k:k + 24]
            for j, raw in zip(part, ex.map(one, part)):
                if raw:
                    d = {c + q: _decode(b) for (c, q), b in zip(NEED, raw)}
                    out[j] = rise(d)
                    if keep is not None and j in keep:
                        keep[j] = d
    return out


def spreading(Y):
    """the divergent wind (m/s) of each frame on the 0.5 deg grid: laplacian(potential) = divergence, zero at the far edge"""
    import scipy.sparse as sp
    import scipy.sparse.linalg as sl
    la, lo = LAT[::2], LON[::2]
    ny, nx, h = len(la), len(lo), .5 * RAD
    c, ch = np.cos(la * RAD), np.cos((la[:-1] + la[1:]) / 2 * RAD)
    idx = np.arange(ny * nx).reshape(ny, nx)
    j, i = [q.ravel() for q in np.meshgrid(np.arange(1, ny - 1), np.arange(1, nx - 1), indexing="ij")]
    p = idx[j, i]
    e, n, s = 1 / (A * c[j] * h) ** 2, ch[j] / (c[j] * (A * h) ** 2), ch[j - 1] / (c[j] * (A * h) ** 2)
    edge = np.setdiff1d(idx.ravel(), p)
    M = sp.csc_matrix((np.r_[-2 * e - n - s, e, e, n, s, np.ones(len(edge))],
                       (np.r_[p, p, p, p, p, edge], np.r_[p, p + 1, p - 1, p + nx, p - nx, edge])), shape=(ny * nx,) * 2)
    lu, U, V = sl.splu(M), [], []
    for y in Y:
        D = -smooth(y, 3)[::2, ::2] / 36 / 30000.    # mean divergence of a 300 hPa layer, 1/s
        D[0] = D[-1] = 0
        D[:, 0] = D[:, -1] = 0
        x = lu.solve(D.ravel().astype(float)).reshape(ny, nx)
        U.append(np.gradient(x, h, axis=1) / (A * c[:, None]))
        V.append(np.gradient(x, h, axis=0) / A)
    return np.array(U), np.array(V)


def by_region(T, Y):
    """per Makkah day: the regions where the rise covers most of the day and the area, strongest first, and those where
    it is almost absent. The measure that was tested on the satellite rain"""
    import sa_geo
    S = sa_geo.regions()
    k, q = (LAT >= 15) & (LAT <= 33.5), (LON >= 34) & (LON <= 56)
    LA, LO = np.meshgrid(LAT[k], LON[q], indexing="ij")
    w = sa_geo.region_of_points(S, LA.ravel(), LO.ravel()).reshape(LA.shape)
    nm = [s["name"] if isinstance(s, dict) else s[0] for s in S]
    out = []
    for d in sorted({t.date() for t in T}):
        f = [n for n, t in enumerate(T) if t.date() == d]
        if len(f) < 6:
            continue
        r = [(float((Y[f][:, k][:, :, q][:, w == n] > 1).mean()), nm[n]) for n in range(len(nm)) if (w == n).any()]
        out.append({"d": d.isoformat(), "up": [n for v, n in sorted(r, reverse=True) if v >= UP],
                    "dn": [n for v, n in sorted(r) if v < DN]})
    return out


def save(path, T, Y, U, V):
    from PIL import Image
    s, n, w, e = BOX
    la, lo = LAT[::2], LON[::2]
    j, i = np.where((la >= s) & (la <= n))[0][::-1], np.where((lo >= w) & (lo <= e))[0]
    b = lambda a: np.clip(np.rint(a), 0, 255).astype(np.uint8)  # noqa: E731
    rows = [np.dstack([b(y[::2, ::2][np.ix_(j, i)] * 8 + 128), b(u[np.ix_(j, i)] * 20 + 128), b(v[np.ix_(j, i)] * 20 + 128)])
            for y, u, v in zip(Y, U, V)]
    Image.fromarray(np.concatenate(rows)).save(path, "WEBP", lossless=True, method=6)
    return {"f": os.path.basename(path), "nx": len(i), "ny": len(j), "lat0": float(la[j[0]]), "lon0": float(lo[i[0]]),
            "t": [t.strftime("%Y-%m-%dT%H") for t in T]}


def run(cycle, fig, more=None):
    """the block of the page for the ECMWF run `cycle`; raises when the run or its daily cycle is not complete enough.
    more: a dict that receives the rise and the 6-hourly fields for rainmix.py"""
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    past = [(t0 - timedelta(days=k)).strftime("%Y%m%d") + "00" for k in range(1, PAST + 1)]
    now = [(cycle, s) for s in range(0, HOURS + 1, 3)]
    hold = {(cycle, s): None for s in range(0, HOURS + 1, 6)} if more is not None else None
    F = frames([(c, s) for c in past for s in range(3, 25, 3)] + now, keep=hold)
    days = [c for c in past if all((c, s) in F for s in range(3, 25, 3))]
    if len(days) < 7 or any(j not in F for j in now):
        raise RuntimeError(f"air: {len(days)} past days, {sum(j in F for j in now)} of {len(now)} steps")
    usual = {s % 24: np.mean([F[(c, s)] for c in days], 0) for s in range(3, 25, 3)}
    mean = np.mean(list(usual.values()), 0)
    X = np.array([F[j] - usual[(t0.hour + j[1]) % 24] + mean for j in now])
    Y = X.copy()
    Y[1:-1] = (X[:-2] + 2 * X[1:-1] + X[2:]) / 4
    U, V = spreading(Y)
    T = [t0 + timedelta(hours=s + 3) for _, s in now]
    Y = np.array([smooth(y, 2.2) for y in Y])
    b = save(os.path.join(fig, "ecair.webp"), T, Y, U, V)
    b["days"] = by_region(T, Y)
    if more is not None:
        more.update(T=T, Y=Y, F={s: d for (_, s), d in hold.items()})
    print("air:", cycle, len(T), "frames,", len(days), "past days,", os.path.getsize(os.path.join(fig, "ecair.webp")) // 1024, "KB", flush=True)
    return b


if __name__ == "__main__":
    import sys
    json.dump(run(sys.argv[1], sys.argv[2]), open(os.path.join(sys.argv[2], "air.json"), "w"), ensure_ascii=False)
