"""Surface pressure centres (L and H) for the satellite layer of the model page.

Fahad 3 Dec 2026: «الفائدة الحقيقية تكون مع توضيح أماكن الضغط المنخفض او العالي المؤثره بالامطار مثل منخفضات البحر
الأحمر السطحية بإظهارها في خريطة القمر الصناعي وكتابة فقط L او H».

Every hour of the last 50 h (and the next 3 h) gets the mean sea level pressure of GFS 0.25° from the newest cycle that
has that hour with the shortest lead (the analysis or the first hours of a cycle; the newest hours from the newest
cycle's forecast), read straight from the NOAA files on AWS (one byte range per hour). The centres are found on the
area that steers the Kingdom's rain: the eastern Mediterranean, the Red Sea and Sudan, the Arabian Sea, the Gulf, Iraq
and Iran. A low counts when it is the lowest point within about 3°, at least 1.2 hPa under the ring 3° around it (the
shallow Red Sea lows pass this) and not above 1016 hPa; a high when it is the highest point within about 8°, at least
1.5 hPa over the ring 8° around it and not under 1018 hPa. Points over ground higher than 1000 m are skipped (the sea level pressure there is a reduction, not air).
usage: pressure_centres.py <data folder>   (reads and rewrites <folder>/centres.json)
"""
import datetime as dt, json, os, sys, tempfile, urllib.request
import numpy as np
import pygrib
from scipy import ndimage

OUT = sys.argv[1]
S, N, W, E = 0.0, 48.0, 10.0, 75.0          # the area read
SHOW_BOX = (10.0, 46.0, 15.0, 66.0)        # the centres marked (the wider area gives their surroundings)
KEEP_H, AHEAD_H = 50, 3
AWS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d}/{c:02d}/atmos/gfs.t{c:02d}z.pgrb2.0p25.f{f:03d}"
UA = {"User-Agent": "Mozilla/5.0 (pressure centres for a personal weather page)"}


def get(url, rng=None, tries=4):
    h = dict(UA)
    if rng: h["Range"] = "bytes=%d-%s" % (rng[0], "" if rng[1] is None else rng[1])
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=90).read()
        except Exception as e:
            if getattr(e, "code", 0) == 404: return None
            if k == tries - 1: return None
    return None


def field(cyc, f, name):
    """one GRIB message (PRMSL or HGT:surface) of a GFS file -> (lat, lon, values) over the area, or None"""
    url = AWS.format(d=cyc.strftime("%Y%m%d"), c=cyc.hour, f=f)
    idx = get(url + ".idx")
    if not idx: return None
    lines = idx.decode().strip().split("\n")
    for i, l in enumerate(lines):
        if (":%s:" % name) in l:
            a = int(l.split(":")[1])
            b = int(lines[i + 1].split(":")[1]) - 1 if i + 1 < len(lines) else None
            break
    else:
        return None
    raw = get(url, (a, b))
    if not raw: return None
    with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as t:
        t.write(raw); path = t.name
    try:
        g = pygrib.open(path).message(1)
        v, la, lo = g.data(lat1=S, lat2=N, lon1=W, lon2=E)
    finally:
        os.unlink(path)
    o = np.argsort(la[:, 0])   # south to north
    return la[o, 0], lo[0], np.asarray(v, float)[o]


def ring(p, r):
    """the mean of p on a ring of radius r grid cells around every point"""
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    d = np.hypot(yy, xx)
    k = ((d >= r - 0.7) & (d <= r + 0.7)).astype(float)
    return ndimage.convolve(p, k / k.sum(), mode="nearest")


def centres(lat, lon, prmsl, oro):
    global SHOW
    SHOW = ((lat[:, None] >= SHOW_BOX[0]) & (lat[:, None] <= SHOW_BOX[1]) & (lon[None, :] >= SHOW_BOX[2]) & (lon[None, :] <= SHOW_BOX[3]))
    p = ndimage.gaussian_filter(prmsl / 100.0, 3)   # hPa, smoothed about 0.75°
    res = []
    for kind, win, r, need in (("L", 13, 12, 1.2), ("H", 33, 32, 1.5)):
        ext = ndimage.minimum_filter(p, win, mode="nearest") if kind == "L" else ndimage.maximum_filter(p, win, mode="nearest")
        rm = ring(p, r)
        depth = (rm - p) if kind == "L" else (p - rm)
        m = (p == ext) & (depth >= need) & (oro < 1000) & ((p <= 1016) if kind == "L" else (p >= 1018)) & SHOW
        pts = sorted(zip(*np.nonzero(m)), key=lambda ij: -depth[ij])
        kept = []
        for j, i in pts:
            la, lo = float(lat[j]), float(lon[i])
            if any(abs(la - a) < 4 and abs(lo - b) < 4 for a, b in kept): continue
            kept.append((la, lo))
            res.append([kind, round(la, 2), round(lo, 2), int(round(prmsl[j, i] / 100.0))])
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    fn = os.path.join(OUT, "centres.json")
    try: old = json.load(open(fn))
    except Exception: old = {"hours": {}}
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    # the newest cycle on AWS that has its 12th hour
    newest = None
    c = now.replace(hour=now.hour // 6 * 6)
    for k in range(6):
        cc = c - dt.timedelta(hours=6 * k)
        if get(AWS.format(d=cc.strftime("%Y%m%d"), c=cc.hour, f=12) + ".idx"):
            newest = cc; break
    if newest is None:
        print("no GFS cycle found"); return
    print("newest GFS cycle", newest)
    oro = None
    hours = {}
    for h in range(-KEEP_H, AHEAD_H + 1):
        t = now + dt.timedelta(hours=h)
        # the cycle with the shortest lead that is out: the cycle of that 6-hour slot, or the newest one
        cyc = min(t.replace(hour=t.hour // 6 * 6), newest)
        lead = int((t - cyc).total_seconds() // 3600)
        key = t.strftime("%Y%m%d%H")
        prev = old["hours"].get(key)
        if prev and prev.get("cyc") == cyc.strftime("%Y%m%d%H"):
            hours[key] = prev; continue
        if lead > 120: continue
        f = field(cyc, lead, "PRMSL:mean sea level")
        if f is None:
            if prev: hours[key] = prev
            continue
        lat, lon, p = f
        if oro is None:
            o = field(newest, 0, "HGT:surface")
            oro = o[2] if o else np.zeros_like(p)
        hours[key] = {"cyc": cyc.strftime("%Y%m%d%H"), "c": centres(lat, lon, p, oro)}
        print(key, "f%03d" % lead, " ".join("%s%.1f,%.1f(%d)" % tuple(x) for x in hours[key]["c"]))
    json.dump({"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "model": "GFS 0.25",
               "hours": dict(sorted(hours.items()))}, open(fn, "w"), separators=(",", ":"))
    print(len(hours), "hours written")


if __name__ == "__main__":
    main()
