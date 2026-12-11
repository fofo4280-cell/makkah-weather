"""«النوافذ الأسبوعية» (Fahad, 9 Dec 2026: tested first, then «انشرها بالتصميم المقترح»).

Weeks 2, 3 and 4 after the newest complete GEFS 00Z 35-day run (31 members): days 10-16, 17-23 and 24-30 of the run.
Per week: share of members whose 7-day Kingdom-mean rain, and mean precipitable water, sit in the upper third of the
GEFSv12 reforecast climate (weekly_clim.json, 2001-2019 Nov-Apr, init date +-30 d), and the MJO class of the same
week from the season.py projection (JMA RMM carried 8 deg/day). The chance of a wetter-than-usual week (top third of
its month over the Kingdom, usual 33 %) comes from the backtest table of GEFS class x MJO class (490 reforecast inits
vs CHIRPS), small cells shrunk toward the GEFS class rate. Backtest: GEFS >=60 % wet members -> 48/45/37 % wet weeks,
<=20 % -> 23/28/28; both agreeing supportive 51/61/45 % vs both suppressive 10/20/15 %. Week 4 is always marked weak.
The trough-member share and CFSv2 were dropped (no skill / untested). A log keeps the last runs for the same week.
"""
import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import numpy as np

AWS = "https://noaa-gefs-pds.s3.amazonaws.com"
HERE = os.path.dirname(os.path.abspath(__file__))
MEM = ["gec00"] + ["gep%02d" % i for i in range(1, 31)]
LA0, LA1, LO0, LO1 = 100, 171, 50, 131          # 40N..5N, 25E..65E on the 0.5 deg global grid
POLY = [(36.5, 29.4), (34.6, 28.1), (35.2, 27.0), (36.6, 25.2), (38.5, 23.0), (39.2, 21.4), (40.8, 19.0), (42.0, 17.0),
        (43.0, 16.4), (44.0, 17.4), (46.4, 17.2), (47.5, 17.0), (49.1, 18.6), (52.0, 19.0), (55.6, 22.0), (55.1, 22.7),
        (52.6, 22.9), (51.6, 24.2), (50.8, 24.8), (50.1, 26.0), (49.6, 27.0), (48.4, 28.5), (46.6, 29.1), (44.7, 29.2),
        (42.1, 31.1), (40.0, 31.9), (39.2, 32.2), (37.0, 31.5), (38.0, 30.5), (37.5, 30.0)]
SHRINK = 40      # pseudo-weeks pulling a small GEFS x MJO cell toward its GEFS class rate


def _mask():
    lat = np.arange(40, 4.99, -.5)
    lon = np.arange(25, 65.01, .5)
    x, y = np.meshgrid(lon, lat)
    c = np.zeros(x.shape, bool)
    n = len(POLY)
    for i in range(n):
        x1, y1 = POLY[i]
        x2, y2 = POLY[(i + 1) % n]
        c ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1)
    return c


def _get(url, rng=None, tries=4):
    import urllib.request
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Range": "bytes=%d-%d" % rng} if rng else {})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            pass
    return None


def _ready(d):
    t = _get(f"{AWS}/gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/gep30.t00z.pgrb2a.0p50.f744.idx", tries=2)
    return bool(t)


def _fetch(d, log):
    """bytes of every needed message: rain 6 h sums f246..f744, PW at 12 UTC of days 10..30"""
    def job(a):
        m, h = a
        u = f"{AWS}/gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/{m}.t00z.pgrb2a.0p50.f{h:03d}"
        t = _get(u + ".idx")
        if not t:
            return m, h, {}
        L = t.decode().strip().split("\n")
        out = {}
        for i, l in enumerate(L):
            p = l.split(":")
            if i + 1 >= len(L):
                continue
            s, e = int(p[1]), int(L[i + 1].split(":")[1]) - 1
            if p[3] == "APCP" and p[5].startswith(f"{h - 6}-{h} hour"):
                out["rain"] = _get(u, (s, e))
            elif h % 24 == 12 and p[3] == "PWAT":
                out["pw"] = _get(u, (s, e))
        return m, h, out
    jobs = [(m, h) for m in MEM for h in range(246, 745, 6)]
    with ThreadPoolExecutor(16) as ex:
        res = list(ex.map(job, jobs))
    log("weekly: fetched", sum(len(o) for _, _, o in res), "messages")
    return res


