"""Where the anticyclone sits when a northern trough comes down, and whether it brings moisture (Fahad 12 Dec 2026:
«أضف دراسة هذه النقاط عند الإشارة الى نزول اخدود وتأثير مطره ع الجزيرة بناء على موقع المرتفع وهل يجلب رطوبة ام
لا مع مناطق التأثير»).

Built on the ERA5 study of 12 Dec 2026 (Nov-Apr 1980-2022, 7,560 days; /mnt/project-files/oman-high-study): the centre of
the high = the most prominent closed maximum of the 850 hPa (terrain over 1,000 m masked) and of the 500 hPa height
between 5-38 N and 30-75 E, classed as Oman/Arabian Sea, Iran/Gulf, inside Arabia, northern Arabia, west of the Red
Sea or none. For every day a trough axis reaches the Kingdom in the GFS run (troughs.reaches) we read the GFS 12 UTC
850/500 heights, the 850 hPa wind and the precipitable water, class the high, and give: the moisture over four regions
against the ERA5 normal, where the low-level wind comes from, and how often each region rained on trough days with the
same placing of the high in 1980-2022 (troughhigh.json).
"""
import json
import os
from datetime import date, timedelta

import numpy as np

H = json.load(open(os.path.join(os.path.dirname(__file__), "troughhigh.json")))
# confidence and spread of the trough case with the tropical phase merged in (Fahad 12 Dec 2026: «ادمجها مع موجات الخصب
# للحالة المدارية لكي نقرر كم نسبة الثقة بالحالة وانتشارها»). Fitted on the 1,219 ERA5 trough days of Nov-Apr
# 1980-2022 (z500 over 25-35N 30-42E one spread below normal): case = 1 mm or more on 10 % of the Kingdom or more
# (40 % of trough days); predictors = our tropical index class that day (tropverdict on ERA5, same EOFs), the 500 hPa
# wave ridge place, the Kingdom PW anomaly, the trough depth, spring. Leave-one-season-out: AUC 0.84, Brier skill 0.34,
# reliable (0.09->0.12, 0.30->0.27, 0.49->0.51, 0.70->0.63, 0.90->0.92); without PW AUC 0.58: the tropical phase
# acts through the moisture (case rate 51 % with phases 7/8/1 vs 28 % with 3-6), so far ahead, where the model's
# moisture is less sure, the no-moisture model weighs more.
Q = json.load(open(os.path.join(os.path.dirname(__file__), "trough_conf.json")))
TROP = {"sup": "داعم", "p2": "في طوره الثاني بلا دعم", "supr": "كابح", "weak": "ضعيف"}
FIELDS = [("z850", r":HGT:850 mb:"), ("z500", r":HGT:500 mb:"), ("u850", r":UGRD:850 mb:"),
          ("v850", r":VGRD:850 mb:"), ("pw", r":PWAT:entire atmosphere")]
LAT = np.arange(-9, 51.0)
LON = np.arange(0, 101.0)
BAD = {(round(a), round(b)) for a, b in H["bad850"]}
NAMES = {"OM": "عُمان وبحر العرب", "IG": "إيران والخليج العربي", "AR": "داخل الجزيرة العربية",
         "NA": "شمال الجزيرة العربية", "AF": "غرب البحر الأحمر", "X": None}
REG = {"N": "الشمال", "C": "الوسط", "W": "الغرب (مكة والمدينة)", "SW": "الجنوب الغربي (الباحة وعسير وجازان)"}


def cut(a):
    """GFS 1 degree (lat 90..-90, lon 0..359) -> (lon 0..100, lat -9..50) as in the study"""
    j = [int(90 - la) for la in LAT]
    return a[j][:, :101].T.astype(np.float64)


