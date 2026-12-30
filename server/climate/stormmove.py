"""The moving storms of the card «العواصف الرعدية على مسار النهر» (Fahad, 30 Dec 2026: «يهمني فيها حركة العواصف الرعدية»,
then «جميل» on the calm light map). The page draws the map itself (model/stormmove.js), so it needs numbers, not pictures:

    fig/rstm.webp    ICON (st.river.move); ecrstm.webp from ECMWF (st.river_ec.move)

One lossless WebP, an hour under an hour (the hours of storm_hrs), each hour two panels side by side on the 0.25 deg box:
  left   red = chance of a severe storm (%) x 2.5, green = river transport / 4 (kg/m/s)
  right  red, green = how the storms move to the next hour, east and south, in grid steps x 20 + 128
The block in mjo.json: {"f", "nx", "ny", "lat0", "lon0", "t": Makkah hours, "c": per hour the main storm's centre
[lon, lat, highest chance, its lon, its lat, spell] or null}. The path on the page joins the centres of one spell.

The movement between two model hours is an estimate (optical flow of the chance itself); the page rests only on model hours.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, label, map_coordinates

BOX = (15.9, 28.9, 34.1, 47.2)        # south, north, west, east of the page's map, with a margin
CORE = (16.2, 28.6, 34.4, 43.5)       # the main storm is followed here: the Red Sea, its coast and the west
KX = 0.9245                           # cos of the map's middle latitude
SEEN = 17.0                           # %: a smoothed chance below this is no storm to follow
REACH = 2.6                           # degrees the centre may move between two frames and still be the same storm


def flow(a, b, levels=(6, 3, 1.5), it=6):
    """(east, south) grid steps that carry a onto b: Lucas-Kanade in wide Gaussian windows, coarse to fine"""
    u, v = np.zeros_like(a), np.zeros_like(a)
    J, I = np.meshgrid(np.arange(a.shape[0]), np.arange(a.shape[1]), indexing="ij")
    for s in levels:
        A, B = gaussian_filter(a, s / 2), gaussian_filter(b, s / 2)
        for _ in range(it):
            wa = map_coordinates(A, [J - v / 2, I - u / 2], order=1, mode="nearest")   # both met half way
            wb = map_coordinates(B, [J + v / 2, I + u / 2], order=1, mode="nearest")
            gy, gx = np.gradient((wa + wb) / 2)
            d = wb - wa
            w = lambda q: gaussian_filter(q, s + 1.5)  # noqa: E731
            xx, yy, xy, xt, yt = w(gx * gx) + .6, w(gy * gy) + .6, w(gx * gy), w(gx * d), w(gy * d)
            det = xx * yy - xy * xy
            u += np.clip(-(yy * xt - xy * yt) / det, -1, 1)
            v += np.clip(-(xx * yt - xy * xt) / det, -1, 1)
        u, v = np.clip(gaussian_filter(u, 1.5), -6, 6), np.clip(gaussian_filter(v, 1.5), -6, 6)
    return u, v


def centres(P, lat, lon):
    """the centre of the main storm in every frame: the body at half its peak or more, followed frame by frame from its
    strongest hour both ways; what is left is another spell"""
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    s_, n_, w_, e_ = CORE
    inb = (LA >= s_) & (LA <= n_) & (LO >= w_) & (LO <= e_)
    sm = [np.where(inb, gaussian_filter(p, .9), 0) for p in P]
    out, free = [None] * len(P), [float(q.max()) >= SEEN for q in sm]

    def body(i, prev):
        q = sm[i] if prev is None else sm[i] * (np.hypot(LA - prev[1], (LO - prev[0]) * KX) < REACH)
        if q.max() < SEEN:
            return None
        lb, _ = label(sm[i] >= .5 * q.max())
        m = lb == lb[np.unravel_index(q.argmax(), q.shape)]
        wt, a = np.where(m, sm[i], 0) ** 2, np.where(m, P[i], 0)
        j = np.unravel_index(a.argmax(), a.shape)
        return [float((wt * LO).sum() / wt.sum()), float((wt * LA).sum() / wt.sum()), float(a.max()), float(lon[j[1]]), float(lat[j[0]])]
    n = 0
    while any(free):
        i0 = max((i for i in range(len(P)) if free[i]), key=lambda i: sm[i].max())
        out[i0], free[i0] = body(i0, None) + [n], False
        for d in (1, -1):
            i = i0 + d
            while 0 <= i < len(P) and free[i]:
                c = body(i, out[i - d])
                if c is None:
                    break
                out[i], free[i] = c + [n], False
                i += d
        n += 1
    for _ in range(2):          # a small back-and-forth of the centre is noise, not movement
        old = [c and list(c) for c in out]
        for i in range(1, len(out) - 1):
            a, b, c = old[i - 1:i + 2]
            if a and b and c and a[5] == b[5] == c[5]:
                out[i][0], out[i][1] = [(a[k] + 2 * b[k] + c[k]) / 4 for k in (0, 1)]
    return out


def save(path, times, P, lat, lon, river):
    """times: Makkah hours; P: chance (%) on lat (north to south) x lon; river: [(Makkah hour, transport, lat, lon)]"""
    from PIL import Image
    s, n, w, e = BOX
    j, i = np.where((lat >= s) & (lat <= n))[0], np.where((lon >= w) & (lon <= e))[0]
    la, lo = lat[j], lon[i]
    P = [np.nan_to_num(np.asarray(p, np.float32))[np.ix_(j, i)] for p in P]
    rt = [r[0] for r in river]
    R = []
    for _t, m, rla, rlo in river:
        y, x = np.meshgrid((la - rla[0]) / (rla[1] - rla[0]), (lo - rlo[0]) / (rlo[1] - rlo[0]), indexing="ij")
        R.append(map_coordinates(np.nan_to_num(m), [y, x], order=1, mode="nearest"))

    def river_at(t):
        if not R:
            return np.zeros_like(P[0])
        k = max(0, min(len(R) - 2, sum(q <= t for q in rt) - 1))
        if len(R) == 1:
            return R[0]
        f = min(1, max(0, (t - rt[k]).total_seconds() / (rt[k + 1] - rt[k]).total_seconds()))
        return R[k] * (1 - f) + R[k + 1] * f
    b = lambda a: np.clip(np.rint(a), 0, 255).astype(np.uint8)  # noqa: E731
    z, rows = np.zeros(P[0].shape, np.uint8), []
    for k, p in enumerate(P):
        u, v = flow(p, P[k + 1]) if k + 1 < len(P) else (np.zeros_like(p), np.zeros_like(p))
        rows.append(np.hstack([np.dstack([b(p * 2.5), b(river_at(times[k]) / 4), z]), np.dstack([b(u * 20 + 128), b(v * 20 + 128), z])]))
    Image.fromarray(np.concatenate(rows)).save(path, "WEBP", lossless=True, method=6)
    C = [c and [round(c[0], 2), round(c[1], 2), round(c[2]), c[3], c[4], c[5]] for c in centres(P, la, lo)]
    return {"f": path.replace("\\", "/").rsplit("/", 1)[-1], "nx": len(lo), "ny": len(la), "lat0": float(la[0]), "lon0": float(lo[0]),
            "t": [t.strftime("%Y-%m-%dT%H") for t in times], "c": C}
