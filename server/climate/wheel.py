"""The eight-phase wheel from Dr. Khalid's own index (Fahad 11 Dec 2026: «ابني عجلة المراحل الثمانية من المؤشر نفسه").

His wheel is PCA1/PCA2 of his warm/cold event index; his main map matches the 800 hPa velocity potential (pattern
correlation 0.9), so ours = the two leading EOFs of the 15 S-15 N mean 800 hPa velocity potential profile
(64 longitudes), after removing the seasonal cycle (3 harmonics, GFS 12 UTC 2021-2026) and the mean of the previous
120 days; the two components are a 3-day trailing mean (GFS 2021-26: support 54 vs 28 % at 3 days, as unsmoothed). EOFs fitted on ERA5 850 hPa 1998-2022 (variance 40 % + 29 %), turned to the RMM phase layout
(2-3 Indian Ocean, 4-5 Maritime Continent, 6-7 West Pacific, 8-1 Western Hemisphere/Africa).
Tests (Kingdom wet weeks, base 33 %): ERA5 1998-2022 week starting 3 days later: phases 6/7/8 45/54/50 %,
2/3/4 14/15/15 %, weak 34 % (BoM RMM same weeks 6-8 50 %, 2-4 15 %: same skill). GFS 2021-2026: 6-8 56/45/54 %, 3 7 %.
Same phase as BoM on 62-64 % of active days; GFS vs ERA5 on the overlap 80 %.
wheel.npz: eof (2, 64), sd, sgn, off (alignment), lo, coef (7, 64) seasonal cycle, seed profiles to 10 Dec 2026.
The analysed daily profiles are kept in state/hist/wheel_prof.npz (400 days).
"""
import os
from datetime import date, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = 400
SUP, SUPR = (7, 8, 1), (2, 3, 4)   # Fahad 11 Dec 2026: 7, 8 and 1 support; 6 weak support


def _w():
    z = np.load(os.path.join(HERE, "wheel.npz"))
    return {k: z[k] for k in z.files}


def profile(c, lo):
    """15 S-15 N mean of a 1 degree global field (rows 90 N .. 90 S) on the wheel's longitudes"""
    la = np.arange(90, -91, -1.0)
    j = (la >= -15) & (la <= 15)
    w = np.cos(np.radians(la[j]))
    p = (c[j] * w[:, None]).sum(0) / w.sum()
    return np.interp(lo, np.r_[np.arange(360.0), 360.0], np.r_[p, p[0]])


def _cache(state, W):
    P = {date.fromisoformat(str(d)): p for d, p in zip(W["seed_d"], W["seed_p"])}
    path = os.path.join(state, "hist", "wheel_prof.npz") if state else None
    if path and os.path.exists(path):
        try:
            z = np.load(path)
            P.update({date.fromisoformat(str(d)): p for d, p in zip(z["d"], z["p"])})
        except Exception:  # noqa: BLE001
            pass
    return P, path