def centre(z, mask850):
    from scipy.ndimage import maximum_filter, uniform_filter
    LO, LA = np.meshgrid(LON, LAT, indexing="ij")
    ok = (LA >= 5) & (LA <= 38) & (LO >= 30) & (LO <= 75)
    if mask850:
        ok &= ~np.vectorize(lambda a, b: (a, b) in BAD)(LA, LO)
    s = uniform_filter(z, 3, mode="nearest")
    lm = (s == maximum_filter(s, 7, mode="nearest")) & ok
    off = [(i, j) for i in range(-7, 8) for j in range(-7, 8) if 5 <= np.hypot(i, j) <= 7]
    best = None
    for i, j in zip(*np.where(lm)):
        ring = [s[i + a, j + b] for a, b in off if 0 <= i + a < s.shape[0] and 0 <= j + b < s.shape[1]]
        p = s[i, j] - np.mean(ring)
        if best is None or p > best[2]:
            best = (float(LAT[j]), float(LON[i]), float(p))
    return best


def klass(c, p500=False):
    if not c:
        return "X"
    la, lo, p = c
    if p < (3 if p500 else 4):
        return "X"
    if 10 <= la < 24.5 and 54 <= lo <= 70:
        return "OM"
    if 24.5 <= la <= 34 and 47 <= lo <= 66:
        return "IG"
    if 12 <= la < 24.5 and 36 <= lo < 54:
        return "AR"
    if 24.5 <= la <= 34 and 34 <= lo < 47:
        return "NA"
    if lo < 36 and la < 24.5 and p500:
        return "AF"
    return "X"


def ridge(z500):
    """the ridge of the 500 hPa wave field (zonal wavenumbers 4-8, waves.band, the site's Rossby map): the highest
    local maximum of +20 gpm or more in 10-40 N, 30-75 E -> (lat, lon, gpm)"""
    import waves
    from scipy.ndimage import maximum_filter
    zp = waves.band(z500)                  # lat 90..-90, lon 0..359
    la = np.arange(90, -91, -1.0)
    lo = np.arange(0, 360, 1.0)
    m = (zp == maximum_filter(zp, 11, mode="nearest")) & (zp >= 20)
    m &= ((la >= 10) & (la <= 40))[:, None] & ((lo >= 30) & (lo <= 75))[None, :]
    if not m.any():
        return None
    j, i = np.unravel_index(np.argmax(np.where(m, zp, -1e9)), zp.shape)
    return (float(la[j]), float(lo[i]), float(zp[j, i]))


def wklass(c):
    """the wave ridge's place, as in the 12 Dec ERA5 study (troughhigh.json "w500")"""
    if not c:
        return "X"
    la, lo, _v = c
    if 24.5 <= la <= 40 and 45 <= lo <= 75:
        return "IGW" if lo < 65 else "IGE"
    if 10 <= la < 24.5 and 54 <= lo <= 75:
        return "OM"
    if 12 <= la < 24.5 and 36 <= lo < 54:
        return "AR"
    if 24.5 <= la <= 40 and 30 <= lo < 45:
        return "NA"
    return "AF" if lo < 36 else "X"


WNAMES = {"IGW": "غرب إيران والخليج العربي", "IGE": "شرق إيران وأفغانستان", "OM": "عُمان وبحر العرب",
          "AR": "داخل الجزيرة العربية", "NA": "شمال الجزيرة العربية", "AF": "غرب البحر الأحمر", "X": None}


def src_of(r, u, v):
    """where the 850 hPa wind over region r comes from (direction it blows from, degrees)"""
    if np.hypot(u, v) < 2:
        return None, "رياح سفلية ضعيفة"
    d = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
    if d >= 315 or d < 45:
        return False, "رياح شمالية جافة"
    if d < 135:
        if r in ("C", "N"):
            return True, "من الخليج العربي"
        return (True, "من بحر العرب وخليج عدن") if r == "SW" and d >= 90 else (False, "من داخل الجزيرة")
    if d <= 247:
        return True, {"SW": "من بحر العرب وخليج عدن" if d < 160 else "من البحر الأحمر", "W": "من البحر الأحمر",
                      "C": "من البحر الأحمر واليمن" if d >= 180 else "من الربع الخالي وبحر العرب",
                      "N": "من البحر الأحمر والحجاز"}[r]
    return {"N": (False, "من مصر وشرق المتوسط"), "W": (True, "من البحر الأحمر"), "C": (False, "من الحجاز"),
            "SW": (True, "من البحر الأحمر")}[r]


def day_key(d):
    return ((d.month - 11) % 12) * 31 + d.day


