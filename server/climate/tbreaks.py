"""The 45-day sub-seasonal MJO index in four sectors (Fahad, 2 Dec 2026, after Dr. Khalid Al-Otaibi's
«Tropical Breaks» chart: «انشر»).

Method (our reading of his chart; his formula is unpublished):
  - JMA's RMM index (OLR + u850 + u200, ENSO removed: the same file daily.py reads), daily from 1992;
  - smoothed with a ~14-day exponential mean (alpha 0.07) minus a ~100-day exponential mean (alpha 0.01): the slow
    background of the season is removed and the fast day-to-day jumps are calmed. Both are one-sided (causal), so the
    last day is final and never redrawn;
  - four sectors by quadrant: EAST 1 = phases 3-4, EAST 2 = 5-6, WEST 1 = 7-8, WEST 2 = 1-2;
  - dwell = 7 days or more moving slower than 3 degrees a day; retrograde = moving west (angle falling) over 3 days.
It reproduces his chart of 29 Nov 2026 (dwell 36 days vs his 38 in EAST 2, same path shape).

Test (25 wet seasons 2001-2026, weekly Kingdom CHIRPS share, wet = top third of its month, base 33 %): as a weekly
forecast it is weaker than the raw index carried at 8 degrees a day (supportive minus suppressing, weeks 1-5:
raw 36/24/14/14/15 points, this index 24/18/16/14/13), because the smoothing delays the signal. So it is shown on the
page for reading the cycle (where the 45-day wave really is, whether it stalls or goes back) and it does NOT change
the seasonal outlook (season.py). Study code and output: project files tropical-breaks/.
"""
import math
import os
from datetime import date, timedelta

import numpy as np

A_FAST, A_SLOW = 0.07, 0.01
SPEED = 8.0
SECT = [("EAST 2", "القطاع الشرقي الثاني", "٥ و٦"), ("WEST 1", "القطاع الغربي الأول", "٧ و٨"),
        ("WEST 2", "القطاع الغربي الثاني", "١ و٢"), ("EAST 1", "القطاع الشرقي الأول", "٣ و٤")]


def _ema(x, al):
    o = np.empty_like(x)
    o[0] = x[0]
    for i in range(1, len(x)):
        o[i] = o[i - 1] + al * (x[i] - o[i - 1])
    return o


