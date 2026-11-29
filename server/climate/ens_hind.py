#!/usr/bin/env python3
"""Test of the ensemble agreement (ensconf.py) on past days: for each day D the ECMWF ensemble of D-1 12 UTC (AWS
archive) with the night's column, sea cells and Rossby support rebuilt as verif_hind.py does; leads 0-2. Writes
OUT/ens_hind.json {day: {lead: {zone: [yes, any, members, peaks]}}}; compared with the observed rain afterwards.

    ens_hind.py OUT FIRST_DAY LAST_DAY [LEADS] [PROCS]
LEADS 1 = lead 0 only (a third of the steps), PROCS = parallel requests (fewer: fewer 503 SlowDown answers from S3)
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import daily as D  # noqa: E402
import ensconf  # noqa: E402
import seacell  # noqa: E402
import vertical  # noqa: E402

CL = "https://raw.githubusercontent.com/fofo4280-cell/makkah-weather/climate-data/mjo.json"


def main():
    out, a, b = sys.argv[1], date.fromisoformat(sys.argv[2]), date.fromisoformat(sys.argv[3])
    leads = int(sys.argv[4]) if len(sys.argv) > 4 else 3
    procs = int(sys.argv[5]) if len(sys.argv) > 5 else 8
    tw = json.load(urllib.request.urlopen(CL, timeout=120)).get("tw")
    path = os.path.join(out, "ens_hind.json")
    res = {}
    d = a
    while d <= b:
        cyc = (datetime(d.year, d.month, d.day) - timedelta(days=1)).strftime("%Y%m%d") + "12"
        try:
            st = {"tw": tw, "cycle": cyc, "vertical": vertical.fetch(cyc, 3, D.gfs_fields),
                  "seacell": seacell.fetch(cyc, 3, D.gfs_fields)}
            E = ensconf.fetch(cyc, d, leads, procs)
            ag = ensconf.agree(E, st, d)
            for k in range(leads):
                dk = (d + timedelta(days=k)).isoformat()
                if dk in ag:
                    res.setdefault(dk, {})[str(k)] = ag[dk]
            print("day", d, "members", E["members"], {k: sum(1 for x in v.values() if x[0] >= 25) for k, v in ag.items()}, flush=True)
        except Exception as e:  # noqa: BLE001
            print("day failed", d, repr(e)[:200], flush=True)
        json.dump(res, open(path, "w"), separators=(",", ":"))
        d += timedelta(days=1)


if __name__ == "__main__":
    main()