def _decode(blob):
    import pygrib
    m = pygrib.fromstring(blob)
    v = np.ma.filled(np.ma.asarray(m.values, dtype=np.float32), np.nan).reshape(361, 720)
    return v[LA0:LA1, LO0:LO1]


def _members(res):
    """per member: daily Kingdom-mean rain (days 10..30) and PW (days 10..30), NaN where missing"""
    K = _mask()
    rain = {m: np.zeros(21) for m in MEM}
    cnt = {m: np.zeros(21) for m in MEM}
    pw = {m: np.full(21, np.nan) for m in MEM}
    for m, h, o in res:       # pygrib is not thread-safe: decode here, on one thread
        if o.get("rain"):
            k = (h - 1) // 24 - 10
            if 0 <= k < 21:
                rain[m][k] += float(np.nanmean(_decode(o["rain"])[K]))
                cnt[m][k] += 1
        if o.get("pw"):
            k = h // 24 - 10
            if 0 <= k < 21:
                pw[m][k] = float(np.nanmean(_decode(o["pw"])[K]))
    for m in MEM:
        rain[m][cnt[m] < 4] = np.nan
    return rain, pw


def _thr(C, d, w):
    off = lambda x: (x - date(x.year if x.month >= 7 else x.year - 1, 10, 15)).days
    best = min(C["thr"], key=lambda k: abs(off(date(2000 if int(k[:2]) >= 7 else 2001, int(k[:2]), int(k[3:]))) - off(d)))
    return C["thr"][best][str(w)]


_WHL = [None]   # the night's wheel, set by run()


def _mjo_cls(obs, a, wh=None):
    """the week's MJO class. With the doctor's wheel (wh): its GFS forecast day by day while in range, then its last
    forecast day carried east at the usual speed, the same path as the report's 40-day track (report8.mjo_track), so
    the page and the report never disagree"""
    if not obs:
        return "m0", None
    import season
    if wh and wh.get("fc"):
        import wheel as WH
        last = wh["fc"][-1]
        ph, amps = [], []
        for i in range(7):
            day = a + timedelta(days=i)
            r = WH.day_row(wh, day)
            ph.append(r["phase"] if r else season._proj(last, day))
            amps.append((r or last)["amp"])
        if sum(amps) / len(amps) < 1:
            return "m0", "weak"
    else:
        ph = [season._proj(obs, a + timedelta(days=i)) for i in range(7)]
        if obs.get("amp", 0) < 1:
            return "m0", "weak"
    if sum(p in season.SUPP for p in ph) >= 4:
        return "m+", "sup"
    if sum(p in season.SUPR for p in ph) >= 4:
        return "m-", "supr"
    return "m0", "mid"


def _chance(C, w, g, m):
    cell = C["agree"][str(w)].get(g + m)
    gk = {"g+": "high", "g-": "low", "g0": "mid"}[g]
    base = C["gefs"][str(w)][gk][0]
    if not cell:
        return base
    return round((cell[0] * cell[1] + base * SHRINK) / (cell[1] + SHRINK))


def _word(p, w):
    if p >= 45:
        s, c = "أكثر مطرًا من المعتاد", "wet"
    elif p <= 25:
        s, c = "أقل من المعتاد", "dry"
    else:
        s, c = "قريب من المعتاد", "mid"
    return s, c


