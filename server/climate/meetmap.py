"""«لقاء الأخدود بالرطوبة» (Fahad, 2 Jan 2027, on the map of his four-day video: «هذه الخريطة جميلة لماذا ليس لدينا مثلها في
الموقع», «ارسمها لاكبر قدر ممكن من الأيام يغطيه الاوروبي», «اختبرها اولا ثم ابنيها»): the trough at 500 hPa moving in from
the west, the moisture of the air column and the wind at 850 hPa that carries it, from ECMWF alone to the end of its run
(15 days: every 3 hours to 144 h, every 6 hours after). The page draws it (model/meetmap.js), so it needs numbers:

    fig/ecmeet.webp  lossless, 0.5 deg box, two panels per time, one under the other:
                     panel 1 red = water of the column (mm) x 3, green, blue = wind east and north (m/s) x 4 + 128
                     panel 2 red, green = (height at 500 hPa - 4800 m) x 20 as high and low byte
    fig/ecmeetc.webp  lossless, one panel per time, for the button «التقارب والتشتت» (Fahad, 2 Jan 2027): red, green = the
                     gathering wind east and north (m/s) x 20 + 128, blue = gathering (1e-5/s) x 40 + 128
The block `meet_ec` in mjo.json: {"f", "nx", "ny", "lat0", "lon0", "t": Makkah hours, "ax": per time [[id, x at 31 N, slope,
south, north, depth]], "sh": per time the share of the Kingdom (%) where trough and moisture meet, "rg": its regions,
"c": {"f", "sh", "rg"} the same for the places where the air gathers over moisture (left out when it could not be made)}.

Axis: at each latitude 25-37 N the place where the height stands lowest under the mean of its two sides (9 deg west and
east); the places of 5 latitudes or more that follow each other (<= 2.5 deg apart) make a line. A trough is a line that can be
followed for 24 hours and is clear (7 latitudes, mean >= 30 m) at three times or more: clear when it comes in, it is still
followed while it weakens over the Kingdom. Meeting: 0-16 deg east of an axis, water >= 20 mm, southerly wind >= 3 m/s.
Gathering: half of (divergence at 300 - divergence at 850), positive where the air gathers below and spreads above; the daily
cycle of the run and what is wider than a trough (12 deg) are taken out; counted from 0.5e-5/s on. The arrows are its wind.
Tests (213 days of analyses, 212 forecasts per lead, satellite rain of 151 days): docs/PROJECT.md on main.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import numpy as np
from scipy.ndimage import gaussian_filter as smooth

import airmove as A

NEED = [("gh", "500"), ("tcwv", ""), ("u", "850"), ("v", "850"), ("d", "850"), ("d", "300")]
STEPS = list(range(0, 145, 3)) + list(range(150, 361, 6))
BOX = (10.0, 41.0, 22.0, 62.0)                # south, north, west, east, a margin round the page's map
ROWS = np.arange(25., 37.1, 1.)
SEEN = (16., 64.)
LOW, SPAN0, MEAN0 = 10., 5, 15.               # a line that only carries on a trough
MIN, MEAN, SPAN, KEEP = 20., 30., 7, 24       # a clear one
WET, SOUTH, AHEAD, GATHER = 20., 3., 16., .5


def depth(z, la, lo):
    z = smooth(z, (1.5 / abs(la[1] - la[0]), 1.5 / abs(lo[1] - lo[0])))
    k, d = int(round(9 / (lo[1] - lo[0]))), np.full_like(z, np.nan)
    d[:, k:-k] = (z[:, :-2 * k] + z[:, 2 * k:]) / 2 - z[:, k:-k]
    return d


def axes(z, la, lo):
    """the trough axes of one time: [{x (longitude at 31 N), s (degrees east per degree north), y0, y1, m (metres)}]"""
    d, rows = depth(z, la, lo), []
    for y in ROWS:
        r = d[np.argmin(abs(la - y))]
        rows.append([(lo[i], r[i]) for i in range(1, len(lo) - 1)
                     if SEEN[0] <= lo[i] <= SEEN[1] and r[i] >= LOW and r[i] >= r[i - 1] and r[i] > r[i + 1]])
    lines = []
    for n, row in enumerate(rows):
        free = list(row)
        for c in sorted(lines, key=lambda c: -c[-1][2]):
            if c[-1][0] != n - 1 or not free:
                continue
            b = min(free, key=lambda p: abs(p[0] - c[-1][1]))
            if abs(b[0] - c[-1][1]) <= 2.5:
                c.append((n, *b))
                free.remove(b)
        lines += [[(n, *p)] for p in free]
    out = []
    for c in lines:
        m = np.array([p[2] for p in c])
        if len(c) < SPAN0 or m.mean() < MEAN0:
            continue
        y = ROWS[[p[0] for p in c]]
        s, b = np.polyfit(y, [p[1] for p in c], 1, w=m)
        out.append({"x": float(s * 31 + b), "s": float(np.clip(s, -1.2, 1.2)), "y0": float(y[0]), "y1": float(y[-1]), "m": float(m.mean()),
                    "ok": len(c) >= SPAN and m.min() >= MIN and m.mean() >= MEAN})
    return out


def follow(L, H, need=3):
    """the axes of the times H (hours) linked into troughs that move on, each at least KEEP hours long: [[(hour, axis)]]"""
    T = []
    for row, h in zip(L, H):
        free = sorted(row, key=lambda a: -a["m"])
        for t in sorted(T, key=lambda t: -t[-1][1]["m"]):
            p, q = t[-1]
            if not 0 < h - p <= 12 or not free:
                continue
            v = (q["x"] - t[-2][1]["x"]) / (p - t[-2][0]) if len(t) > 1 else .35
            c = min(free, key=lambda a: abs(a["x"] - q["x"] - np.clip(v, -.2, 1.) * (h - p)))
            if -2 - .15 * (h - p) <= c["x"] - q["x"] <= 2.5 + h - p:
                t.append((h, c))
                free.remove(c)
        T += [[(h, a)] for a in free]
    return [t for t in T if t[-1][0] - t[0][0] >= KEEP and sum(a["ok"] for _, a in t) >= need]


def smoothed(t, H):
    """one trough at every time between its first and last, its line eased over neighbours: {hour: [x, s, y0, y1, m]}"""
    h = [p for p, _ in t]
    V = np.array([[a[k] for k in ("x", "s", "y0", "y1", "m")] for _, a in t])
    g = [x for x in H if h[0] <= x <= h[-1]]
    V = np.array([np.interp(g, h, V[:, k]) for k in range(5)]).T
    W = V.copy()
    for n in range(len(g)):
        w = np.exp(-((np.array(g) - g[n]) / 5.) ** 2)
        W[n] = (w[:, None] * V).sum(0) / w.sum()
    return dict(zip(g, W))


def ahead(ax, LA, LO):
    o = np.zeros(LA.shape, bool)
    for _, x, s, y0, y1, _ in ax:
        e = LO - (x + s * (np.clip(LA, y0, y1) - 31))
        o |= (e >= 0) & (e <= AHEAD) & (LA <= y1 + 2)
    return o


def gathering(lo8, up3, steps):
    """1e-5/s at every time, 0.25 deg: where the air gathers at 850 hPa and spreads at 300 hPa, from their divergences"""
    h, W = np.array(steps) % 24, []
    for D in (lo8, up3):
        D = np.array(D, "f4")
        mean = D.mean(0)
        for q in np.unique(h):
            k = h == q
            if k.sum() > 4:
                D[k] -= .9 * (D[k].mean(0) - mean)
        W.append(D)
    W = (W[1] - W[0]) / 2
    W = np.array([smooth(w - smooth(w, 48), 3) for w in W])
    W[1:-1] = (W[:-2] + 2 * W[1:-1] + W[2:]) / 4
    return W * 1e5


def run(cycle, fig):
    t0 = datetime.strptime(cycle, "%Y%m%d%H")
    la, lo = A.LAT[::2], A.LON[::2]
    F, DV = {}, {}

    def one(s):
        try:
            return A._raw(cycle, s, NEED)
        except Exception as e:  # noqa: BLE001
            print("meet: not read", s, repr(e)[:120], flush=True)
            return None
    with ThreadPoolExecutor(8) as ex:
        for k in range(0, len(STEPS), 24):           # decoding stays in this thread
            part = STEPS[k:k + 24]
            for s, raw in zip(part, ex.map(one, part)):
                if raw:
                    v = [A._decode(b) for b in raw]
                    F[s] = [q[::2, ::2] for q in v[:4]]
                    DV[s] = [smooth(q, 5) for q in v[4:]]
    H = [s for s in STEPS if s in F]
    if len(H) < len(STEPS) - 3 or H[0] != 0 or H[-1] < 348 or max(np.diff(H)) > 12:
        raise RuntimeError(f"meet: {len(H)} of {len(STEPS)} steps")
    D = [smoothed(t, H) for t in follow([axes(F[s][0], la, lo) for s in H], H)]
    AX = [[[n] + [float(q) for q in d[s]] for n, d in enumerate(D) if s in d] for s in H]
    import sa_geo
    S = sa_geo.regions()
    j, i = (la >= 15) & (la <= 33.5), (lo >= 34) & (lo <= 56)
    LA, LO = np.meshgrid(la[j], lo[i], indexing="ij")
    reg, cs = sa_geo.region_of_points(S, LA.ravel(), LO.ravel()).reshape(LA.shape), np.cos(LA * A.RAD)
    K = (reg >= 0) & (reg < len(S))

    def places(M):           # per time the share of the Kingdom (%) and the regions it covers by 40 % or more, widest first
        sh, rg = [], []
        for m in M:
            sh.append(int(round(100 * float((m * cs)[K].sum() / cs[K].sum()))))
            p = sorted(((float(m[reg == n].mean()), q["name"]) for n, q in enumerate(S) if (reg == n).any()), reverse=True)
            rg.append([n for v, n in p if v >= .4])
        return sh, rg
    wet = [F[s][1][np.ix_(j, i)] >= WET for s in H]
    sh, rg = places([ahead(ax, LA, LO) & w & (F[s][3][np.ix_(j, i)] >= SOUTH) for s, ax, w in zip(H, AX, wet)])
    b = save(os.path.join(fig, "ecmeet.webp"), [F[s] for s in H], la, lo)
    b.update(t=[(t0 + timedelta(hours=s + 3)).strftime("%Y-%m-%dT%H") for s in H], sh=sh, rg=rg,
             ax=[[[a[0]] + [round(q, 2) for q in a[1:5]] + [round(a[5])] for a in ax] for ax in AX])
    try:
        W = gathering([DV[s][0] for s in H], [DV[s][1] for s in H], H)
        U, V = A.spreading([w * 36 * .3 for w in W])              # hPa/h of a 300 hPa layer, as airmove.spreading reads it
        g = np.ix_(*(np.where(q)[0][::o] for q, o in (((la >= BOX[0]) & (la <= BOX[1]), -1), ((lo >= BOX[2]) & (lo <= BOX[3]), 1))))
        byte = lambda a: np.clip(np.rint(a + 128), 0, 255).astype(np.uint8)  # noqa: E731
        from PIL import Image
        Image.fromarray(np.concatenate([np.dstack([byte(u[g] * 20), byte(v[g] * 20), byte(w[::2, ::2][g] * 40)]) for u, v, w in zip(U, V, W)])
                        ).save(os.path.join(fig, "ecmeetc.webp"), "WEBP", lossless=True, method=6)
        c = places([(w[::2, ::2][np.ix_(j, i)] >= GATHER) & q for w, q in zip(W, wet)])
        b["c"] = {"f": "ecmeetc.webp", "sh": c[0], "rg": c[1]}
    except Exception as e:  # noqa: BLE001
        print("meet: gathering not drawn", repr(e)[:200], flush=True)
    print("meet:", cycle, len(H), "times,", len(D), "troughs,", os.path.getsize(os.path.join(fig, "ecmeet.webp")) // 1024, "KB", flush=True)
    return b


def save(path, F, la, lo):
    from PIL import Image
    s, n, w, e = BOX
    j, i = np.where((la >= s) & (la <= n))[0][::-1], np.where((lo >= w) & (lo <= e))[0]
    g = np.ix_(j, i)
    b = lambda a: np.clip(np.rint(a), 0, 255).astype(np.uint8)  # noqa: E731
    rows = []
    for z, q, u, v in F:
        h = np.clip(np.rint((smooth(z, 1.2)[g] - 4800) * 20), 0, 65535).astype(int)
        rows += [np.dstack([b(q[g] * 3), b(u[g] * 4 + 128), b(v[g] * 4 + 128)]),
                 np.dstack([(h >> 8).astype(np.uint8), (h & 255).astype(np.uint8), np.zeros(h.shape, np.uint8)])]
    Image.fromarray(np.concatenate(rows)).save(path, "WEBP", lossless=True, method=6)
    return {"f": os.path.basename(path), "nx": len(i), "ny": len(j), "lat0": float(la[j[0]]), "lon0": float(lo[i[0]])}


if __name__ == "__main__":
    import sys
    json.dump(run(sys.argv[1], sys.argv[2]), open(os.path.join(sys.argv[2], "meet.json"), "w"), ensure_ascii=False)
