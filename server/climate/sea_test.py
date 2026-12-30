#!/usr/bin/env python3
"""Test of the published sea-cell line and refill of the observed rain with the microwave-checked product (30 Dec 2026).

    sea_test.py OUT FIRST LAST [workers]
For each Makkah day: obs.json = the region shares (obsday.grid: PDIR-Now 3-hourly kept only where CMORPH2 has 1 mm) and
the wet share of the sea strip and coast of every stretch of seacell.py for the night day 21 h -> next day 21 h; si.json =
the sea-cell index of night 0 of the GFS 12 UTC run of that day."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def one(ds):
    import obsday, seacell, sa_geo, daily as D
    d = date.fromisoformat(ds)
    r = {"d": ds}
    try:
        n = seacell.night(D.gfs_fields, d.strftime("%Y%m%d") + "12", 0)
        r["si"], r["strong"], r["plain"] = n["si"], n["strong"], n["plain"]
        r["times"] = [[t["h"], t["si"]] for t in n["times"]]
        r["M"] = {k: [m.tolist() for m in v] for k, v in seacell._MASKS.items() if k in seacell.NAME} if ds == FIRST else None
    except Exception as e:  # noqa: BLE001
        r["err"] = repr(e)[:200]
    try:
        # the Makkah day ds for the regions; the day after it for the night that starts at 9 PM of ds
        for key, dd in (("day", d), ("next", d + timedelta(days=1))):
            g = obsday.grid(dd)
            if g is None:
                continue
            a, lat, lon, t0, t1, nf, chk = g
            v = np.nan_to_num(a)
            if key == "day":
                regs = sa_geo.regions()
                LA, LO = np.meshgrid(lat, lon, indexing="ij")
                ri = sa_geo.region_of_points(regs, LA.ravel(), LO.ravel()).reshape(v.shape)
                r["regions"] = {x["name"].removeprefix("منطقة "): round(float((v[ri == k] >= 1).mean()), 4)
                                for k, x in enumerate(regs) if (ri == k).any()}
                r["ksa1"] = round(float((v[ri >= 0] >= 1).mean()), 4)
                r["frames"], r["mw"] = nf, chk
            la, lo = seacell._grid()
            r.setdefault("st", {})[key] = {}
            for k, (sea, coast) in seacell._MASKS.items():
                if k not in seacell.NAME:
                    continue
                res = []
                for m in (sea, coast):
                    vals = [v[np.ix_(abs(lat - la[j]) <= .125, abs(lon - lo[i]) <= .125)].ravel() for j, i in zip(*np.nonzero(m))]
                    x = np.concatenate(vals) if vals else np.zeros(1)
                    res.append([round(float((x >= 1).mean()), 3), round(float(x.max()), 1)])
                r["st"][key][k] = res
    except Exception as e:  # noqa: BLE001
        r["err2"] = repr(e)[:200]
    r.pop("M", None)
    return r


FIRST = None


def main():
    out, a, b = sys.argv[1:4]
    n = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    a, b = date.fromisoformat(a), date.fromisoformat(b)
    days = [(a + timedelta(days=k)).isoformat() for k in range((b - a).days + 1)]
    rows = []
    with ProcessPoolExecutor(n) as ex:
        for r in ex.map(one, days):
            rows.append(r)
            print(r["d"], r.get("err"), r.get("err2"), (r.get("mw") or {}).get("used"), r.get("si"), flush=True)
            json.dump(rows, open(os.path.join(out, "rows.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