def _weeks(C, d, obs, log):
    rain, pw = _members(_fetch(d, log))
    weeks = []
    for w in (2, 3, 4):
        a = d + timedelta(days=10 + 7 * (w - 2))
        ks = list(range(7 * (w - 2), 7 * (w - 2) + 7))
        tr, tp = _thr(C, d, w)
        r_ = [np.nansum(rain[m][ks]) for m in MEM if not np.isnan(rain[m][ks]).any()]
        p_ = [np.nanmean(pw[m][ks]) for m in MEM if not np.isnan(pw[m][ks]).all()]
        if len(r_) < 15:
            continue
        fr = float(np.mean(np.array(r_) > tr))
        fp = float(np.mean(np.array(p_) > tp)) if p_ else None
        g = "g+" if fr >= 0.6 else "g-" if fr <= 0.2 else "g0"
        m, mc = _mjo_cls(obs, a, _WHL[0])
        p = _chance(C, w, g, m)
        word, cls = _word(p, w)
        weeks.append({"w": w, "a": a.isoformat(), "b": (a + timedelta(days=6)).isoformat(), "n": len(r_),
                      "rain": round(100 * fr), "pw": None if fp is None else round(100 * fp), "g": g, "mjo": mc,
                      "p": p, "word": word, "cls": cls, "weak": w == 4})
    return weeks


def run(st, prev, today, log=print):
    C = json.load(open(os.path.join(HERE, "weekly_clim.json")))
    d = None
    for k in range(0, 3):
        t = today - timedelta(days=k)
        if _ready(t):
            d = t
            break
    if d is None:
        log("weekly: no complete GEFS 35-day run")
        return prev
    old = prev or {}
    if old.get("run") == d.isoformat():
        log("weekly: run", d, "already read")
        return old
    # our own index (tropverdict.py, 9 Dec 2026) when it ran: it tracks BoM RMM (r 0.91/0.92), the index the chances
    # were tested with, and does not wait for JMA
    # the doctor's wheel (wheel.py; Fahad 11 Dec 2026: one reading for the whole site), projected the same way. Tested
    # ERA5 2001-2022 with the chances' own classes: weeks 2/3/4 sup 45/44/43 % vs supr 27/25/28 (BoM RMM 43/41/44 vs
    # 22/25/25), so the chances calibrated on the RMM classes carry over
    import wheel as WH
    _WHL[0] = WH.of(st)
    who = ((_WHL[0] or {}).get("obs") or [None])[-1]
    tvo = None if who else ((st.get("tv") or {}).get("obs") or [None])[-1]
    obs = who or tvo or (st.get("rmm_jma") or st.get("rmm_obs") or [None])[-1]
    weeks = _weeks(C, d, obs, log)
    if not weeks:
        return prev
    hist = [{"run": d.isoformat(), "weeks": [{"a": x["a"], "rain": x["rain"], "p": x["p"]} for x in weeks]}]
    older = [h for h in (old.get("hist") or []) if h.get("run") != d.isoformat()]
    if not older:     # first night: read the two runs before too, so the log starts full
        for k in (1, 2):
            try:
                wk_ = _weeks(C, d - timedelta(days=k), obs, log)
                older.append({"run": (d - timedelta(days=k)).isoformat(),
                              "weeks": [{"a": x["a"], "rain": x["rain"], "p": x["p"]} for x in wk_]})
            except Exception as e:  # noqa: BLE001
                log("weekly: older run failed", repr(e))
    hist += older[:5]
    for x in weeks:
        a = date.fromisoformat(x["a"])
        lg = []
        for h in hist[1:4]:
            best = None
            for y in h["weeks"]:
                ov = 7 - abs((date.fromisoformat(y["a"]) - a).days)
                if ov >= 4 and (best is None or ov > best[0]):
                    best = (ov, y)
            if best:
                lg.append({"run": h["run"], "rain": best[1]["rain"], "p": best[1]["p"]})
        x["log"] = lg[::-1]
        if lg:
            ch = [v["p"] for v in x["log"]] + [x["p"]]
            x["steady"] = max(ch) - min(ch) <= 10
    out = {"run": d.isoformat(), "weeks": weeks, "hist": hist, "mjo_src": "wheel" if who else "ours" if tvo else "jma" if st.get("rmm_jma") else "bom",
           "mjo_amp": obs.get("amp") if obs else None}
    log("weekly:", json.dumps([(x["w"], x["rain"], x["pw"], x["mjo"], x["p"]) for x in weeks]))
    return out
