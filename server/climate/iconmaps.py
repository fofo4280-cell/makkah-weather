#!/usr/bin/env python3
"""The German ICON maps of the oscillation page, drawn the moment an ICON run is complete (Fahad, 22 Dec 2026: «هذه
مرتبطة بتحديثات الأمريكي أو الألماني أو الأوروبي أولا بأول»). Before, they were redrawn only inside the GFS maps run
(maps.yml), so an ICON run complete at 15:25 UTC waited for the GFS 15-day files and then for the night report.

iconmaps.py river <out>   river + storms on it (river.py), 2 m temperature every 3 hours (ksa kt2), river timetable
                          (tabx rivtt): ICON alone, about 3 h 25 min after the run's hour
iconmaps.py winds <out>   wind collision (taifconv) + Red Sea flow and inland energy (redsea): ICON winds with the CAPE of
                          the GFS run of the same hour, which is out to 7.5 days about an hour later
<out> holds the published page data (mjo.json is read for the river's support strip). Writes <out>/fig and
<out>/icon.json, shaped like mjo.json, for pubmaps.py lay. ICON_CYCLE=YYYYMMDDHH: a given run.
iconmaps.py newest        prints the newest complete ICON 00/12 UTC run (nothing when none)

Only the 00 and 12 UTC runs reach 180 h; the 06/18 runs stop at 120 h and would shorten every map by 2.5 days.
"""
import json
import os
import sys
import traceback
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import icon  # noqa: E402

# DWD writes the variables of a step within a minute or two of each other: a run counts as complete when the last step
# of all of these is there
LAST = [("T_2M", ""), ("V_10M", ""), ("TOT_PREC", ""), ("CAPE_ML", ""), ("PS", ""), ("U", "850"), ("V", "500"), ("T", "500"),
        ("RELHUM", "850"), ("RELHUM", "500")]


def complete(run):
    try:
        for var, lev in LAST:
            icon._http(icon._url(var, run, 180, lev), tries=1, head=True)
        return True
    except Exception:  # noqa: BLE001
        return False


