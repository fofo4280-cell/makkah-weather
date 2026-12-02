#!/usr/bin/env python3
"""Phase study over the whole year (Fahad, 2 Dec 2026: the southwest and Makkah are unique, terrain matters even in
summer; the rest of the Kingdom responds alike). CHIRPS v2 daily 0.25 deg (IRI library), 2001-2025, every day of the
year; daily share with 5 mm or more and mean rain for: southwest, Makkah/Hijaz, rest of the Kingdom.
    phase_year.py CODE_DIR OUT_JSON"""
import json, os, sys, time, subprocess
from datetime import date, timedelta
import numpy as np
sys.path.insert(0, os.path.join(sys.argv[1], "server", "climate"))
import tropics_long as TL, sa_geo
G = {"الجنوب الغربي": [9, 11, 12, 8], "منطقة مكة": [3, 2], "بقية المملكة": [7, 6, 4, 5, 1, 10, 0]}
W, E, S, N = TL.W, TL.E, TL.S, TL.N

def chunk(a, b, y, tmp="/tmp/ch.nc"):
    import netCDF4
    url = ("https://iridl.ldeo.columbia.edu/SOURCES/.UCSB/.CHIRPS/.v2p0/.daily-improved/.global/.0p25/.prcp/"
           f"X/{W}/{E}/RANGEEDGES/Y/{S}/{N}/RANGEEDGES/T/({a})/({b})/RANGEEDGES/data.nc").replace(" ", "%20")
    for k in range(4):
        r = subprocess.run(f"curl -sfL -m 1500 -o {tmp} '{url}'", shell=True)
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > 1e4:
            break
        time.sleep(30 * (k + 1))
    else:
        print("failed", a, b, flush=True); return None
    with netCDF4.Dataset(tmp) as nc:
        la, lo = np.asarray(nc["Y"][:], float), np.asarray(nc["X"][:], float)
        tv = np.asarray(nc["T"][:], float); un = str(getattr(nc["T"], "units", ""))
        if "julian" in un.lower():
            dd = [date.fromordinal(int(round(v - 1721424.5))) for v in tv]
        else:
            t0 = date(y, int(a.split()[1] == "Jan") and 1 or 7, 1)
            try:
                dd = [date(x.year, x.month, x.day) for x in netCDF4.num2date(tv, un)]
            except Exception:
                dd = [t0 + timedelta(i) for i in range(len(tv))]
        p = np.ma.filled(nc["prcp"][:].astype(float), np.nan)
    os.remove(tmp)
    if la[0] > la[-1]:
        la, p = la[::-1], p[:, ::-1]
    return dd, la, lo, p

def main():
    out = {}
    regs = sa_geo.regions(); mask = wc = None
    for y in range(2001, 2026):
        for a, b in ((f"1 Jan {y}", f"30 Jun {y}"), (f"1 Jul {y}", f"31 Dec {y}")):
            c = chunk(a, b, y)
            if c is None: continue
            dd, la, lo, p = c
            if mask is None:
                LA, LO = np.meshgrid(la, lo, indexing="ij")
                mask = sa_geo.region_of_points(regs, LA.ravel(), LO.ravel()).reshape(LA.shape); wc = np.cos(np.radians(LA))
            for k, d in enumerate(dd):
                pk = p[k]; r = {}
                for g, ids in G.items():
                    m = np.isin(mask, ids) & np.isfinite(pk)
                    if m.sum():
                        r[g] = [round(float((wc * (pk >= 5))[m].sum() / wc[m].sum()), 4), round(float((wc * pk)[m].sum() / wc[m].sum()), 3),
                                round(float((wc * (pk >= 1))[m].sum() / wc[m].sum()), 4)]
                out[d.isoformat()] = r
        print("year", y, len(out), flush=True)
    json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)

main()