def phase_of(a):
    return int(((np.degrees(a) - 180) % 360) // 45) + 1


def run(CH, today, state=None, log=print):
    """CH {date: 800 hPa velocity potential, 1 degree}; days <= today are analyses (cached), later ones forecasts"""
    W = _w()
    lo = W["lo"]
    P, path = _cache(state, W)
    for d, c in CH.items():
        if d <= today:
            P[d] = profile(c, lo).astype(np.float32)
    P = {d: p for d, p in P.items() if (today - d).days <= KEEP}
    if path:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ks = sorted(P)
            np.savez_compressed(path, d=np.array([d.isoformat() for d in ks]), p=np.array([P[d] for d in ks]))
        except Exception as e:  # noqa: BLE001
            log("wheel cache save failed:", repr(e))
    F = {d: profile(c, lo) for d, c in CH.items() if d > today}
    S = {**P, **F}
    d0, d1 = min(S), max(S)
    days = [d0 + timedelta(days=k) for k in range((d1 - d0).days + 1)]
    have = np.array([d in S for d in days])
    if have.sum() < 150:
        return None
    X = np.array([S[d] if d in S else np.full(len(lo), np.nan) for d in days], dtype=float)
    idx = np.arange(len(days))
    for j in range(X.shape[1]):          # short gaps filled linearly
        X[~have, j] = np.interp(idx[~have], idx[have], X[have, j])
    tt = 2 * np.pi * np.array([d.timetuple().tm_yday for d in days]) / 365.25
    H = np.column_stack([np.ones_like(tt)] + [f(k * tt) for k in (1, 2, 3) for f in (np.sin, np.cos)])
    A = X - H @ W["coef"]
    cs = np.cumsum(np.vstack([np.zeros((1, A.shape[1])), A]), 0)
    rows, PC = [], {}
    for i in range(120, len(days)):
        b = A[i] - (cs[i] - cs[i - 120]) / 120
        PC[i] = (b @ W["eof"].T) / W["sd"]
        pc = np.mean([PC[j] for j in (i - 2, i - 1, i) if j in PC], axis=0)   # 3-day trailing mean (same skill, smoother)
        a = float(W["sgn"]) * np.arctan2(pc[1], pc[0]) + float(W["off"])
        amp = float(np.hypot(*pc))
        rows.append({"d": days[i].isoformat(), "r1": round(amp * np.cos(a), 3), "r2": round(amp * np.sin(a), 3),
                     "phase": phase_of(a), "amp": round(amp, 2), "fc": days[i] > today, "gap": not bool(have[i])})
    obs = [r for r in rows if not r["fc"]][-45:]
    fc = [r for r in rows if r["fc"]]
    out = {"obs": obs, "fc": fc}
    out["read"] = read(obs, fc)
    log("wheel:", [(r["d"][5:], r["phase"], r["amp"]) for r in obs[-3:]], "fc", [(r["d"][5:], r["phase"], r["amp"]) for r in fc[::3]])
    return out


WHERE = {1: "غرب الكرة وأفريقيا", 2: "المحيط الهندي", 3: "المحيط الهندي", 4: "القارة البحرية", 5: "القارة البحرية",
         6: "غرب الهادئ", 7: "غرب الهادئ", 8: "غرب الكرة وأفريقيا"}
WET = {1: 42, 2: 14, 3: 15, 4: 15, 5: 32, 6: 45, 7: 54, 8: 50}


def cls(r):
    if r["amp"] < 1:
        return "weak"
    return "sup" if r["phase"] in SUP else "supr" if r["phase"] in SUPR else "sup6" if r["phase"] == 6 else "mid"


def _ard(d):
    from report2 import ar
    from lowwarm import AR_MONTHS
    d = date.fromisoformat(d)
    return f"{ar(d.day)} {AR_MONTHS[d.month - 1]}"


def read(obs, fc):
    from report2 import ar
    if not obs:
        return None
    o = obs[-1]
    nm = lambda x: f"{x:.1f}".replace(".", "٫")
    t = f"عجلة المراحل الثماني من مؤشر الدكتور: الطور {ar(o['phase'])} ({WHERE[o['phase']]}) بسعة {ar(nm(o['amp']))}"
    c = cls(o)
    if c == "weak":
        t += "، والتذبذب ضعيف فلا حكم للطور"
    else:
        t += f"، {'وهو داعم' if c == 'sup' else 'وهو كابح' if c == 'supr' else 'وهو تمهيد ودعم ضعيف' if c == 'sup6' else 'وهو طور انتقالي'}: تاريخيًا يصير الأسبوع الذي يبدأ بعد ٣ أيام ممطرًا في {ar(WET[o['phase']])}٪ من المرات مقابل ٣٣٪ معتادًا"
    nxt = next((r for r in fc if cls(r) == "sup"), None) if c != "sup" else None
    if nxt:
        k = (date.fromisoformat(nxt['d']) - date.fromisoformat(o['d'])).days
        cf = "عالية" if k <= 7 else "متوسطة" if k <= 12 else "منخفضة"
        t += f". ويتوقع النموذج الأمريكي أن تبلغ العجلة الأطوار الداعمة قرابة {_ard(nxt['d'])}، والثقة {cf}"
    elif fc:
        e = fc[-1]
        t += f". وفي آخر التوقع ({_ard(e['d'])}) الطور {ar(e['phase'])} بسعة {ar(nm(e['amp']))}"
    return t + "."