def trough_days(st, day0, n=10):
    import troughs as TRG
    out = []
    for t in st.get("troughs") or []:
        ds = sorted({x["d"] for x in t["days"] if TRG.reaches(x)
                     and 0 <= (date.fromisoformat(x["d"]) - day0).days < n})
        if ds:
            out.append(ds)
    out.sort()
    return out[:3]


def fetch(cycle, st, day0, gfs_fields):
    """one reading per trough (its first day over the Kingdom)"""
    c0 = date(int(cycle[:4]), int(cycle[4:6]), int(cycle[6:8]))
    hh = int(cycle[8:10])
    rows = []
    for ds in trough_days(st, day0):
        d = date.fromisoformat(ds[0])
        fh = (d - c0).days * 24 + 12 - hh
        if fh < 0 or fh > 384:
            continue
        f = gfs_fields(cycle, fh, fields=FIELDS)
        g = {k: cut(f[k]) for k, _ in FIELDS}
        c8 = centre(g["z850"], True)
        c5 = ridge(f["z500"])
        r = {"d": ds[0], "days": ds, "c850": c8, "c500": c5, "k850": klass(c8), "k500": wklass(c5), "reg": {}}
        for k, pts in H["boxes"].items():
            ii = [int(b) for a, b in pts]
            jj = [int(a + 9) for a, b in pts]
            pw = float(g["pw"][ii, jj].mean())
            cl = H["pw_clim"][k].get(str(day_key(d)))
            u, v = float(g["u850"][ii, jj].mean()), float(g["v850"][ii, jj].mean())
            r["reg"][k] = {"pw": round(pw, 1), "pwa": round(pw - cl, 1) if cl else None, "u": round(u, 1), "v": round(v, 1)}
        key = str(day_key(d))
        tb = [(int(b), int(a + 9)) for a, b in Q["tbox"]]
        r["tidx"] = round(float(np.mean([g["z500"][i, j] for i, j in tb])) - Q["tclim"][key], 1)
        r["pwk"] = {}
        for k, pts in Q["masks"].items():
            v_ = float(np.mean([g["pw"][int(b), int(a + 9)] for a, b in pts]))
            r["pwk"][k] = round(v_ - Q["pwclim"][k][key], 2)
        try:
            import tropverdict as TV
            # the class over three days (the day and its neighbours), so a one-day blip is not read as support
            cs = [TV.cls_of(x) for x in (TV.day_cls(st.get("tv"), d + timedelta(days=k)) for k in (-1, 0, 1)) if x]
            r["trop"] = next((c for c in ("sup", "supr", "p2") if cs.count(c) >= 2), "weak" if cs else None)
        except Exception as e:  # noqa: BLE001
            print("troughhigh: tropical class not read:", repr(e), flush=True)
            r["trop"] = None
        r["lead"] = (d - day0).days
        rows.append(r)
    return rows


def hist(k8, k5):
    j = H["joint"].get(f"{k8}|{k5}")
    if j:
        return j, "joint"
    if k8 in H["c850"] and H["c850"][k8]["n"] >= 40:
        return H["c850"][k8], "850"
    return H["all"], "all"


def _ar(x):
    return str(x).translate(str.maketrans("0123456789.-", "٠١٢٣٤٥٦٧٨٩٫−"))


def _x(r, pwa, with_pw=True):
    t = r.get("trop") or "weak"
    x = [float(t == "sup"), float(t == "p2"), float(t == "supr"), float(r["k500"] == "IGW"), float(r["k500"] == "IGE")]
    if with_pw:
        x.append(pwa)
    x += [r["tidx"] / 100.0, float(date.fromisoformat(r["d"]).month in (3, 4))]
    return np.array(x)


