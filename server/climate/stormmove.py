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
from scipy.ndimage import distance_transform_edt, gaussian_filter, label, map_coordinates, maximum_filter

BOX = (9.5, 36.5, 27.5, 60.5)         # south, north, west, east of the page's map, with a margin: the frame of the inland
                                      # energy map, redsea.IN_EXTENT (Fahad, 1 Jan 2027: «حدودها جميلة», «وسعهما»)
NEAR = 1.8                            # the main storm is followed over the Kingdom and this many degrees around it (its seas)
WIDE = 2.6                            # degrees around the strongest place that make the storm's body: a band is not one storm
KX = 0.9205                           # cos of the map's middle latitude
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


def followed(lat, lon):
    """where the main storm is looked for: the Kingdom, NEAR degrees around it, and the whole Red Sea; and how far its
    centre may go before it is left"""
    import sa_geo
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    k = (sa_geo.region_of_points(sa_geo.regions(), LA.ravel(), LO.ravel()) >= 0).reshape(LA.shape)
    if not 120 < k.sum() * abs((lat[1] - lat[0]) * (lon[1] - lon[0])) < 220:      # the Kingdom is about 170 square degrees
        raise RuntimeError("the Kingdom's outline was not read")
    d = distance_transform_edt(~k, sampling=(abs(lat[1] - lat[0]), abs(lon[1] - lon[0]) * KX))
    sea = (LA >= 15.8) & (LA <= 28.6) & (LO <= 43.2) & (LO >= 34.2 + (28 - LA) * .36)
    return (d <= NEAR) | sea, (d <= NEAR + 1.4) | sea


def centres(P, lat, lon):
    """the centre of the main storm in every frame: the body at half its peak or more, followed frame by frame from its
    strongest hour both ways; what is left is another spell"""
    LA, LO = np.meshgrid(lat, lon, indexing="ij")
    inb, reach = followed(lat, lon)
    full = [gaussian_filter(p, .9) for p in P]       # the body is read whole, also where it crosses the edge of the area
    sm = [np.where(inb, q, 0) for q in full]
    out, free = [None] * len(P), [float(q.max()) >= SEEN for q in sm]

    def body(i, prev):
        q = sm[i] if prev is None else sm[i] * (np.hypot(LA - prev[1], (LO - prev[0]) * KX) < REACH)
        while q.max() >= SEEN:
            jj, ii = np.unravel_index(q.argmax(), q.shape)
            lb, _ = label((full[i] >= .5 * q.max()) & (np.hypot(LA - lat[jj], (LO - lon[ii]) * KX) < WIDE))
            m = lb == lb[jj, ii]
            wt, a = np.where(m, full[i], 0) ** 2, np.where(m, P[i], 0)
            c = float((wt * LO).sum() / wt.sum()), float((wt * LA).sum() / wt.sum())
            if reach[np.abs(lat - c[1]).argmin(), np.abs(lon - c[0]).argmin()]:
                j = np.unravel_index(a.argmax(), a.shape)
                return [*c, float(a.max()), float(lon[j[1]]), float(lat[j[0]])]
            q = np.where(m, 0, q)                    # a neighbour's storm that only touches the area: the next one
        return None
    n = 0
    while any(free):
        i0 = max((i for i in range(len(P)) if free[i]), key=lambda i: sm[i].max())
        c = body(i0, None)
        out[i0], free[i0] = c and c + [n], False
        if c is None:
            continue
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
        if k + 1 < len(P):                # no storm within reach: no movement to send (a third of the file)
            near = maximum_filter(np.maximum(p, P[k + 1]), 15) >= 4
            u, v = u * near, v * near
        rows.append(np.hstack([np.dstack([b(p * 2.5), b(np.maximum(river_at(times[k]), 180) / 4), z]), np.dstack([b(u * 20 + 128), b(v * 20 + 128), z])]))
    Image.fromarray(np.concatenate(rows)).save(path, "WEBP", lossless=True, method=6)
    C = [c and [round(c[0], 2), round(c[1], 2), round(c[2]), c[3], c[4], c[5]] for c in centres(P, la, lo)]
    return {"f": path.replace("\\", "/").rsplit("/", 1)[-1], "nx": len(lo), "ny": len(la), "lat0": float(la[0]), "lon0": float(lo[0]),
            "t": [t.strftime("%Y-%m-%dT%H") for t in times], "c": C}