def newest():
    t = datetime.now(timezone.utc)
    t = t.replace(hour=t.hour // 12 * 12, minute=0, second=0, microsecond=0)
    for k in range(3):
        r = (t - timedelta(hours=12 * k)).strftime("%Y%m%d%H")
        if complete(r):
            return r
    return None


def gfs_static(cycle, fh, extra=(), res="0p25", fields=None):
    """GFS terrain and land mask only: the run of the same hour may not be out yet, an earlier one is the same"""
    import daily
    err = None
    t = datetime.strptime(cycle, "%Y%m%d%H")
    for back in (0, 6, 12, 18):
        try:
            return daily.gfs_fields((t - timedelta(hours=back)).strftime("%Y%m%d%H"), fh, extra, res, fields)
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


# ------------------------------------------------------------------ the 2 m temperature every 3 hours
_T = {}


def _t2_frame(job):
    import numpy as np
    import ksa
    from datetime import date
    from PIL import Image
    k, h, d, fh, fig = job
    try:
        la, lo = np.linspace(90, -90, 721), np.arange(1440) * 0.25
        a, lat, lon = ksa.cut(icon.field(_T["cycle"], fh, "T_2M"), la, lo)
        f = {"t2": a - 273.15, "lat": lat, "lon": lon, **_T["static"]}
        p = os.path.join(fig, f"kt2h_{k:02d}_{h:02d}.png")
        ksa.draw(p, "kt2", f, width_px=1400, when=date.fromisoformat(d), model="الألماني", hour=h, run=_T["cycle"])
        Image.open(p).convert("RGB").save(p[:-4] + ".webp", "WEBP", quality=78, method=4)
        if h == 15:      # the day's own picture (12 UTC), shown when a day has no frames
            os.replace(p, os.path.join(fig, f"kt2_{k:02d}.png"))
        else:
            os.remove(p)
        ex = ksa.explain("kt2", f)
        return k, {"h": h, "t": {"kt2": ex[0] if ex else ""}}
    except Exception as e:  # noqa: BLE001
        print("2 m temperature failed", d, h, repr(e)[:160], flush=True)
        return k, None


def t2(run, fig, procs=3):
    import numpy as np
    import ksa
    from multiprocessing import get_context
    t0 = datetime.strptime(run, "%Y%m%d%H")
    s = gfs_static(run, 0, fields=ksa.STATIC)
    la, lo = np.linspace(90, -90, 721), np.arange(1440) * 0.25
    _T.update(cycle=run, static={k: ksa.cut(a, la, lo)[0] for k, a in s.items()})
    steps = range(0, icon.steps(run)[-1] + 1, 3)
    icon.prefetch(run, steps, [("T_2M", "")])
    icon.index(run)
    days = sorted({(t0 + timedelta(hours=x + 3)).date().isoformat() for x in steps})
    jobs = []
    for x in steps:
        mk = t0 + timedelta(hours=x + 3)
        jobs.append((days.index(mk.date().isoformat()), mk.hour, mk.date().isoformat(), x, fig))
    hrs = [[] for _ in days]
    with get_context("fork").Pool(procs) as pool:
        for k, r in pool.imap(_t2_frame, jobs):
            if r:
                hrs[k].append(r)
    n = sum(map(len, hrs))
    print("2 m temperature:", n, "of", len(jobs), "frames", flush=True)
    if n < 0.8 * len(jobs):
        raise RuntimeError(f"2 m temperature: only {n} of {len(jobs)} frames")
    return {"days": days, "hrs": hrs, "t2_model": "icon"}


def timetable(run, fig):
    import tabx
    day = (datetime.now(timezone.utc) + timedelta(hours=3)).date()
    C = tabx.ec_points(run, day, hum=False)
    if C["ivt_src"] != "icon":
        raise RuntimeError("the timetable was not read from ICON")
    info = tabx.draw_rivtt(C, os.path.join(fig, "rivtt.png"))
    return {"rivtt": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"), "rivtt_info": info}


# ------------------------------------------------------------------ the two parts
def river_part(run, out, res):
    import daily
    import river
    fig = os.path.join(out, "fig")
    fert = daily.river_fert_prev(out)
    r = river.run(run, fig, gfs_fields=gfs_static, defer=True, use_icon=True)
    river.draw_rivers(fert)
    good = sum(1 for x in (r or {}).get("rows", []) if x.get("g"))
    if not r or good < 6:
        raise RuntimeError(f"river: only {good} days read")
    r["ver"] = "i" + run
    res["river"] = r
    for name, fn in (("ksa", lambda: t2(run, fig)), ("tabx", lambda: timetable(run, fig))):
        try:
            res[name] = fn()
        except Exception:  # noqa: BLE001   (the page keeps its own)
            traceback.print_exc()
    res["icon_cycle"] = run


def winds_part(run, out, res):
    import daily
    import redsea
    import taifconv
    fig = os.path.join(out, "fig")
    src = icon.fields_like_gfs(daily.gfs_fields, allow=icon.WINDS)
    taifconv.ICON_ONLY = redsea.ICON_ONLY = True
    tc = taifconv.run(src, run, fig, model="الألماني")
    tc["model"] = "icon"
    taifconv.hourly(src, run, fig, tc)
    rs = redsea.run(src, run, fig)
    redsea.hourly(src, run, fig, rs)
    nt = sum(len(r.get("hours") or []) for r in tc["rows"])
    nr = sum(len(r.get("hours") or []) for r in rs["rows"])
    if nt < 40 or nr < 40:
        raise RuntimeError(f"collision {nt} frames, Red Sea {nr} frames: not published")
    res.update(taifc=tc, rsflow=rs, icon_w_cycle=run, icon_w_gfs=run)


def main():
    what = sys.argv[1]
    if what == "newest":
        print(newest() or "")
        return
    out = sys.argv[2]
    run = os.environ.get("ICON_CYCLE") or newest()
    if not run:
        sys.exit("no complete ICON run")
    os.makedirs(os.path.join(out, "fig"), exist_ok=True)
    if not icon.prepare(run):
        sys.exit("ICON not readable")
    if icon.run_for(run)[0] != run:
        sys.exit(f"ICON run {run} is not complete")
    # the pictures of the page leave this folder first: only what this run draws may be published
    import pubmaps
    rx = (pubmaps.RIVER_F, pubmaps.KT2_F) if what == "river" else (pubmaps.WINDS_F,)
    for f in os.listdir(os.path.join(out, "fig")):
        if any(x.match(f) for x in rx):
            os.remove(os.path.join(out, "fig", f))
    res = {"icon_updated": None}
    (river_part if what == "river" else winds_part)(run, out, res)
    res["icon_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    with open(os.path.join(out, "icon.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, separators=(",", ":"))
    print("ICON", what, run, "done:", sorted(res), flush=True)


if __name__ == "__main__":
    main()
