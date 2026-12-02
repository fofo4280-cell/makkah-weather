#!/usr/bin/env python3
"""Seed of the 3-hourly zone verification log (verif.py) from past days (Fahad 29 Nov 2026, «تم.. قم بعملك»).

For each day D the night's state is rebuilt from the archived GFS 12 UTC run of D-1 (AWS), as the midnight report
had it: the 3-hourly zone reading (timing.py), the column (vertical.py) and the night sea cells (seacell.py); the
Rossby support comes from the published series (tw, an analysis: slightly better than the forecast the night had).
engine.day_read then gives the calls of D, D+1, D+2, and the observed rain of every zone is read every 3 hours
(PERSIANN-PDIR-Now 3-hourly). Writes OUT/verif_hind.json and prints the scores.

    verif_hind.py OUT FIRST_DAY LAST_DAY
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily as D  # noqa: E402
import seacell  # noqa: E402
import timing  # noqa: E402
import verif  # noqa: E402
import vertical  # noqa: E402

CL = "https://raw.githubusercontent.com/fofo4280-cell/makkah-weather/climate-data/mjo.json"


def state(day, tw):
    cyc = (datetime(day.year, day.month, day.day) - timedelta(days=1)).strftime("%Y%m%d") + "12"
    st = {"tw": tw, "cycle": cyc}
    st["timing"] = timing.fetch(cyc, day, 3, D.gfs_fields, procs=4)
    st["vertical"] = vertical.fetch(cyc, 3, D.gfs_fields)
    st["seacell"] = seacell.fetch(cyc, 3, D.gfs_fields)
    return cyc, st


def main():
    out, a, b = sys.argv[1], date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
    tw = json.load(urllib.request.urlopen(CL, timeout=120)).get("tw")
    path = os.path.join(out, "verif_hind.json")
    log = {"v": 2, "zf": {}, "obsz": {}}
    days = [a + timedelta(days=k) for k in range((b - a).days + 1)]

    def one(d):
        try:
            return d, state(d, tw)
        except Exception as e:  # noqa: BLE001
            print("state failed", d, repr(e)[:200], flush=True)
            return d, None
    with ThreadPoolExecutor(3) as ex:
        for d, r in ex.map(one, days):
            if r:
                verif.record_zones(log, d, r[0], r[1], hind=True)
                print("forecast", d, {k: sum(1 for e in x["z"].values() if e[0] >= 2) for k, x in log["zf"].get(d.isoformat(), {}).items()}, flush=True)
            json.dump(log, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
    # observations: every day with a forecast at any lead, up to yesterday
    import obs_rain
    for d in sorted(log["zf"]):
        dd = date.fromisoformat(d)
        if dd >= date.today():
            continue
        z = obs_rain.zones_day(dd)
        if z:
            log["obsz"][d] = {"src": "pdir3h", "z": z}
            print("observed", d, sorted(k for k, v in z.items() if v[2] >= verif.ZWET_DAY), flush=True)
        json.dump(log, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
    sc = verif.zone_scores(log)
    for k, s in sc.items():
        n = s["a"] + s["b"] + s["c"]
        print(f"LEAD {k}: days {s['days']} a {s['a']} b {s['b']} c {s['c']} d {s['d']}  POD {verif.pct(s['a'], s['a'] + s['c'])} "
              f"FAR {verif.pct(s['b'], s['a'] + s['b'])} CSI {verif.pct(s['a'], n)} bias {round((s['a'] + s['b']) / max(s['a'] + s['c'], 1), 2)}")
        print("  reliability", {verif.CALL_NAME[c]: (x[0], verif.pct(x[1], x[0])) for c, x in s["rel"].items()})
        print("  timing hits on time", s["time"], "obs rain frames at night", s["night"])
        print("  mechanisms", {m: (x[0], verif.pct(x[1], x[0])) for m, x in s["mech"].items()})
        print("  best strength threshold", verif.best_threshold(s["S"]))
    json.dump({k: {kk: vv for kk, vv in s.items() if kk != "S"} for k, s in sc.items()},
              open(os.path.join(out, "scores.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