def _sector(g):
    return int((g % 360) // 90)      # 0: EAST 2 (0-90), 1: WEST 1, 2: WEST 2, 3: EAST 1


def compute(rows):
    """rows: [(date, r1, r2)] in order, the whole JMA file"""
    if len(rows) < 400:
        return None
    d0 = rows[0][0]
    n = (rows[-1][0] - d0).days + 1
    a = np.full((n, 2), np.nan)
    for d, r1, r2 in rows:
        a[(d - d0).days] = (r1, r2)
    for j in range(2):
        m = np.isnan(a[:, j])
        if m.any():
            a[m, j] = np.interp(np.where(m)[0], np.where(~m)[0], a[~m, j])
    b = _ema(a, A_FAST) - _ema(a, A_SLOW)
    days = [d0 + timedelta(i) for i in range(n)]
    k0 = n - 122                                      # 1 Aug .. 29 Nov in his chart: the last ~4 months
    x, y = b[k0:, 0], b[k0:, 1]
    ang = np.degrees(np.unwrap(np.arctan2(y, x)))
    sp = np.r_[np.full(3, np.nan), (ang[3:] - ang[:-3]) / 3]
    dwell, s = [], 0
    slow = np.abs(np.nan_to_num(sp, nan=99)) < 3
    while s < len(slow):
        if slow[s]:
            e = s
            while e + 1 < len(slow) and slow[e + 1]:
                e += 1
            if e - s + 1 >= 7:
                dwell.append({"a": days[k0 + s].isoformat(), "b": days[k0 + e].isoformat(), "n": e - s + 1,
                              "x": round(float(x[s:e + 1].mean()), 3), "y": round(float(y[s:e + 1].mean()), 3)})
            s = e + 1
        else:
            s += 1
    g = math.degrees(math.atan2(y[-1], x[-1])) % 360
    sec = _sector(g)
    sp7 = float((ang[-1] - ang[-8]) / 7)
    nxt, last = [], sec
    for k in range(1, 46):
        s_ = _sector(g + SPEED * k)
        if s_ != last:
            nxt.append({"sec": s_, "d": (days[-1] + timedelta(k)).isoformat()})
            last = s_
            if len(nxt) == 3:
                break
    # the window (Fahad, 2 Dec 2026: in the western sectors the support and the moisture stay for a long, steady
    # spell, and any trough inside it opens a fertile period; test: western spells last 26 days on average, 76 % over
    # 15 days, against 13 days for the raw phases 7/8/1/2; PW 105 % vs 95 %)
    wnd = {"open": 90 <= g < 270}
    if wnd["open"]:
        k = len(x) - 1
        while k > 0 and 90 <= math.degrees(math.atan2(y[k - 1], x[k - 1])) % 360 < 270:
            k -= 1
        wnd["since"] = days[k0 + k].isoformat() if k > 0 else None
        wnd["to"] = (days[-1] + timedelta(math.ceil(((270 - g) % 360) / SPEED))).isoformat()
    else:
        a_ = (90 - g) % 360
        wnd["from"] = (days[-1] + timedelta(math.ceil(a_ / SPEED))).isoformat()
        wnd["to"] = (days[-1] + timedelta(math.ceil((a_ + 180) / SPEED))).isoformat()
    cur_dwell = dwell[-1]["n"] if dwell and dwell[-1]["b"] == days[-1].isoformat() else 0
    return {"d": days[-1].isoformat(), "x": round(float(x[-1]), 3), "y": round(float(y[-1]), 3),
            "amp": round(float(math.hypot(x[-1], y[-1])), 2), "ang": round(g, 1), "sec": sec,
            "speed": round(sp7, 1), "retro": bool(sp7 < -1), "dwell_now": cur_dwell, "dwell": dwell, "next": nxt, "window": wnd,
            "path": {"d0": days[k0].isoformat(), "x": [round(float(v), 3) for v in x],
                     "y": [round(float(v), 3) for v in y], "sp": [None if not np.isfinite(v) else round(float(v), 2)
                                                              for v in sp]}}


def draw(tb, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    try:
        import figures  # noqa: F401  (the soft watermark on save)
    except Exception:  # noqa: BLE001
        pass
    x, y, sp = np.array(tb["path"]["x"]), np.array(tb["path"]["y"]), tb["path"]["sp"]
    d0 = date.fromisoformat(tb["path"]["d0"])
    fig, ax = plt.subplots(figsize=(8, 8.6), dpi=150)
    fig.patch.set_facecolor("#f8f6f1")
    ax.set_facecolor("white")
    L = max(1.6, float(np.abs(np.r_[x, y]).max()) + 0.25)
    q = tb["sec"]
    qx, qy = [(0, L), (-L, 0), (-L, 0), (0, L)][q], [(0, L), (0, L), (-L, 0), (-L, 0)][q]
    ax.fill_between(qx, qy[0], qy[1], color="#fbf0ea", zorder=0)
    ax.axhline(0, c="#aaa", lw=1)
    ax.axvline(0, c="#aaa", lw=1)
    for s in range(len(x) - 1):
        v = sp[s + 1]
        ax.plot(x[s:s + 2], y[s:s + 2], c="#5b8fc9" if (v is not None and v < -1) else "#d4704f", lw=2.4,
                solid_capstyle="round")
    for dw in tb["dwell"]:
        ax.scatter(dw["x"], dw["y"], s=520, facecolors="none", edgecolors="#6b8a55", lw=2.2, zorder=5)
        ax.text(dw["x"] + 0.1, dw["y"] - 0.13, f"dwell {dw['n']} d", color="#5a7a45", fontsize=10, zorder=6)
    for k in range(0, len(x), 15):
        if k > len(x) - 8:
            break
        ax.annotate((d0 + timedelta(k)).strftime("%d %b"), (x[k], y[k]), xytext=(6, 6),
                    textcoords="offset points", fontsize=8.5, color="#888")
    ax.scatter(x[0], y[0], c="#6b8a55", s=50, zorder=6)
    ax.scatter(x[-1], y[-1], c="k", s=60, zorder=7)
    dl = date.fromisoformat(tb["d"])
    ax.annotate(dl.strftime("%d %b"), (x[-1], y[-1]), xytext=(8, 8), textcoords="offset points", fontsize=10,
                weight="bold")
    g0, r = math.atan2(y[-1], x[-1]), math.hypot(x[-1], y[-1])
    pa = [g0 + math.radians(SPEED * k) for k in range(22)]
    ax.plot([r * math.cos(t) for t in pa], [r * math.sin(t) for t in pa], "--", c="#999", lw=1.4)
    for k in (7, 14, 21):
        t = pa[k]
        ax.scatter(r * math.cos(t), r * math.sin(t), c="#999", s=18)
        ax.annotate((dl + timedelta(k)).strftime("%d %b"), (r * math.cos(t), r * math.sin(t)), xytext=(-12, -14),
                    textcoords="offset points", fontsize=8, color="#777")
    ax.set_xlim(-L, L)
    ax.set_ylim(-L, L)
    ax.set_aspect("equal")
    kw = dict(fontsize=12, weight="bold")
    e = L - 0.1
    ax.text(e, 0.8, "EAST 2\n(phases 5-6)", ha="right", color="#5b8fc9", **kw)
    ax.text(e, -0.8, "EAST 1\n(phases 3-4)", ha="right", color="#5b8fc9", **kw)
    ax.text(-e, 0.8, "WEST 1\n(phases 7-8)", ha="left", color="#d4704f", **kw)
    ax.text(-e, -0.8, "WEST 2\n(phases 1-2)", ha="left", color="#d4704f", **kw)
    ax.set_title("45-day sub-seasonal MJO index\nJMA RMM, ~14-day mean minus ~100-day background · "
                 f"{d0.strftime('%d %b')} - {dl.strftime('%d %b %Y')}", fontsize=11.5)
    ax.text(0, -L - 0.17, "orange = eastward · blue = westward (retrograde) · circle = dwell (7+ days slower than "
            "3°/day) · dashed = carried at 8°/day", ha="center", va="top", fontsize=8.3, color="#666")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def run(rows, fig_dir, log=print):
    tb = compute(rows)
    if not tb:
        log("tbreaks: too few rows")
        return None
    draw(tb, os.path.join(fig_dir, "tb_00.png"))
    log("tbreaks:", tb["d"], SECT[tb["sec"]][0], "amp", tb["amp"], "speed", tb["speed"], "dwell", tb["dwell_now"],
        "next", tb["next"])
    # the path stays: the page draws the chart itself (SVG, Fahad 2 Dec 2026)
    return tb