def conf(r):
    """-> (case chance 0-1, spread share of the Kingdom 0-1, [(region name, chance)]): the moisture model blended with
    the no-moisture model by lead (0 up to 3 days, half at 4-7, 0.8 beyond)"""
    sig = lambda z: 1 / (1 + np.exp(-z))
    lead = r.get("lead") or 0
    a = 0.0 if lead <= 3 else 0.5 if lead <= 7 else 0.8
    pk = r["pwk"]["ksa"]
    c, b = Q["case"]["pw"]; cn, bn = Q["case"]["nopw"]
    p = (1 - a) * sig(_x(r, pk) @ np.array(c) + b) + a * sig(_x(r, 0, False) @ np.array(cn) + bn)
    c, b = Q["spread"]["pw"]; cn, bn = Q["spread"]["nopw"]
    sp = (1 - a) * (_x(r, pk) @ np.array(c) + b) + a * (_x(r, 0, False) @ np.array(cn) + bn)
    reg = []
    for k, q in Q["reg"].items():
        c, b = q["coef"]
        pr = sig(_x(r, r["pwk"].get(k, 0.0)) @ np.array(c) + b)
        reg.append((q["name"], (1 - a) * pr + a * q["rate"]))
    reg.sort(key=lambda x: -x[1])
    return float(p), float(min(max(sp, 0.0), 1.0)), reg


def text(rows, ar_date):
    """one plain paragraph per trough"""
    out = []
    for r in rows[:2]:
        d = date.fromisoformat(r["d"])
        n8, n5 = NAMES.get(r["k850"]), WNAMES.get(r["k500"])
        t = f"أخدود {ar_date(d)}: "
        t += (f"يقابله مرتفع عند ٥٠٠ فوق {n5} (+{_ar(int(round(r['c500'][2])))} م)" if n5
              else "لا يقابله مرتفع واضح عند ٥٠٠")
        if n8:
            t += f"، ويدور الهواء في الطبقة السفلى حول مركز فوق {n8}"
        moist, dry = [], []
        for k in ("SW", "W", "C", "N"):
            x = r["reg"][k]
            ok, src = src_of(k, x["u"], x["v"])
            a = x["pwa"]
            if a is not None and a >= 1:
                moist.append(f"{REG[k].split(' (')[0]} (+{_ar(round(a, 1))} ملم" + (f"، والرياح السفلى {src})" if ok else ")"))
            elif a is not None and a <= -1:
                dry.append(REG[k].split(" (")[0])
        if len(moist) >= 2:
            t += "؛ ويجلب رطوبة فعلية فوق " + "، و".join(moist)
        elif moist:
            t += "؛ ويجلب رطوبة محدودة فوق " + moist[0]
        else:
            t += "؛ ولا يجلب رطوبة تُذكر، فالماء القابل للهطول قريب من معتاده أو دونه"
        if dry:
            t += "، والجو أجف من المعتاد فوق " + "، و".join(dry)
        h = H["w500"].get(r["k500"]) or H["all"]
        if h["n"] < 40:
            h = H["all"]
        A = H["all"]
        rel = sum(h[k] for k in REG) / max(sum(A[k] for k in REG), 1)
        t += (f". في {_ar(h['n'])} حالة أخدود مماثلة بين ١٩٨٠ و٢٠٢٢ أمطر "
              + "، و".join(f"{REG[k].split(' (')[0]} {_ar(round(h[k]))}٪" for k in ("SW", "W", "C", "N"))
              + " من أيامها، وهذا " + ("أعلى من متوسط الأخاديد" if rel >= 1.2 else "أقل من متوسط الأخاديد" if rel <= 0.8
                                      else "قريب من متوسط الأخاديد"))
        t += "."
        if r.get("pwk") and r.get("tidx") is not None:
            p, sp, reg = conf(r)
            tw = TROP.get(r.get("trop") or "weak")
            top = [(n, q) for n, q in reg if q >= 0.3][:4]
            t += (f" وبدمج الطور المداري ({tw} يومها) مع الرطوبة وعمق الأخدود وموقع المرتفع: الثقة بحالة مطرية تبلغ عُشر "
                  f"المملكة فأكثر {_ar(int(round(100 * p)))}٪، والانتشار المتوقع قرابة {_ar(int(round(100 * sp)))}٪ من مساحتها"
                  + ("؛ وأعلى المناطق احتمالًا: " + "، و".join(f"{n} {_ar(int(round(100 * q)))}٪" for n, q in top) if top
                     else "؛ ولا تبلغ منطقة ٣٠٪") + ".")
        out.append(t)
    return out
